"""Rehearse application-data recovery into a disposable local Postgres cluster."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import psycopg
from psycopg import sql

from .seed import ROOT, local_status


def postgres_tool(name):
    for candidate in (f"{name}-18", f"{name}-17", name):
        executable = shutil.which(candidate)
        if executable:
            return executable
    raise RuntimeError(f"PostgreSQL client tool is required: {name}")


def pg(name, *args, environment=None):
    return subprocess.run([postgres_tool(name), *map(str, args)], env=environment, check=True,
                          capture_output=True, text=True)


def table_signatures(connection):
    tables = connection.execute(
        "select tablename from pg_tables where schemaname = 'mf_orm' order by tablename",
    ).fetchall()
    signatures = {}
    for (table,) in tables:
        query = sql.SQL("select count(*), md5(coalesce(string_agg(item, '' order by item), '')) "
                        "from (select md5(to_jsonb(t)::text) as item from mf_orm.{} t) s").format(sql.Identifier(table))
        signatures[table] = connection.execute(query).fetchone()
    return signatures


def digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rehearse():
    status = local_status(ROOT)
    dsn = status["DB_URL"]
    address = urlsplit(dsn)
    if (address.hostname, address.port) != ("127.0.0.1", 55322):
        raise RuntimeError("Recovery rehearsal requires the local MF-ORM database")
    digest = None
    backup_recorded = False

    def record(kind, outcome, detail):
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "insert into mf_orm.recovery_history (kind, status, digest, detail) values (%s, %s, %s, %s)",
                (kind, outcome, digest, detail),
            )

    source_env = {**os.environ, "PGPASSWORD": address.password or "", "PGTZ": "UTC"}
    source_url = f"postgresql://{address.username}@{address.hostname}:{address.port}{address.path}"
    try:
        with TemporaryDirectory(prefix="mf-recovery-", dir="/tmp") as directory:
            base = Path(directory)
            archive = base / "application.dump"
            cluster = base / "pg"
            with psycopg.connect(dsn, options="-c timezone=UTC") as source:
                source.execute("set transaction isolation level repeatable read read only")
                snapshot = source.execute("select pg_export_snapshot()").fetchone()[0]
                reference_users = source.execute("select user_id from mf_orm.staff").fetchall()
                expected = table_signatures(source)
                pg("pg_dump", "--schema=mf_orm", "--no-owner", "--no-privileges",
                   "--format=custom", "--file", archive, "--snapshot", snapshot, source_url,
                   environment=source_env)
            digest = digest_file(archive)
            record("backup", "verified", "Local application-schema snapshot captured and hashed.")
            backup_recorded = True

            pg("initdb", "-D", cluster, "--username=postgres", "--auth=trust", "--no-locale", "--encoding=UTF8")
            # A private UNIX socket and no TCP listener keep this target isolated.
            pg("pg_ctl", "-D", cluster, "-l", base / "postgres.log", "-w",
               "-o", f"-k {base} -h ''", "start")
            try:
                with psycopg.connect(host=base, dbname="postgres", user="postgres", options="-c timezone=UTC") as target:
                    target.execute("create schema auth")
                    target.execute("create table auth.users (id uuid primary key)")
                    with target.cursor() as cursor:
                        cursor.executemany("insert into auth.users values (%s)", reference_users)
                pg("pg_restore", "--exit-on-error", "--no-owner", "--no-privileges",
                   "--host", base, "--username=postgres", "--dbname=postgres", archive)
                with psycopg.connect(host=base, dbname="postgres", user="postgres", options="-c timezone=UTC") as target:
                    if table_signatures(target) != expected:
                        raise RuntimeError("Restored row signatures differ from the exported snapshot")
                    totals = target.execute(
                        "select sum(l.debit),sum(l.credit) from mf_orm.voucher_lines l "
                        "join mf_orm.vouchers v on v.id = l.voucher_id where v.status = 'posted'",
                    ).fetchone()
                    if totals[0] != totals[1]:
                        raise RuntimeError("Restored ledger debits and credits differ")
            finally:
                pg("pg_ctl", "-D", cluster, "-w", "-m", "fast", "stop")
        record("restore_rehearsal", "verified",
               f"Restored and matched {len(expected)} application tables and reconciled posted ledger totals.")
        print(f"Application restore verified across {len(expected)} tables.")
    except Exception as error:
        record("restore_rehearsal" if backup_recorded else "backup", "failed", type(error).__name__)
        raise


if __name__ == "__main__":
    rehearse()
