from django import template
from postings.catalog import SENIORITY_CHOICES, WORK_MODEL_CHOICES

register = template.Library()
_LABELS = dict(SENIORITY_CHOICES + WORK_MODEL_CHOICES)


@register.filter
def job_label(value):
    return _LABELS.get(value) or str(value).replace('_', ' ').capitalize()
