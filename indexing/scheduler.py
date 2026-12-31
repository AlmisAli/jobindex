"""Credential-isolated source orchestration; no Django/database identity in this process."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_ENV = frozenset({'PATH', 'SYSTEMROOT', 'SYSTEMDRIVE', 'WINDIR', 'TEMP', 'TMP', 'HOME', 'LANG', 'LC_ALL'})
WORKER_ENV = frozenset({'JOBINDEX_ENV', 'JOBINDEX_DB_HOST', 'JOBINDEX_DB_PORT', 'JOBINDEX_DB_NAME',
    'JOBINDEX_WORKER_USER', 'JOBINDEX_WORKER_PASSWORD', 'DJANGO_SECRET_KEY', 'JOBINDEX_WORKER_SECRET_KEY',
    'JOBINDEX_ALLOWED_HOSTS', 'JOBINDEX_SITE_URL'})


def protected_json(filename):
    path = Path(filename).absolute()
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or path.is_symlink():
        raise ValueError('protected_regular_file_required')
    path = path.resolve(strict=True)
    if path == ROOT or ROOT in path.parents:
        raise ValueError('credentials_must_be_outside_repository')
    if os.name != 'nt' and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077):
        raise ValueError('private_file_permissions_required')
    if info.st_size > 262144:
        raise ValueError('configuration_size')
    return json.loads(path.read_text(encoding='utf-8'))


def child_environment(values):
    if not isinstance(values, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in values.items()):
        raise ValueError('worker_environment_schema')
    allowed = WORKER_ENV | {k for k in values if re.fullmatch(r'JOBINDEX_SOURCE_[A-Z0-9_]+', k)}
    if set(values) - allowed or len([k for k in values if k.startswith('JOBINDEX_SOURCE_')]) > 1:
        raise ValueError('unrelated_worker_credentials')
    if any(not values.get(k) for k in ('JOBINDEX_WORKER_USER', 'JOBINDEX_WORKER_PASSWORD', 'DJANGO_SECRET_KEY')):
        raise ValueError('worker_credentials_required')
    if not re.fullmatch(r'jobindex_source_[1-9][0-9]*', values['JOBINDEX_WORKER_USER']):
        raise ValueError('source_specific_login_required')
    env = {k: v for k, v in os.environ.items() if k.upper() in SYSTEM_ENV}
    env.update(values)
    env['DJANGO_SETTINGS_MODULE'] = 'jobindex.settings_worker'
    env['PYTHONNOUSERSITE'] = '1'
    return env


def load_manifest(filename):
    manifest = protected_json(filename)
    if not isinstance(manifest, dict) or set(manifest) != {'version', 'sources'} or manifest['version'] != 1:
        raise ValueError('scheduler_manifest_schema')
    sources = manifest['sources']
    if not isinstance(sources, list) or len(sources) > 100:
        raise ValueError('scheduler_source_bound')
    scopes, roles = set(), set()
    prepared = []
    for source in sources:
        if (not isinstance(source, dict) or set(source) - {'scope_key', 'environment_file', 'local_file'}
                or not all(isinstance(source.get(k), str) and source[k] for k in ('scope_key', 'environment_file'))
                or len(source['scope_key']) > 160 or source['scope_key'] in scopes
                or ('local_file' in source and not isinstance(source['local_file'], str))):
            raise ValueError('scheduler_source_schema')
        if not Path(source['environment_file']).is_absolute():
            raise ValueError('absolute_environment_path_required')
        env = child_environment(protected_json(source['environment_file']))
        if env['JOBINDEX_WORKER_USER'] in roles:
            raise ValueError('shared_worker_identity_forbidden')
        scopes.add(source['scope_key'])
        roles.add(env['JOBINDEX_WORKER_USER'])
        prepared.append((source, env))
    return prepared


def attempt(prepared):
    source, env = prepared
    command = [sys.executable, str(ROOT / 'manage.py'), 'run_source_worker', '--once', '--json',
               '--scope-key', source['scope_key'], '--settings=jobindex.settings_worker']
    if source.get('local_file'):
        command += ['--local-file', source['local_file']]
    try:
        # TemporaryFile is private and auto-unlinked; stderr never enters memory/logs.
        with tempfile.TemporaryFile() as output:
            result = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                stdout=output, stderr=subprocess.DEVNULL, timeout=180, check=False)
            output.seek(0)
            payload = output.read(262145)
        if len(payload) > 262144:
            raise ValueError('worker_report_size')
        report = json.loads(payload)
        if not isinstance(report, dict) or report.get('status') not in ('completed', 'not_due', 'permission_skipped', 'failed'):
            raise ValueError('worker_report_schema')
        if result.returncode and report['status'] != 'failed':
            raise ValueError('worker_exit_status')
        return {'scope_key': source['scope_key'], **report}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        # Child stderr, URLs, exception text and environment are deliberately excluded.
        return {'scope_key': source['scope_key'], 'status': 'failed', 'reason': 'worker_process_failed', 'attempted': None}


def cycle(prepared, registry, *, concurrency=4):
    started = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    candidates = registry.get('employers', [])
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        results = list(executor.map(attempt, prepared))
    completed = [r for r in results if r['status'] == 'completed']
    indexed = {key for r in completed for key in r.get('indexed_job_keys', [])}
    employers = {key for r in completed for key in r.get('employer_keys', [])}
    signatures = {}
    within, across = 0, 0
    for result in completed:
        seen = set()
        for key in result.get('duplicate_keys', []):
            if key in seen:
                within += 1
            elif key in signatures and signatures[key] != result['scope_key']:
                across += 1
            seen.add(key)
            signatures.setdefault(key, result['scope_key'])
    skipped_candidates = sum(1 for row in candidates if row.get('permission_state') != 'APPROVED')
    return {'version': 1, 'started_at': started_at,
        'registry_candidates': len(candidates), 'configured_sources': len(prepared),
        'sources_attempted': sum(r.get('attempted') is True for r in results),
        'attempts_unknown': sum(r.get('attempted') is None for r in results),
        'sources_integrated': sum(r['status'] in ('completed', 'not_due') for r in results),
        'employers_observed': len(employers),
        'postings_collected': sum(r.get('collected', 0) for r in completed),
        'postings_accepted': sum(r.get('accepted', 0) for r in completed),
        'postings_rejected': sum(r.get('rejected', 0) for r in completed),
        'postings_metrics_scope': 'completed_source_observations_only',
        'postings_metrics_incomplete': any(r['status'] == 'failed' and r.get('attempted') is not False for r in results),
        'postings_expired': sum(r.get('expired', 0) for r in results),
        'postings_snapshot_closed': sum(r.get('snapshot_closed', 0) for r in completed),
        'unique_canadian_indexed': len(indexed),
        'duplicates': {'within_source_candidates': within, 'across_source_candidates': across,
            'grouped': 0, 'removed': 0, 'policy': 'operator_review_required'},
        'skipped_permissions': {'registry_candidates': skipped_candidates,
            'configured_sources': sum(r['status'] == 'permission_skipped' for r in results)},
        'failed': [{'scope_key': r['scope_key'], 'reason': r.get('reason', 'source_attempt_failed')}
            for r in results if r['status'] == 'failed'],
        'duration_seconds': round(time.monotonic() - started, 3),
        'sources': [{k: v for k, v in r.items() if k not in ('indexed_job_keys', 'duplicate_keys', 'employer_keys')} for r in results]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--registry', default=str(ROOT / 'indexing/data/employer_candidates.json'))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--once', action='store_true')
    mode.add_argument('--loop', action='store_true')
    parser.add_argument('--poll-seconds', type=int, default=30)
    parser.add_argument('--concurrency', type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 16 or not 5 <= args.poll_seconds <= 300:
        parser.error('Scheduler concurrency/poll bounds exceeded.')
    while True:
        try:
            prepared = load_manifest(args.manifest)
            registry = json.loads(Path(args.registry).read_text(encoding='utf-8'))
            if not isinstance(registry, dict) or not isinstance(registry.get('employers'), list):
                raise ValueError('registry_schema')
            print(json.dumps(cycle(prepared, registry, concurrency=args.concurrency), sort_keys=True), flush=True)
        except (OSError, ValueError):
            print(json.dumps({'version': 1, 'status': 'refused', 'reason': 'scheduler_configuration_invalid'}), flush=True)
            return 1
        if args.once:
            return 0
        time.sleep(args.poll_seconds)


if __name__ == '__main__':
    sys.exit(main())
