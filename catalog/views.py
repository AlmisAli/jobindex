"""Read-only browser and minimized API consumers of operation-specific views."""
from urllib.parse import parse_qsl, urlencode

from django.core.exceptions import SuspiciousOperation
from django.db import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render

from catalog.service import CatalogUnavailable, public_snapshot, recheck_visible
from postings.catalog import (
    SENIORITY_CHOICES, WORK_MODEL_CHOICES, filtered_postings, parse_search,
    search_page, validate_cursor,
)
from postings.models import ApiPosting, PublicPosting
from postings.validation import FixtureError

_MESSAGES = {
    400: ("Search not accepted", "Use valid search text, filter choices and a current page link. Salary amounts need an uppercase currency and pay period."),
    404: ("Job not found", "This job is not currently available from an eligible source."),
    405: ("Method not allowed", "Job browsing accepts GET and HEAD requests only."),
    503: ("Catalog unavailable", "The catalog is temporarily unavailable. Please try again later."),
}
_LOCATION_FIELDS = ("original_text", "city", "region", "country_code", "work_model")
_SALARY_FIELDS = ("scope_kind", "scope_text", "lower_amount", "upper_amount", "currency", "period", "basis", "location_key")
_PUBLIC_FIELDS = (
    "job_id", "title", "employer_name", "content_kind", "seniority",
    "source_seniority_text", "work_authorization_text", "sponsorship_text",
    "source_published_at", "source_updated_at", "first_observed_at", "last_observed_at",
    "application_url", "application_link_kind", "source_url", "source_name", "attribution_text",
)


def _secure(response):
    response["Cache-Control"] = "no-store"
    response["Content-Security-Policy"] = "default-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "same-origin"
    return response


def _error(request, status, *, api=False):
    heading, message = _MESSAGES[status]
    if api:
        response = JsonResponse({"error": {"status": status, "message": message}}, status=status)
    else:
        response = render(request, "catalog/error.html", {"heading": heading, "message": message}, status=status)
    if status == 405:
        response["Allow"] = "GET, HEAD"
    return _secure(response)


def _state(request, context):
    raw = request.META.get("QUERY_STRING", "")
    if len(raw) > 8192:
        raise ValueError
    parse_qsl(raw, encoding="utf-8", errors="strict")
    parameters = parse_search(request.GET)
    cursor = request.GET.get("cursor", "")
    validate_cursor(cursor, parameters, context)
    query = urlencode({key: value for key, value in parameters.items() if value})
    return parameters, cursor, query + ("&" + urlencode({"cursor": cursor}) if cursor else "")


def _payload(row, *, detail=False):
    """Explicit transport allowlist; never serialize model dictionaries wholesale."""
    payload = {key: row.get(key) for key in _PUBLIC_FIELDS}
    # Link location-scoped salary to visible location text, not private child IDs.
    locations = {item.get("location_key"): item for item in row.get("locations", [])}
    payload["locations"] = [{key: item.get(key) for key in _LOCATION_FIELDS} for item in locations.values()]
    payload["compensation"] = []
    for item in row.get("compensation", []):
        salary = {key: item.get(key) for key in _SALARY_FIELDS if key != "location_key"}
        office = locations.get(item.get("location_key"))
        salary["location"] = ({key: office.get(key) for key in _LOCATION_FIELDS} if office else None)
        payload["compensation"].append(salary)
    body = "description_text" if detail else "description_excerpt"
    payload[body] = row.get(body)
    return payload


def _search(request, *, api=False):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405, api=api)
    context = "api" if api else "display"
    model = ApiPosting if api else PublicPosting
    try:
        parameters, cursor, query_string = _state(request, context)
        with public_snapshot():
            page = search_page(model.objects.all(), parameters, cursor=cursor, context=context)
        recheck_visible(model, page["rows"])
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return _error(request, 400, api=api)
    except (CatalogUnavailable, DatabaseError):
        return _error(request, 503, api=api)
    if api:
        return _secure(JsonResponse({"jobs": [_payload(row) for row in page["rows"]],
                                     "next_cursor": page["next_cursor"], "previous_cursor": page["previous_cursor"],
                                     "parameters": parameters}))
    return _secure(render(request, "catalog/search.html", {
        "postings": page["rows"], "parameters": parameters,
        "query_string": query_string, "page_query": page["query_string"],
        "next_cursor": page["next_cursor"], "previous_cursor": page["previous_cursor"],
        "work_model_choices": WORK_MODEL_CHOICES, "seniority_choices": SENIORITY_CHOICES,
        "has_filters": any(value for key, value in parameters.items() if key != "basis") or parameters["basis"] != "explicit",
    }))


def _detail(request, job_id, *, api=False):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405, api=api)
    model = ApiPosting if api else PublicPosting
    context = "api" if api else "display"
    try:
        parameters, cursor, query_string = _state(request, context)
        with public_snapshot():
            candidates = model.objects.filter(job_id=job_id)
            active = any(value for key, value in parameters.items() if key != "basis") or parameters["basis"] != "explicit"
            if active:
                candidates = filtered_postings(candidates, parameters)
            ordering = ("-rank", "pk") if parameters["q"] else ("title", "pk")
            posting = candidates.order_by(*ordering).values().first()
        if posting is not None:
            posting.pop("rank", None)
        recheck_visible(model, [posting] if posting else [])
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return _error(request, 400, api=api)
    except (CatalogUnavailable, DatabaseError):
        return _error(request, 503, api=api)
    if posting is None:
        return _error(request, 404, api=api)
    if api:
        return _secure(JsonResponse({"job": _payload(posting, detail=True)}))
    return _secure(render(request, "catalog/detail.html", {"posting": posting, "parameters": parameters, "query_string": query_string}))


def search(request):
    return _search(request)


def detail(request, job_id):
    return _detail(request, job_id)


def api_search(request):
    return _search(request, api=True)


def api_detail(request, job_id):
    return _detail(request, job_id, api=True)
