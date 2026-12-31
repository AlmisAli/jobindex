"""Read-only local fixture workspace, intentionally separate from permission views."""
from urllib.parse import parse_qsl, urlencode

from django.core.exceptions import SuspiciousOperation
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse

from catalog.visual_boundary import visual_enabled
from catalog.visual_data import fixture_rows
from catalog.visual_search import fixture_page, matches
from postings.catalog import SENIORITY_CHOICES, WORK_MODEL_CHOICES, parse_search
from postings.validation import FixtureError


def _context():
    return {"local_visual_fixture": True,
            "fixture_search_url": reverse("catalog:search"),
            "fixture_locations_url": reverse("catalog:locations")}


def _error(request, status):
    messages = {
        400: ("Fixture search not accepted", "Use valid search text, filter choices and a current fixture page link."),
        404: ("Fictional fixture not found", "No fictional visual fixture matches this address and search."),
    }
    heading, message = messages[status]
    return render(request, "catalog/error.html", {**_context(), "heading": heading, "message": message}, status=status)


def _guard(request):
    if not visual_enabled():
        return HttpResponse("Local fictional visual testing only.\n", status=403, content_type="text/plain")
    if request.method not in ("GET", "HEAD"):
        response = HttpResponse("Visual fixtures are read-only.\n", status=405, content_type="text/plain")
        response["Allow"] = "GET, HEAD"
        return response
    return None


def _state(request):
    raw = request.META.get("QUERY_STRING", "")
    if len(raw) > 8192:
        raise FixtureError("Search too long")
    parse_qsl(raw, encoding="utf-8", errors="strict")
    p = parse_search(request.GET)
    page = fixture_page(fixture_rows(), p, request.GET.get("cursor", ""))
    query = page["query_string"]
    if request.GET.get("cursor"):
        query += "&" + urlencode({"cursor": request.GET["cursor"]})
    return p, page, query


def _chips(p):
    labels = dict(WORK_MODEL_CHOICES + SENIORITY_CHOICES)
    result = []
    for key, value in p.items():
        if not value or key == "sort" or key == "basis" and value == "explicit":
            continue
        reduced = {**p, key: "explicit" if key == "basis" else ""}
        if key in ("currency", "period"):
            reduced.update(min_salary="", max_salary="")
        label = labels.get(value, value) if key in ("work_model", "seniority") else value
        result.append({"label": f"{key.replace('_', ' ').capitalize()}: {label}",
                       "remove_url": reverse("catalog:search") + "?" + urlencode({k: v for k, v in reduced.items() if v})})
    return result


def _link(row, query):
    if row:
        row["detail_url"] = reverse("catalog:detail", args=[row["job_id"]]) + ("?" + query if query else "")
    return row


def search(request):
    denied = _guard(request)
    if denied is not None:
        return denied
    try:
        p, page, query = _state(request)
        selected_id = request.GET.get("job", "")
        if selected_id and (not selected_id.isascii() or not selected_id.isdigit()
                            or len(selected_id) > 19 or not 0 < int(selected_id) <= 9223372036854775807):
            raise FixtureError("Invalid selected fixture")
        selected = None
        if selected_id:
            selected = next((row for row in fixture_rows() if row["job_id"] == int(selected_id) and matches(row, p)), None)
        elif page["rows"]:
            selected = page["rows"][0]
        for row in page["rows"]:
            _link(row, query)
        _link(selected, query)
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return _error(request, 400)
    template = "catalog/workspace.html" if request.headers.get("X-Jobindex-Fragment") == "search" else "catalog/search.html"
    return render(request, template, {
        **_context(), "postings": page["rows"], "parameters": p, "total_count": page["total_count"],
        "query_string": query, "page_query": page["query_string"],
        "next_cursor": page["next_cursor"], "previous_cursor": page["previous_cursor"],
        "work_model_choices": WORK_MODEL_CHOICES, "seniority_choices": SENIORITY_CHOICES,
        "has_filters": any(value for key, value in p.items() if key not in ("basis", "sort")) or p["basis"] != "explicit",
        "filter_chips": _chips(p), "selected_job": selected, "saved_job_pk": None,
    })


def detail(request, job_id):
    denied = _guard(request)
    if denied is not None:
        return denied
    try:
        p, _, query = _state(request)
        posting = next((row for row in fixture_rows() if row["job_id"] == job_id and matches(row, p)), None)
        _link(posting, query)
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return _error(request, 400)
    if posting is None:
        return _error(request, 404)
    is_panel = request.headers.get("X-Jobindex-Fragment") == "detail"
    return render(request, "catalog/detail_content.html" if is_panel else "catalog/detail.html", {
        **_context(), "posting": posting, "parameters": p, "query_string": query,
        "saved_job_pk": None, "is_panel": is_panel,
    })


def locations(request):
    denied = _guard(request)
    if denied is not None:
        return denied
    try:
        raw = request.META.get("QUERY_STRING", "")
        if len(raw) > 8192:
            raise FixtureError("Search too long")
        parse_qsl(raw, encoding="utf-8", errors="strict")
        query = parse_search({"location": request.GET.get("q", "")})["location"].casefold()
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return JsonResponse({"error": "Invalid fictional fixture location search"}, status=400)
    suggestions = sorted({office["original_text"] for row in fixture_rows() for office in row["locations"]
                          if len(query) >= 2 and query in office["original_text"].casefold()})[:8]
    return JsonResponse({"suggestions": suggestions, "local_visual_fixture": True})
