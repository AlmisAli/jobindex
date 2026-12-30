"""Pure in-memory fixture search; production read models are never consulted."""
from decimal import Decimal
from urllib.parse import urlencode

from django.core import signing

from postings.catalog import CURSOR_MAX_AGE, PAGE_SIZE, parse_search
from postings.validation import FixtureError

_CURSOR_SALT = "catalog.local-visual.page.v1"


def matches(row, parameters):
    """Mirror public salary/office comparability without a database or conversion."""
    p = parameters
    words = p["q"].casefold().split()
    haystack = " ".join(str(row.get(key) or "") for key in ("title", "employer_name", "description_text")).casefold()
    if any(word not in haystack for word in words):
        return False
    if p["seniority"] and row["seniority"] != p["seniority"]:
        return False
    office_filter = bool(p["location"] or p["work_model"])
    offices = [office for office in row["locations"] if (
        (not p["location"] or any(p["location"].casefold() in str(office.get(key) or "").casefold()
                                 for key in ("original_text", "city", "region", "country_code")))
        and (not p["work_model"] or office.get("work_model") == p["work_model"]))]
    office_match = bool(offices) or (p["work_model"] == "unknown" and not p["location"] and not row["locations"])
    if office_filter and not office_match:
        return False
    if not any(p[key] for key in ("min_salary", "max_salary", "currency", "period")):
        return True
    for salary in row["compensation"]:
        low, high = salary.get("lower_amount"), salary.get("upper_amount")
        if low is None and high is None:
            continue
        if any(p[key] and p[key] != "any" and salary.get(key) != p[key] for key in ("currency", "period", "basis")):
            continue
        if p["min_salary"] and high is not None and Decimal(high) < Decimal(p["min_salary"]):
            continue
        if p["max_salary"] and low is not None and Decimal(low) > Decimal(p["max_salary"]):
            continue
        if office_filter and not (
            salary.get("scope_kind") == "posting" and office_match
            or salary.get("scope_kind") == "location" and any(
                office.get("location_key") == salary.get("location_key") for office in offices)):
            continue
        return True
    return False


def fixture_page(rows, values, cursor=""):
    p = parse_search(values)
    offset = 0
    if cursor:
        try:
            if not isinstance(cursor, str) or len(cursor) > 2048:
                raise ValueError
            payload = signing.loads(cursor, salt=_CURSOR_SALT, max_age=CURSOR_MAX_AGE)
            if (not isinstance(payload, dict) or set(payload) != {"parameters", "offset"}
                    or payload["parameters"] != p or type(payload["offset"]) is not int
                    or payload["offset"] < 0 or payload["offset"] % PAGE_SIZE):
                raise ValueError
            offset = payload["offset"]
        except (signing.BadSignature, ValueError, TypeError):
            raise FixtureError("Invalid or expired fictional fixture page") from None
    matching = [row for row in rows if matches(row, p)]
    if p["sort"] == "newest":
        matching.sort(key=lambda row: (-row["first_observed_at"].timestamp(), row["posting_id"]))
    elif p["sort"] == "recommended" and p["q"]:
        words = p["q"].casefold().split()
        matching.sort(key=lambda row: (-sum(row["title"].casefold().count(word) for word in words), row["posting_id"]))
    else:
        matching.sort(key=lambda row: (row["title"], row["posting_id"]))
    if offset and offset >= len(matching):
        raise FixtureError("Fictional fixture page no longer exists")

    def token(start):
        return signing.dumps({"parameters": p, "offset": start}, salt=_CURSOR_SALT, compress=True)

    return {
        "rows": matching[offset:offset + PAGE_SIZE], "total_count": len(matching), "parameters": p,
        "previous_cursor": token(offset - PAGE_SIZE) if offset else "",
        "next_cursor": token(offset + PAGE_SIZE) if offset + PAGE_SIZE < len(matching) else "",
        "query_string": urlencode({key: value for key, value in p.items() if value}),
    }
