# CW Consultants – Candidate Registration System

A Flask + MongoDB app for registering visa candidates. It reads passport/NIC details with OCR (a TensorFlow CNN plus Tesseract) and tracks payments, documents and follow-ups.

## Run locally (Windows)
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
copy .env.example .env      # then edit: APP_ENV=development, MONGO_URI=mongomock://,
                            # DEV_ADMIN_USER / DEV_ADMIN_PASSWORD for a seeded test admin
.venv\Scripts\python dev_server.py
```
Open http://localhost:5000. `mongomock://` uses an in-memory database that is wiped on restart. Use a real `MONGO_URI` to keep data. Install Tesseract (`winget install UB-Mannheim.TesseractOCR`) to enable passport text OCR.

## Create an admin (real database)
```powershell
.venv\Scripts\flask --app app auth create-admin admin --name "Administrator"
```

## Security features
- Login is required for every page. Users are stored in MongoDB with hashed passwords and have an `admin` or `staff` role. Admins manage users under **Manage Users**.
- CSRF protection on every form and AJAX call. Logins are rate-limited.
- Uploads are stored outside `static/`, get random file names and have their content checked. They are served only to logged-in users through `/media/...`.
- Security headers (CSP, HSTS, X-Frame-Options and more), secure session cookies, and `no-store` caching for pages that contain personal data.

## Deploy
See [DEPLOYMENT.md](DEPLOYMENT.md).
