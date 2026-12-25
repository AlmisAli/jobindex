"""Internal point-in-time checks, not a delivery transaction or authorization token.

No bodies or approval evidence are returned. Coarse fields such as locations and
compensation require explicit projections, never raw related-model dictionaries.
"""
from dataclasses import dataclass
from datetime import datetime
import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit

from django.utils import timezone

from postings.models import SourceAuthorization, SourcePosting
from postings.validation import POLICY_VERSION


CORE_FIELDS = frozenset({
    "title", "employer_name", "application_url", "application_link_kind",
})
PUBLIC_FIELDS = CORE_FIELDS | frozenset({
    "description_text", "content_kind", "source_url", "work_authorization_text",
    "sponsorship_text", "source_seniority_text", "source_published_at",
    "source_updated_at", "locations", "compensation", "geography",
    "geographic_eligibility", "technology_inclusion", "seniority",
})
OPERATIONS = frozenset({"display", "index", "api"})
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


@dataclass(frozen=True)
class AttributionObligation:
    mode: str
    text: str | None = None


@dataclass(frozen=True)
class PublicationDecision:
    eligible: bool
    reasons: tuple[str, ...]
    authorization_id: int | None
    evaluated_at: datetime
    fields: frozenset[str]
    attribution: AttributionObligation | None


def _nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def _hostname(value):
    if not isinstance(value, str) or len(value) > 253 or value != value.lower():
        return False
    labels = value.split(".")
    if len(labels) < 2 or labels[-1].isdigit():
        return False
    if not all(_DNS_LABEL.fullmatch(label) for label in labels):
        return False
    if value == "localhost" or value.endswith(".localhost"):
        return False
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return True
    return False


def _hosts(value, *, required=False):
    return (isinstance(value, list) and (bool(value) or not required)
            and all(_hostname(host) for host in value))


def _safe_url(value, hosts):
    if not isinstance(value, str) or not 1 <= len(value) <= 2048:
        return False
    if any(char.isspace() or unicodedata.category(char).startswith("C")
           or char == "\\" for char in value):
        return False
    try:
        parts = urlsplit(value)
        host = parts.hostname
        port = parts.port
    except ValueError:
        return False
    if (parts.scheme != "https" or not host or not _hostname(host)
            or host not in hosts or parts.username is not None
            or parts.password is not None):
        return False
    # Only an exact DNS authority, optionally followed by a numeric valid port.
    # Reject escaped, trailing-dot, empty-port and other ambiguous authorities.
    authority = parts.netloc.lower()
    if authority != host:
        if not authority.startswith(host + ":"):
            return False
        suffix = authority[len(host) + 1:]
        if not suffix.isascii() or not suffix.isdigit() or port is None:
            return False
    return port is None or 1 <= port <= 65535


def _publication_policy(retention):
    if not isinstance(retention, dict):
        return None
    policy = retention.get("publication")
    if not isinstance(policy, dict) or set(policy) != {
        "version", "max_age_seconds", "open_state", "content_kinds",
        "removal_policy_reference",
    }:
        return None
    kinds = policy["content_kinds"]
    if (policy["version"] != "publication-v1" or policy["open_state"] != "explicit"
            or type(policy["max_age_seconds"]) is not int
            or policy["max_age_seconds"] <= 0
            or not isinstance(kinds, list) or not kinds
            or not all(isinstance(kind, str) and kind in {"full_description", "snippet"}
                       for kind in kinds)
            or not _nonblank(policy["removal_policy_reference"])):
        return None
    return policy


def _attribution(value):
    if not isinstance(value, dict):
        return None
    if value == {"mode": "none"}:
        return AttributionObligation("none")
    if set(value) != {"mode", "text"} or value["mode"] != "source_link":
        return None
    text = value["text"]
    if (not _nonblank(text) or len(text) > 300
            or any(char in "<>" or unicodedata.category(char).startswith("C")
                   or char in "\u2028\u2029" for char in text)):
        return None
    return AttributionObligation("source_link", text)


def _string_list(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def evaluate_publication(posting_id, *, operation, fields, now=None):
    """Re-read registry and posting state; return only a bounded eligibility decision.

    The caller must enforce both this decision and an approved projection at actual
    delivery. Registry changes after this evaluation can invalidate the decision.
    """
    evaluated_at = timezone.now() if now is None else now
    if not isinstance(evaluated_at, datetime) or not timezone.is_aware(evaluated_at):
        raise ValueError("now must be an aware datetime")
    reasons = []
    valid_fields = (isinstance(fields, (set, frozenset, list, tuple))
                    and all(isinstance(field, str) for field in fields))
    requested = frozenset(fields) if valid_fields else frozenset()
    if not isinstance(operation, str) or operation not in OPERATIONS:
        reasons.append("unsupported_operation")
    if not valid_fields or not requested or not requested <= PUBLIC_FIELDS:
        reasons.append("invalid_fields")
    if not CORE_FIELDS <= requested:
        reasons.append("missing_core_fields")
    if "description_text" in requested and "content_kind" not in requested:
        reasons.append("description_requires_content_kind")

    def decision(authorization=None, attribution=None):
        return PublicationDecision(not reasons, tuple(reasons), authorization,
                                   evaluated_at, requested, attribution)

    posting = None
    if type(posting_id) is int and posting_id > 0:
        posting = (SourcePosting.objects.select_related("scope", "latest_valid_run")
                   .filter(pk=posting_id).first())
    if posting is None:
        reasons.append("posting_not_found")
        return decision()
    scope = posting.scope
    if scope.kind != "live":
        reasons.append("scope_not_live")
    if not scope.enabled:
        reasons.append("scope_paused")
    if posting.validation_state != "valid":
        reasons.append("posting_invalid")
    if posting.source_state != "open":
        reasons.append("source_not_open")
    if posting.geographic_eligibility != "eligible":
        reasons.append("geography_not_eligible")
    if posting.technology_inclusion != "included":
        reasons.append("technology_not_included")
    if posting.policy_version != POLICY_VERSION:
        reasons.append("classification_policy_outdated")
    if SourcePosting.objects.filter(job_id=posting.job_id).exclude(pk=posting.pk).exists():
        reasons.append("job_not_singleton")
    if posting.last_observed_at > evaluated_at:
        reasons.append("observation_in_future")
    run = posting.latest_valid_run
    if (run.scope_id != scope.pk or run.outcome not in {"succeeded", "partial"}
            or run.observed_at != posting.last_observed_at):
        reasons.append("invalid_observation_run")
    authorization = (SourceAuthorization.objects.filter(scope_id=scope.pk)
                     .order_by("-revision").first())
    if authorization is None:
        reasons.append("authorization_missing")
        return decision()
    if run.authorization_id != authorization.pk:
        reasons.append("run_authorization_mismatch")
    if authorization.status != "approved":
        reasons.append("authorization_not_approved")
    if not all(_nonblank(value) for value in (
        authorization.reviewed_method, authorization.evidence_reference,
        authorization.approver_role,
    )):
        reasons.append("authorization_incomplete")
    if (authorization.decision_at is None
            or authorization.decision_at > posting.last_observed_at
            or authorization.decision_at > evaluated_at):
        reasons.append("authorization_decision_invalid")
    if authorization.valid_until is None or authorization.valid_until <= evaluated_at:
        reasons.append("authorization_expired")
    required_actions = {"store", "normalize", "display"}
    if isinstance(operation, str) and operation in OPERATIONS:
        required_actions.add(operation)
    if (not _string_list(authorization.permitted_actions)
            or not required_actions <= set(authorization.permitted_actions)):
        reasons.append("actions_not_permitted")
    if (not _string_list(authorization.permitted_fields)
            or not requested <= set(authorization.permitted_fields)):
        reasons.append("fields_not_permitted")
    resource = authorization.resource_scope
    resource_valid = (isinstance(resource, dict) and set(resource) == {
        "scope_key", "application_hosts", "source_hosts",
    } and resource["scope_key"] == scope.scope_key
        and _hosts(resource["application_hosts"], required=True)
        and _hosts(resource["source_hosts"]))
    if not resource_valid:
        reasons.append("resource_scope_invalid")
    policy = _publication_policy(authorization.retention)
    if policy is None:
        reasons.append("publication_policy_invalid")
    else:
        # Compare exact elapsed microseconds without constructing overflowing
        # timedeltas or rounding the strict freshness boundary through floats.
        age = evaluated_at - posting.last_observed_at
        age_microseconds = ((age.days * 86400 + age.seconds) * 1000000
                            + age.microseconds)
        if age_microseconds >= policy["max_age_seconds"] * 1000000:
            reasons.append("observation_stale")
        if posting.content_kind not in policy["content_kinds"]:
            reasons.append("content_kind_not_permitted")
    attribution = _attribution(authorization.attribution)
    if attribution is None:
        reasons.append("attribution_unsupported")
    requires_source = attribution is not None and attribution.mode == "source_link"
    if requires_source and "source_url" not in requested:
        reasons.append("attribution_requires_source_url")
    if requires_source and (not _string_list(authorization.permitted_fields)
                            or "source_url" not in authorization.permitted_fields):
        reasons.append("attribution_source_not_permitted")
    if not _safe_url(posting.application_url, resource["application_hosts"] if resource_valid else []):
        reasons.append("application_url_unsafe")
    if ("source_url" in requested or requires_source) and not _safe_url(
        posting.source_url, resource["source_hosts"] if resource_valid else [],
    ):
        reasons.append("source_url_unsafe")
    return decision(authorization.pk, attribution)
