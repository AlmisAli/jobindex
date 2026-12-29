import uuid
from urllib.parse import urlencode
from django.contrib.auth import login as auth_login, logout as auth_logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST
from catalog.service import CatalogUnavailable, public_snapshot, recheck_visible
from postings.catalog import parse_search
from postings.models import PublicPosting
from notifications.queue import cancel_pending
from .forms import SignupForm, EmailAuthenticationForm, EmailForm, NewPasswordForm, PreferencesForm, DeleteForm
from .mail import queue_account_email
from .models import User, SavedJob, SavedSearch
from .security import permitted, token_data, token_matches, user_lock

def wants_action(request):
    return request.headers.get("X-Jobindex-Action") == "1"

def action_error(request, message, status=400):
    if wants_action(request):
        return JsonResponse({"ok": False, "message": message}, status=status)
    return page(request, "Unable to complete request", message=message, status=status)

def action_success(request, message, route, **extra):
    if wants_action(request):
        return JsonResponse({"ok": True, "message": message, **extra})
    return redirect(route)

def page(request, title, form=None, status=200, **context):
    if form:
        for field in form:
            attrs = field.field.widget.attrs
            attrs["class"] = "field"
            if field.field.widget.input_type == "password":
                attrs["autocomplete"] = "current-password" if field.name == "old_password" or request.resolver_match.url_name in ("login", "delete") else "new-password"
            elif field.name in ("email", "username"):
                attrs.update({"autocomplete": "email", "autocapitalize": "none"})
            described = []
            if field.help_text:
                described.append(f"{field.auto_id}_help")
            if field.errors:
                attrs["aria-invalid"] = "true"
                described.append(f"{field.auto_id}_errors")
            if described:
                attrs["aria-describedby"] = " ".join(described)
    return render(request,"accounts/form.html",dict(title=title,form=form,**context),status=status)

def safe_next(request):
    value = request.POST.get("next", request.GET.get("next", ""))
    return value if url_has_allowed_host_and_scheme(value,allowed_hosts={request.get_host()},require_https=request.is_secure()) else "/"

@require_http_methods(["GET","POST"])
def signup(request):
    form = SignupForm(request.POST or None)
    if request.method == "POST":
        if not permitted(request,"signup",5):
            return page(request,"Please try again later",message="Too many attempts. Wait before trying again.",status=429)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = User.objects.create_user(username=form.cleaned_data["email"],email=form.cleaned_data["email"],password=form.cleaned_data["password"])
                    queue_account_email(user,"verification")
            except IntegrityError:
                # A repeated signup also recovers an expired verification link,
                # without changing credentials or disclosing account existence.
                existing = User.objects.filter(email=form.cleaned_data["email"],is_active=True,verified_at__isnull=True).first()
                if existing:
                    with user_lock(existing.pk):
                        existing = User.objects.filter(pk=existing.pk,is_active=True,verified_at__isnull=True).first()
                        if existing:
                            queue_account_email(existing,"verification")
            return page(request,"Check your email",message="If this address can be registered, a verification link has been queued.")
    return page(request,"Create account",form)

@require_http_methods(["GET","POST"])
def login(request):
    if request.method == "POST" and not permitted(request,"login",30):
        return page(request,"Please try again later",message="Too many attempts. Wait before trying again.",status=429)
    form = EmailAuthenticationForm(request,data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        auth_login(request,form.get_user())
        return redirect(safe_next(request))
    return page(request,"Log in",form,next=safe_next(request))

@require_POST
def logout(request):
    auth_logout(request)
    return redirect("catalog:search")

def get_token_user(token,purpose):
    try:
        data = token_data(token,purpose)
        user = User.objects.filter(pk=data.get("uid")).first()
        return (user,data) if user and token_matches(user,data,purpose) else (None,None)
    except (signing.BadSignature, ValueError, TypeError):
        return None,None

@require_http_methods(["GET","POST"])
def verify(request,token):
    user,data = get_token_user(token,"verification")
    if not user:
        return page(request,"Link unavailable",message="This link is invalid, expired, or already used.")
    if request.method == "POST":
        with user_lock(user.pk):
            user = User.objects.filter(pk=user.pk).first()
            if not user or not token_matches(user,data,"verification"):
                return page(request,"Link unavailable",message="This link is invalid, expired, or already used.",status=400)
            user.verified_at = timezone.now()
            user.save(update_fields=["verified_at"])
        return page(request,"Email verified",message="You can now log in and enable email alerts in preferences.")
    return page(request,"Verify email",submit_label="Verify email",confirm=True)

@require_http_methods(["GET","POST"])
def password_reset(request):
    form = EmailForm(request.POST or None)
    if request.method == "POST":
        if not permitted(request,"reset",10):
            return page(request,"Please try again later",message="Too many attempts. Wait before trying again.",status=429)
        if form.is_valid():
            user = User.objects.filter(email=form.cleaned_data["email"].strip().lower(),is_active=True,verified_at__isnull=False).first()
            if user and user.has_usable_password():
                with user_lock(user.pk):
                    queue_account_email(user,"reset")
            return redirect("accounts:password_reset_done")
    return page(request,"Reset password",form)

@require_http_methods(["GET","POST"])
def password_reset_confirm(request,token):
    user,data = get_token_user(token,"reset")
    if not user:
        return page(request,"Link unavailable",message="This link is invalid, expired, or already used.")
    form = NewPasswordForm(request.POST or None,user=user)
    if request.method == "POST" and form.is_valid():
        with user_lock(user.pk):
            user = User.objects.filter(pk=user.pk).first()
            if not user or not token_matches(user,data,"reset"):
                return page(request,"Link unavailable",message="This link is invalid, expired, or already used.",status=400)
            user.set_password(form.cleaned_data["password"])
            user.unsubscribe_nonce = uuid.uuid4()
            user.save(update_fields=["password","unsubscribe_nonce"])
            cancel_pending(user.pk)
        return redirect("accounts:password_reset_complete")
    return page(request,"Choose new password",form)

@require_http_methods(["GET","HEAD"])
def password_reset_done(request):
    return page(request,"Check your email",message="If an eligible account exists, a password reset link has been queued.")

@require_http_methods(["GET","HEAD"])
def password_reset_complete(request):
    return page(request,"Password updated",message="Your password has been updated. You can now log in.")

@login_required
@require_http_methods(["GET","POST"])
def password_change(request):
    form = PasswordChangeForm(request.user,request.POST or None)
    if request.method == "POST" and form.is_valid():
        with user_lock(request.user.pk):
            current = get_object_or_404(User,pk=request.user.pk)
            if not current.check_password(request.POST.get("old_password", "")):
                return page(request,"Password changed",message="Your password changed in another session. Please sign in again.",status=400)
            user = form.save(commit=False)
            user.unsubscribe_nonce = uuid.uuid4()
            user.save(update_fields=["password", "unsubscribe_nonce"])
            cancel_pending(user.pk)
            update_session_auth_hash(request,user)
        return page(request,"Password updated",message="Your password has been changed.")
    return page(request,"Change password",form)

@login_required
@require_http_methods(["GET","POST"])
def preferences(request):
    form = PreferencesForm(request.POST or None,initial={"alerts_enabled":request.user.alerts_enabled})
    if request.method == "POST" and form.is_valid():
        with user_lock(request.user.pk):
            user = get_object_or_404(User,pk=request.user.pk)
            if form.cleaned_data["alerts_enabled"] and not user.verified_at:
                form.add_error("alerts_enabled","Verify your email before enabling alerts.")
            else:
                user.alerts_enabled = form.cleaned_data["alerts_enabled"]
                user.save(update_fields=["alerts_enabled"])
                if not user.alerts_enabled:
                    cancel_pending(user.pk,alerts_only=True)
                return action_success(request, "Email preferences updated.", "accounts:preferences")
    if request.method == "POST" and wants_action(request):
        return JsonResponse({"ok": False, "message": "Check your preferences below.", "errors": form.errors}, status=400)
    return page(request,"Account settings",form,account_section="preferences",submit_label="Save preferences")

@login_required
@require_http_methods(["GET","POST"])
def delete(request):
    form = DeleteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with user_lock(request.user.pk):
            user = get_object_or_404(User,pk=request.user.pk)
            if not user.check_password(form.cleaned_data["password"]):
                form.add_error("password","Incorrect password.")
            else:
                cancel_pending(user.pk)
                # Remove accepted-account mail content too; keep nonpersonal delivery/dedupe audit.
                from notifications.models import Outbox
                Outbox.objects.filter(user_id=user.pk).update(recipient="",text_body="",metadata={})
                user.delete()
                auth_logout(request)
                return redirect("catalog:search")
    return page(request,"Delete account permanently",form,account_section="delete",submit_label="Delete account permanently")

@login_required
@require_http_methods(["GET","HEAD"])
def saved_jobs(request):
    try:
        with public_snapshot():
            saved = list(SavedJob.objects.filter(user=request.user).order_by("-created_at")[:200])
            rows = list(PublicPosting.objects.filter(job_id__in=[s.job_id for s in saved]).order_by("posting_id").values(
                "posting_id", "job_id", "title", "employer_name", "content_revision", "locations", "seniority",
                "source_name", "source_url", "attribution_text", "compensation",
                "source_published_at", "first_observed_at",
            ))
        # The completed snapshot is not continuing authorization to disclose.
        recheck_visible(PublicPosting, rows)
    except (DatabaseError, CatalogUnavailable):
        return render(request,"accounts/form.html",{
            "title":"Saved jobs unavailable",
            "message":"Saved jobs are temporarily unavailable. Please try again later.",
        },status=503)
    visible = {}
    for row in rows:
        visible.setdefault(row["job_id"], row)
    return render(request,"accounts/saved_jobs.html",{"items":[(s,visible.get(s.job_id)) for s in saved]})

@login_required
@require_POST
def save_job(request,job_id):
    with user_lock(request.user.pk):
        user = get_object_or_404(User,pk=request.user.pk)
        # Multiple approved source alternatives may legitimately share a job.
        if not PublicPosting.objects.filter(job_id=job_id).exists():
            return action_error(request, "Job is no longer available.", status=404)
        if not SavedJob.objects.filter(user=user,job_id=job_id).exists() and SavedJob.objects.filter(user=user).count() >= 200:
            return action_error(request, "Saved job limit reached.")
        saved, _ = SavedJob.objects.get_or_create(user=user,job_id=job_id)
    return action_success(request, "Job saved.", "accounts:saved_jobs", job_id=job_id, saved=True,
                          action_url=reverse("accounts:delete_saved_job", kwargs={"pk": saved.pk}))

@login_required
@require_POST
def delete_saved_job(request,pk):
    saved = SavedJob.objects.filter(user=request.user,pk=pk).first()
    if not saved:
        return action_error(request, "Saved job not found.", status=404)
    job_id = saved.job_id
    saved.delete()
    return action_success(request, "Job removed from saved jobs.", "accounts:saved_jobs", job_id=job_id, saved=False,
                          action_url=reverse("accounts:save_job", kwargs={"job_id": job_id}))

@login_required
@require_http_methods(["GET","HEAD"])
def saved_searches(request):
    items = list(SavedSearch.objects.filter(user=request.user).order_by("-created_at")[:50])
    labels = {"q": "Keywords", "location": "Location", "work_model": "Workplace", "seniority": "Level",
              "min_salary": "Minimum pay", "max_salary": "Maximum pay", "currency": "Currency",
              "period": "Pay period", "basis": "Salary basis", "sort": "Sort"}
    choices = {"onsite": "On-site", "entry_level": "Entry level", "explicit": "Published pay",
               "predicted": "Predicted pay", "any": "Published or predicted pay"}
    for search in items:
        search.run_url = reverse("catalog:search") + "?" + urlencode({k: v for k, v in search.parameters.items() if v})
        search.chips = []
        for key, label in labels.items():
            value = search.parameters.get(key)
            if not value:
                continue
            display = choices.get(str(value), str(value).replace("_", " ").capitalize())
            if key in ("q", "location", "currency"):
                display = value
            search.chips.append(f"{label}: {display}")
    return render(request,"accounts/saved_searches.html",{"items":items})

@login_required
@require_POST
def save_search(request):
    try:
        parameters = parse_search(request.POST)
        sort = request.POST.get("sort", "recommended")
        if sort not in ("recommended", "newest", "title"):
            return action_error(request, "Choose a valid sort order.")
        parameters["sort"] = sort
    except (ValidationError,ValueError) as exc:
        return action_error(request, str(exc))
    name = request.POST.get("name", "Saved search").strip()
    if not name or len(name)>120:
        return action_error(request, "Name must be 1–120 characters.")
    with user_lock(request.user.pk):
        user = get_object_or_404(User,pk=request.user.pk)
        enabled = request.POST.get("alerts_enabled") in ("on","true","1")
        if enabled and not (user.verified_at and user.alerts_enabled):
            return action_error(request, "Verify your email and opt in through preferences first.")
        if SavedSearch.objects.filter(user=user).count() >= 50:
            return action_error(request, "Saved search limit reached.")
        SavedSearch.objects.create(user=user,name=name,parameters=parameters,alerts_enabled=enabled)
    return action_success(request, "Search saved.", "accounts:saved_searches",
                          redirect_url=reverse("accounts:saved_searches"))

@login_required
@require_POST
def delete_saved_search(request,pk):
    with user_lock(request.user.pk):
        search = get_object_or_404(SavedSearch,user=request.user,pk=pk)
        from notifications.models import Outbox
        Outbox.objects.filter(user_id=request.user.pk,kind="alert",state__in=["pending","leased"],metadata__subscription_id=search.pk).update(state="cancelled",text_body="",recipient="",metadata={})
        search.delete()
    return action_success(request, "Saved search deleted.", "accounts:saved_searches")

@login_required
@require_POST
def toggle_saved_search(request,pk):
    with user_lock(request.user.pk):
        user = get_object_or_404(User,pk=request.user.pk)
        search = get_object_or_404(SavedSearch,user=user,pk=pk)
        enabled = request.POST.get("alerts_enabled") in ("on","true","1")
        if enabled and not (user.verified_at and user.alerts_enabled):
            return action_error(request, "Verify your email and opt in through preferences first.")
        search.alerts_enabled = enabled
        search.save(update_fields=["alerts_enabled"])
        if not enabled:
            from notifications.models import Outbox
            Outbox.objects.filter(user_id=user.pk,kind="alert",state__in=["pending","leased"],metadata__subscription_id=search.pk).update(state="cancelled",text_body="",recipient="",metadata={})
    return action_success(request, "Search alerts updated.", "accounts:saved_searches", alerts_enabled=enabled)
