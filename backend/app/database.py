"""
Database layer (SQLite).

SQLite keeps the whole database in ONE file: backend/foodauditor.db.
It ships with Python, so there's no database server to install or start.
Open the file with "DB Browser for SQLite" (free) to show the tables during a demo.

Tables
------
users          one row per account (+ dietary profile)
products       product catalogue: seeded demo products + barcodes looked up online + labels scanned by users
scans          every audit a user ran; the full report is stored as JSON in `report`
chat_messages  questions asked to the AI assistant and its answers

Every function opens its own short-lived connection. That's slower than a pool,
but it's simple and safe for a project of this size.
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT    NOT NULL,
    email             TEXT    NOT NULL UNIQUE,
    password_hash     TEXT    NOT NULL,
    language          TEXT    NOT NULL DEFAULT 'en',
    diet_type         TEXT    NOT NULL DEFAULT 'any',      -- any | vegetarian | vegan | eggetarian
    allergies         TEXT    NOT NULL DEFAULT '[]',       -- JSON list
    avoid_ingredients TEXT    NOT NULL DEFAULT '[]',       -- JSON list
    conditions        TEXT    NOT NULL DEFAULT '[]',       -- JSON list: diabetes, high_bp, weight
    created_at        TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    barcode     TEXT PRIMARY KEY,
    name        TEXT,
    brand       TEXT,
    category    TEXT,
    source      TEXT,
    data        TEXT NOT NULL,                             -- full product as JSON
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scans (
    id            TEXT PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    method        TEXT NOT NULL,                           -- barcode | label
    barcode       TEXT,
    product_name  TEXT,
    brand         TEXT,
    score         INTEGER,
    verdict       TEXT,
    report        TEXT NOT NULL,                           -- full audit report as JSON
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_scans_user ON scans(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS chat_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scan_id     TEXT,
    role        TEXT NOT NULL,                             -- user | assistant
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_user_scan ON chat_messages(user_id, scan_id, id);
"""

USER_JSON_FIELDS = ("allergies", "avoid_ingredients", "conditions")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_conn():
    conn = sqlite3.connect(settings.DATABASE_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    Path(settings.DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)


# ─────────────────────────── users ───────────────────────────

def _user_from_row(row) -> dict | None:
    if row is None:
        return None
    user = dict(row)
    for f in USER_JSON_FIELDS:
        user[f] = json.loads(user.get(f) or "[]")
    return user


def public_user(user: dict) -> dict:
    """User data that is safe to send to the browser (no password hash)."""
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "language": user["language"],
        "dietType": user["diet_type"],
        "allergies": user["allergies"],
        "avoidIngredients": user["avoid_ingredients"],
        "conditions": user["conditions"],
        "createdAt": user["created_at"],
    }


def create_user(name: str, email: str, password_hash: str, language: str = "en") -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, language, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, email.lower().strip(), password_hash, language, now_iso()),
        )
        user_id = cur.lastrowid
    return get_user_by_id(user_id)


def get_user_by_email(email: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email.lower().strip(),)).fetchone()
    return _user_from_row(row)


def get_user_by_id(user_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _user_from_row(row)


def update_user(user_id: int, **fields) -> dict:
    allowed = {"name", "language", "diet_type", "allergies", "avoid_ingredients", "conditions"}
    sets, values = [], []
    for key, value in fields.items():
        if key not in allowed or value is None:
            continue
        if key in USER_JSON_FIELDS:
            value = json.dumps([str(v).strip() for v in value if str(v).strip()])
        sets.append(f"{key} = ?")
        values.append(value)
    if sets:
        with get_conn() as conn:
            conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id = ?", (*values, user_id))
    return get_user_by_id(user_id)


# ─────────────────────────── products ───────────────────────────

def get_product(barcode: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT data FROM products WHERE barcode = ?", (barcode,)).fetchone()
    return json.loads(row["data"]) if row else None


def save_product(product: dict) -> None:
    if not product.get("barcode"):
        return
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO products (barcode, name, brand, category, source, data, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(barcode) DO UPDATE SET
                 name=excluded.name, brand=excluded.brand, category=excluded.category,
                 source=excluded.source, data=excluded.data, updated_at=excluded.updated_at""",
            (product["barcode"], product.get("name"), product.get("brand"), product.get("category"),
             product.get("source"), json.dumps(product, ensure_ascii=False), now_iso()),
        )


def list_products() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT data FROM products ORDER BY name").fetchall()
    return [json.loads(r["data"]) for r in rows]


def count_products() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]


# ─────────────────────────── scans ───────────────────────────

def save_scan(scan_id: str, user_id: int, method: str, report: dict) -> None:
    product = report.get("product", {})
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO scans (id, user_id, method, barcode, product_name, brand, score, verdict, report, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (scan_id, user_id, method, product.get("barcode"), product.get("name"), product.get("brand"),
             report.get("score"), report.get("verdict", {}).get("level"),
             json.dumps(report, ensure_ascii=False), report.get("createdAt") or now_iso()),
        )


def get_scan(scan_id: str, user_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT report FROM scans WHERE id = ? AND user_id = ?", (scan_id, user_id)).fetchone()
    return json.loads(row["report"]) if row else None


def list_scans(user_id: int, limit: int = 100) -> list[dict]:
    """Lightweight list for the History page (no full report)."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT id, method, barcode, product_name, brand, score, verdict, created_at,
                      json_extract(report, '$.product.imageUrl') AS image_url
               FROM scans WHERE user_id = ? ORDER BY created_at DESC LIMIT ?""",
            (user_id, limit),
        ).fetchall()
    return [
        {"id": r["id"], "method": r["method"], "barcode": r["barcode"], "productName": r["product_name"],
         "brand": r["brand"], "score": r["score"], "verdict": r["verdict"], "createdAt": r["created_at"],
         "imageUrl": r["image_url"]}
        for r in rows
    ]


def delete_scan(scan_id: str, user_id: int) -> bool:
    with get_conn() as conn:
        conn.execute("DELETE FROM chat_messages WHERE scan_id = ? AND user_id = ?", (scan_id, user_id))
        cur = conn.execute("DELETE FROM scans WHERE id = ? AND user_id = ?", (scan_id, user_id))
    return cur.rowcount > 0


def count_scans() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0]


# ─────────────────────────── chat ───────────────────────────

def add_chat_message(user_id: int, scan_id: str | None, role: str, content: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO chat_messages (user_id, scan_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, scan_id, role, content, now_iso()),
        )


def get_chat_messages(user_id: int, scan_id: str | None, limit: int = 20) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT role, content, created_at FROM chat_messages
               WHERE user_id = ? AND scan_id IS ? ORDER BY id DESC LIMIT ?""",
            (user_id, scan_id, limit),
        ).fetchall()
    return [{"role": r["role"], "content": r["content"], "createdAt": r["created_at"]} for r in reversed(rows)]
