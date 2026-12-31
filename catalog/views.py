"""Read-only browser and minimized API consumers of operation-specific views."""
from urllib.parse import parse_qsl, urlencode

from django.core.exceptions import SuspiciousOperation
from django.db import DatabaseError, connection, transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse

from accounts.models import SavedJob
from jobindex.web_middleware import PRODUCT_CSP

from catalog.service import CatalogUnavailable, public_snapshot, recheck_visible
from postings.catalog import (
    SENIORITY_CHOICES, WORK_MODEL_CHOICES, filtered_postings, matching_postings,
    parse_search, search_ordering, search_page, validate_cursor,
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
    response["Content-Security-Policy"] = PRODUCT_CSP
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


def _has_filters(parameters):
    return any(value for key, value in parameters.items() if key not in ("basis", "sort")) or parameters["basis"] != "explicit"


def _filter_chips(parameters):
    labels = dict(WORK_MODEL_CHOICES + SENIORITY_CHOICES)
    chips = []
    for key, value in parameters.items():
        if not value or key == "sort" or (key == "basis" and value == "explicit"):
            continue
        reduced = {**parameters, key: "explicit" if key == "basis" else ""}
        # Removing a comparability unit also removes its dependent bounds.
        if key in ("currency", "period"):
            reduced.update(min_salary="", max_salary="")
        query = urlencode({k: v for k, v in reduced.items() if v})
        label = labels.get(value, value) if key in ("work_model", "seniority") else value
        chips.append({"label": f"{key.replace('_', ' ').capitalize()}: {label}",
                      "remove_url": reverse("catalog:search") + "?" + query})
    return chips


def _total_count(queryset, parameters):
    """An optional exact identity count; timeout failures roll back a savepoint."""
    with connection.cursor() as cursor:
        cursor.execute("SHOW statement_timeout")
        previous_timeout = cursor.fetchone()[0]
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('statement_timeout', %s, true)", ["1500ms"])
            return filtered_postings(queryset, parameters).order_by().values("job_id").distinct().count()
    except DatabaseError:
        return None
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('statement_timeout', %s, true)", [previous_timeout])


def _enrich_saved(request, rows):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return
    saved = dict(SavedJob.objects.filter(user=user, job_id__in={row["job_id"] for row in rows}).values_list("job_id", "pk"))
    for row in rows:
        row["saved_job_pk"] = saved.get(row["job_id"])


def _selected_id(request):
    value = request.GET.get("job", "")
    if not value:
        return None
    if not value.isascii() or not value.isdigit() or len(value) > 19 or not 0 < int(value) <= 9223372036854775807:
        raise FixtureError("Invalid selected job")
    return int(value)


def _matching_detail(queryset, parameters, *, allow_unindexed=False):
    row = matching_postings(queryset, parameters).order_by(*search_ordering(parameters)).values().first()
    if row is None and allow_unindexed and not _has_filters(parameters):
        # Direct detail is a display/API operation, not an index operation.
        # Prefer the searchable representative, preserving list/detail identity.
        row = queryset.order_by(*search_ordering(parameters)).values().first()
    if row is not None:
        row.pop("rank", None)
    return row


def _search(request, *, api=False):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405, api=api)
    context = "api" if api else "display"
    model = ApiPosting if api else PublicPosting
    try:
        parameters, cursor, query_string = _state(request, context)
        selected_id = _selected_id(request) if not api else None
        with public_snapshot():
            page = search_page(model.objects.all(), parameters, cursor=cursor, context=context)
            selected = None
            if not api:
                if selected_id is None and page["rows"]:
                    selected_id = page["rows"][0]["job_id"]
                if selected_id is not None:
                    selected = _matching_detail(model.objects.filter(job_id=selected_id), parameters)
        if not api:
            with public_snapshot():
                total_count = _total_count(model.objects.all(), parameters)
        recheck_visible(model, page["rows"] + ([selected] if selected else []))
        if not api:
            _enrich_saved(request, page["rows"] + ([selected] if selected else []))
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return _error(request, 400, api=api)
    except (CatalogUnavailable, DatabaseError):
        return _error(request, 503, api=api)
    if api:
        return _secure(JsonResponse({"jobs": [_payload(row) for row in page["rows"]],
                                     "next_cursor": page["next_cursor"], "previous_cursor": page["previous_cursor"],
                                     "parameters": parameters}))
    template = "catalog/workspace.html" if request.headers.get("X-Jobindex-Fragment") == "search" else "catalog/search.html"
    return _secure(render(request, template, {
        "postings": page["rows"], "parameters": parameters, "total_count": total_count,
        "query_string": query_string, "page_query": page["query_string"],
        "next_cursor": page["next_cursor"], "previous_cursor": page["previous_cursor"],
        "work_model_choices": WORK_MODEL_CHOICES, "seniority_choices": SENIORITY_CHOICES,
        "has_filters": _has_filters(parameters), "filter_chips": _filter_chips(parameters),
        "selected_job": selected, "saved_job_pk": selected.get("saved_job_pk") if selected else None,
    }))


def _detail(request, job_id, *, api=False):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405, api=api)
    model = ApiPosting if api else PublicPosting
    context = "api" if api else "display"
    try:
        parameters, cursor, query_string = _state(request, context)
        with public_snapshot():
            posting = _matching_detail(model.objects.filter(job_id=job_id), parameters, allow_unindexed=True)
        recheck_visible(model, [posting] if posting else [])
        if posting and not api:
            _enrich_saved(request, [posting])
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return _error(request, 400, api=api)
    except (CatalogUnavailable, DatabaseError):
        return _error(request, 503, api=api)
    if posting is None:
        return _error(request, 404, api=api)
    if api:
        return _secure(JsonResponse({"job": _payload(posting, detail=True)}))
    template = "catalog/detail_content.html" if request.headers.get("X-Jobindex-Fragment") == "detail" else "catalog/detail.html"
    return _secure(render(request, template, {
        "posting": posting, "parameters": parameters, "query_string": query_string,
        "saved_job_pk": posting.get("saved_job_pk"),
        "is_panel": request.headers.get("X-Jobindex-Fragment") == "detail",
    }))


def locations(request):
    if request.method not in ("GET", "HEAD"):
        return _error(request, 405, api=True)
    try:
        raw = request.META.get("QUERY_STRING", "")
        if len(raw) > 8192:
            raise ValueError
        parse_qsl(raw, encoding="utf-8", errors="strict")
        query = parse_search({"location": request.GET.get("q", "")})["location"]
        if len(query) < 2:
            return _secure(JsonResponse({"suggestions": []}))
        with public_snapshot():
            suggestions, rows = _location_suggestions(PublicPosting.objects.all(), query)
        recheck_visible(PublicPosting, rows)
    except (FixtureError, UnicodeError, ValueError, SuspiciousOperation):
        return _error(request, 400, api=True)
    except (CatalogUnavailable, DatabaseError):
        return _error(request, 503, api=True)
    return _secure(JsonResponse({"suggestions": suggestions}))


def _location_suggestions(queryset, query):
    # Only values in the display+index permission-filtered, field-redacted view.
    eligible = filtered_postings(queryset, parse_search({}))
    sql, params = eligible.order_by().values("posting_id", "locations").query.sql_with_params()
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT DISTINCT ON (labels.value) labels.value, posting_id FROM (" + sql + ") eligible "
            "CROSS JOIN LATERAL jsonb_array_elements(eligible.locations) location "
            "CROSS JOIN LATERAL (VALUES (location->>'original_text'), (location->>'city'), "
            "(location->>'region'), (location->>'country_code')) labels(value) "
            "WHERE char_length(labels.value) BETWEEN 2 AND 128 AND strpos(lower(labels.value), lower(%s)) > 0 "
            "ORDER BY labels.value, posting_id LIMIT 8", [*params, query])
        matches = cursor.fetchall()
    rows = list(eligible.filter(pk__in={pk for _, pk in matches}).values())
    return [value for value, _ in matches], rows


def search(request):
    return _search(request)


def detail(request, job_id):
    return _detail(request, job_id)


def api_search(request):
    return _search(request, api=True)


def api_detail(request, job_id):
    return _detail(request, job_id, api=True)
