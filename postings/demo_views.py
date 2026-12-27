"""Local-only HTML consumer of the restricted synthetic demo database view."""
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

from django.db import DatabaseError
from django.http import FileResponse
from django.shortcuts import render

from postings.demo_access import DemoUnavailable, demo_snapshot
from postings.demo_filters import (
    SENIORITY_CHOICES, WORK_MODEL_CHOICES, filter_postings, parse_filters,
)
from postings.models import SyntheticDemoPosting
from postings.search import ranked_matches
from postings.validation import FixtureError, text


_STYLESHEET = Path(__file__).resolve().parent / "static" / "postings" / "synthetic-demo.css"
_RESULT_LIMIT = 20


def _error(request, status):
    messages = {
        400: ("Search not accepted", "Use valid text and filter choices: at most 256 search characters and 128 location characters, without null characters."),
        404: ("Posting not found", "This fictional posting is not available in the local demo."),
        405: ("Method not allowed", "This read-only demo accepts GET and HEAD requests only."),
        503: ("Demo unavailable", "The local synthetic demo is temporarily unavailable. Please try again later."),
    }
    heading, message = messages[status]
    response = render(request, "postings/demo/error.html", {
        "heading": heading, "message": message, "status": status,
    }, status=status)
    if status == 405:
        response["Allow"] = "GET, HEAD"
    return response


def _search_state(request):
    # QueryDict replaces invalid UTF-8 by default; reject malformed bytes first.
    parse_qsl(request.META.get("QUERY_STRING", ""), encoding="utf-8", errors="strict")
    query_text = text(request.GET.get("q", ""), 256, blank=True)
    filters = parse_filters(request.GET)
    parameters = {"q": query_text, **filters}
    return {
        "query": query_text,
        "filters": filters,
        "has_filters": any(filters.values()),
        "query_string": urlencode({key: value for key, value in parameters.items() if value}),
        "clear_filters_query": urlencode({"q": query_text}) if query_text else "",
    }


def search(request):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405)
    try:
        state = _search_state(request)
    except (FixtureError, UnicodeError, ValueError):
        return _error(request, 400)
    try:
        with demo_snapshot() as snapshot_at:
            candidates = filter_postings(SyntheticDemoPosting.objects.all(), state["filters"])
            if state["query"].strip():
                candidates = ranked_matches(candidates, state["query"])
            else:
                candidates = candidates.order_by("title", "pk")
            postings = list(candidates[:_RESULT_LIMIT + 1])
            has_more = len(postings) > _RESULT_LIMIT
            postings = postings[:_RESULT_LIMIT]
    except (DemoUnavailable, DatabaseError):
        return _error(request, 503)
    return render(request, "postings/demo/search.html", {
        **state, "postings": postings, "has_more": has_more, "snapshot_at": snapshot_at,
        "work_model_choices": WORK_MODEL_CHOICES, "seniority_choices": SENIORITY_CHOICES,
    })


def detail(request, posting_id):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405)
    if posting_id <= 0:
        return _error(request, 404)
    try:
        state = _search_state(request)
    except (FixtureError, UnicodeError, ValueError):
        return _error(request, 400)
    try:
        with demo_snapshot() as snapshot_at:
            posting = SyntheticDemoPosting.objects.filter(pk=posting_id).first()
    except (DemoUnavailable, DatabaseError):
        return _error(request, 503)
    if posting is None:
        return _error(request, 404)
    return render(request, "postings/demo/detail.html", {
        **state, "posting": posting, "snapshot_at": snapshot_at,
    })


def stylesheet(request):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405)
    return FileResponse(_STYLESHEET.open("rb"), content_type="text/css; charset=utf-8")


def not_found(request, exception=None):
    return _error(request, 404)
