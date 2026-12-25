# PrivacyShield — One-day MVP

PrivacyShield scans searchable PDF and TXT files for common PII patterns, reports masked findings and risk, stores scan summaries in MySQL, and creates redacted downloads.

## Requirements
- Windows 11
- Python 3.10+
- Node.js 20+
- MySQL Server 8+

## 1. MySQL setup
Open MySQL Workbench and run `backend/schema.sql`.

## 2. Backend setup (PowerShell)
```powershell
cd PrivacyShield\backend
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```
Edit `.env` and set your MySQL username/password/database. Then:
```powershell
python app.py
```
Backend: http://127.0.0.1:5000

If PowerShell blocks activation, use:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```
Or skip activation and run `venv\Scripts\python.exe -m pip install -r requirements.txt`.

## 3. Frontend setup (new PowerShell terminal)
```powershell
cd PrivacyShield\frontend
npm install
npm run dev
```
Open the URL Vite prints, usually http://localhost:5173.

## 4. Test
Upload a TXT file containing dummy test values such as:
```
Contact: demo.person@example.com
Phone: 9876543210
PAN: ABCDE1234F
Aadhaar-like number: 1234 5678 9012
```
Use fictional test data only. Check findings, risk score, history and redacted download.

## API
- `GET /api/health`
- `GET /api/history`
- `POST /api/scan` — multipart form field `file`
- `GET /api/scans/<id>`
- `GET /api/scans/<id>/redacted`

## MVP limitations and responsible use
- Regex detection can produce false positives and false negatives.
- Aadhaar detection checks a 12-digit pattern only; it does not validate Aadhaar or prove identity.
- PDF redaction supports searchable/selectable text. Image-only scans require OCR.
- Redacted PDF generation uses PyMuPDF text search and redaction annotations. Review every output manually.
- This demo stores uploaded originals in `backend/uploads` and scan metadata in MySQL. Do not upload real personal, financial, government-ID or confidential documents.
- For production, add authentication, authorization, CSRF protection, rate limiting, encrypted storage, retention/deletion controls, audit logs, malware scanning, HTTPS, secret management and security testing.
