import re
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from . import config

_READ_ONLY_PREFIX = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


class NotReadOnlyError(ValueError):
    pass


@contextmanager
def get_connection():
    conn = psycopg.connect(config.DATABASE_URL, row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


def list_tables() -> list[str]:
    query = """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name
    """
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(query)
        return [row["table_name"] for row in cur.fetchall()]


def get_schema(table_name: str) -> list[dict]:
    query = """
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position
    """
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(query, (table_name,))
        rows = cur.fetchall()
    if not rows:
        raise ValueError(f"Unknown table: {table_name!r}")
    return rows


def run_sql(query: str) -> dict:
    """Execute a read-only SQL query and return its columns and rows.

    Only SELECT/WITH statements are allowed, run inside a read-only
    transaction with a statement timeout, and results are capped at
    config.SQL_ROW_LIMIT rows so a broad query can't blow up token spend.
    """
    if not _READ_ONLY_PREFIX.match(query):
        raise NotReadOnlyError(
            "Only SELECT (or WITH ... SELECT) statements are allowed."
        )

    with get_connection() as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            cur.execute(f"SET LOCAL statement_timeout = {config.SQL_STATEMENT_TIMEOUT_MS}")
            cur.execute(query)
            columns = [c.name for c in cur.description] if cur.description else []
            rows = cur.fetchmany(config.SQL_ROW_LIMIT)
            truncated = cur.fetchone() is not None

    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
    }
