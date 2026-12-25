"""Conservative title-only role policy; source levels are independent evidence.

These rules describe the selected technical-plus-adjacent scope, not employer
industry or real-source classifier quality. Unmatched or mixed titles stay unknown.
"""
import re

ROLE_POLICY_VERSION = "technology-adjacent-v1"
SENIORITY_POLICY_VERSION = "explicit-seniority-v1"


def _compile_rules(rules):
    return tuple((name, re.compile(pattern)) for name, pattern in rules)


_LEVEL_RULES = _compile_rules((
    ("intern", r"\b(?:intern|internship)\b"),
    ("entry_level", r"\b(?:entry level|new grad(?:uate)?|new graduate)\b"),
    ("junior", r"\b(?:junior|jr)\b\.?"),
    ("mid", r"\b(?:mid(?: level)?|intermediate)\b"),
    ("senior", r"\b(?:senior|sr)\b\.?"),
    ("staff", r"\bstaff\b"),
    ("principal", r"\bprincipal\b"),
    ("lead", r"\blead\b"),
    ("manager", r"\bmanager\b"),
    ("director", r"\bdirector\b"),
    ("executive", r"\b(?:executive|chief (?:[a-z]+ )*officer|ceo|cto|cio|ciso|cfo|coo)\b"),
))
_SOURCE_LABEL = "(?:" + "|".join(
    pattern.pattern.replace(" ", "[ -]+") for _, pattern in _LEVEL_RULES
) + ")"
_SOURCE_ANNOTATION = re.compile(
    _SOURCE_LABEL + r"(?:\s*(?:[/,;\u2013\u2014-]|\b(?:and|or|to)\b)\s*"
    + _SOURCE_LABEL + r")*"
)
_PREFIX = re.compile(
    r"^(?:intern|entry level|new graduate|new grad|junior|jr\.?|mid level|mid|"
    r"intermediate|senior|sr\.?|staff|principal|lead|associate)\s+"
)
_TRAILING_LEVEL = re.compile(
    r"\s+(?:intern|internship|entry level|junior|senior|intermediate)$"
)
_ROLE_GRADE = re.compile(r"\s+(?:i{1,3}|iv|v|vi|[1-6])$")
_QUALIFIER_SEPARATOR = re.compile(r"\s*(?:,|\s-\s|[\u2013\u2014])\s*")
# A qualifier may name a team, domain or location, but not silently add another
# occupation. UX/UI is the only slash spelling accepted by this policy.
_MIXED = re.compile(r"/|&|\b(?:and|or)\b")
_QUALIFIER_ROLE = re.compile(
    r"\b(?:engineers?|developers?|scientists?|architects?|designers?|researchers?|"
    r"writers?|managers?|directors?|consultants?|recruit\w*|sales|marketing|"
    r"hr|human resources|finance|accountants?|assistants?|executives?|officers?|"
    r"technicians?|analysts?|administrators?|specialists?|interns?)\b"
)

_TECHNICAL_RULES = _compile_rules((
    ("software", r"(?:software|backend|back end|frontend|front end|full stack|fullstack|web|mobile|ios|android|application|applications) (?:engineer|developer|architect|engineering intern)"),
    ("data_ai", r"(?:data (?:engineer|scientist|analyst|architect)|data science intern|(?:machine learning|ai|artificial intelligence|ml) (?:engineer|researcher|scientist)|(?:analytics|business intelligence) (?:engineer|developer|analyst))"),
    ("infrastructure", r"(?:(?:devops|dev ops|site reliability|cloud|network|software platform|cloud infrastructure|software infrastructure|it systems|linux systems|windows systems) engineer|(?:cloud|network|cloud solutions|software systems|it systems) architect|(?:database|network|it systems|linux systems|windows systems) administrator|database engineer|sre)"),
    ("security", r"(?:cybersecurity|cyber security|information security|application security|cloud security|software security) (?:engineer|analyst|architect|researcher)"),
    ("hardware_embedded", r"(?:hardware|embedded|embedded software|firmware|fpga|hardware electrical|hardware electronics) (?:engineer|developer|architect)"),
    ("technical_it", r"(?:(?:it|information technology|technical|desktop) support (?:engineer|specialist|technician)|(?:it|information technology) (?:engineer|administrator|specialist)|help desk technician)"),
    ("quality_assurance", r"(?:software (?:qa|quality assurance|test) (?:engineer|analyst|tester)|(?:qa|quality assurance) automation engineer|automation qa engineer|software tester|test automation engineer|sdet)"),
    ("technical_management", r"(?:(?:software (?:engineering|development)|hardware engineering|embedded engineering|data engineering|machine learning|cloud infrastructure|information security|cybersecurity|it|information technology) (?:manager|director)|(?:manager|director|head|vp|vice president) of (?:software engineering|software development|hardware engineering|embedded engineering|data engineering|machine learning|cloud infrastructure|information security|cybersecurity|it|information technology)|chief (?:technology|information|information security) officer|cto|cio|ciso)"),
))
_ADJACENT_RULES = _compile_rules((
    ("product_management", r"(?:technical )?product manager"),
    ("design_research", r"(?:(?:ux|ui|ux ui|user experience|user interface|product|interaction) designer|(?:ux|user experience|product) researcher|(?:ux|ui|ux ui|product) design manager)"),
    ("technical_program_management", r"technical program manager"),
    ("technical_writing", r"technical writer"),
))
_NONTECHNICAL_RULES = _compile_rules((
    ("recruiting_hr", r"(?:(?:technical |software |engineering )?recruiter(?: for (?:software engineers|engineers))?|software engineer recruiter|(?:hr|human resources|talent acquisition) (?:manager|specialist|coordinator|director))"),
    ("sales_marketing", r"(?:(?:sales|marketing|product marketing|business development) (?:manager|director|representative|associate|specialist)|account executive|sales representative)"),
    ("finance_administration", r"(?:accountant|financial analyst|finance manager|payroll specialist|executive assistant(?: to (?:the )?(?:cto|ceo|cio|chief technology officer))?|chief financial officer|cfo)"),
))
_MANAGEMENT_TITLE = re.compile(
    r"(?:(?:engineering|software engineering|software development|data engineering|"
    r"it|information technology|infrastructure|security|sales|marketing|finance|hr|"
    r"human resources|design|ux design|product design) (?:manager|director)|"
    r"(?:manager|director)(?: of [a-z ]+)?|"
    r"chief (?:[a-z]+ )*officer|ceo|cto|cio|ciso|cfo|coo)"
)


def _normalize(value):
    return " ".join(value.casefold().replace("-", " ").split())


def _title_parts(title):
    parts = _QUALIFIER_SEPARATOR.split(title.casefold().strip())
    return [_normalize(part).replace("ux/ui", "ux ui").replace("ux / ui", "ux ui")
            .replace("ui/ux", "ux ui").replace("ui / ux", "ux ui") for part in parts]


def _without_levels(primary):
    while True:
        stripped = _PREFIX.sub("", primary, count=1)
        if stripped == primary:
            if primary.endswith(("engineering intern", "science intern")):
                return primary
            return _TRAILING_LEVEL.sub("", primary)
        primary = stripped


def _role_decision(parts):
    primary = _ROLE_GRADE.sub("", _without_levels(parts[0]))
    if any(_MIXED.search(part) for part in parts):
        return "unknown", "mixed_role_title", None
    if any(not part or _QUALIFIER_ROLE.search(part) for part in parts[1:]):
        return "unknown", "ambiguous_title_qualifier", None
    for category, rules in (("included", _TECHNICAL_RULES), ("included", _ADJACENT_RULES),
                            ("excluded", _NONTECHNICAL_RULES)):
        for name, pattern in rules:
            if pattern.fullmatch(primary):
                return category, "explicit_role_title", name
    return "unknown", "unrecognized_role_title", None


def _explicit_levels(text):
    return {level for level, pattern in _LEVEL_RULES if pattern.search(text)}


def _source_levels(value):
    annotation = " ".join((value or "").casefold().split()).rstrip(".")
    if annotation == "intermediate or equivalent experience":
        return {"mid"}
    if not _SOURCE_ANNOTATION.fullmatch(annotation):
        return set()
    return _explicit_levels(_normalize(annotation))


def _title_levels(parts):
    primary = parts[0]
    if _MIXED.search(primary):
        levels = set().union(*(_title_levels([part.strip()]) for part in _MIXED.split(primary)))
        for qualifier in parts[1:]:
            if any(pattern.fullmatch(qualifier) for _, pattern in _LEVEL_RULES):
                levels.update(_explicit_levels(qualifier))
        return levels
    levels = set()
    if any(pattern.fullmatch(primary) for _, pattern in _LEVEL_RULES):
        levels.update(_explicit_levels(primary))
    # Only prefix/suffix levels and actual management title forms count. Words
    # in team qualifiers (or "Executive Assistant") are not level evidence.
    remaining = primary
    while match := _PREFIX.match(remaining):
        levels.update(_explicit_levels(match.group()))
        remaining = remaining[match.end():]
    if match := _TRAILING_LEVEL.search(remaining):
        levels.update(_explicit_levels(match.group()))
        remaining = remaining[:match.start()]
    for qualifier in parts[1:]:
        if any(pattern.fullmatch(qualifier) for _, pattern in _LEVEL_RULES):
            levels.update(_explicit_levels(qualifier))
    if not levels and _MANAGEMENT_TITLE.fullmatch(remaining):
        # Leadership is a fallback label, not a ranking of an explicit prefix.
        # Product/program/account managers are job functions, not direct-report
        # evidence, and are deliberately absent from the leadership rule table.
        levels.update(_explicit_levels(remaining) & {"manager", "director", "executive"})
    return levels


def classify_role(title, source_seniority_text=None):
    """Return inclusion, explicit seniority and source-field evidence only.

    Inputs are validated bounded strings. Original text is never rewritten or
    returned as derived evidence; references point back to preserved source facts.
    """
    parts = _title_parts(title)
    technology, reason, rule = _role_decision(parts)
    technology_evidence = {
        "policy": ROLE_POLICY_VERSION, "reason": reason, "references": ["title"],
    }
    if rule is not None:
        technology_evidence["rule"] = rule

    title_levels = _title_levels(parts)
    source_levels = _source_levels(source_seniority_text)
    if source_levels and title_levels == {"manager"} and _MANAGEMENT_TITLE.fullmatch(parts[0]):
        # A manager function is only the fallback when no explicit level exists.
        # A source annotation of Manager remains explicit evidence in its own right.
        title_levels = set()
    levels = title_levels | source_levels
    references = ["title"]
    if source_seniority_text is not None:
        references.append("source_seniority_text")
    if len(levels) > 1:
        seniority, reason = "unknown", "conflicting_explicit_levels"
    elif levels:
        seniority, reason = next(iter(levels)), "explicit_level"
    else:
        seniority, reason = "unknown", "no_explicit_level"
    seniority_evidence = {
        "policy": SENIORITY_POLICY_VERSION, "reason": reason,
        "references": references,
    }
    if levels:
        seniority_evidence["levels"] = sorted(levels)
    return technology, seniority, {
        "technology": technology_evidence, "seniority": seniority_evidence,
    }
