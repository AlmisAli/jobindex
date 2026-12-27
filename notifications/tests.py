import json
import smtplib
import urllib.error
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import socketserver
import threading
from contextlib import contextmanager
from datetime import timedelta
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from accounts.models import User, SavedSearch
from .models import AlertDelivery, Outbox, Recipient
from .queue import enqueue_email
from .service import claim_message, deliver_message, current_content
from .test_fixtures import PublicAlertFixture

@contextmanager
def smtp_server(*, reject=False):
    messages = []
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.wfile.write(b"220 local test SMTP\r\n")
            while True:
                line = self.rfile.readline(65536)
                command = line.upper()
                if command.startswith(b"DATA"):
                    if reject:
                        self.wfile.write(b"451 temporary service failure\r\n"); continue
                    self.wfile.write(b"354 send content\r\n")
                    body = bytearray()
                    while True:
                        line = self.rfile.readline(65536)
                        if line in (b".\r\n",b""):
                            break
                        body.extend(line)
                    messages.append(bytes(body))
                    self.wfile.write(b"250 queued\r\n")
                elif command.startswith(b"QUIT"):
                    self.wfile.write(b"221 goodbye\r\n"); break
                elif not line:
                    break
                else:
                    self.wfile.write(b"250 OK\r\n")
    server = socketserver.TCPServer(("127.0.0.1",0),Handler)
    thread = threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    try:
        with override_settings(EMAIL_HOST="127.0.0.1",EMAIL_PORT=server.server_address[1],EMAIL_USE_TLS=False,EMAIL_HOST_USER="",EMAIL_HOST_PASSWORD=""):
            yield messages
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)

@override_settings(ROOT_URLCONF="jobindex.web_urls",SITE_URL="http://testserver",JOBINDEX_ENV="local",JOBINDEX_EMAIL_PROVIDER="smtp",DEFAULT_FROM_EMAIL="jobs@example.com",EMAIL_TIMEOUT=2,NOTIFICATION_MAX_ATTEMPTS=2)
class OutboxTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="recipient@example.com",email="recipient@example.com",password="passphrase")

    def queue(self, key="verify:1", kind="verification"):
        return enqueue_email(user_id=self.user.pk,kind=kind,recipient=self.user.email,subject="Verification",text_body="Open your verification link.",dedupe_key=key,metadata={"nonce":str(self.user.unsubscribe_nonce)})

    def test_dedupe_and_real_smtp_acceptance(self):
        row = self.queue()
        self.assertEqual(self.queue().pk,row.pk)
        with smtp_server() as messages:
            claim = claim_message()
            self.assertEqual(claim.pk,row.pk)
            self.assertEqual(deliver_message(claim),"accepted")
            self.assertIsNone(claim_message())
        row.refresh_from_db()
        self.assertEqual(row.attempts,1); self.assertIsNotNone(row.accepted_at)
        self.assertEqual(len(messages),1)
        self.assertIn(b"Open your verification link.",messages[0])
        self.assertIn(str(row.pk).encode(),messages[0])

    def test_retry_is_bounded_with_durable_availability(self):
        row = self.queue()
        with smtp_server(reject=True):
            self.assertEqual(deliver_message(claim_message()),"pending")
            row.refresh_from_db()
            self.assertEqual(row.last_error,"smtp_451")
            self.assertGreater(row.available_at,timezone.now())
            self.assertIsNone(claim_message())
            Outbox.objects.filter(pk=row.pk).update(available_at=timezone.now()-timedelta(seconds=1))
            self.assertEqual(deliver_message(claim_message()),"failed")
        row.refresh_from_db(); self.assertEqual(row.attempts,2)
        self.assertIsNone(claim_message())

    def test_expiration_and_lease_recovery_reject_old_claim(self):
        row = self.queue()
        old = claim_message()
        Outbox.objects.filter(pk=row.pk).update(lease_until=timezone.now()-timedelta(seconds=1))
        replacement = claim_message()
        self.assertNotEqual(old.lease_token,replacement.lease_token)
        self.assertEqual(deliver_message(old),"cancelled")
        Outbox.objects.filter(pk=row.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(deliver_message(replacement),"cancelled")
        row.refresh_from_db(); self.assertEqual(row.state,"cancelled")

    def test_verified_or_deleted_recipient_cancels_pending_verification(self):
        row = self.queue()
        claimed = claim_message()
        self.user.verified_at=timezone.now(); self.user.save(update_fields=["verified_at"])
        self.assertEqual(deliver_message(claimed),"cancelled")
        row = self.queue("deleted:1")
        claimed = claim_message(); self.user.delete()
        self.assertEqual(deliver_message(claimed),"cancelled")

    def test_closed_missing_job_and_disabled_subscription_never_send(self):
        self.user.verified_at=timezone.now(); self.user.alerts_enabled=True
        self.user.save(update_fields=["verified_at","alerts_enabled"])
        search = SavedSearch.objects.create(user=self.user,name="Jobs",parameters={"q":""},alerts_enabled=True)
        row = self.queue("closed:1","alert")
        row.metadata.update(subscription_id=search.pk,job_id=987654321)
        row.save(update_fields=["metadata"])
        self.assertIsNone(current_content(row,Recipient.objects.get(pk=self.user.pk)))
        self.assertEqual(deliver_message(claim_message()),"cancelled")
        search.alerts_enabled=False; search.save(update_fields=["alerts_enabled"])
        self.assertIsNone(current_content(row,Recipient.objects.get(pk=self.user.pk)))

    def test_sender_change_after_retry_cancels_instead_of_changing_request(self):
        row = self.queue()
        with smtp_server(reject=True):
            self.assertEqual(deliver_message(claim_message()),"pending")
        Outbox.objects.filter(pk=row.pk).update(available_at=timezone.now()-timedelta(seconds=1))
        with override_settings(DEFAULT_FROM_EMAIL="changed@example.com"), patch("notifications.service.send") as send:
            self.assertEqual(deliver_message(claim_message()),"cancelled")
        send.assert_not_called()
        row.refresh_from_db()
        self.assertEqual(row.last_error,"content_changed")

    def test_delivery_uniqueness_is_subscription_job_not_posting_revision(self):
        AlertDelivery.objects.create(subscription_id=1,job_id=2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            AlertDelivery.objects.create(subscription_id=1,job_id=2)
        AlertDelivery.objects.create(subscription_id=2,job_id=2)
        self.assertEqual(AlertDelivery.objects.count(),2)

@override_settings(ROOT_URLCONF="jobindex.web_urls",SITE_URL="http://testserver",JOBINDEX_ENV="local",JOBINDEX_EMAIL_PROVIDER="smtp",DEFAULT_FROM_EMAIL="jobs@example.com",EMAIL_TIMEOUT=2,NOTIFICATION_MAX_ATTEMPTS=2)
class AlertContentTests(PublicAlertFixture, TestCase):

    def generate(self):
        from .service import generate_alerts
        return generate_alerts()

    def test_new_only_generation_dedupes_and_rebuilds_current_content(self):
        self.assertEqual(self.generate(),1)
        self.assertEqual(self.generate(),0)
        self.posting.title="Updated Engineer"; self.posting.content_revision=2
        self.posting.save(update_fields=["title","content_revision"])
        self.assertEqual(self.generate(),0)
        with smtp_server() as messages:
            self.assertEqual(deliver_message(claim_message()),"accepted")
        self.assertEqual(len(messages),1)
        self.assertIn(b"Updated Engineer",messages[0])
        self.assertNotIn(b"Original Engineer",messages[0])
        self.assertIn(b"List-Unsubscribe-Post: List-Unsubscribe=One-Click",messages[0])

    def test_historical_publication_never_generates(self):
        self.posting.source_published_at=timezone.now()-timedelta(days=1)
        self.posting.save(update_fields=["source_published_at"])
        self.assertEqual(self.generate(),0)
        self.assertFalse(AlertDelivery.objects.exists())

    def test_closure_and_permission_withdrawal_cancel_queued_jobs(self):
        self.assertEqual(self.generate(),1)
        self.posting.source_state="closed"; self.posting.save(update_fields=["source_state"])
        self.assertEqual(deliver_message(claim_message()),"cancelled")
        self.posting.source_state="open"; self.posting.save(update_fields=["source_state"])
        # A distinct subscription provides a fresh, unique delivery opportunity.
        self.search.pk=None; self.search.save()
        SavedSearch.objects.filter(pk=self.search.pk).update(created_at=timezone.now()-timedelta(minutes=1))
        self.assertEqual(self.generate(),1)
        self.scope.enabled=False; self.scope.save(update_fields=["enabled"])
        self.assertEqual(deliver_message(claim_message()),"cancelled")

    def test_changed_content_after_ambiguous_attempt_is_not_replayed(self):
        self.assertEqual(self.generate(),1)
        with smtp_server(reject=True):
            self.assertEqual(deliver_message(claim_message()),"pending")
        self.posting.title="Changed after attempt"; self.posting.save(update_fields=["title"])
        Outbox.objects.update(available_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(deliver_message(claim_message()),"cancelled")
        row=Outbox.objects.get()
        self.assertEqual(row.last_error,"content_changed")

    def test_retry_rechecks_global_opt_in_and_subscription_deletion(self):
        for change in ("opt_out", "delete_search"):
            with self.subTest(change=change):
                self.user.alerts_enabled=True
                self.user.save(update_fields=["alerts_enabled"])
                if change == "delete_search":
                    self.search.pk=None
                    self.search.save()
                    SavedSearch.objects.filter(pk=self.search.pk).update(created_at=timezone.now()-timedelta(minutes=1))
                self.assertEqual(self.generate(),1)
                with smtp_server(reject=True):
                    self.assertEqual(deliver_message(claim_message()),"pending")
                if change == "opt_out":
                    self.user.alerts_enabled=False
                    self.user.save(update_fields=["alerts_enabled"])
                else:
                    self.search.delete()
                Outbox.objects.filter(state="pending").update(available_at=timezone.now()-timedelta(seconds=1))
                with patch("notifications.service.send") as send:
                    self.assertEqual(deliver_message(claim_message()),"cancelled")
                send.assert_not_called()

class ProviderConfigurationTests(TestCase):
    def test_no_console_or_implicit_provider_fallback(self):
        from django.core.exceptions import ImproperlyConfigured
        from .transports import validate_configuration
        for provider in ("", "console", "unknown"):
            with override_settings(JOBINDEX_EMAIL_PROVIDER=provider,DEFAULT_FROM_EMAIL="jobs@example.com"):
                with self.assertRaises(ImproperlyConfigured):
                    validate_configuration()

    def test_production_resend_requires_secret_and_local_smtp_is_explicit(self):
        from django.core.exceptions import ImproperlyConfigured
        from .transports import validate_configuration
        with override_settings(JOBINDEX_ENV="production",JOBINDEX_EMAIL_PROVIDER="resend",RESEND_API_KEY="",DEFAULT_FROM_EMAIL="jobs@example.com"):
            with self.assertRaises(ImproperlyConfigured):
                validate_configuration()
        with override_settings(JOBINDEX_ENV="production",JOBINDEX_EMAIL_PROVIDER="smtp",EMAIL_HOST="mailpit",DEFAULT_FROM_EMAIL="jobs@example.com"):
            with self.assertRaises(ImproperlyConfigured):
                validate_configuration()
        with override_settings(JOBINDEX_ENV="local",JOBINDEX_EMAIL_PROVIDER="smtp",EMAIL_HOST="mailpit",DEFAULT_FROM_EMAIL="jobs@example.com"):
            validate_configuration()


@override_settings(JOBINDEX_ENV="local",DEFAULT_FROM_EMAIL="jobs@example.com",EMAIL_TIMEOUT=2)
class TransportTests(TestCase):
    def setUp(self):
        import uuid
        self.row = SimpleNamespace(id=uuid.uuid4())

    def send(self):
        from .transports import send
        return send(row=self.row,recipient="recipient@example.com",subject="Subject",text="Body",headers={"List-Unsubscribe":"<https://example.com/unsubscribe>"})

    @override_settings(JOBINDEX_EMAIL_PROVIDER="smtp",EMAIL_HOST="127.0.0.1")
    def test_smtp_rcpt_rejection_distinguishes_permanent_and_transient(self):
        from .transports import DeliveryError
        for code,retryable in ((550,False),(450,True)):
            smtp = MagicMock()
            smtp.send_message.side_effect=smtplib.SMTPRecipientsRefused({"recipient@example.com":(code,b"refused")})
            with self.subTest(code=code), patch("notifications.transports.smtplib.SMTP",return_value=smtp):
                with self.assertRaises(DeliveryError) as caught:
                    self.send()
                self.assertEqual(caught.exception.code,"smtp_recipient_rejected")
                self.assertEqual(caught.exception.retryable,retryable)
                smtp.close.assert_called_once()

    @override_settings(JOBINDEX_EMAIL_PROVIDER="resend",RESEND_API_KEY="fake-test-only")
    def test_resend_contract_is_https_and_uses_stable_idempotency_key(self):
        response = MagicMock(status=200)
        response.read.return_value=b'{"id":"provider-id"}'
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value=response
        with patch("notifications.transports.urllib.request.build_opener",return_value=opener):
            self.assertEqual(self.send(),"provider-id")
            self.assertEqual(self.send(),"provider-id")
        first,second = [call.args[0] for call in opener.open.call_args_list]
        self.assertEqual(first.full_url,"https://api.resend.com/emails")
        self.assertEqual(first.method,"POST")
        self.assertEqual(first.get_header("Authorization"),"Bearer fake-test-only")
        self.assertEqual(first.get_header("Idempotency-key"),"jobindex-"+str(self.row.id))
        self.assertEqual(first.data,second.data)
        self.assertEqual(json.loads(first.data)["to"],["recipient@example.com"])
        self.assertEqual(json.loads(first.data)["from"],"jobs@example.com")

    @override_settings(JOBINDEX_EMAIL_PROVIDER="resend",RESEND_API_KEY="fake-test-only")
    def test_resend_invalid_success_and_http_failures_are_bounded(self):
        from .transports import DeliveryError
        opener = MagicMock()
        response = MagicMock(status=200)
        opener.open.return_value.__enter__.return_value=response
        for body in (b'[]',b'null',b'{"id":""}',b'{"id":4}'):
            response.read.return_value=body
            with self.subTest(body=body), patch("notifications.transports.urllib.request.build_opener",return_value=opener):
                with self.assertRaises(DeliveryError) as caught:
                    self.send()
                self.assertEqual(caught.exception.code,"provider_invalid_response")
        for code,retryable in ((302,False),(401,False),(429,True),(503,True)):
            opener.open.side_effect=urllib.error.HTTPError("https://api.resend.com/emails",code,"test",{},None)
            with self.subTest(code=code), patch("notifications.transports.urllib.request.build_opener",return_value=opener):
                with self.assertRaises(DeliveryError) as caught:
                    self.send()
                self.assertEqual(caught.exception.retryable,retryable)
