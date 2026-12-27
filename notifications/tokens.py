from django.conf import settings
from django.core import signing

def unsubscribe_token(recipient):
    return signing.dumps({"uid":recipient.user_id,"email":recipient.email,"nonce":str(recipient.unsubscribe_nonce)},key=settings.UNSUBSCRIBE_SIGNING_KEY,salt="accounts.unsubscribe",compress=True)
