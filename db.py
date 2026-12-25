import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = "gram_yojana.db"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def get_connection(db_path: str = DEFAULT_DB_PATH):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    schema_sql = """
    CREATE TABLE IF NOT EXISTS schemes (
        id TEXT PRIMARY KEY,
        name_en TEXT NOT NULL,
        name_hi TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'General Welfare',
        benefit TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS official_sources (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scheme_id TEXT NOT NULL UNIQUE,
        source_url TEXT NOT NULL,
        authority TEXT NOT NULL DEFAULT '',
        last_verified TEXT NOT NULL,
        valid_until TEXT,
        FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS eligibility_rules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scheme_id TEXT NOT NULL,
        field TEXT NOT NULL,
        operator TEXT NOT NULL,
        value_json TEXT NOT NULL,
        severity TEXT NOT NULL DEFAULT 'hard',
        label TEXT NOT NULL,
        is_override INTEGER NOT NULL DEFAULT 0,
        sort_order INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS scheme_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scheme_id TEXT NOT NULL,
        document_name TEXT NOT NULL,
        sort_order INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (scheme_id) REFERENCES schemes(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS assessment_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        state TEXT,
        is_rural INTEGER,
        occupation TEXT,
        eligible_count INTEGER NOT NULL DEFAULT 0,
        needs_verification_count INTEGER NOT NULL DEFAULT 0,
        not_eligible_count INTEGER NOT NULL DEFAULT 0,
        unmet_conditions_json TEXT NOT NULL DEFAULT '[]',
        is_test_data INTEGER NOT NULL DEFAULT 0
    );

    CREATE INDEX IF NOT EXISTS idx_rules_scheme_id ON eligibility_rules(scheme_id);
    CREATE INDEX IF NOT EXISTS idx_docs_scheme_id ON scheme_documents(scheme_id);
    CREATE INDEX IF NOT EXISTS idx_schemes_active ON schemes(is_active);
    """
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)


def _sync_child_records(
    conn: sqlite3.Connection,
    scheme_id: str,
    source: dict[str, Any] | None,
    rules: list[dict[str, Any]] | None,
    documents: list[str] | None,
) -> None:
    if source is not None:
        conn.execute("DELETE FROM official_sources WHERE scheme_id = ?;", (scheme_id,))
        conn.execute(
            """
            INSERT INTO official_sources (scheme_id, source_url, authority, last_verified, valid_until)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                scheme_id,
                source.get("source_url", ""),
                source.get("authority", ""),
                source.get("last_verified", ""),
                source.get("valid_until"),
            ),
        )

    if rules is not None:
        conn.execute("DELETE FROM eligibility_rules WHERE scheme_id = ?;", (scheme_id,))
        for idx, rule in enumerate(rules):
            conn.execute(
                """
                INSERT INTO eligibility_rules (
                    scheme_id, field, operator, value_json, severity, label, is_override, sort_order
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    scheme_id,
                    rule["field"],
                    rule["operator"],
                    json.dumps(rule["value"], ensure_ascii=False),
                    rule.get("severity", "hard"),
                    rule.get("label") or f"{rule['field']} {rule['operator']} {rule['value']}",
                    1 if rule.get("is_override") else 0,
                    rule.get("sort_order", idx),
                ),
            )

    if documents is not None:
        conn.execute("DELETE FROM scheme_documents WHERE scheme_id = ?;", (scheme_id,))
        for idx, doc in enumerate(documents):
            conn.execute(
                """
                INSERT INTO scheme_documents (scheme_id, document_name, sort_order)
                VALUES (?, ?, ?);
                """,
                (scheme_id, doc, idx),
            )


def create_scheme(scheme_data: dict[str, Any], db_path: str = DEFAULT_DB_PATH) -> str:
    now = _utc_now()
    scheme_id = scheme_data["id"].strip()

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO schemes (id, name_en, name_hi, category, benefit, notes, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                scheme_id,
                scheme_data["name_en"].strip(),
                scheme_data["name_hi"].strip(),
                scheme_data.get("category", "General Welfare").strip(),
                scheme_data["benefit"].strip(),
                scheme_data.get("notes", "").strip(),
                1 if scheme_data.get("is_active", True) else 0,
                now,
                now,
            ),
        )
        _sync_child_records(
            conn=conn,
            scheme_id=scheme_id,
            source=scheme_data.get("source") or {
                "source_url": scheme_data.get("source_url", ""),
                "authority": scheme_data.get("authority", ""),
                "last_verified": scheme_data.get("last_verified", ""),
                "valid_until": scheme_data.get("valid_until"),
            },
            rules=scheme_data.get("rules", []),
            documents=scheme_data.get("documents", []),
        )
    return scheme_id


def get_scheme_by_id(scheme_id: str, db_path: str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM schemes WHERE id = ?;", (scheme_id,)).fetchone()
        if row is None:
            return None

        src_row = conn.execute(
            "SELECT source_url, authority, last_verified, valid_until FROM official_sources WHERE scheme_id = ?;",
            (scheme_id,),
        ).fetchone()

        rule_rows = conn.execute(
            """
            SELECT id, field, operator, value_json, severity, label, is_override, sort_order
            FROM eligibility_rules
            WHERE scheme_id = ?
            ORDER BY sort_order ASC, id ASC;
            """,
            (scheme_id,),
        ).fetchall()

        doc_rows = conn.execute(
            """
            SELECT document_name
            FROM scheme_documents
            WHERE scheme_id = ?
            ORDER BY sort_order ASC, id ASC;
            """,
            (scheme_id,),
        ).fetchall()

    rules = [
        {
            "id": r["id"],
            "field": r["field"],
            "operator": r["operator"],
            "value": json.loads(r["value_json"]),
            "severity": r["severity"],
            "label": r["label"],
            "is_override": bool(r["is_override"]),
            "sort_order": r["sort_order"],
        }
        for r in rule_rows
    ]

    return {
        "id": row["id"],
        "name_en": row["name_en"],
        "name_hi": row["name_hi"],
        "category": row["category"],
        "benefit": row["benefit"],
        "notes": row["notes"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "source_url": src_row["source_url"] if src_row else "",
        "authority": src_row["authority"] if src_row else "",
        "last_verified": src_row["last_verified"] if src_row else "",
        "valid_until": src_row["valid_until"] if src_row else None,
        "rules": rules,
        "documents": [d["document_name"] for d in doc_rows],
    }


def list_schemes(include_inactive: bool = False, db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        if include_inactive:
            rows = conn.execute("SELECT id FROM schemes ORDER BY name_en ASC;").fetchall()
        else:
            rows = conn.execute("SELECT id FROM schemes WHERE is_active = 1 ORDER BY name_en ASC;").fetchall()

    schemes: list[dict[str, Any]] = []
    for r in rows:
        item = get_scheme_by_id(r["id"], db_path=db_path)
        if item is not None:
            schemes.append(item)
    return schemes


def update_scheme(scheme_id: str, updates: dict[str, Any], db_path: str = DEFAULT_DB_PATH) -> bool:
    existing = get_scheme_by_id(scheme_id, db_path=db_path)
    if existing is None:
        return False

    now = _utc_now()
    name_en = updates.get("name_en", existing["name_en"]).strip()
    name_hi = updates.get("name_hi", existing["name_hi"]).strip()
    category = updates.get("category", existing["category"]).strip()
    benefit = updates.get("benefit", existing["benefit"]).strip()
    notes = updates.get("notes", existing["notes"]).strip()
    is_active = 1 if updates.get("is_active", existing["is_active"]) else 0

    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE schemes
            SET name_en = ?, name_hi = ?, category = ?, benefit = ?, notes = ?, is_active = ?, updated_at = ?
            WHERE id = ?;
            """,
            (name_en, name_hi, category, benefit, notes, is_active, now, scheme_id),
        )

        source_payload = updates.get("source")
        if source_payload is None and any(k in updates for k in ("source_url", "authority", "last_verified", "valid_until")):
            source_payload = {
                "source_url": updates.get("source_url", existing["source_url"]),
                "authority": updates.get("authority", existing["authority"]),
                "last_verified": updates.get("last_verified", existing["last_verified"]),
                "valid_until": updates.get("valid_until", existing["valid_until"]),
            }

        _sync_child_records(
            conn=conn,
            scheme_id=scheme_id,
            source=source_payload,
            rules=updates.get("rules"),
            documents=updates.get("documents"),
        )
    return True


def delete_scheme(scheme_id: str, db_path: str = DEFAULT_DB_PATH) -> bool:
    with get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM schemes WHERE id = ?;", (scheme_id,))
        return cur.rowcount > 0


def get_schemes_for_engine(db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    raw_schemes = list_schemes(include_inactive=False, db_path=db_path)
    formatted: list[dict[str, Any]] = []

    for s in raw_schemes:
        override_rules = [r for r in s["rules"] if r.get("is_override")]
        standard_rules = [r for r in s["rules"] if not r.get("is_override")]
        formatted.append({
            "id": s["id"],
            "name_en": s["name_en"],
            "name_hi": s["name_hi"],
            "category": s["category"],
            "benefit": s["benefit"],
            "notes": s["notes"],
            "source_url": s["source_url"],
            "authority": s["authority"],
            "last_verified": s["last_verified"],
            "valid_until": s["valid_until"],
            "documents": s["documents"],
            "override_rules": override_rules,
            "rules": standard_rules,
        })
    return formatted
