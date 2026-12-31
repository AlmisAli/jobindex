"""Shared public-view search. Amounts overlap inclusive ranges without conversion.

Unknown bounds are open ends, but a wholly unknown amount never matches. A
location salary must belong to the same matching office; posting-wide salary
applies to any office. Predicted amounts require an explicit opt-in.
"""
import hashlib
import math
import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.core import signing
from django.db.models import BooleanField, F, Func, Q, Subquery

from postings.search import ranked_matches
from postings.validation import FixtureError, choice, text

WORK_MODEL_CHOICES = (("remote", "Remote"), ("hybrid", "Hybrid"), ("onsite", "On-site"), ("unknown", "Unknown"))
SENIORITY_CHOICES = tuple((x, x.replace("_", " ").capitalize()) for x in (
    "intern", "entry_level", "junior", "mid", "senior", "staff", "principal", "lead", "manager", "director", "executive", "unknown"))
PERIOD_CHOICES = ("hour", "day", "week", "month", "year")
PAGE_SIZE = 20
CURSOR_MAX_AGE = 86400


def _amount(value):
    value = text(value, 15, blank=True)
    if not value:
        return ""
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", value):
        raise FixtureError("Invalid salary amount")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise FixtureError("Invalid salary amount") from None
    return format(amount.quantize(Decimal("0.01")), "f")


def parse_search(values):
    parameters = {
        "q": text(values.get("q", ""), 256, blank=True).strip(),
        "location": text(values.get("location", ""), 128, blank=True).strip(),
        "work_model": choice(values.get("work_model", ""), ("", *(x for x, _ in WORK_MODEL_CHOICES))),
        "seniority": choice(values.get("seniority", ""), ("", *(x for x, _ in SENIORITY_CHOICES))),
        "min_salary": _amount(values.get("min_salary", "")),
        "max_salary": _amount(values.get("max_salary", "")),
        "currency": text(values.get("currency", ""), 3, blank=True),
        "period": choice(values.get("period", ""), ("", *PERIOD_CHOICES)),
        "basis": choice(values.get("basis", "explicit"), ("explicit", "predicted", "any")),
        "sort": choice(values.get("sort", "recommended"), ("recommended", "newest", "title")),
    }
    if parameters["currency"] and not re.fullmatch("[A-Z]{3}", parameters["currency"]):
        raise FixtureError("Use an uppercase currency code")
    low, high = parameters["min_salary"], parameters["max_salary"]
    if (low or high) and not (parameters["currency"] and parameters["period"]):
        raise FixtureError("Salary bounds require currency and period")
    if low and high and Decimal(low) > Decimal(high):
        raise FixtureError("Salary bounds are reversed")
    return parameters


class _FactsMatch(Func):
    output_field = BooleanField()

    def __init__(self, parameters):
        self.parameters = parameters
        super().__init__(F("locations"), F("compensation"))

    def as_sql(self, compiler, connection, **extra_context):
        locations, lp = compiler.compile(self.source_expressions[0])
        compensation, cp = compiler.compile(self.source_expressions[1])
        p = self.parameters
        office = []
        args = []
        if p["location"]:
            office.append("(" + " OR ".join(f"strpos(lower(coalesce(l->>'{key}', '')), lower(%s)) > 0" for key in ("original_text", "city", "region", "country_code")) + ")")
            args.extend([p["location"]] * 4)
        if p["work_model"]:
            office.append("l->>'work_model' = %s")
            args.append(p["work_model"])
        office_sql = " AND ".join(office) or "TRUE"
        office_exists = f"EXISTS (SELECT 1 FROM jsonb_array_elements({locations}) l WHERE {office_sql})"
        office_args = lp + args
        if p["work_model"] == "unknown" and not p["location"]:
            office_exists = f"({office_exists} OR {locations} = '[]'::jsonb)"
            office_args += lp
        salary = bool(p["min_salary"] or p["max_salary"] or p["currency"] or p["period"])
        if not salary:
            return (office_exists, office_args) if office else ("TRUE", [])
        clauses = ["(c->>'lower_amount' IS NOT NULL OR c->>'upper_amount' IS NOT NULL)"]
        salary_args = []
        for key in ("currency", "period", "basis"):
            if p[key] and p[key] != "any":
                clauses.append(f"c->>'{key}' = %s")
                salary_args.append(p[key])
        if p["min_salary"]:
            clauses.append("(c->>'upper_amount' IS NULL OR (c->>'upper_amount')::numeric >= %s::numeric)")
            salary_args.append(p["min_salary"])
        if p["max_salary"]:
            clauses.append("(c->>'lower_amount' IS NULL OR (c->>'lower_amount')::numeric <= %s::numeric)")
            salary_args.append(p["max_salary"])
        if office:
            clauses.append(f"((c->>'scope_kind' = 'posting' AND {office_exists}) OR (c->>'scope_kind' = 'location' AND EXISTS (SELECT 1 FROM jsonb_array_elements({locations}) l WHERE {office_sql} AND l->>'location_key' = c->>'location_key')))" )
            salary_args += office_args + lp + args
        return f"EXISTS (SELECT 1 FROM jsonb_array_elements({compensation}) c WHERE {' AND '.join(clauses)})", cp + salary_args


def filtered_postings(queryset, parameters):
    """Lazy AND filters over an already permission-filtered public read model."""
    p = parse_search(parameters)
    if any(field.name == "index_allowed" for field in queryset.model._meta.fields):
        queryset = queryset.filter(index_allowed=True)
    queryset = queryset.filter(_FactsMatch(p))
    if p["seniority"]:
        queryset = queryset.filter(seniority=p["seniority"])
    return ranked_matches(queryset, p["q"]) if p["q"] else queryset


def _state(parameters):
    return hashlib.sha256(json.dumps(parameters, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _sort(parameters):
    if parameters["sort"] == "newest":
        return "first_observed_at", True
    if parameters["sort"] == "recommended" and parameters["q"]:
        return "rank", True
    return "title", False


def search_ordering(parameters, *, backwards=False):
    key, descending = _sort(parameters)
    if key == "first_observed_at":
        order = F(key).asc(nulls_first=True) if backwards else F(key).desc(nulls_last=True)
    else:
        order = ("-" if descending != backwards else "") + key
    return (order, "-pk" if backwards else "pk")


def matching_postings(queryset, parameters):
    """Choose the same matching source for both list and detail before paging."""
    p = parse_search(parameters)
    candidates = filtered_postings(queryset, p)
    if any(field.name == "job_id" for field in queryset.model._meta.fields):
        representatives = candidates.order_by("job_id", *search_ordering(p)).distinct("job_id").values("pk")
        candidates = candidates.filter(pk__in=Subquery(representatives))
    return candidates


def validate_cursor(cursor, parameters, context):
    if not cursor:
        return None
    if not isinstance(cursor, str) or len(cursor) > 2048:
        raise FixtureError("Invalid page cursor")
    try:
        data = signing.loads(cursor, salt="catalog.page.v1", max_age=CURSOR_MAX_AGE)
        if (not isinstance(data, dict) or set(data) != {"s", "c", "d", "k", "p"}
                or data["s"] != _state(parameters) or data["c"] != context
                or data["d"] not in ("next", "previous") or type(data["p"]) is not int
                or data["p"] <= 0):
            raise ValueError
        key, _ = _sort(parameters)
        if key == "rank":
            if type(data["k"]) is not float or not math.isfinite(data["k"]) or data["k"] < 0:
                raise ValueError
        elif key == "first_observed_at":
            if data["k"] is not None:
                if not isinstance(data["k"], str) or len(data["k"]) > 40:
                    raise ValueError
                stamp = datetime.fromisoformat(data["k"])
                if stamp.tzinfo is None or stamp.utcoffset() is None:
                    raise ValueError
                data["k"] = stamp
        elif not isinstance(data["k"], str) or len(data["k"]) > 300:
            raise ValueError
        return data
    except (signing.BadSignature, ValueError, TypeError, OverflowError):
        raise FixtureError("Invalid or expired page cursor") from None


def search_page(queryset, parameters, *, cursor="", context="display"):
    p = parse_search(parameters)
    boundary = validate_cursor(cursor, p, context)
    candidates = matching_postings(queryset, p)
    key, descending = _sort(p)
    backwards = bool(boundary and boundary["d"] == "previous")
    if boundary:
        op = "gt" if (not backwards) != descending else "lt"
        pk_op = "lt" if backwards else "gt"
        value = boundary["k"]
        if key == "first_observed_at" and value is None:
            predicate = Q(**{f"{key}__isnull": True, f"pk__{pk_op}": boundary["p"]})
            if backwards:
                predicate |= Q(**{f"{key}__isnull": False})
        else:
            predicate = Q(**{f"{key}__{op}": value}) | Q(**{key: value, f"pk__{pk_op}": boundary["p"]})
            if key == "first_observed_at" and not backwards:
                predicate |= Q(**{f"{key}__isnull": True})
        candidates = candidates.filter(predicate)
    rows = list(candidates.order_by(*search_ordering(p, backwards=backwards)).values()[:PAGE_SIZE + 1])
    more = len(rows) > PAGE_SIZE
    rows = rows[:PAGE_SIZE]
    if backwards:
        rows.reverse()

    def token(row, direction):
        value = row[key]
        if isinstance(value, datetime):
            value = value.isoformat()
        return signing.dumps({"s": _state(p), "c": context, "d": direction, "k": value, "p": row["posting_id"]}, salt="catalog.page.v1", compress=True)

    previous = token(rows[0], "previous") if rows and (more if backwards else boundary is not None) else ""
    following = token(rows[-1], "next") if rows and (boundary is not None if backwards else more) else ""
    for row in rows:
        row["description_excerpt"] = (row.pop("description_text", None) or "")[:260]
        row.pop("rank", None)
    return {"rows": rows, "next_cursor": following, "previous_cursor": previous,
            "parameters": p, "query_string": urlencode({k: v for k, v in p.items() if v})}
