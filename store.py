# -*- coding: utf-8 -*-
"""Record storage: Postgres when it is configured, local CSV otherwise.

One table holds everything, so the schema never has to change when a new kind of record appears:

    records(id, username, kind, payload jsonb, created_at)

``kind`` is ``results`` (experiment rows), ``recipe`` (a saved weighing list) or ``feedback``.
``payload`` is one JSON object per row, which keeps the uploaded CSV columns exactly as they were.

The connection string comes from ``DESLAB_DATABASE_URL`` or ``[database] url`` in
``.streamlit/secrets.toml``. With neither, every function here stays out of the way and the app keeps
using the CSV files in ``user_data/``.
"""
from __future__ import annotations

import contextlib
import json
import math
import os
import time
from typing import Any, Iterable

import pandas as pd

URL_ENV = "DESLAB_DATABASE_URL"
SCHEMA = """
create table if not exists records (
    id bigserial primary key,
    username text not null,
    kind text not null,
    payload jsonb not null,
    created_at timestamptz not null default now()
);
create index if not exists records_lookup on records (username, kind, id);
create table if not exists accounts (
    username text primary key,
    salt text not null,
    hash text not null,
    iterations integer not null,
    created timestamptz not null default now(),
    last_login timestamptz
);
alter table accounts add column if not exists failed_attempts integer not null default 0;
alter table accounts add column if not exists locked_until timestamptz;
alter table accounts add column if not exists is_admin boolean not null default false;
alter table accounts add column if not exists role text not null default 'intern';
alter table accounts add column if not exists supervisor text;
alter table accounts add column if not exists expires_at timestamptz;
create table if not exists reset_tokens (
    token_hash text primary key,
    username text not null,
    created timestamptz not null default now(),
    expires timestamptz not null,
    used boolean not null default false
);
create index if not exists reset_tokens_user on reset_tokens (username);
create table if not exists images (
    id bigserial primary key,
    owner text not null,
    project text,
    sample_id text,
    category text,
    note text,
    filename text,
    mime text,
    bytes bytea not null,
    created_at timestamptz not null default now()
);
create index if not exists images_owner on images (owner, sample_id);
create table if not exists sessions (
    token_hash text primary key,
    username text not null,
    created timestamptz not null default now(),
    expires timestamptz not null
);
create table if not exists papers (
    id serial primary key,
    owner text not null,
    doi text,
    title text,
    year int,
    payload jsonb not null,
    created timestamptz not null default now()
);
create table if not exists projects (
    owner text not null,
    name text not null,
    status text not null default 'In progress',
    created timestamptz not null default now(),
    primary key (owner, name)
);
alter table projects add column if not exists status text not null default 'In progress';
alter table projects add column if not exists formulation text;
alter table projects add column if not exists variables text;
alter table projects add column if not exists pinned_at timestamptz;
alter table projects add column if not exists result_variable text;
"""


def database_url() -> str | None:
    """The Postgres URL, or None when the app should stay on local CSV files."""
    if os.environ.get("DESLAB_STORAGE", "").strip().lower() == "file":
        return None  # explicit override: keep using local CSV files
    url = os.environ.get(URL_ENV)
    if url:
        return url.strip()
    try:
        import streamlit as st

        for section in ("database", "supabase", "postgres"):
            try:
                block = st.secrets[section]
            except Exception:
                continue
            if not block:
                continue
            value = block.get("url") or block.get("DATABASE_URL") or block.get("connection_string")
            if value:
                return str(value).strip()
    except Exception:
        pass
    return None


def enabled() -> bool:
    return bool(database_url())


def _clean(value: Any) -> Any:
    """Make a value JSON-safe: NaN/inf become null, numpy scalars become plain Python."""
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if hasattr(value, "item") and callable(value.item):  # numpy scalar
        try:
            value = value.item()
        except Exception:
            return str(value)
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return value
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    return str(value)


def clean_row(row: dict) -> dict:
    return {str(key): _clean(value) for key, value in row.items()}


def _rows(frame: pd.DataFrame) -> list[dict]:
    # NaN -> None first, otherwise json cannot represent the payload
    return [clean_row(record) for record in frame.astype(object).where(pd.notna(frame), None).to_dict("records")]


_POOL = None
_POOL_URL = None
_DOWN_UNTIL = 0.0


def is_down() -> bool:
    """True while a recent connection failure is still inside its cool-down window."""
    return _DOWN_UNTIL > time.time()


def _mark_down(seconds: int = 30) -> None:
    global _DOWN_UNTIL
    _DOWN_UNTIL = time.time() + seconds


def clear_down() -> None:
    global _DOWN_UNTIL
    _DOWN_UNTIL = 0.0


def close_pool() -> None:
    """Drop the shared pool (used by tests and when the URL changes)."""
    global _POOL, _POOL_URL
    if _POOL is not None:
        try:
            _POOL.close()
        except Exception:
            pass
    _POOL, _POOL_URL = None, None


def _pool(url: str):
    """One process-wide pool: opening a connection costs ~2.5 s, a query ~0.2 s, so reusing wins."""
    global _POOL, _POOL_URL
    if _POOL is not None and _POOL_URL == url:
        return _POOL
    from psycopg_pool import ConnectionPool

    # autocommit: every statement is its own transaction, so a read costs one round trip instead of
    # a BEGIN/COMMIT pair on top of it (that was ~250 ms per query on a remote database)
    # short timeouts: a dead database must fail in seconds, not stall every click for ~13 s
    try:
        pool = ConnectionPool(conninfo=url, min_size=1, max_size=4, timeout=3,
                              kwargs={"connect_timeout": 5, "autocommit": True}, open=True)
        with pool.connection() as conn:  # make sure the schema exists, once per process
            conn.execute(SCHEMA)
            conn.commit()
    except Exception:
        _mark_down(30)
        raise
    clear_down()
    _POOL, _POOL_URL = pool, url
    return pool


class _SingleConnection:
    """Fallback when psycopg_pool is unavailable: open, use, close - slower but never broken."""

    def __init__(self, url: str):
        self.url = url

    @contextlib.contextmanager
    def connection(self):
        import psycopg

        conn = psycopg.connect(self.url, connect_timeout=5, autocommit=True)
        try:
            conn.execute(SCHEMA)
            yield conn
        finally:
            conn.close()


def _connect():
    """A connection borrowed from the pool; the caller's ``with`` returns it."""
    url = database_url()
    if not url:
        raise RuntimeError("no database is configured for this deployment")
    if is_down():
        # do not pay the timeout again for 30 s; callers fall back or show the message
        raise RuntimeError("database is unreachable (cool-down)")
    try:
        return _pool(url).connection()
    except ImportError:  # the pool package is missing (older deployment, trimmed environment)
        return _SingleConnection(url).connection()


def ping() -> str:
    """Round-trip check used by the setup screen."""
    with _connect() as conn:
        row = conn.execute("select count(*), now() from records").fetchone()
    return f"connected · {row[0]} rows · server time {row[1]:%Y-%m-%d %H:%M}"


def append(username: str, kind: str, frame: pd.DataFrame) -> int:
    rows = _rows(frame)
    if not rows:
        return 0
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                "insert into records (username, kind, payload) values (%s, %s, %s::jsonb)",
                [(username, kind, json.dumps(row, ensure_ascii=False)) for row in rows],
            )
        conn.commit()
    return len(rows)


def append_row(username: str, kind: str, row: dict) -> None:
    with _connect() as conn:
        conn.execute(
            "insert into records (username, kind, payload) values (%s, %s, %s::jsonb)",
            (username, kind, json.dumps(clean_row(row), ensure_ascii=False)),
        )
        conn.commit()


def replace(username: str, kind: str, frame: pd.DataFrame) -> int:
    with _connect() as conn:
        conn.execute("delete from records where username = %s and kind = %s", (username, kind))
        conn.commit()
        return append(username, kind, frame)


def _has_runs(conn) -> bool:
    try:
        row = conn.execute("select to_regclass('public.runs') is not null").fetchone()
        return bool(row and row[0])
    except Exception:
        return False


def load(username: str, kind: str) -> pd.DataFrame:
    """Records and runs in a single round trip; a migrated row is served from runs only.

    Each of these used to be its own query - three round trips per page. They are now one, because
    every click in the UI pays for them.
    """
    query_records = (
        "select payload from records where username = %s and kind = %s"
        " and not exists (select 1 from runs x where x.legacy_record_id = records.id)"
        " order by id")
    query_runs = (
        "select payload || jsonb_build_object('sample_id', sample_id,"
        " 'project', project, 'recorded_at', coalesce(recorded_at, imported_at))"
        " from runs where owner = %s order by id")
    with _connect() as conn:
        try:
            rows = conn.execute(
                "select payload from records where username = %s and kind = %s"
                " and not exists (select 1 from runs x where x.legacy_record_id = records.id)"
                " union all " + query_runs, (username, kind, username)).fetchall()
        except Exception:
            rows = []
            if kind == "results":
                try:
                    rows = conn.execute(query_runs, (username,)).fetchall()
                except Exception:
                    rows = []
            else:
                rows = conn.execute(
                    "select payload from records where username = %s and kind = %s",
                    (username, kind)).fetchall()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([row[0] for row in rows])


def load_all(kind: str, limit: int = 5000) -> pd.DataFrame:
    with _connect() as conn:
        rows = conn.execute(
            "select payload from records where kind = %s order by id desc limit %s", (kind, limit)
        ).fetchall()
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame([row[0] for row in rows])
    return frame.iloc[::-1].reset_index(drop=True)


def count(username: str | None = None, kind: str | None = None) -> int:
    query = "select count(*) from records where true"
    params: list[Any] = []
    if username:
        query += " and username = %s"
        params.append(username)
    if kind:
        query += " and kind = %s"
        params.append(kind)
    with _connect() as conn:
        return int(conn.execute(query, params).fetchone()[0])


def add_columns(username: str, kind: str, columns: Iterable[str]) -> None:
    """Postgres needs no schema change for new columns: they live inside the jsonb payload."""
    return None


# ------------------------------------------------------------------ accounts
def accounts_all() -> dict:
    """Every account as ``{username: entry}``; ``entry`` keeps the same shape the JSON store uses."""
    with _connect() as conn:
        rows = conn.execute(
            "select username, salt, hash, iterations, created, last_login from accounts order by created"
        ).fetchall()
    accounts = {}
    for username, salt, digest, iterations, created, last_login in rows:
        accounts[username] = {
            "salt": salt,
            "hash": digest,
            "iterations": iterations,
            "created": created.strftime("%Y-%m-%d %H:%M:%S") if created else "",
            "last_login": last_login.strftime("%Y-%m-%d %H:%M:%S") if last_login else "",
        }
    return accounts


def account_upsert(username: str, entry: dict) -> None:
    with _connect() as conn:
        conn.execute(
            """
            insert into accounts (username, salt, hash, iterations)
            values (%s, %s, %s, %s)
            on conflict (username) do update
              set salt = excluded.salt, hash = excluded.hash, iterations = excluded.iterations
            """,
            (username, entry["salt"], entry["hash"], int(entry.get("iterations", 200_000))),
        )
        conn.commit()


def account_delete(username: str) -> None:
    with _connect() as conn:
        conn.execute("delete from accounts where username = %s", (username,))
        conn.commit()


def account_touch_login(username: str) -> None:
    with _connect() as conn:
        conn.execute(
            "update accounts set last_login = now(), failed_attempts = 0, locked_until = null"
            " where username = %s",
            (username,),
        )
        conn.commit()


def account_lock_state(username: str) -> dict:
    """How many failures so far and until when the account is locked."""
    with _connect() as conn:
        row = conn.execute(
            "select failed_attempts, locked_until from accounts where username = %s", (username,)
        ).fetchone()
    if not row:
        return {"failed": 0, "locked_until": None}
    locked = row[1]
    if locked is not None and locked.tzinfo is None:
        from datetime import timezone

        locked = locked.replace(tzinfo=timezone.utc)
    return {"failed": int(row[0] or 0), "locked_until": locked}


def account_login_failed(username: str, failed: int, locked_until) -> None:
    with _connect() as conn:
        conn.execute(
            "update accounts set failed_attempts = %s, locked_until = %s where username = %s",
            (int(failed), locked_until, username),
        )
        conn.commit()


def team_of(supervisor: str) -> list[str]:
    """Accounts that belong to one supervisor (never anyone else's)."""
    with _connect() as conn:
        rows = conn.execute("select username from accounts where supervisor = %s", (supervisor,)).fetchall()
    return [row[0] for row in rows]


def account_profile(username: str) -> dict:
    with _connect() as conn:
        row = conn.execute(
            "select role, supervisor, expires_at, is_admin from accounts where username = %s", (username,)
        ).fetchone()
    if not row:
        return {"role": "intern", "supervisor": None, "expires_at": None, "is_admin": False}
    expires = row[2]
    if expires is not None and expires.tzinfo is None:
        from datetime import timezone

        expires = expires.replace(tzinfo=timezone.utc)
    return {"role": row[0] or "intern", "supervisor": row[1], "expires_at": expires,
            "is_admin": bool(row[3])}


def account_set_team(username: str, role: str, supervisor: str | None, expires_at) -> None:
    with _connect() as conn:
        conn.execute(
            "update accounts set role = %s, supervisor = %s, expires_at = %s where username = %s",
            (role, supervisor, expires_at, username),
        )
        conn.commit()


def load_many(usernames: list[str], kind: str) -> pd.DataFrame:
    """Rows for several accounts at once, newest last, with the owner recorded per row."""
    if not usernames:
        return pd.DataFrame()
    with _connect() as conn:
        rows = conn.execute(
            "select username, payload from records where kind = %s and username = any(%s) order by id",
            (kind, list(usernames)),
        ).fetchall()
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame([{**payload, "_owner": owner} for owner, payload in rows])
    return frame


def accounts_rows() -> list[dict]:
    """Rows for the team table, newest first."""
    with _connect() as conn:
        rows = conn.execute(
            "select username, created, last_login, is_admin, role, supervisor, expires_at"
            " from accounts order by created desc"
        ).fetchall()
    return [
        {
            "username": name,
            "created": created.strftime("%Y-%m-%d") if created else "",
            "last_login": last_login.strftime("%Y-%m-%d %H:%M") if last_login else "never",
            "is_admin": bool(is_admin),
            "role": role or "intern",
            "supervisor": supervisor or "",
            "expires": expires.strftime("%Y-%m-%d") if expires else "",
        }
        for name, created, last_login, is_admin, role, supervisor, expires in rows
    ]


def account_admin_names() -> set:
    with _connect() as conn:
        rows = conn.execute("select username from accounts where is_admin").fetchall()
    return {row[0] for row in rows}


def account_set_admin(username: str, flag: bool) -> None:
    with _connect() as conn:
        conn.execute("update accounts set is_admin = %s where username = %s", (bool(flag), username))
        conn.commit()


# --------------------------------------------------------------------- images
def image_add(owner: str, project: str | None, sample_id: str | None, category: str | None,
              note: str | None, filename: str, mime: str, payload: bytes) -> int:
    with _connect() as conn:
        row = conn.execute(
            "insert into images (owner, project, sample_id, category, note, filename, mime, bytes)"
            " values (%s, %s, %s, %s, %s, %s, %s, %s) returning id",
            (owner, project, sample_id, category, note, filename, mime, payload),
        ).fetchone()
        conn.commit()
    return int(row[0])


def image_rows(owners: list[str]) -> list[dict]:
    """Metadata only: the bytes stay in the database until somebody actually opens a picture."""
    if not owners:
        return []
    with _connect() as conn:
        rows = conn.execute(
            "select id, owner, project, sample_id, category, note, filename, mime,"
            " length(bytes) as size, created_at from images"
            " where owner = any(%s) order by created_at desc", (list(owners),),
        ).fetchall()
    return [
        {
            "id": row[0],
            "owner": row[1],
            "project": row[2] or "",
            "sample_id": row[3] or "",
            "category": row[4] or "",
            "note": row[5] or "",
            "filename": row[6] or "",
            "mime": row[7] or "image/png",
            "size": int(row[8] or 0),
            "created_at": row[9].strftime("%Y-%m-%d %H:%M") if row[9] else "",
        }
        for row in rows
    ]


def image_bytes(image_id: int, owners: list[str]):
    if not owners:
        return None
    with _connect() as conn:
        row = conn.execute(
            "select bytes, mime from images where id = %s and owner = any(%s)",
            (image_id, list(owners)),
        ).fetchone()
    return row


def image_reassign(owner: str, project: str, old_id: str, new_id: str) -> None:
    with _connect() as conn:
        conn.execute(
            "update images set sample_id = %s where owner = %s and project = %s and sample_id = %s",
            (new_id, owner, project, old_id))
        conn.commit()


def image_delete_by_project(owner: str, project: str) -> None:
    with _connect() as conn:
        conn.execute("delete from images where owner = %s and project = %s", (owner, project))
        conn.commit()


def image_delete(image_id: int, owners: list[str]) -> None:
    if not owners:
        return
    with _connect() as conn:
        conn.execute("delete from images where id = %s and owner = any(%s)",
                     (image_id, list(owners)))
        conn.commit()


# ------------------------------------------------------------------- projects
def project_create(owner: str, name: str) -> None:
    with _connect() as conn:
        conn.execute(
            "insert into projects (owner, name) values (%s, %s) on conflict do nothing",
            (owner, name),
        )
        conn.commit()


def projects_of(owners: list[str]) -> list[str]:
    """Project names that belong to these accounts (never another team's)."""
    if not owners:
        return []
    with _connect() as conn:
        rows = conn.execute(
            "select distinct name from projects where owner = any(%s) order by name", (list(owners),)
        ).fetchall()
    return [row[0] for row in rows]


def project_states(owners: list[str]) -> dict:
    """name -> status, for the status chips on the workspace."""
    if not owners:
        return {}
    with _connect() as conn:
        rows = conn.execute("select name, status from projects where owner = any(%s)",
                            (list(owners),)).fetchall()
    return {row[0]: row[1] for row in rows}


def project_set_status(owner: str, name: str, status: str) -> None:
    with _connect() as conn:
        conn.execute("insert into projects (owner, name, status) values (%s, %s, %s)"
                     " on conflict (owner, name) do update set status = excluded.status",
                     (owner, name, status))
        conn.commit()


def project_formulation_get(owner: str, name: str):
    with _connect() as conn:
        row = conn.execute("select formulation from projects where owner = %s and name = %s",
                           (owner, name)).fetchone()
    return row[0] if row else None


def project_formulation_set(owner: str, name: str, payload: str) -> None:
    with _connect() as conn:
        conn.execute(
            "insert into projects (owner, name, formulation) values (%s, %s, %s)"
            " on conflict (owner, name) do update set formulation = excluded.formulation",
            (owner, name, payload))
        conn.commit()


def project_variables_get(owner: str, name: str):
    with _connect() as conn:
        row = conn.execute("select variables from projects where owner = %s and name = %s",
                           (owner, name)).fetchone()
    return row[0] if row else None


def project_variables_set(owner: str, name: str, payload: str) -> None:
    with _connect() as conn:
        conn.execute(
            "insert into projects (owner, name, variables) values (%s, %s, %s)"
            " on conflict (owner, name) do update set variables = excluded.variables",
            (owner, name, payload))
        conn.commit()


def session_put(token_hash: str, username: str, expires) -> None:
    with _connect() as conn:
        conn.execute("insert into sessions (token_hash, username, expires) values (%s, %s, %s)"
                     " on conflict (token_hash) do nothing", (token_hash, username, expires))
        conn.commit()


def session_get(token_hash: str):
    """Return (username, expires) for a remembered session, or None."""
    with _connect() as conn:
        row = conn.execute("select username, expires from sessions where token_hash = %s",
                           (token_hash,)).fetchone()
    return row


def session_drop(token_hash: str) -> None:
    with _connect() as conn:
        conn.execute("delete from sessions where token_hash = %s", (token_hash,))
        conn.commit()


def session_purge(now) -> None:
    with _connect() as conn:
        conn.execute("delete from sessions where expires < %s", (now,))
        conn.commit()


def project_result_get(owner: str, name: str) -> str:
    with _connect() as conn:
        row = conn.execute("select result_variable from projects where owner = %s and name = %s",
                           (owner, name)).fetchone()
    return str(row[0]) if row and row[0] else ""


def project_result_set(owner: str, name: str, variable: str) -> None:
    with _connect() as conn:
        conn.execute("update projects set result_variable = %s where owner = %s and name = %s",
                     (variable or None, owner, name))
        conn.commit()


def paper_add(owner: str, doi: str, title: str, year, payload: str) -> int:
    with _connect() as conn:
        row = conn.execute(
            "insert into papers (owner, doi, title, year, payload) values (%s, %s, %s, %s, %s)"
            " returning id", (owner, doi, title, year, payload)).fetchone()
        conn.commit()
    return int(row[0])


def paper_rows(owner: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "select id, doi, title, year, payload from papers where owner = %s"
            " order by created desc", (owner,)).fetchall()
    return [{"id": row[0], "doi": row[1], "title": row[2], "year": row[3], "payload": row[4]}
            for row in rows]


def paper_update(payload: str, paper_id: int, owner: str) -> None:
    with _connect() as conn:
        conn.execute("update papers set payload = %s where id = %s and owner = %s",
                     (payload, paper_id, owner))
        conn.commit()


def paper_delete(paper_id: int, owner: str) -> None:
    with _connect() as conn:
        conn.execute("delete from papers where id = %s and owner = %s", (paper_id, owner))
        conn.commit()


def run_delete(owner: str, project: str, sample_id: str) -> int:
    """Delete one run and the photographs attached to it."""
    removed = 0
    with _connect() as conn:
        with conn.transaction():
            cur = conn.execute(
                "delete from runs where owner = %s and project = %s and sample_id = %s",
                (owner, project, sample_id))
            removed += cur.rowcount
            cur = conn.execute(
                "delete from records where username = %s and kind = 'results'"
                " and payload->>'project' = %s and payload->>'sample_id' = %s",
                (owner, project, sample_id))
            removed += cur.rowcount
            conn.execute("delete from images where owner = %s and sample_id = %s",
                         (owner, sample_id))
    return removed


def run_set_field(owner: str, project: str, sample_id: str, field: str, value) -> int:
    """Set one field of one run; the value keeps its JSON type (a number stays a number)."""
    changed = 0
    encoded = json.dumps(value)
    with _connect() as conn:
        with conn.transaction():
            cur = conn.execute(
                "update runs set payload = jsonb_set(payload, %s, %s::jsonb, true)"
                " where owner = %s and project = %s and sample_id = %s",
                ("{" + field + "}", encoded, owner, project, sample_id))
            changed += cur.rowcount
            cur = conn.execute(
                "update records set payload = jsonb_set(payload, %s, %s::jsonb, true)"
                " where username = %s and kind = 'results' and payload->>'project' = %s"
                " and payload->>'sample_id' = %s",
                ("{" + field + "}", encoded, owner, project, sample_id))
            changed += cur.rowcount
    return changed


def run_rename(owner: str, project: str, old_id: str, new_id: str) -> int:
    """Rename one run wherever it is stored: runs, records and its photographs."""
    changed = 0
    with _connect() as conn:
        with conn.transaction():
            cur = conn.execute(
                "update runs set sample_id = %s where owner = %s and project = %s"
                " and sample_id = %s", (new_id, owner, project, old_id))
            changed += cur.rowcount
            cur = conn.execute(
                "update records set payload = jsonb_set(payload, '{sample_id}', to_jsonb(%s::text))"
                " where username = %s and kind = 'results' and payload->>'project' = %s"
                " and payload->>'sample_id' = %s", (new_id, owner, project, old_id))
            changed += cur.rowcount
            cur = conn.execute(
                "update images set sample_id = %s where owner = %s and sample_id = %s",
                (new_id, owner, old_id))
            changed += cur.rowcount
    return changed


def variable_rows(owner: str, project: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "select name, display_name, unit, data_type, role, priority, definition,"
            " synonyms, method, formula, hidden, position, removed_at"
            " from project_variables where owner = %s and project = %s order by position, name",
            (owner, project)).fetchall()
    return [{"name": row[0], "display_name": row[1], "unit": row[2], "data_type": row[3],
             "role": row[4], "priority": row[5], "definition": row[6],
             "synonyms": row[7] or [], "method": row[8], "formula": row[9],
             "hidden": bool(row[10]), "position": row[11], "removed": row[12] is not None}
            for row in rows]


def variable_put(owner: str, project: str, items: list) -> None:
    """Replace the project's variable set in one statement per row; the key is the name."""
    with _connect() as conn:
        with conn.transaction():
            conn.execute("delete from project_variables where owner = %s and project = %s",
                         (owner, project))
            for position, item in enumerate(items):
                if not item.get("name"):
                    continue
                conn.execute(
                    "insert into project_variables (owner, project, name, display_name, unit,"
                    " data_type, role, priority, definition, synonyms, method, formula, hidden,"
                    " position) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
                    " on conflict (owner, project, name) do update set"
                    " display_name = excluded.display_name, unit = excluded.unit,"
                    " data_type = excluded.data_type, role = excluded.role,"
                    " priority = excluded.priority, definition = excluded.definition,"
                    " synonyms = excluded.synonyms, method = excluded.method,"
                    " formula = excluded.formula, hidden = excluded.hidden,"
                    " position = excluded.position",
                    (owner, project, item["name"], item.get("display_name") or item["name"],
                     item.get("unit") or "", item.get("data_type") or "",
                     item.get("role") or "", item.get("priority") or "",
                     item.get("definition") or "", json.dumps(item.get("synonyms") or []),
                     item.get("method") or "", item.get("formula") or "",
                     bool(item.get("hidden")), position))


def project_rows(owners: list[str]) -> list[dict]:
    """Name, creation date and pin state for every project of these accounts."""
    if not owners:
        return []
    with _connect() as conn:
        rows = conn.execute(
            "select name, created, pinned_at from projects where owner = any(%s) order by name",
            (list(owners),)).fetchall()
    return [{"name": row[0],
             "created": row[1].strftime("%Y-%m-%d") if row[1] else "",
             "pinned": row[2].strftime("%Y-%m-%d %H:%M") if row[2] else ""} for row in rows]


def project_pin(owner: str, name: str, when) -> None:
    with _connect() as conn:
        conn.execute("update projects set pinned_at = %s where owner = %s and name = %s",
                     (when, owner, name))
        conn.commit()


def project_delete(owner: str, name: str) -> None:
    with _connect() as conn:
        conn.execute("delete from projects where owner = %s and name = %s", (owner, name))
        conn.commit()


def project_rename(owner: str, old: str, new: str) -> None:
    with _connect() as conn:
        conn.execute("update projects set name = %s where owner = %s and name = %s", (new, owner, old))
        conn.commit()


# ------------------------------------------------------------- password resets
def token_create(username: str, token_hash: str, expires) -> None:
    """Store one pending link; older unused links for the same account are dropped."""
    with _connect() as conn:
        conn.execute("delete from reset_tokens where username = %s and used = false", (username,))
        conn.execute(
            "insert into reset_tokens (token_hash, username, expires) values (%s, %s, %s)",
            (token_hash, username, expires),
        )
        conn.commit()


def token_lookup(token_hash: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "select username, expires, used from reset_tokens where token_hash = %s", (token_hash,)
        ).fetchone()
    if not row:
        return None
    return {"username": row[0], "expires": row[1], "used": row[2]}


def token_use(token_hash: str) -> None:
    with _connect() as conn:
        conn.execute("update reset_tokens set used = true where token_hash = %s", (token_hash,))
        conn.commit()


def tokens_pending() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "select username, created, expires from reset_tokens where used = false order by created desc"
        ).fetchall()
    return [
        {
            "username": name,
            "created": created.strftime("%Y-%m-%d %H:%M") if created else "",
            "expires": expires.strftime("%Y-%m-%d %H:%M") if expires else "",
        }
        for name, created, expires in rows
    ]

