import os
import sqlite3
import secrets
from datetime import datetime

DB_PATH = os.environ.get("DG_DB", os.path.join(os.path.dirname(__file__), "instance", "darkguard.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'consumer', api_key TEXT UNIQUE NOT NULL, created_at TEXT);
CREATE TABLE IF NOT EXISTS scans(
  id INTEGER PRIMARY KEY, user_id INTEGER, url TEXT, domain TEXT, source TEXT,
  score INTEGER, total INTEGER, pages INTEGER DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS findings(
  id INTEGER PRIMARY KEY, scan_id INTEGER NOT NULL, ccpa_id INTEGER, category TEXT,
  label TEXT, severity INTEGER, text TEXT, detected_by TEXT, page_url TEXT);
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY, finding_id INTEGER, user_id INTEGER, text TEXT,
  ccpa_id INTEGER, is_false_positive INTEGER NOT NULL, created_at TEXT);
CREATE INDEX IF NOT EXISTS ix_scans_domain ON scans(domain);
CREATE INDEX IF NOT EXISTS ix_findings_scan ON findings(scan_id);
"""


def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with conn() as c:
        c.executescript(SCHEMA)


def now():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def new_api_key():
    return "dg_" + secrets.token_urlsafe(24)


def save_scan(user_id, url, domain, source, score, findings, pages=1):
    with conn() as c:
        cur = c.execute("INSERT INTO scans(user_id,url,domain,source,score,total,pages,created_at) VALUES(?,?,?,?,?,?,?,?)",
                        (user_id, url, domain, source, score, len(findings), pages, now()))
        sid = cur.lastrowid
        for f in findings:
            cur = c.execute("INSERT INTO findings(scan_id,ccpa_id,category,label,severity,text,detected_by,page_url) VALUES(?,?,?,?,?,?,?,?)",
                            (sid, f.get("ccpa_id"), f["category"], f["label"], f["severity"], f["text"],
                             f["detected_by"], f.get("page_url")))
            f["id"] = cur.lastrowid
    return sid
