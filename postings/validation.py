"""Bounded source-neutral validation for original local synthetic fixtures only."""
import hashlib
import json
import re
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

MAX_BYTES = 256 * 1024
NORMALIZER_VERSION = "synthetic-normalizer-v1"
POLICY_VERSION = "synthetic-classification-v2"
GEOGRAPHY_POLICY_VERSION = "synthetic-geography-v1"


class FixtureError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code="invalid_record"):
    if not condition:
        raise FixtureError(code)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate_key")
        result[key] = value
    return result


def _constant(value):
    raise FixtureError("nonfinite_number")


def _depth(value, level=1):
    require(level <= 8, "nesting_limit")
    if isinstance(value, dict):
        for child in value.values():
            _depth(child, level + 1)
    elif isinstance(value, list):
        for child in value:
            _depth(child, level + 1)


def parse_envelope(payload):
    require(isinstance(payload, bytes) and len(payload) <= MAX_BYTES, "input_size")
    try:
        data = json.loads(payload.decode("utf-8"), object_pairs_hook=_pairs,
                          parse_float=Decimal, parse_constant=_constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        if isinstance(exc, FixtureError):
            raise
        raise FixtureError("invalid_json") from None
    _depth(data)
    require(isinstance(data, dict) and set(data) == {"schema_version", "coverage", "records"}, "invalid_envelope")
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "schema_version")
    require(data["coverage"] in ("complete", "partial", "unknown"), "coverage")
    require(isinstance(data["records"], list) and len(data["records"]) <= 100, "record_limit")
    return data


def text(value, limit, nullable=False, blank=False):
    if value is None and nullable:
        return None
    require(isinstance(value, str) and len(value) <= limit)
    require(blank or bool(value.strip()))
    # JSON accepts escaped lone surrogates, but PostgreSQL UTF-8 does not.
    require("\x00" not in value)
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise FixtureError("invalid_text") from None
    return value


def choice(value, choices):
    require(isinstance(value, str) and value in choices)
    return value


def code(value, size):
    if value is None:
        return None
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z]{%d}" % size, value) is not None)
    return value.upper()


def timestamp(value):
    if value is None:
        return None
    require(isinstance(value, str) and len(value) <= 64)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        require(parsed.tzinfo is not None and parsed.utcoffset() is not None)
    except (ValueError, OverflowError):
        raise FixtureError("invalid_timestamp") from None
    return parsed


def url(value, nullable=False, *, kind=None):
    if value is None and nullable:
        return None
    text(value, 2048)
    require(not any(c.isspace() or unicodedata.category(c) == "Cc" or c == "\\" for c in value), "invalid_url")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        # Accessing port validates its syntax/range; no connection is ever opened.
        parsed.port
        require(parsed.scheme == "https" and host is not None and parsed.username is None and parsed.password is None, "invalid_url")
        require(re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]+)?", parsed.netloc) is not None, "invalid_url")
        require(len(host) <= 253 and host.endswith(".invalid"), "invalid_url")
        require(all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label) for label in host.split(".")), "invalid_url")
    except ValueError:
        raise FixtureError("invalid_url") from None
    return value


def keys(value, allowed, required=()):
    require(isinstance(value, dict))
    require(set(value) <= set(allowed) and set(required) <= set(value), "record_keys")


def evidence(value):
    require(isinstance(value, dict))
    # Normalize exact JSON numbers into JSON-compatible values without losing text facts.
    def normalize(item):
        if isinstance(item, Decimal):
            return str(item)
        if isinstance(item, dict):
            return {text(k, MAX_BYTES, blank=True): normalize(v) for k, v in item.items()}
        if isinstance(item, list):
            return [normalize(v) for v in item]
        if isinstance(item, str):
            return text(item, MAX_BYTES, blank=True)
        return item
    return normalize(value)


def amount(value):
    if value is None:
        return None
    require(not isinstance(value, bool) and isinstance(value, (str, int, Decimal)), "invalid_amount")
    try:
        result = Decimal(value)
        require(result.is_finite() and result >= 0 and result < Decimal("1000000000000"), "invalid_amount")
        require(result.as_tuple().exponent >= -2 and result == result.quantize(Decimal("0.01")), "invalid_amount")
    except (InvalidOperation, ValueError):
        raise FixtureError("invalid_amount") from None
    return result


RECORD_KEYS = {
    "record_kind", "external_id", "employer_name", "title", "description_text", "content_kind",
    "application_url", "application_link_kind", "source_url", "locations", "compensation", "geography",
    "work_authorization_text", "sponsorship_text", "source_seniority_text", "source_published_at",
    "source_updated_at", "source_state",
}


def safe_identity(record):
    """Only a complete record with a bounded opaque identity can invalidate existing facts."""
    if not isinstance(record, dict) or record.get("record_kind") != "complete":
        return None
    try:
        return text(record.get("external_id"), 200)
    except FixtureError:
        return None


def validate_record(record, *, url_validator=url):
    keys(record, RECORD_KEYS)
    require(record.get("record_kind") == "complete", "record_kind")
    result = {key: text(record.get(key), limit) for key, limit in (
        ("external_id", 200), ("employer_name", 240), ("title", 300), ("description_text", 20000))}
    result["content_kind"] = choice(record.get("content_kind"), ("full_description", "snippet"))
    result["application_url"] = url_validator(record.get("application_url"), kind="application")
    result["application_link_kind"] = choice(record.get("application_link_kind"), ("employer", "aggregator"))
    result["source_url"] = url_validator(record.get("source_url"), nullable=True, kind="source")
    for key in ("work_authorization_text", "sponsorship_text", "source_seniority_text"):
        result[key] = text(record.get(key), 4000, nullable=True, blank=True)
    for key in ("source_published_at", "source_updated_at"):
        result[key] = timestamp(record.get(key))
    result["source_state"] = choice(record.get("source_state", "unknown"), ("open", "closed", "unknown"))
    locations = record.get("locations", [])
    require(isinstance(locations, list) and len(locations) <= 20, "location_limit")
    normalized_locations = []
    location_keys = set()
    for loc in locations:
        keys(loc, ("location_key", "original_text", "city", "region", "country_code", "work_model", "evidence"))
        key = text(loc.get("location_key"), 40)
        require(key not in location_keys, "duplicate_location")
        location_keys.add(key)
        normalized_locations.append({
            "location_key": key, "original_text": text(loc.get("original_text"), 2000),
            "city": text(loc.get("city"), 160, nullable=True, blank=True),
            "region": text(loc.get("region"), 160, nullable=True, blank=True),
            "country_code": code(loc.get("country_code"), 2),
            "work_model": choice(loc.get("work_model", "unknown"), ("onsite", "hybrid", "remote", "unknown")),
            "evidence": evidence(loc.get("evidence", {})),
        })
    result["locations"] = normalized_locations
    rows = record.get("compensation", [])
    require(isinstance(rows, list) and len(rows) <= 20, "compensation_limit")
    result["compensation"] = []
    for row in rows:
        keys(row, ("location_key", "scope_kind", "scope_text", "lower_amount", "upper_amount", "currency", "period", "basis", "evidence"))
        kind = choice(row.get("scope_kind"), ("posting", "location", "unknown"))
        location_key = row.get("location_key")
        require((kind == "location" and isinstance(location_key, str) and location_key in location_keys)
                or (kind != "location" and location_key is None), "compensation_location")
        lower, upper = amount(row.get("lower_amount")), amount(row.get("upper_amount"))
        require(lower is not None or upper is not None, "invalid_amount")
        require(lower is None or upper is None or lower <= upper, "invalid_amount")
        period = row.get("period")
        require(period is None or period in ("hour", "day", "week", "month", "year"))
        result["compensation"].append({
            "location_key": location_key, "scope_kind": kind,
            "scope_text": text(row.get("scope_text"), 4000, nullable=True, blank=True),
            "lower_amount": lower, "upper_amount": upper, "currency": code(row.get("currency"), 3),
            "period": period, "basis": choice(row.get("basis"), ("explicit", "predicted")),
            "evidence": evidence(row.get("evidence", {})),
        })
    geo = record.get("geography", {})
    keys(geo, ("eligible_countries", "excluded_countries", "worldwide", "restriction_text"))
    allowed, excluded = geo.get("eligible_countries"), geo.get("excluded_countries", [])
    require(allowed is None or isinstance(allowed, list))
    require(isinstance(excluded, list))
    require(geo.get("worldwide") is None or type(geo["worldwide"]) is bool)
    result["geography"] = {
        "eligible_countries": None if allowed is None else [code(text(v, 2), 2) for v in allowed],
        "excluded_countries": [code(text(v, 2), 2) for v in excluded],
        "worldwide": geo.get("worldwide"),
        "restriction_text": text(geo.get("restriction_text"), 4000, nullable=True, blank=True),
    }
    return result


def geographic_decision(record):
    geo = record["geography"]
    allowed = geo["eligible_countries"]
    excluded = geo["excluded_countries"]
    canadian = [i for i, loc in enumerate(record["locations"]) if loc["country_code"] == "CA"]
    remote = [i for i, loc in enumerate(record["locations"]) if loc["work_model"] == "remote"]
    explicit_ca = bool(canadian) or (allowed is not None and "CA" in allowed)
    barred = "CA" in excluded or (allowed is not None and "CA" not in allowed)
    if explicit_ca and barred:
        decision, reason = "unknown", "contradictory_canada_restrictions"
    elif barred:
        decision, reason = "ineligible", "canada_excluded"
    elif canadian:
        decision, reason = "eligible", "explicit_canadian_location"
    elif remote and ((allowed is not None and "CA" in allowed) or geo["worldwide"] is True):
        decision, reason = "eligible", "explicit_remote_canada"
    else:
        decision, reason = "unknown", "insufficient_geographic_evidence"
    refs = [f"locations[{i}].country_code" for i in canadian]
    refs += [f"locations[{i}].work_model" for i in remote]
    refs += ["geography.eligible_countries", "geography.excluded_countries", "geography.worldwide"]
    return decision, {"geography": {"policy": GEOGRAPHY_POLICY_VERSION, "reason": reason, "references": refs}}


def content_digest(record):
    facts = {k: v for k, v in record.items() if k not in ("source_published_at", "source_updated_at")}
    encoded = json.dumps(facts, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                         default=lambda value: format(value, ".2f") if isinstance(value, Decimal) else value.isoformat())
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
