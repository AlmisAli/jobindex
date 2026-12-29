from decimal import Decimal

from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class SourceScope(models.Model):
    class Kind(models.TextChoices):
        SYNTHETIC = "synthetic"
        LIVE = "live"

    id = models.BigAutoField(primary_key=True)
    scope_key = models.CharField(max_length=160, unique=True)
    kind = models.CharField(max_length=9, choices=Kind.choices, default=Kind.LIVE)
    provider = models.CharField(max_length=80)
    tenant = models.CharField(max_length=160)
    region = models.CharField(max_length=40, null=True, blank=True)
    enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=["synthetic", "live"]), name="scope_kind_valid"
            ),
        ]


class SourceAuthorization(models.Model):
    class Status(models.TextChoices):
        UNVERIFIED = "unverified"
        IN_REVIEW = "in_review"
        APPROVED = "approved"
        REJECTED = "rejected"
        SUSPENDED = "suspended"
        REVOKED = "revoked"

    id = models.BigAutoField(primary_key=True)
    scope = models.ForeignKey(
        SourceScope, on_delete=models.PROTECT, related_name="authorizations"
    )
    revision = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UNVERIFIED)
    reviewed_method = models.CharField(max_length=80, blank=True)
    resource_scope = models.JSONField(default=dict)
    permitted_actions = models.JSONField(default=list)
    permitted_fields = models.JSONField(default=list)
    attribution = models.JSONField(default=dict)
    retention = models.JSONField(default=dict)
    evidence_reference = models.TextField(blank=True)
    approver_role = models.CharField(max_length=120, null=True, blank=True)
    decision_at = models.DateTimeField(null=True, blank=True)
    valid_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["scope", "revision"], name="authorization_scope_revision_unique"),
            models.CheckConstraint(
                condition=Q(status__in=["unverified", "in_review", "approved", "rejected", "suspended", "revoked"]),
                name="authorization_status_valid",
            ),
        ]


class Job(models.Model):
    id = models.BigAutoField(primary_key=True)
    created_at = models.DateTimeField(default=timezone.now)
    created_scope = models.ForeignKey(
        SourceScope, null=True, blank=True, on_delete=models.PROTECT,
        related_name="created_jobs",
    )


class IngestionRun(models.Model):
    class Outcome(models.TextChoices):
        RUNNING = "running"
        SUCCEEDED = "succeeded"
        PARTIAL = "partial"
        FAILED = "failed"
        CANCELLED = "cancelled"

    class Coverage(models.TextChoices):
        COMPLETE = "complete"
        PARTIAL = "partial"
        UNKNOWN = "unknown"

    id = models.BigAutoField(primary_key=True)
    scope = models.ForeignKey(
        SourceScope, on_delete=models.PROTECT, related_name="ingestion_runs"
    )
    run_key = models.CharField(max_length=120)
    input_digest = models.CharField(max_length=64)
    observed_at = models.DateTimeField()
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=9, choices=Outcome.choices, default=Outcome.RUNNING)
    coverage = models.CharField(max_length=8, choices=Coverage.choices, default=Coverage.UNKNOWN)
    normalizer_version = models.CharField(max_length=40)
    policy_version = models.CharField(max_length=40)
    authorization = models.ForeignKey(
        SourceAuthorization, null=True, blank=True, on_delete=models.PROTECT,
        related_name="ingestion_runs",
    )
    total_count = models.PositiveIntegerField(default=0)
    next_index = models.PositiveIntegerField(default=0)
    accepted_count = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    changed_count = models.PositiveIntegerField(default=0)
    rejected_count = models.PositiveIntegerField(default=0)
    stale_count = models.PositiveIntegerField(default=0)
    error_codes = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["scope", "run_key"], name="run_scope_key_unique"),
            models.CheckConstraint(
                condition=Q(outcome__in=["running", "succeeded", "partial", "failed", "cancelled"]),
                name="run_outcome_valid",
            ),
            models.CheckConstraint(
                condition=Q(coverage__in=["complete", "partial", "unknown"]),
                name="run_coverage_valid",
            ),
        ]


class SourcePosting(models.Model):
    class ContentKind(models.TextChoices):
        FULL_DESCRIPTION = "full_description"
        SNIPPET = "snippet"

    class ApplicationLinkKind(models.TextChoices):
        EMPLOYER = "employer"
        AGGREGATOR = "aggregator"

    class GeographicEligibility(models.TextChoices):
        ELIGIBLE = "eligible"
        INELIGIBLE = "ineligible"
        UNKNOWN = "unknown"

    class TechnologyInclusion(models.TextChoices):
        INCLUDED = "included"
        EXCLUDED = "excluded"
        UNKNOWN = "unknown"

    class SourceState(models.TextChoices):
        OPEN = "open"
        CLOSED = "closed"
        UNKNOWN = "unknown"

    class ValidationState(models.TextChoices):
        VALID = "valid"
        INVALID = "invalid"

    id = models.BigAutoField(primary_key=True)
    scope = models.ForeignKey(SourceScope, on_delete=models.PROTECT, related_name="postings")
    external_id = models.CharField(max_length=200)
    job = models.ForeignKey(Job, on_delete=models.PROTECT, related_name="postings")
    employer_name = models.CharField(max_length=240)
    title = models.CharField(max_length=300)
    description_text = models.TextField()
    content_kind = models.CharField(max_length=16, choices=ContentKind.choices)
    application_url = models.URLField(max_length=2048)
    application_link_kind = models.CharField(max_length=10, choices=ApplicationLinkKind.choices)
    source_url = models.URLField(max_length=2048, null=True, blank=True)
    work_authorization_text = models.TextField(null=True, blank=True)
    sponsorship_text = models.TextField(null=True, blank=True)
    source_seniority_text = models.TextField(null=True, blank=True)
    source_published_at = models.DateTimeField(null=True, blank=True)
    source_updated_at = models.DateTimeField(null=True, blank=True)
    geography = models.JSONField(default=dict)
    geographic_eligibility = models.CharField(
        max_length=10, choices=GeographicEligibility.choices, default=GeographicEligibility.UNKNOWN
    )
    technology_inclusion = models.CharField(
        max_length=8, choices=TechnologyInclusion.choices, default=TechnologyInclusion.UNKNOWN
    )
    seniority = models.CharField(max_length=64, default="unknown")
    classification_evidence = models.JSONField(default=dict)
    policy_version = models.CharField(max_length=40)
    classified_at = models.DateTimeField()
    source_state = models.CharField(max_length=7, choices=SourceState.choices, default=SourceState.UNKNOWN)
    validation_state = models.CharField(max_length=7, choices=ValidationState.choices, default=ValidationState.VALID)
    first_observed_at = models.DateTimeField()
    last_observed_at = models.DateTimeField()
    last_content_changed_at = models.DateTimeField()
    content_revision = models.PositiveIntegerField(default=1)
    content_digest = models.CharField(max_length=64)
    latest_valid_run = models.ForeignKey(
        IngestionRun, on_delete=models.PROTECT, related_name="latest_valid_postings"
    )
    latest_applied_run = models.ForeignKey(
        IngestionRun, on_delete=models.PROTECT, related_name="latest_applied_postings"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["scope", "external_id"], name="posting_scope_external_unique"),
            models.CheckConstraint(condition=Q(content_revision__gte=1), name="posting_revision_positive"),
            models.CheckConstraint(
                condition=Q(first_observed_at__lte=F("last_observed_at")),
                name="posting_observation_ordered",
            ),
            models.CheckConstraint(
                condition=Q(content_kind__in=["full_description", "snippet"]),
                name="posting_content_kind_valid",
            ),
            models.CheckConstraint(
                condition=Q(application_link_kind__in=["employer", "aggregator"]),
                name="posting_application_kind_valid",
            ),
            models.CheckConstraint(
                condition=Q(geographic_eligibility__in=["eligible", "ineligible", "unknown"]),
                name="posting_geography_valid",
            ),
            models.CheckConstraint(
                condition=Q(technology_inclusion__in=["included", "excluded", "unknown"]),
                name="posting_technology_valid",
            ),
            models.CheckConstraint(
                condition=Q(source_state__in=["open", "closed", "unknown"]),
                name="posting_source_state_valid",
            ),
            models.CheckConstraint(
                condition=Q(validation_state__in=["valid", "invalid"]),
                name="posting_validation_state_valid",
            ),
        ]


class PostingLocation(models.Model):
    class WorkModel(models.TextChoices):
        ONSITE = "onsite"
        HYBRID = "hybrid"
        REMOTE = "remote"
        UNKNOWN = "unknown"

    id = models.BigAutoField(primary_key=True)
    posting = models.ForeignKey(SourcePosting, on_delete=models.CASCADE, related_name="locations")
    location_key = models.CharField(max_length=40)
    original_text = models.TextField()
    city = models.CharField(max_length=160, null=True, blank=True)
    region = models.CharField(max_length=160, null=True, blank=True)
    country_code = models.CharField(max_length=2, null=True, blank=True)
    work_model = models.CharField(max_length=7, choices=WorkModel.choices)
    evidence = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["posting", "location_key"], name="location_posting_key_unique"),
            models.UniqueConstraint(fields=["id", "posting"], name="location_id_posting_unique"),
            models.CheckConstraint(
                condition=Q(work_model__in=["onsite", "hybrid", "remote", "unknown"]),
                name="location_work_model_valid",
            ),
        ]


class PostingCompensation(models.Model):
    class ScopeKind(models.TextChoices):
        POSTING = "posting"
        LOCATION = "location"
        UNKNOWN = "unknown"

    class Period(models.TextChoices):
        HOUR = "hour"
        DAY = "day"
        WEEK = "week"
        MONTH = "month"
        YEAR = "year"

    class Basis(models.TextChoices):
        EXPLICIT = "explicit"
        PREDICTED = "predicted"

    id = models.BigAutoField(primary_key=True)
    posting = models.ForeignKey(SourcePosting, on_delete=models.CASCADE, related_name="compensation")
    location = models.ForeignKey(
        PostingLocation, null=True, blank=True, on_delete=models.CASCADE, related_name="compensation"
    )
    scope_kind = models.CharField(max_length=8, choices=ScopeKind.choices)
    scope_text = models.TextField(null=True, blank=True)
    lower_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    upper_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, null=True, blank=True)
    period = models.CharField(max_length=5, choices=Period.choices, null=True, blank=True)
    basis = models.CharField(max_length=9, choices=Basis.choices)
    evidence = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(scope_kind__in=["posting", "location", "unknown"]),
                name="compensation_scope_valid",
            ),
            models.CheckConstraint(
                condition=Q(period__isnull=True) | Q(period__in=["hour", "day", "week", "month", "year"]),
                name="compensation_period_valid",
            ),
            models.CheckConstraint(
                condition=Q(basis__in=["explicit", "predicted"]), name="compensation_basis_valid"
            ),
            models.CheckConstraint(
                condition=Q(lower_amount__isnull=False) | Q(upper_amount__isnull=False),
                name="compensation_amount_required",
            ),
            models.CheckConstraint(
                condition=Q(lower_amount__isnull=True)
                | (Q(lower_amount__gte=0) & Q(lower_amount__lte=Decimal("999999999999.99"))),
                name="compensation_lower_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(upper_amount__isnull=True)
                | (Q(upper_amount__gte=0) & Q(upper_amount__lte=Decimal("999999999999.99"))),
                name="compensation_upper_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(lower_amount__isnull=True) | Q(upper_amount__isnull=True)
                | Q(lower_amount__lte=F("upper_amount")),
                name="compensation_bounds_ordered",
            ),
            models.CheckConstraint(
                condition=(Q(scope_kind="location") & Q(location__isnull=False))
                | (Q(scope_kind__in=["posting", "unknown"]) & Q(location__isnull=True)),
                name="compensation_location_scope",
            ),
        ]


class SyntheticDemoPosting(models.Model):
    """Read model for the separately granted, synthetic-only security-barrier view."""

    posting_id = models.BigIntegerField(primary_key=True)
    title = models.CharField(max_length=300)
    employer_name = models.CharField(max_length=240)
    description_text = models.TextField()
    content_kind = models.CharField(max_length=16)
    seniority = models.CharField(max_length=16)
    source_seniority_text = models.TextField(null=True)
    work_authorization_text = models.TextField(null=True)
    sponsorship_text = models.TextField(null=True)
    source_published_at = models.DateTimeField(null=True)
    source_updated_at = models.DateTimeField(null=True)
    last_observed_at = models.DateTimeField()
    first_observed_at = models.DateTimeField()
    locations = models.JSONField()
    compensation = models.JSONField()

    class Meta:
        managed = False
        db_table = "postings_synthetic_demo"


class CatalogPosting(models.Model):
    """Per-operation, field-minimized live read model; never a writable posting."""

    posting_id = models.BigIntegerField(primary_key=True)
    job_id = models.BigIntegerField()
    title = models.CharField(max_length=300)
    employer_name = models.CharField(max_length=240)
    description_text = models.TextField(null=True)
    content_kind = models.CharField(max_length=16)
    seniority = models.CharField(max_length=64, null=True)
    source_seniority_text = models.TextField(null=True)
    work_authorization_text = models.TextField(null=True)
    sponsorship_text = models.TextField(null=True)
    source_published_at = models.DateTimeField(null=True)
    source_updated_at = models.DateTimeField(null=True)
    first_observed_at = models.DateTimeField()
    last_observed_at = models.DateTimeField()
    last_content_changed_at = models.DateTimeField()
    content_revision = models.PositiveIntegerField()
    application_url = models.URLField(max_length=2048)
    application_link_kind = models.CharField(max_length=10)
    source_url = models.URLField(max_length=2048, null=True)
    source_name = models.CharField(max_length=80)
    attribution_text = models.TextField(null=True)
    locations = models.JSONField()
    compensation = models.JSONField()
    index_allowed = models.BooleanField()

    class Meta:
        abstract = True
        managed = False


class PublicPosting(CatalogPosting):
    class Meta:
        managed = False
        db_table = "postings_public_display"


class ApiPosting(CatalogPosting):
    class Meta:
        managed = False
        db_table = "postings_public_api"


class NotificationPosting(CatalogPosting):
    class Meta:
        managed = False
        db_table = "postings_public_notify"
