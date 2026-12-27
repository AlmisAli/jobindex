#!/usr/bin/env python3
"""Explicit self-hosted operations; run with Python 3.12 on Linux/WSL.

No operation starts sources or notifications. `--help` and subcommand help are
safe offline. Requires Docker Compose v2; backup/restore additionally require age.
Use a trusted host, encrypted disk and a private, encrypted off-host backup store.
Never upload dumps, identities or environment files to this repository or CI.

First setup (environment file must be outside the repo, chmod 600):
  docker compose --env-file /secure/jobindex.env -f compose.production.yaml up -d db
  python dev/operations/jobindex_ops.py --env-file /secure/jobindex.env migrate --confirm migrate
  python dev/operations/jobindex_ops.py --env-file /secure/jobindex.env roles --confirm roles
  docker compose --env-file /secure/jobindex.env -f compose.production.yaml up -d web caddy

Compose production bootstrap intentionally uses database jobindex_dev; changing
JOBINDEX_DB_NAME does not retarget it. Use separate explicit restore targets.
Set JOBINDEX_DOMAIN to a bare hostname and include it in JOBINDEX_ALLOWED_HOSTS.
The fixed private proxy subnet 172.30.40.0/29 must not conflict with host routes;
changing it requires matching Caddy/web addresses and trusted-proxy CIDRs.
Generate separate JOBINDEX_MIGRATION_SECRET_KEY, JOBINDEX_OPS_SECRET_KEY and
JOBINDEX_WORKER_SECRET_KEY; these map to Django's required key without exposing
the web session/account-token signing key to source or management processes.
Clear conflicting JOBINDEX_* shell variables before using an environment file:
Compose intentionally gives the invoking shell precedence over --env-file.
The Docker daemon and its administrators are trusted: they can inspect service
environment secrets and access volumes. Do not publish compose config output.

Product SQL creates missing roles but NEVER rotates retained-volume passwords.
Review all SQL before applying it. An existing local database may need the
original 001/002 role setup separately; do not overwrite it or delete its volume.
Public launch additionally requires DNS, firewall/TLS, protected secrets and
volumes, production HTTPS settings, current source-specific approval, and verified
sender/domain/provider configuration. Real email delivery remains a pre-launch
operator check; do not enable the notifications profile until authorized.

Local capture: JOBINDEX_ENV=local, JOBINDEX_DOMAIN=localhost, HTTPS site URL,
JOBINDEX_EMAIL_PROVIDER=smtp, JOBINDEX_SMTP_HOST=mailpit, sender configured;
explicitly start --profile local-mail --profile notifications. Trust local Caddy
CA only on the development machine. Mailpit UI binds only to loopback port 8025.

Source: explicitly provision/configure/approve an exact source with ops commands,
then the protected 005-source-worker-role.sql script, before `--profile source`.
Never treat a source priority or candidate as permission. Worker has no mail or
account secrets. `ops help` lists real management commands.

Backup output directory must already exist, be owned by you, and chmod 700.
Encrypted backups must have access controls and retention configured separately;
keep age identities offline/separate from backups. Restore creates ONLY a new
network-isolated PostgreSQL container and new labeled volume, with no host ports,
no application containers, no production grants and no automatic ingestion/email.
Inspect via `docker exec -it <target> psql -U postgres -d <database>`; cleanup
requires the exact labeled target name. Restore is never a production cutover.
"""

import argparse
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
POSTGRES = "postgres:18.7-bookworm@sha256:d010eedf02d9fddccef1645e12d6ea4154b2b412606e130bc2149740613fcbc0"
LABEL = "io.jobindex.isolated-restore"


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def protected(path, *, directory=False):
    path = Path(path).expanduser().absolute()
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode):
        raise ValueError("Protected paths must not be symlinks")
    path = path.resolve(strict=True)
    if directory != stat.S_ISDIR(info.st_mode):
        raise ValueError("Expected a protected directory" if directory else "Expected a protected regular file")
    if not directory and not stat.S_ISREG(info.st_mode):
        raise ValueError("Expected a regular file")
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError("Protected path must be owned by this user and inaccessible to group/others")
    if path == ROOT or ROOT in path.parents:
        raise ValueError("Protected material must be outside the repository")
    return path


def compose(args):
    if not args.env_file:
        raise ValueError("This operation requires --env-file with a protected external file")
    env_file = protected(args.env_file)
    return ["docker", "compose", "--env-file", str(env_file), "-f", str(ROOT / "compose.production.yaml")]


def confirm(args):
    if args.confirm != args.operation:
        raise ValueError("Use --confirm " + args.operation + " after reviewing this operation")


def database(value):
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", value):
        raise argparse.ArgumentTypeError("Use an explicit simple lowercase PostgreSQL database name")
    return value


def target(value):
    if not re.fullmatch(r"jobindex-restore-[a-z0-9][a-z0-9-]{0,38}", value):
        raise argparse.ArgumentTypeError("Target must be jobindex-restore-<unique lowercase name>")
    return value


def pipeline(producer, consumer, *, destination=None):
    first = subprocess.Popen(producer, stdout=subprocess.PIPE)
    try:
        second = subprocess.Popen(consumer, stdin=first.stdout, stdout=destination)
        first.stdout.close()
        consumer_code = second.wait()
        producer_code = first.wait()
        if producer_code or consumer_code:
            raise RuntimeError("Pipeline failed; incomplete output must not be used")
    finally:
        if first.poll() is None:
            first.kill()
            first.wait()


def backup(args):
    directory = protected(args.directory, directory=True)
    recipients = protected(args.recipients)
    destination = directory / (args.database + "-" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + secrets.token_hex(4) + ".dump.age")
    command = compose(args) + ["exec", "-T", "db", "sh", "-eu", "-c",
        'test "$POSTGRES_DB" = "$1"; test -n "$JOBINDEX_BACKUP_PASSWORD"; '
        'export PGPASSWORD="$JOBINDEX_BACKUP_PASSWORD"; '
        'exec pg_dump -h 127.0.0.1 -U jobindex_backup --format=custom --no-owner --no-acl --enable-row-security --dbname="$1"',
        "jobindex-backup", args.database]
    try:
        with destination.open("xb") as output:
            pipeline(command, ["age", "--encrypt", "--recipients-file", str(recipients)], destination=output)
            output.flush()
            os.fsync(output.fileno())
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    print(destination)


def restore(args):
    backup_file = protected(args.backup)
    identity = protected(args.identity)
    # Existence checks prevent docker run from reusing someone else's target.
    for kind, name in [("container", args.target), ("volume", args.target + "-data")]:
        result = subprocess.run(["docker", kind, "inspect", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if result.returncode == 0:
            raise ValueError("Restore target already exists; choose a new unique target")
    run(["docker", "volume", "create", "--label", LABEL + "=true", args.target + "-data"])
    try:
        with tempfile.TemporaryDirectory(prefix="jobindex-restore-") as temp:
            env_file = Path(temp) / "postgres.env"
            env_file.write_text("POSTGRES_PASSWORD=" + secrets.token_urlsafe(48) + "\nPOSTGRES_DB=" + args.database + "\n", encoding="utf-8")
            env_file.chmod(0o600)
            run(["docker", "run", "--detach", "--name", args.target, "--label", LABEL + "=true", "--network", "none",
                 "--memory", "1g", "--cpus", "2", "--pids-limit", "256", "--security-opt", "no-new-privileges:true",
                 "--env-file", str(env_file), "--mount", "type=volume,source=" + args.target + "-data,target=/var/lib/postgresql", POSTGRES])
        for _ in range(60):
            result = subprocess.run(["docker", "exec", args.target, "pg_isready", "-U", "postgres", "-d", args.database], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if result.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Isolated PostgreSQL did not become ready")
        pipeline(["age", "--decrypt", "--identity", str(identity), str(backup_file)],
                 ["docker", "exec", "-i", args.target, "pg_restore", "-U", "postgres", "--dbname", args.database,
                  "--exit-on-error", "--single-transaction", "--no-owner", "--no-privileges"])
        print("Restore complete in isolated target " + args.target + "; no app/source/notifier started. Review before any separately authorized cutover.")
    except BaseException:
        print("Restore failed. Isolated resources retained for diagnosis; use cleanup --target " + args.target + " --confirm cleanup", file=sys.stderr)
        raise


def cleanup(args):
    # Check every existing target label before removing any resource. A failed
    # docker run may have created only the isolated volume.
    existing = run(["docker", "container", "ls", "--all", "--filter",
                    "name=^/" + args.target + "$", "--format", "{{.Names}}"],
                   capture_output=True, text=True).stdout.strip()
    resources = [("volume", args.target + "-data")]
    if existing:
        if existing != args.target:
            raise ValueError("Unexpected container match; refusing cleanup")
        resources.insert(0, ("container", args.target))
    for kind, name in resources:
        template = '{{index .Config.Labels "' + LABEL + '"}}' if kind == "container" else '{{index .Labels "' + LABEL + '"}}'
        result = run(["docker", kind, "inspect", "--format", template, name], capture_output=True, text=True)
        if result.stdout.strip() != "true":
            raise ValueError("Refusing cleanup: target does not have the isolated-restore label")
    if existing:
        run(["docker", "container", "rm", "--force", args.target])
    run(["docker", "volume", "rm", args.target + "-data"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env-file", help="External chmod-600 Compose environment file; required for protected production operations")
    subs = parser.add_subparsers(dest="operation", required=True)
    for operation in ("migrate", "roles"):
        sub = subs.add_parser(operation, help="Explicit one-shot " + operation + "; never starts web/source/notifier")
        sub.add_argument("--confirm", required=True)
    sub = subs.add_parser("backup", help="Encrypt one explicitly named database using the dedicated backup login")
    sub.add_argument("--database", required=True, type=database)
    sub.add_argument("--directory", required=True)
    sub.add_argument("--recipients", required=True, help="Protected age recipients file; not a private identity")
    sub.add_argument("--confirm", required=True)
    sub = subs.add_parser("restore", help="Decrypt into a NEW isolated target; no production connection or runtime grants")
    sub.add_argument("--database", required=True, type=database)
    sub.add_argument("--target", required=True, type=target)
    sub.add_argument("--backup", required=True)
    sub.add_argument("--identity", required=True, help="Protected age private identity, held separately from backup storage")
    sub.add_argument("--confirm", required=True)
    sub = subs.add_parser("cleanup", help="Remove only the exact labeled isolated restore container and its volume")
    sub.add_argument("--target", required=True, type=target)
    sub.add_argument("--confirm", required=True)
    args = parser.parse_args()
    if os.name != "posix":
        parser.error("Run protected operations on Linux/WSL so ownership and POSIX file permissions can be enforced")
    os.umask(0o077)
    confirm(args)
    if args.operation == "migrate":
        run(compose(args) + ["run", "--rm", "--no-deps", "migrate"])
    elif args.operation == "roles":
        run(compose(args) + ["exec", "-T", "db", "sh", "-eu", "-c",
            'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -h 127.0.0.1 -U postgres -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -f /opt/jobindex/004-product-roles.sql'])
    else:
        {"backup": backup, "restore": restore, "cleanup": cleanup}[args.operation](args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print("Operation failed: " + str(error), file=sys.stderr)
        sys.exit(1)
