"""One pipeline run contains independently committed steps."""

from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from .database import transaction


@contextmanager
def run(conn, pipeline):
    run_id = uuid4()
    conn.execute(
        "INSERT INTO audit.runs (run_id, pipeline, status) VALUES (?, ?, 'running')",
        [run_id, pipeline],
    )
    try:
        yield run_id
    except Exception as exc:
        # Keep raw exception messages out of audit data: they may contain source values.
        conn.execute(
            """UPDATE audit.runs SET status='failed', finished_at=now(), error_type=?
               WHERE run_id=?""", [type(exc).__name__, run_id]
        )
        raise
    else:
        conn.execute(
            "UPDATE audit.runs SET status='success', finished_at=now() WHERE run_id=?",
            [run_id],
        )


def checkpoint(conn, source, entity):
    row = conn.execute(
        "SELECT marker FROM audit.checkpoints WHERE source=? AND entity=?",
        [source, entity],
    ).fetchone()
    return row[0] if row else None


@contextmanager
def step(conn, run_id, source, entity):
    """Yield (step_id, metrics). Set metrics['marker'] to advance on success."""
    step_id = uuid4()
    metrics = {}
    conn.execute(
        """INSERT INTO audit.steps (step_id, run_id, source, step_name, status)
           VALUES (?, ?, ?, ?, 'running')""", [step_id, run_id, source, entity]
    )
    try:
        with transaction(conn):
            yield step_id, metrics
            marker = metrics.get("marker")
            if marker is not None:
                conn.execute(
                    """INSERT OR REPLACE INTO audit.checkpoints
                       (source, entity, marker, step_id, advanced_at)
                       VALUES (?, ?, ?, ?, current_timestamp)""",
                    [source, entity, marker, step_id],
                )
            fields = ("rows_read", "rows_written", "rejected", "duplicates",
                      "inserted", "updated", "unchanged", "corrected")
            conn.execute(
                """UPDATE audit.steps SET status='success', finished_at=?,
                   marker=?, rows_read=?, rows_written=?, rejected=?, duplicates=?,
                   inserted=?, updated=?, unchanged=?, corrected=? WHERE step_id=?""",
                [datetime.now(UTC), marker, *(metrics.get(key, 0) for key in fields), step_id],
            )
    except Exception as exc:
        conn.execute(
            """UPDATE audit.steps SET status='failed', finished_at=now(), error_type=?
               WHERE step_id=?""", [type(exc).__name__, step_id]
        )
        raise
