import os
import re
import json
import uuid
from pathlib import Path

import fitz
import mysql.connector
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "development-only-change-me")
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
CORS(app, resources={r"/api/*": {"origins": ["http://localhost:5173", "http://127.0.0.1:5173"]}})

PATTERNS = [
    ("Email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), 20),
    ("Phone", re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"), 20),
    ("PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.IGNORECASE), 30),
    ("Aadhaar-like number", re.compile(r"(?<!\d)(?:\d{4}[\s-]?){2}\d{4}(?!\d)"), 30),
]

def db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "privacyshield"),
    )

def extract_text(path, file_type):
    if file_type == "txt":
        return path.read_text(encoding="utf-8", errors="replace")
    doc = fitz.open(path)
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()

def mask_value(value):
    if "@" in value:
        name, domain = value.split("@", 1)
        return (name[:1] + "***@" + domain) if name else "***@" + domain
    digits = re.sub(r"\D", "", value)
    if len(digits) >= 4:
        return ("*" * (len(digits) - 4)) + digits[-4:]
    return value[:1] + "***"

def find_pii(text):
    findings = []
    for label, pattern, weight in PATTERNS:
        for match in pattern.finditer(text):
            findings.append({
                "type": label,
                "value": match.group(0),
                "masked": mask_value(match.group(0)),
                "start": match.start(),
                "end": match.end(),
                "weight": weight,
            })
    findings.sort(key=lambda item: item["start"])
    return findings

def calculate_risk(findings):
    # Simple demo heuristic, not a formal security or compliance score.
    return min(100, sum(item["weight"] for item in findings))

@app.get("/api/health")
def health():
    try:
        conn = db_connection()
        conn.close()
        return jsonify({"status": "ok", "database": "connected"})
    except mysql.connector.Error as exc:
        return jsonify({"status": "degraded", "database": "unavailable", "message": str(exc)}), 503

@app.get("/api/history")
def history():
    try:
        conn = db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT id, original_filename, file_type, risk_score,
                   JSON_LENGTH(findings_json) AS finding_count, created_at
            FROM scans ORDER BY id DESC LIMIT 20
        """)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        for row in rows:
            row["created_at"] = row["created_at"].isoformat()
        return jsonify(rows)
    except mysql.connector.Error as exc:
        return jsonify({"error": "Could not load scan history.", "details": str(exc)}), 500

@app.post("/api/scan")
def scan():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Choose a PDF or TXT file."}), 400

    original_name = secure_filename(uploaded.filename)
    extension = Path(original_name).suffix.lower().lstrip(".")
    if extension not in {"pdf", "txt"}:
        return jsonify({"error": "Only PDF and TXT files are supported."}), 400

    stored_name = f"{uuid.uuid4().hex}.{extension}"
    stored_path = UPLOAD_DIR / stored_name
    uploaded.save(stored_path)

    try:
        text = extract_text(stored_path, extension)
        findings = find_pii(text)
        risk_score = calculate_risk(findings)
        # Never return raw matched values to the browser.
        public_findings = [
            {"type": item["type"], "masked": item["masked"], "weight": item["weight"]}
            for item in findings
        ]

        conn = db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO scans
               (original_filename, stored_filename, file_type, risk_score, findings_json)
               VALUES (%s, %s, %s, %s, %s)""",
            (original_name, stored_name, extension, risk_score, json.dumps(findings)),
        )
        scan_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({
            "id": scan_id,
            "filename": original_name,
            "file_type": extension,
            "risk_score": risk_score,
            "finding_count": len(findings),
            "findings": public_findings,
            "message": "Scan completed. Review every finding before sharing the document."
        }), 201
    except Exception as exc:
        if stored_path.exists():
            stored_path.unlink()
        app.logger.exception("Scan failed")
        return jsonify({"error": "Could not scan this file. Check that the PDF contains selectable text.", "details": str(exc)}), 500

def get_scan(scan_id):
    conn = db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM scans WHERE id = %s", (scan_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row

@app.get("/api/scans/<int:scan_id>")
def scan_details(scan_id):
    try:
        row = get_scan(scan_id)
        if not row:
            return jsonify({"error": "Scan not found."}), 404
        findings = json.loads(row["findings_json"]) if isinstance(row["findings_json"], str) else row["findings_json"]
        return jsonify({
            "id": row["id"],
            "filename": row["original_filename"],
            "risk_score": row["risk_score"],
            "findings": [{"type": f["type"], "masked": f["masked"]} for f in findings],
        })
    except mysql.connector.Error as exc:
        return jsonify({"error": "Database error.", "details": str(exc)}), 500

@app.get("/api/scans/<int:scan_id>/redacted")
def download_redacted(scan_id):
    try:
        row = get_scan(scan_id)
        if not row:
            return jsonify({"error": "Scan not found."}), 404
        source = UPLOAD_DIR / row["stored_filename"]
        if not source.exists():
            return jsonify({"error": "Original upload is no longer available."}), 404

        findings = json.loads(row["findings_json"]) if isinstance(row["findings_json"], str) else row["findings_json"]
        output = UPLOAD_DIR / f"redacted_{row['stored_filename']}"

        if row["file_type"] == "txt":
            content = source.read_text(encoding="utf-8", errors="replace")
            for item in sorted(findings, key=lambda f: f["start"], reverse=True):
                content = content[:item["start"]] + "[REDACTED]" + content[item["end"]:]
            output.write_text(content, encoding="utf-8")
            mimetype = "text/plain"
        else:
            doc = fitz.open(source)
            try:
                for page in doc:
                    page_text = page.get_text("text")
                    page_findings = find_pii(page_text)
                    for item in page_findings:
                        # Search exact detected text on this page; redact matching selectable text.
                        for rect in page.search_for(item["value"]):
                            page.add_redact_annot(rect, fill=(0, 0, 0))
                    page.apply_redactions()
                doc.save(output, garbage=4, deflate=True)
            finally:
                doc.close()
            mimetype = "application/pdf"

        return send_file(output, as_attachment=True,
                         download_name=f"redacted_{row['original_filename']}",
                         mimetype=mimetype)
    except Exception as exc:
        app.logger.exception("Redaction failed")
        return jsonify({"error": "Could not generate redacted file.", "details": str(exc)}), 500

@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "File is too large. Maximum upload size is 10 MB."}), 413

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
