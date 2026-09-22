import sqlite3
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS investigations (id INTEGER PRIMARY KEY, case_name TEXT NOT NULL, case_number TEXT NOT NULL UNIQUE, hospital_name TEXT NOT NULL, incident_type TEXT, description TEXT, status TEXT DEFAULT 'Open', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS evidence_files (id INTEGER PRIMARY KEY, investigation_id INTEGER NOT NULL, original_filename TEXT, stored_filename TEXT, file_type TEXT, file_size INTEGER, uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP, processing_status TEXT, FOREIGN KEY(investigation_id) REFERENCES investigations(id));
CREATE TABLE IF NOT EXISTS evidence_records (id INTEGER PRIMARY KEY, investigation_id INTEGER NOT NULL, evidence_file_id INTEGER, timestamp TEXT, source TEXT, event_type TEXT, user TEXT, source_ip TEXT, destination_ip TEXT, hostname TEXT, process_name TEXT, action TEXT, details TEXT, raw_record TEXT, FOREIGN KEY(investigation_id) REFERENCES investigations(id));
CREATE TABLE IF NOT EXISTS ai_claims (id INTEGER PRIMARY KEY, investigation_id INTEGER NOT NULL, claim_text TEXT, claim_category TEXT, original_confidence REAL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS claim_verifications (id INTEGER PRIMARY KEY, claim_id INTEGER NOT NULL, verification_status TEXT, verified_confidence REAL, explanation TEXT, evidence_record_ids TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(_=None):
    db = g.pop("db", None)
    if db is not None: db.close()

def init_db():
    db = get_db(); db.executescript(SCHEMA); db.commit()

def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context(): init_db()
