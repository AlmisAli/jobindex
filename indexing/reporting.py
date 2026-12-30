"""Private aggregate metrics derived only from currently publication-permitted facts."""
import hashlib
import json
from postings.models import SourcePosting
from postings.publication import CORE_FIELDS, evaluate_publication


def run_metrics(run):
    attribution = run.authorization.attribution
    base_fields = (CORE_FIELDS | {'source_url'}
        if isinstance(attribution, dict) and attribution.get('mode') == 'source_link'
        else CORE_FIELDS)
    indexed, duplicate_keys, employer_keys = [], [], set()
    # A cycle describes its bounded observations, not a market-wide catalog count.
    rows = SourcePosting.objects.filter(scope_id=run.scope_id, latest_valid_run=run).prefetch_related('locations')
    for posting in rows:
        if posting.geographic_eligibility != 'eligible':
            continue
        if not all(evaluate_publication(posting.pk, operation=operation, fields=base_fields).eligible
                   for operation in ('display', 'index')):
            continue
        indexed.append(hashlib.sha256(str(posting.job_id).encode('ascii')).hexdigest())
        employer_keys.add(hashlib.sha256(posting.employer_name.casefold().strip().encode('utf-8')).hexdigest())
        # Locations require their own permission; no description/private evidence enters comparison.
        fields = base_fields | {'locations'}
        if not all(evaluate_publication(posting.pk, operation=operation, fields=fields).eligible
                   for operation in ('display', 'index')):
            continue
        locations = sorted(posting.locations.values_list('original_text', 'city', 'region', 'country_code', 'work_model'), key=repr)
        signature = [posting.application_url, posting.employer_name, posting.title, locations]
        duplicate_keys.append(hashlib.sha256(json.dumps(signature, sort_keys=True).encode('utf-8')).hexdigest())
    return {'status': 'completed', 'attempted': True, 'run_id': run.pk, 'outcome': run.outcome,
        'collected': run.total_count, 'accepted': run.accepted_count, 'rejected': run.rejected_count,
        'created': run.created_count, 'changed': run.changed_count, 'stale': run.stale_count,
        'indexed_job_keys': indexed, 'duplicate_keys': duplicate_keys, 'employer_keys': sorted(employer_keys)}
