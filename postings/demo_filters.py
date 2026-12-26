"""Validated filters over the synthetic demo's already-eligible public view."""
import json

from django.db.models import BooleanField, F, Func, Q, Value

from postings.models import PostingLocation
from postings.validation import choice, text


WORK_MODEL_CHOICES = tuple(PostingLocation.WorkModel.choices)
SENIORITY_CHOICES = (
    ("intern", "Intern"),
    ("entry_level", "Entry level"),
    ("junior", "Junior"),
    ("mid", "Mid level"),
    ("senior", "Senior"),
    ("staff", "Staff"),
    ("principal", "Principal"),
    ("lead", "Lead"),
    ("manager", "Manager"),
    ("director", "Director"),
    ("executive", "Executive"),
    ("unknown", "Unknown"),
)


def parse_filters(values):
    """Validate raw form values; only location whitespace is normalized."""
    return {
        "location": text(values.get("location", ""), 128, blank=True).strip(),
        "work_model": choice(values.get("work_model", ""),
                             ("", *(value for value, _ in WORK_MODEL_CHOICES))),
        "seniority": choice(values.get("seniority", ""),
                            ("", *(value for value, _ in SENIORITY_CHOICES))),
    }


def filter_postings(queryset, filters):
    """Apply lazy, same-office predicates without reading underlying tables."""
    location = filters["location"]
    work_model = filters["work_model"]
    predicates = []
    if location:
        # JSON quoting protects JSONPath syntax; q makes regex metacharacters
        # literal, while i retains case-insensitive substring matching.
        literal = json.dumps(location)
        fields = ("original_text", "city", "region", "country_code")
        predicates.append("(" + " || ".join(
            f'@.{field} like_regex {literal} flag "iq"' for field in fields
        ) + ")")
    if work_model:
        predicates.append(f"@.work_model == {json.dumps(work_model)}")
    if predicates:
        matches = Func(
            F("locations"), Value("$[*] ? (" + " && ".join(predicates) + ")"),
            function="jsonb_path_exists", output_field=BooleanField(),
        )
        condition = Q(matches)
        if work_model == "unknown" and not location:
            condition |= Q(locations=[])
        queryset = queryset.filter(condition)
    if filters["seniority"]:
        queryset = queryset.filter(seniority=filters["seniority"])
    return queryset
