from django.db import IntegrityError, transaction
from django.test import TransactionTestCase

from postings.models import SourceAuthorization, SourceScope


class RegistryIntegrityTests(TransactionTestCase):
    def setUp(self):
        self.scope = SourceScope.objects.create(
            scope_key="synthetic:integrity:v1",
            kind="synthetic",
            provider="original-fixture",
            tenant="integrity-tests",
            enabled=True,
        )

    def test_scope_cannot_be_repurposed_as_live_or_given_a_new_identity(self):
        for change in ({"kind": "live"}, {"scope_key": "replacement-scope"}):
            with self.subTest(change=change):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    SourceScope.objects.filter(pk=self.scope.pk).update(**change)
        self.scope.refresh_from_db()
        self.assertEqual(self.scope.kind, "synthetic")
        self.assertEqual(self.scope.scope_key, "synthetic:integrity:v1")

    def test_operator_can_pause_without_rewriting_scope_identity(self):
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
        self.scope.refresh_from_db()
        self.assertFalse(self.scope.enabled)
        self.assertEqual(self.scope.scope_key, "synthetic:integrity:v1")

    def test_review_change_requires_an_appended_authorization_revision(self):
        original = SourceAuthorization.objects.create(
            scope=self.scope, revision=1, status="unverified"
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            SourceAuthorization.objects.filter(pk=original.pk).update(status="approved")
        SourceAuthorization.objects.create(scope=self.scope, revision=2, status="approved")
        self.assertEqual(
            list(self.scope.authorizations.order_by("revision").values_list("revision", "status")),
            [(1, "unverified"), (2, "approved")],
        )
