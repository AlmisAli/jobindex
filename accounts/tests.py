from unittest.mock import patch
from django.core import signing
from django.db import DatabaseError, IntegrityError, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from notifications.models import Outbox
from notifications.queue import enqueue_email
from notifications.test_fixtures import PublicAlertFixture
from .models import User, SavedJob, SavedSearch
from .security import token_for, token_data, token_matches

@override_settings(ROOT_URLCONF="jobindex.web_urls",SITE_URL="http://testserver")
class AccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="first@example.com",email="First@EXAMPLE.com",password="A-long-passphrase-923!")
        self.other = User.objects.create_user(username="other@example.com",email="other@example.com",password="Another-passphrase-923!")

    def test_canonical_email_and_case_insensitive_unique(self):
        self.assertEqual(self.user.email,"first@example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username="FIRST@example.com",email="FIRST@example.com",password="somepass")

    def test_scoped_tokens_expiry_and_state_replay(self):
        token = token_for(self.user,"verification")
        data = token_data(token,"verification")
        self.assertTrue(token_matches(self.user,data,"verification"))
        with self.assertRaises(signing.BadSignature):
            token_data(token,"reset")
        with patch("django.core.signing.time.time",return_value=timezone.now().timestamp()+86401):
            with self.assertRaises(signing.SignatureExpired):
                token_data(token,"verification")
        self.user.verified_at = timezone.now()
        self.assertFalse(token_matches(self.user,data,"verification"))
        reset = token_data(token_for(self.user,"reset"),"reset")
        self.user.set_password("changed-password")
        self.assertFalse(token_matches(self.user,reset,"reset"))

    def test_unsubscribe_key_crosses_services_without_session_signing_power(self):
        from notifications.models import Recipient
        from notifications.tokens import unsubscribe_token
        recipient = Recipient(user_id=self.user.pk,email=self.user.email,unsubscribe_nonce=self.user.unsubscribe_nonce)
        with override_settings(SECRET_KEY="notifier-only-secret",UNSUBSCRIBE_SIGNING_KEY="shared-scoped-unsubscribe-secret"):
            token = unsubscribe_token(recipient)
            forged_verification = signing.dumps({"uid":self.user.pk},key="shared-scoped-unsubscribe-secret",salt="accounts.verification")
        with override_settings(SECRET_KEY="web-only-secret",UNSUBSCRIBE_SIGNING_KEY="shared-scoped-unsubscribe-secret"):
            self.assertTrue(token_matches(self.user,token_data(token,"unsubscribe"),"unsubscribe"))
            with self.assertRaises(signing.BadSignature):
                token_data(forged_verification,"verification")
            with patch("django.core.signing.time.time",return_value=timezone.now().timestamp()+2592001):
                with self.assertRaises(signing.SignatureExpired):
                    token_data(token,"unsubscribe")

    def test_verification_get_is_readonly_and_post_is_single_use(self):
        url = reverse("accounts:verify",kwargs={"token":token_for(self.user,"verification")})
        self.assertEqual(self.client.get(url).status_code,200)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.verified_at)
        self.assertEqual(self.client.post(url).status_code,200)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.verified_at)
        verified = self.user.verified_at
        self.client.post(url)
        self.user.refresh_from_db()
        self.assertEqual(self.user.verified_at,verified)

    def test_saved_state_ownership_and_post_only_mutations(self):
        job = SavedJob.objects.create(user=self.other,job_id=123)
        search = SavedSearch.objects.create(user=self.other,name="Private",parameters={})
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(reverse("accounts:delete_saved_job",kwargs={"pk":job.pk})).status_code,404)
        self.assertEqual(self.client.post(reverse("accounts:delete_saved_search",kwargs={"pk":search.pk})).status_code,404)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code,405)
        self.assertEqual(self.client.get(reverse("accounts:save_job",kwargs={"job_id":123})).status_code,405)
        self.assertEqual(self.client.post(reverse("accounts:save_job",kwargs={"job_id":123})).status_code,404)
        self.assertNotContains(self.client.get(reverse("accounts:saved_searches")),"Private")

    def test_safe_redirect_and_csrf(self):
        response = self.client.post(reverse("accounts:login"),{"username":self.user.email,"password":"A-long-passphrase-923!","next":"https://evil.example/"})
        self.assertEqual(response["Location"],"/")
        from django.test import Client
        csrf_client = Client(enforce_csrf_checks=True)
        self.assertEqual(csrf_client.post(reverse("accounts:login"),{}).status_code,403)

    def test_reset_request_does_not_disclose_account_and_reset_replay_fails(self):
        self.user.verified_at = timezone.now(); self.user.save(update_fields=["verified_at"])
        known = self.client.post(reverse("accounts:password_reset"),{"email":self.user.email})
        unknown = self.client.post(reverse("accounts:password_reset"),{"email":"absent@example.com"})
        self.assertEqual((known.status_code,known["Location"]),(unknown.status_code,unknown["Location"]))
        self.assertEqual(Outbox.objects.filter(kind="reset").count(),1)
        token = token_for(self.user,"reset")
        url = reverse("accounts:password_reset_confirm",kwargs={"token":token})
        result = self.client.post(url,{"password":"New-passphrase-959!","password_confirm":"New-passphrase-959!"})
        self.assertEqual(result.status_code,302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-passphrase-959!"))
        self.assertEqual(Outbox.objects.get(kind="reset").state,"cancelled")
        self.client.post(url,{"password":"Later-passphrase-959!","password_confirm":"Later-passphrase-959!"})
        self.user.refresh_from_db()
        self.assertFalse(self.user.check_password("Later-passphrase-959!"))

    def test_opt_in_requires_verified_email_and_unsubscribe_get_is_readonly(self):
        self.client.force_login(self.user)
        self.client.post(reverse("accounts:preferences"),{"alerts_enabled":"on"})
        self.user.refresh_from_db(); self.assertFalse(self.user.alerts_enabled)
        self.user.verified_at = timezone.now(); self.user.alerts_enabled = True
        self.user.save(update_fields=["verified_at","alerts_enabled"])
        row = enqueue_email(user_id=self.user.pk,kind="alert",recipient=self.user.email,subject="New job",text_body="private",dedupe_key="test:alert",metadata={"nonce":str(self.user.unsubscribe_nonce)})
        token = token_for(self.user,"unsubscribe")
        url = reverse("notifications:unsubscribe",kwargs={"token":token})
        self.client.get(url); self.user.refresh_from_db(); self.assertTrue(self.user.alerts_enabled)
        self.assertEqual(self.client.post(url,{}).status_code,400)
        self.assertEqual(self.client.post(url,{"List-Unsubscribe":"One-Click"}).status_code,200)
        self.user.refresh_from_db(); row.refresh_from_db()
        self.assertFalse(self.user.alerts_enabled); self.assertEqual(row.state,"cancelled")
        self.assertEqual(row.text_body,"")
        self.assertEqual(self.client.post(url,{"List-Unsubscribe":"One-Click"}).status_code,400)

    def test_deletion_removes_personal_queue_data_and_saved_state(self):
        self.client.force_login(self.user)
        SavedJob.objects.create(user=self.user,job_id=100)
        row = enqueue_email(user_id=self.user.pk,kind="verification",recipient=self.user.email,subject="Verify",text_body="secret",dedupe_key="delete:mail")
        self.client.post(reverse("accounts:delete"),{"password":"A-long-passphrase-923!"})
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(SavedJob.objects.filter(user_id=self.user.pk).exists())
        row.refresh_from_db()
        self.assertEqual((row.state,row.recipient,row.text_body,row.metadata),("cancelled","","",{}))

    def test_signup_verification_and_reset_links_complete_account_lifecycle(self):
        from urllib.parse import urlsplit
        signup = reverse("accounts:signup")
        credentials = {"email":"New@EXAMPLE.com","password":"Unique-passphrase-972!"}
        response = self.client.post(signup,credentials)
        self.assertEqual(response.status_code,200)
        user = User.objects.get(email="new@example.com")
        self.assertIsNone(user.verified_at)
        verification = Outbox.objects.get(user_id=user.pk,kind="verification")
        verify_url = urlsplit(verification.text_body.splitlines()[1]).path
        self.assertEqual(self.client.post(verify_url).status_code,200)
        user.refresh_from_db()
        self.assertIsNotNone(user.verified_at)
        self.assertEqual(self.client.post(reverse("accounts:login"),{"username":user.email,"password":credentials["password"]}).status_code,302)
        self.assertEqual(self.client.post(reverse("accounts:password_reset"),{"email":user.email}).status_code,302)
        reset = Outbox.objects.get(user_id=user.pk,kind="reset")
        reset_url = urlsplit(reset.text_body.splitlines()[1]).path
        new_password = "Different-passphrase-973!"
        self.assertEqual(self.client.post(reset_url,{"password":new_password,"password_confirm":new_password}).status_code,302)
        user.refresh_from_db()
        self.assertTrue(user.check_password(new_password))
        self.assertEqual(self.client.get(reverse("accounts:preferences")).status_code,302)

    def test_duplicate_signup_preserves_credentials_and_recovers_verification(self):
        url = reverse("accounts:signup")
        original = self.user.password
        response = self.client.post(url,{"email":self.user.email.upper(),"password":"Replacement-passphrase-972!"})
        self.assertEqual(response.status_code,200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.password,original)
        self.assertEqual(User.objects.filter(email=self.user.email).count(),1)
        self.assertEqual(Outbox.objects.filter(user_id=self.user.pk,kind="verification").count(),1)

    def test_saved_search_opt_in_toggle_and_delete_cancel_leased_mail(self):
        from notifications.service import claim_message, deliver_message
        self.client.force_login(self.user)
        payload = {"name":"Remote engineer","q":"engineer","work_model":"remote","alerts_enabled":"on"}
        self.assertEqual(self.client.post(reverse("accounts:save_search"),payload).status_code,400)
        self.assertFalse(SavedSearch.objects.filter(user=self.user).exists())
        self.user.verified_at=timezone.now()
        self.user.save(update_fields=["verified_at"])
        self.client.post(reverse("accounts:preferences"),{"alerts_enabled":"on"})
        self.assertEqual(self.client.post(reverse("accounts:save_search"),payload).status_code,302)
        search = SavedSearch.objects.get(user=self.user)
        self.assertTrue(search.alerts_enabled)
        self.assertEqual(search.parameters["work_model"],"remote")
        for action in ("toggle_saved_search","delete_saved_search"):
            row = enqueue_email(user_id=self.user.pk,kind="alert",recipient=self.user.email,subject="New job",text_body="private",dedupe_key="search:"+action,metadata={"subscription_id":search.pk,"nonce":str(self.user.unsubscribe_nonce)})
            claimed = claim_message()
            self.assertEqual(claimed.pk,row.pk)
            self.assertEqual(self.client.post(reverse("accounts:"+action,kwargs={"pk":search.pk}),{}).status_code,302)
            with patch("notifications.service.send") as send:
                self.assertEqual(deliver_message(claimed),"cancelled")
            send.assert_not_called()
            row.refresh_from_db()
            self.assertEqual((row.state,row.text_body,row.recipient,row.metadata),("cancelled","","",{}))
        self.assertFalse(SavedSearch.objects.filter(pk=search.pk).exists())

    def test_ajax_saved_search_keeps_sort_and_consent_explicit(self):
        from urllib.parse import parse_qs, urlsplit
        self.client.force_login(self.user)
        headers = {"HTTP_X_JOBINDEX_ACTION": "1", "HTTP_ACCEPT": "application/json"}
        url = reverse("accounts:save_search")
        payload = {"name": "Remote engineer", "q": "engineer", "work_model": "remote", "sort": "newest"}
        response = self.client.post(url, {**payload, "alerts_enabled": "on"}, **headers)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])
        self.assertFalse(SavedSearch.objects.filter(user=self.user).exists())
        response = self.client.post(url, payload, **headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["redirect_url"], reverse("accounts:saved_searches"))
        search = SavedSearch.objects.get(user=self.user)
        self.assertFalse(search.alerts_enabled)
        self.assertEqual(search.parameters["sort"], "newest")
        response = self.client.get(reverse("accounts:saved_searches"))
        run_url = response.context["items"][0].run_url
        self.assertEqual(parse_qs(urlsplit(run_url).query)["sort"], ["newest"])
        self.assertEqual(parse_qs(urlsplit(run_url).query)["q"], ["engineer"])
        response = self.client.post(url, {**payload, "sort": "unsafe"}, **headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(SavedSearch.objects.filter(user=self.user).count(), 1)

    def test_ajax_preferences_enforce_verification_and_search_ownership(self):
        self.client.force_login(self.user)
        headers = {"HTTP_X_JOBINDEX_ACTION": "1", "HTTP_ACCEPT": "application/json"}
        response = self.client.post(reverse("accounts:preferences"), {"alerts_enabled": "on"}, **headers)
        self.assertEqual(response.status_code, 400)
        self.assertIn("alerts_enabled", response.json()["errors"])
        self.user.refresh_from_db()
        self.assertFalse(self.user.alerts_enabled)
        self.user.verified_at = timezone.now()
        self.user.save(update_fields=["verified_at"])
        response = self.client.post(reverse("accounts:preferences"), {"alerts_enabled": "on"}, **headers)
        self.assertTrue(response.json()["ok"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.alerts_enabled)
        search = SavedSearch.objects.create(user=self.other, name="Private", parameters={})
        for action in ("toggle_saved_search", "delete_saved_search"):
            response = self.client.post(reverse("accounts:" + action, kwargs={"pk": search.pk}), {"alerts_enabled": "on"}, **headers)
            self.assertEqual(response.status_code, 404)
        search.refresh_from_db()
        self.assertFalse(search.alerts_enabled)

    def test_ajax_mutations_still_require_csrf(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.post(reverse("accounts:save_search"), {"name": "Test"},
                               HTTP_X_JOBINDEX_ACTION="1", HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(SavedSearch.objects.filter(user=self.user).exists())

    def test_unsubscribe_error_does_not_change_alert_consent(self):
        self.user.verified_at = timezone.now()
        self.user.alerts_enabled = True
        self.user.save(update_fields=["verified_at", "alerts_enabled"])
        token = token_for(self.user, "unsubscribe")
        url = reverse("notifications:unsubscribe", kwargs={"token": token})
        response = self.client.post(url, {})
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.alerts_enabled)
        invalid_url = reverse("notifications:unsubscribe", kwargs={"token": "invalid"})
        for method in (self.client.get, self.client.post):
            response = method(invalid_url)
            self.assertEqual(response.status_code, 400)
            self.assertNotContains(response, self.user.email, status_code=400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.alerts_enabled)

@override_settings(ROOT_URLCONF="jobindex.web_urls",SITE_URL="http://testserver")
class SavedJobVisibilityTests(PublicAlertFixture, TransactionTestCase):
    def setUp(self):
        super().setUp()
        SavedJob.objects.create(user=self.user,job_id=self.posting.job_id)
        self.client.force_login(self.user)

    def test_live_saved_job_is_visible_but_closed_job_facts_are_not(self):
        response = self.client.get(reverse("accounts:saved_jobs"))
        self.assertContains(response,"Original Engineer")
        self.posting.source_state="closed"
        self.posting.save(update_fields=["source_state"])
        response = self.client.get(reverse("accounts:saved_jobs"))
        self.assertContains(response,"This job is no longer available.")
        self.assertNotContains(response,"Original Engineer")
        self.assertNotContains(response,"Imaginary Notification Workshop")

    def test_scope_revoked_between_snapshot_and_response_fails_closed(self):
        from catalog.service import recheck_visible
        def revoke_then_recheck(model, rows):
            self.assertEqual(rows[0]["title"],"Original Engineer")
            self.scope.enabled=False
            self.scope.save(update_fields=["enabled"])
            return recheck_visible(model,rows)
        with patch("accounts.views.recheck_visible",side_effect=revoke_then_recheck):
            response = self.client.get(reverse("accounts:saved_jobs"))
        self.assertEqual(response.status_code,503)
        self.assertNotContains(response,"Original Engineer",status_code=503)
        self.assertNotContains(response,"Imaginary Notification Workshop",status_code=503)
        self.assertNotContains(response,"Fictional role",status_code=503)

    def test_changed_visible_content_invalidates_old_snapshot(self):
        from catalog.service import recheck_visible
        def change_then_recheck(model, rows):
            self.posting.title="Changed Engineer"
            self.posting.content_revision+=1
            self.posting.save(update_fields=["title","content_revision"])
            return recheck_visible(model,rows)
        with patch("accounts.views.recheck_visible",side_effect=change_then_recheck):
            response = self.client.get(reverse("accounts:saved_jobs"))
        self.assertEqual(response.status_code,503)
        self.assertNotContains(response,"Original Engineer",status_code=503)
        self.assertNotContains(response,"Changed Engineer",status_code=503)

    def test_database_and_guard_errors_render_only_generic_unavailable(self):
        from catalog.service import CatalogUnavailable
        for error in (DatabaseError("private database diagnostic"),CatalogUnavailable()):
            with patch("accounts.views.recheck_visible",side_effect=error):
                response=self.client.get(reverse("accounts:saved_jobs"))
            self.assertEqual(response.status_code,503)
            self.assertContains(response,"Saved jobs are temporarily unavailable",status_code=503)
            self.assertNotContains(response,"Original Engineer",status_code=503)
            self.assertNotContains(response,"private database diagnostic",status_code=503)

    def test_ajax_save_and_remove_return_owner_scoped_toggle_actions(self):
        headers = {"HTTP_X_JOBINDEX_ACTION": "1", "HTTP_ACCEPT": "application/json"}
        save_url = reverse("accounts:save_job", kwargs={"job_id": self.posting.job_id})
        response = self.client.post(save_url, **headers)
        self.assertEqual(response.status_code, 200)
        saved = SavedJob.objects.get(user=self.user, job_id=self.posting.job_id)
        delete_url = reverse("accounts:delete_saved_job", kwargs={"pk": saved.pk})
        self.assertEqual(response.json()["action_url"], delete_url)
        self.assertTrue(response.json()["saved"])
        self.assertEqual(response.json()["job_id"], self.posting.job_id)
        self.assertEqual(SavedJob.objects.filter(user=self.user, job_id=self.posting.job_id).count(), 1)
        response = self.client.post(delete_url, **headers)
        self.assertEqual(response.json()["action_url"], save_url)
        self.assertFalse(response.json()["saved"])
        self.assertFalse(SavedJob.objects.filter(pk=saved.pk).exists())
        response = self.client.post(delete_url, **headers)
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json()["ok"])

    def test_ajax_cannot_save_closed_job_or_remove_another_users_job(self):
        from accounts.models import User
        other = User.objects.create_user(username="saved-other@example.com", email="saved-other@example.com", password="Other-passphrase-872!")
        saved = SavedJob.objects.create(user=other, job_id=self.posting.job_id)
        headers = {"HTTP_X_JOBINDEX_ACTION": "1", "HTTP_ACCEPT": "application/json"}
        response = self.client.post(reverse("accounts:delete_saved_job", kwargs={"pk": saved.pk}), **headers)
        self.assertEqual(response.status_code, 404)
        self.assertTrue(SavedJob.objects.filter(pk=saved.pk).exists())
        self.posting.source_state = "closed"
        self.posting.save(update_fields=["source_state"])
        response = self.client.post(reverse("accounts:save_job", kwargs={"job_id": self.posting.job_id}), **headers)
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json()["ok"])
