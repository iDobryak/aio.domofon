from __future__ import annotations
import asyncpg
from typing import Optional

POOL: Optional[asyncpg.Pool] = None

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS panel_state (
  panel_id TEXT PRIMARY KEY,
  state_json JSONB NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS panel_event (
  id BIGSERIAL PRIMARY KEY,
  panel_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  ts TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_panel_event_panel_ts ON panel_event(panel_id, ts DESC);

CREATE TABLE IF NOT EXISTS panel_command (
  correlation_id TEXT PRIMARY KEY,
  panel_id TEXT NOT NULL,
  cmd_type TEXT NOT NULL,
  idempotency_key TEXT,
  req_json JSONB NOT NULL,
  ack_json JSONB,
  status TEXT NOT NULL, -- SENT | OK | TIMEOUT | ERROR
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  ack_at TIMESTAMPTZ
);

ALTER TABLE panel_command
  ADD COLUMN IF NOT EXISTS idempotency_key TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS ux_panel_command_panel_idem
  ON panel_command(panel_id, idempotency_key)
  WHERE idempotency_key IS NOT NULL;

CREATE INDEX IF NOT EXISTS ix_panel_command_panel_created
  ON panel_command(panel_id, created_at DESC);
"""

async def init_db(dsn: str):
    global POOL
    POOL = await asyncpg.create_pool(dsn, min_size=1, max_size=10)
    async with POOL.acquire() as conn:
        await conn.execute(SCHEMA_SQL)

async def upsert_state(panel_id: str, state_json: dict):
    assert POOL is not None
    async with POOL.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO panel_state(panel_id, state_json, updated_at)
            VALUES($1, $2, now())
            ON CONFLICT(panel_id) DO UPDATE
              SET state_json = EXCLUDED.state_json,
                  updated_at = now()
            """,
            panel_id,
            state_json,
        )

async def insert_event(panel_id: str, event_type: str, payload_json: dict, ts):
    assert POOL is not None
    async with POOL.acquire() as conn:
        await conn.execute(
            "INSERT INTO panel_event(panel_id, event_type, payload_json, ts) VALUES($1,$2,$3,$4)",
            panel_id,
            event_type,
            payload_json,
            ts,
        )

async def get_state(panel_id: str) -> dict | None:
    assert POOL is not None
    async with POOL.acquire() as conn:
        row = await conn.fetchrow("SELECT state_json FROM panel_state WHERE panel_id=$1", panel_id)
        return dict(row["state_json"]) if row else None

async def get_events(panel_id: str, limit: int = 100) -> list[dict]:
    assert POOL is not None
    async with POOL.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT ts, event_type, payload_json
            FROM panel_event
            WHERE panel_id=$1
            ORDER BY ts DESC
            LIMIT $2
            """,
            panel_id,
            limit,
        )
        return [
            {"ts": r["ts"].isoformat(), "type": r["event_type"], "payload": dict(r["payload_json"])}
            for r in rows
        ]

async def get_commands(panel_id: str, limit: int = 50) -> list[dict]:
    assert POOL is not None
    async with POOL.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT correlation_id, cmd_type, status, created_at, ack_at, req_json, ack_json
            FROM panel_command
            WHERE panel_id=$1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            panel_id, limit
        )
        return [
            {
                "correlation_id": r["correlation_id"],
                "cmd_type": r["cmd_type"],
                "status": r["status"],
                "created_at": r["created_at"].isoformat(),
                "ack_at": r["ack_at"].isoformat() if r["ack_at"] else None,
                "req": dict(r["req_json"]),
                "ack": dict(r["ack_json"]) if r["ack_json"] else None,
            }
            for r in rows
        ]

async def get_command_by_id(correlation_id: str) -> dict | None:
    assert POOL is not None
    async with POOL.acquire() as conn:
        r = await conn.fetchrow(
            """
            SELECT correlation_id, panel_id, cmd_type, status, created_at, ack_at, req_json, ack_json
            FROM panel_command
            WHERE correlation_id=$1
            """,
            correlation_id
        )
        if not r:
            return None
        return {
            "correlation_id": r["correlation_id"],
            "cmd_type": r["cmd_type"],
            "status": r["status"],
            "created_at": r["created_at"].isoformat(),
            "ack_at": r["ack_at"].isoformat() if r["ack_at"] else None,
            "req": dict(r["req_json"]),
            "ack": dict(r["ack_json"]) if r["ack_json"] else None,
        }

async def insert_command(correlation_id: str, panel_id: str, cmd_type: str, req_json: dict) -> dict:
    assert POOL is not None
    async with POOL.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO panel_command(correlation_id, panel_id, cmd_type, req_json, status)
            VALUES($1,$2,$3,$4,'SENT')
            """,
            correlation_id, panel_id, cmd_type, req_json
        )
    row = await get_command_by_id(correlation_id)
    assert row is not None
    return row

async def insert_command_idempotent(
    correlation_id: str,
    panel_id: str,
    cmd_type: str,
    req_json: dict,
    idempotency_key: str | None,
) -> tuple[dict, bool]:
    """Return (row, created). created=False if replay by (panel_id, idempotency_key)."""
    assert POOL is not None

    if not idempotency_key:
        row = await insert_command(correlation_id, panel_id, cmd_type, req_json)
        return row, True

    async with POOL.acquire() as conn:
        result = await conn.execute(
            """
            INSERT INTO panel_command(correlation_id, panel_id, cmd_type, idempotency_key, req_json, status)
            VALUES($1,$2,$3,$4,$5,'SENT')
            ON CONFLICT (panel_id, idempotency_key) DO NOTHING
            """,
            correlation_id, panel_id, cmd_type, idempotency_key, req_json
        )

    created = result.startswith("INSERT 0 1")
    if created:
        row = await get_command_by_id(correlation_id)
        assert row is not None
        return row, True

    async with POOL.acquire() as conn:
        r = await conn.fetchrow(
            """
            SELECT correlation_id
            FROM panel_command
            WHERE panel_id=$1 AND idempotency_key=$2
            """,
            panel_id, idempotency_key
        )
    assert r is not None
    row = await get_command_by_id(r["correlation_id"])
    assert row is not None
    return row, False

async def update_command_ack(correlation_id: str, status: str, ack_json: dict | None) -> dict:
    assert POOL is not None
    async with POOL.acquire() as conn:
        await conn.execute(
            """
            UPDATE panel_command
            SET status=$2,
                ack_json=$3,
                ack_at=CASE WHEN $2 IN ('OK','ERROR') THEN now() ELSE ack_at END
            WHERE correlation_id=$1
            """,
            correlation_id, status, ack_json
        )
    row = await get_command_by_id(correlation_id)
    assert row is not None
    return row
