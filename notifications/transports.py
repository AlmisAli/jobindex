"""Actual SMTP and Resend transports. Accepted is not delivery confirmation.

Resend protocol: https://resend.com/docs/api-reference/emails/send-email
Idempotency lifetime: https://resend.com/docs/dashboard/emails/idempotency-keys
"""
import json
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

class DeliveryError(Exception):
    def __init__(self, code, retryable=True):
        self.code, self.retryable = code, retryable
        super().__init__(code)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def validate_configuration():
    provider = getattr(settings,"JOBINDEX_EMAIL_PROVIDER",None)
    if provider not in ("smtp","resend") or not getattr(settings,"DEFAULT_FROM_EMAIL",""):
        raise ImproperlyConfigured("Explicit SMTP or Resend provider and sender required")
    if provider == "resend" and not getattr(settings,"RESEND_API_KEY",""):
        raise ImproperlyConfigured("RESEND_API_KEY required")
    if provider == "smtp" and not getattr(settings,"EMAIL_HOST",""):
        raise ImproperlyConfigured("Explicit SMTP host required")
    if getattr(settings,"JOBINDEX_ENV","local") == "production" and provider != "resend":
        raise ImproperlyConfigured("Production requires explicitly configured Resend")

def send(*, row, recipient, subject, text, headers):
    validate_configuration()
    timeout = min(30,max(1,getattr(settings,"EMAIL_TIMEOUT",10)))
    if settings.JOBINDEX_EMAIL_PROVIDER == "resend":
        payload = json.dumps({"from":settings.DEFAULT_FROM_EMAIL,"to":[recipient],"subject":subject,"text":text,"headers":headers}).encode()
        request = urllib.request.Request("https://api.resend.com/emails",data=payload,method="POST",headers={"Authorization":"Bearer "+settings.RESEND_API_KEY,"Content-Type":"application/json","Idempotency-Key":"jobindex-"+str(row.id),"User-Agent":"JobIndexer/1"})
        try:
            with urllib.request.build_opener(NoRedirect).open(request,timeout=timeout) as response:
                data = json.loads(response.read(16385))
                if response.status != 200 or not isinstance(data, dict) or not isinstance(data.get("id"),str) or not data["id"]:
                    raise DeliveryError("provider_invalid_response")
                return data["id"][:200]
        except urllib.error.HTTPError as exc:
            raise DeliveryError("provider_http_"+str(exc.code),exc.code in (408,429) or exc.code>=500) from None
        except (urllib.error.URLError,TimeoutError,OSError,ValueError) as exc:
            raise DeliveryError("provider_connection") from None
    message = EmailMessage()
    message["From"] = settings.DEFAULT_FROM_EMAIL
    message["To"] = recipient
    message["Subject"] = subject
    message["Message-ID"] = f"<{row.id}@jobindex.invalid>"
    for key,value in headers.items():
        message[key] = value
    message.set_content(text)
    smtp = None
    try:
        smtp = smtplib.SMTP(settings.EMAIL_HOST,getattr(settings,"EMAIL_PORT",1025),timeout=timeout)
        if getattr(settings,"EMAIL_USE_TLS",False):
            smtp.starttls(context=ssl.create_default_context())
        if getattr(settings,"EMAIL_HOST_USER",""):
            smtp.login(settings.EMAIL_HOST_USER,settings.EMAIL_HOST_PASSWORD)
        rejected = smtp.send_message(message)
        if rejected:
            raise DeliveryError("smtp_recipient_rejected",False)
        return str(message["Message-ID"])
    except smtplib.SMTPRecipientsRefused as exc:
        # send_message raises, rather than returns, when every RCPT is refused.
        # Permanent address failures must not become transient connection retries.
        retryable = any(400 <= code < 500 for code, _ in exc.recipients.values())
        raise DeliveryError("smtp_recipient_rejected", retryable) from None
    except smtplib.SMTPResponseException as exc:
        raise DeliveryError("smtp_"+str(exc.smtp_code),400<=exc.smtp_code<500) from None
    except (smtplib.SMTPException,OSError,TimeoutError):
        raise DeliveryError("smtp_connection") from None
    finally:
        # DATA's successful response is the acceptance boundary. Do not convert
        # a subsequent QUIT failure into a retry of an already accepted message.
        if smtp is not None:
            smtp.close()
