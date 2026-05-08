"""Simple SQLite helper for local job_cards.db

This module creates/initialises a small SQLite database at the repository
root named `job_cards.db` and provides basic upsert/read/update helpers
used by the simulator and backend.
"""
import os
import sqlite3
from typing import Optional, Dict, Any


DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'job_cards.db'))


def _get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the job_cards table if it doesn't exist."""
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS job_cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER UNIQUE
        )
        """
    )

    # Ensure expected columns exist (migrate older DBs)
    expected_columns = {
        "part_id": "INTEGER",
        "shelf_position": "INTEGER",
        "serial_number": "TEXT",
        "customer_name": "TEXT",
        "created_by": "TEXT",
        "date_created": "TEXT",
        "part_state": "TEXT",
        "status": "TEXT",
        "timestamp": "TEXT",
        "job_id": "INTEGER"
    }

    cur.execute("PRAGMA table_info(job_cards)")
    existing = {row[1] for row in cur.fetchall()}  # row[1] is column name

    for col, col_type in expected_columns.items():
        if col not in existing:
            # ALTER TABLE to add missing column
            try:
                cur.execute(f"ALTER TABLE job_cards ADD COLUMN {col} {col_type}")
            except Exception:
                # Best-effort migration; ignore failures
                pass

    conn.commit()
    # Ensure unique index on job_id exists (use index rather than UNIQUE column to be safe)
    try:
        cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_job_cards_job_id ON job_cards(job_id)")
        conn.commit()
    except Exception:
        pass
    conn.close()


def upsert_job_card(job_card: Dict[str, Any]) -> None:
    """Insert or update a job card by `job_id`.

    Accepts a dict containing keys like `job_id`, `part_id`, `shelf_position`,
    `serial_number`, `customer_name`, `created_by`, `date_created`,
    `part_state`, `status`, `timestamp`.
    """
    if not job_card:
        return

    job_id = job_card.get('job_id') or job_card.get('id')
    if job_id is None:
        return

    conn = _get_connection()
    cur = conn.cursor()

    # Coerce status to allowed values to satisfy existing DB CHECK constraints
    allowed_statuses = ('pending', 'in_progress', 'complete')
    status_val = job_card.get('status', 'pending')
    if status_val not in allowed_statuses:
        status_val = 'pending'

    # Try update first
    cur.execute(
        """
        UPDATE job_cards SET
            part_id = ?,
            shelf_position = ?,
            serial_number = ?,
            customer_name = ?,
            created_by = ?,
            date_created = ?,
            part_state = ?,
            status = ?,
            timestamp = ?
        WHERE job_id = ?
        """,
        (
            job_card.get('part_id'),
            job_card.get('shelf_position'),
            job_card.get('serial_number'),
            job_card.get('customer_name'),
            job_card.get('created_by'),
            job_card.get('date_created'),
            job_card.get('part_state', 'pending'),
            status_val,
            job_card.get('timestamp'),
            job_id,
        ),
    )

    if cur.rowcount == 0:
        cur.execute(
            """
            INSERT INTO job_cards
                (job_id, part_id, shelf_position, serial_number, customer_name, created_by, date_created, part_state, status, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                job_card.get('part_id'),
                job_card.get('shelf_position'),
                job_card.get('serial_number'),
                job_card.get('customer_name'),
                job_card.get('created_by'),
                job_card.get('date_created'),
                job_card.get('part_state', 'pending'),
                status_val,
                job_card.get('timestamp'),
            ),
        )

    conn.commit()
    conn.close()


def update_job_card_status(job_id: int, part_state: Optional[str] = None, status: Optional[str] = None, timestamp: Optional[str] = None) -> None:
    """Update status fields for a job card by `job_id`."""
    if job_id is None:
        return

    conn = _get_connection()
    cur = conn.cursor()
    fields = []
    params = []
    if part_state is not None:
        fields.append("part_state = ?")
        params.append(part_state)
    if status is not None:
        fields.append("status = ?")
        params.append(status)
    if timestamp is not None:
        fields.append("timestamp = ?")
        params.append(timestamp)

    if not fields:
        conn.close()
        return

    params.append(job_id)
    cur.execute(f"UPDATE job_cards SET {', '.join(fields)} WHERE job_id = ?", params)
    conn.commit()
    conn.close()


def get_job_card(job_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a job card by `job_id`. Returns a dict or None."""
    if job_id is None:
        return None

    conn = _get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM job_cards WHERE job_id = ?", (job_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    return dict(row)
