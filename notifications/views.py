import uuid
from django.core import signing
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from accounts.models import User
from accounts.security import token_data, token_matches, user_lock
from .queue import cancel_pending

@csrf_exempt
@require_http_methods(["GET","POST"])
def unsubscribe(request,token):
    # Scoped expiring capability replaces CSRF only on this endpoint. GET never
    # mutates; RFC8058 automated POST requires the exact one-click field.
    try:
        data = token_data(token,"unsubscribe")
        user = User.objects.filter(pk=data.get("uid")).first()
    except (signing.BadSignature,ValueError,TypeError):
        user = None
    if not user or not token_matches(user,data,"unsubscribe"):
        return render(request, "notifications/unsubscribe.html", {"error": "This unsubscribe link is invalid or expired."}, status=400)
    if request.method == "POST":
        if request.POST.get("List-Unsubscribe") != "One-Click":
            return render(request, "notifications/unsubscribe.html", {"error": "Confirmation required. Open the unsubscribe link and confirm your choice."}, status=400)
        with user_lock(user.pk):
            user = User.objects.filter(pk=user.pk).first()
            if not user or not token_matches(user,data,"unsubscribe"):
                return render(request, "notifications/unsubscribe.html", {"error": "This unsubscribe link is invalid or expired."}, status=400)
            user.alerts_enabled = False
            user.unsubscribe_nonce = uuid.uuid4()
            user.save(update_fields=["alerts_enabled","unsubscribe_nonce"])
            cancel_pending(user.pk,alerts_only=True)
        return render(request,"notifications/unsubscribe.html",{"complete":True})
    return render(request,"notifications/unsubscribe.html",{})
