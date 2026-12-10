import os
from datetime import timezone
from pathlib import Path

import psycopg
from flask import Flask, request
from psycopg.rows import dict_row

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
SEVERITIES = ("Low", "Medium", "High", "Critical")
STATUSES = ("New", "In Progress", "Resolved")
COLUMNS = "id, title, description, severity, status, created_at"


def connect():
    password_path = Path(os.environ.get("DB_PASSWORD_FILE", "/run/secrets/db_password"))
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ.get("DB_NAME", "incidents"),
        user=os.environ.get("DB_USER", "incident_app"),
        password=password_path.read_text(encoding="utf-8").strip(),
        connect_timeout=3,
        options="-c statement_timeout=5000",
        row_factory=dict_row,
    )


def incident_json(row):
    row["created_at"] = row["created_at"].astimezone(timezone.utc).isoformat()
    return row


@app.errorhandler(psycopg.Error)
@app.errorhandler(OSError)
def database_unavailable(_error):
    return {"error": "Incident storage is temporarily unavailable."}, 503


@app.errorhandler(413)
def request_too_large(_error):
    return {"error": "The request is too large."}, 413


@app.get("/health")
def health():
    with connect() as connection:
        connection.execute("SELECT id FROM incidents LIMIT 1")
    return {"status": "ok"}


@app.get("/api/incidents")
def list_incidents():
    with connect() as connection:
        rows = connection.execute(
            f"SELECT {COLUMNS} FROM incidents ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return {"incidents": [incident_json(row) for row in rows]}


@app.post("/api/incidents")
def create_incident():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return {"error": "Send an incident JSON object."}, 400

    title = payload.get("title")
    description = payload.get("description")
    severity = payload.get("severity")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120 or "\x00" in title:
        return {"error": "Enter a title of 1–120 characters."}, 400
    if not isinstance(description, str) or not 1 <= len(description.strip()) <= 2000 or "\x00" in description:
        return {"error": "Enter a description of 1–2,000 characters."}, 400
    if severity not in SEVERITIES:
        return {"error": "Select a valid severity."}, 400
    try:
        title.encode("utf-8")
        description.encode("utf-8")
    except UnicodeEncodeError:
        return {"error": "Enter valid Unicode text."}, 400

    with connect() as connection:
        row = connection.execute(
            f"INSERT INTO incidents (title, description, severity) VALUES (%s, %s, %s) RETURNING {COLUMNS}",
            (title.strip(), description.strip(), severity),
        ).fetchone()
    return incident_json(row), 201


@app.patch("/api/incidents/<int:incident_id>")
def change_status(incident_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or payload.get("status") not in STATUSES:
        return {"error": "Select a valid status."}, 400
    if not 1 <= incident_id <= 2_147_483_647:
        return {"error": "Incident not found."}, 404
    with connect() as connection:
        row = connection.execute(
            f"UPDATE incidents SET status = %s WHERE id = %s RETURNING {COLUMNS}",
            (payload["status"], incident_id),
        ).fetchone()
    if row is None:
        return {"error": "Incident not found."}, 404
    return incident_json(row)
