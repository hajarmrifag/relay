"""Small internal DuckDB boundary. No arbitrary SQL is exposed by public readers."""

from pathlib import Path
from typing import Any

import duckdb

from .errors import RelayError


def connect(path: Path, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    try:
        conn = duckdb.connect(str(path), read_only=read_only)
        conn.execute("SET TimeZone='UTC'")
        conn.execute("SET threads=2")
        conn.execute("SET preserve_insertion_order=true")
        return conn
    except duckdb.Error as exc:
        raise RelayError(
            "DATABASE_OPEN",
            "Cannot open the analytical database.",
            "Check file integrity, engine version and filesystem access; re-ingest if needed.",
            path=str(path),
            detail=str(exc),
        ) from exc


def scalar(conn: duckdb.DuckDBPyConnection, sql: str, params: list[Any] | None = None) -> Any:
    row = conn.execute(sql, params or []).fetchone()
    if row is None:
        raise RelayError(
            "EMPTY_SCALAR",
            "An internal scalar query returned no row.",
            "Preserve the query context and report the engine error.",
        )
    return row[0]


def rows(conn: duckdb.DuckDBPyConnection, sql: str, params: list[Any]) -> list[dict[str, Any]]:
    result = conn.execute(sql, params)
    return [
        dict(zip([d[0] for d in result.description], row, strict=True)) for row in result.fetchall()
    ]
