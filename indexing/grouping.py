"""Private, source-preserving exact grouping; never rewrites source identity or facts."""
from django.db import connection, transaction
from postings.models import SourcePosting, SourceScope, Job
from .models import GroupingAudit
from .security import require_ops, deny

GROUP_FIELDS = ('id', 'scope', 'scope__kind', 'job', 'application_url',
                'employer_name', 'title', 'validation_state')


def signature(posting):
    locations = tuple(sorted(posting.locations.values_list('original_text','city','region','country_code','work_model'), key=repr))
    return posting.application_url, posting.employer_name, posting.title, locations


def group(posting_ids, *, reason, unmerge=False):
    actor = require_ops()
    if (not isinstance(reason,str) or not 1 <= len(reason.strip()) <= 4000
            or not isinstance(posting_ids,list) or not 1 <= len(posting_ids) <= 100
            or any(type(pk) is not int or pk <= 0 for pk in posting_ids) or len(set(posting_ids)) != len(posting_ids)):
        deny('grouping_request')
    with transaction.atomic():
        # Serialize operator regrouping so the contributor set cannot change
        # while discovering every scope that must precede posting/Job locks.
        # Two-key advisory locks are disjoint from the bigint source locks.
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s, %s)', [731924, 1])
        selected = list(SourcePosting.objects.filter(pk__in=posting_ids).values_list('id', 'scope_id', 'job_id'))
        if len(selected) != len(posting_ids):
            deny('grouping_live_only')
        participants = selected if unmerge else list(SourcePosting.objects.filter(
            job_id__in={row[2] for row in selected}).values_list('id', 'scope_id', 'job_id')[:101])
        if len(participants) > 100:
            deny('grouping_incompatible_existing_group')
        scope_ids = sorted({row[1] for row in participants})
        with connection.cursor() as cursor:
            for scope_id in scope_ids:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [scope_id])
        list(SourceScope.objects.filter(pk__in=scope_ids).order_by('pk').select_for_update(no_key=True))
        rows = list(SourcePosting.objects.only(*GROUP_FIELDS).select_for_update(of=('self',)).select_related('scope').filter(pk__in=posting_ids).order_by('pk'))
        if len(rows) != len(posting_ids) or any(row.scope.kind != 'live' for row in rows):
            deny('grouping_live_only')
        previous = {str(row.pk):row.job_id for row in rows}
        if unmerge:
            for row in rows:
                row.job = Job.objects.create(created_scope=row.scope)
                row.save(update_fields=['job'])
            target = None
        else:
            if len(rows)<2 or any(row.validation_state != 'valid' for row in rows):
                deny('grouping_valid_pair_required')
            key = signature(rows[0])
            if not key[-1] or any(signature(row) != key for row in rows[1:]):
                deny('grouping_exact_facts_required')
            # Include every existing group contributor before deciding compatibility.
            contributors = list(SourcePosting.objects.only(*GROUP_FIELDS).select_for_update(of=('self',)).select_related('scope').filter(job_id__in=set(previous.values())).order_by('pk')[:101])
            if (len(contributors) != len(participants)
                    or any(row.scope_id not in scope_ids or row.scope.kind != 'live'
                           or row.validation_state != 'valid' or signature(row) != key for row in contributors)):
                deny('grouping_incompatible_existing_group')
            rows = contributors
            previous = {str(row.pk):row.job_id for row in rows}
            target = Job.objects.get(pk=min(previous.values()))
            for row in rows:
                if row.job_id != target.pk:
                    row.job = target
                    row.save(update_fields=['job'])
        return GroupingAudit.objects.create(operation='unmerge' if unmerge else 'exact_merge',
            posting_ids=[row.pk for row in rows],previous_jobs=previous,target_job=target,reason=reason,actor=actor)
