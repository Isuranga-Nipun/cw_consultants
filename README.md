# CW_Consultations

> Professional consulting services tailored to your business needs.

## 📌 Overview

CW_Consultations is a consulting firm dedicated to delivering strategic advice, operational improvements, and innovative solutions to clients across various industries.

## 🚀 Services

- **Business Strategy** – Market analysis, growth planning, and competitive positioning
- **Operations Consulting** – Process optimization and efficiency improvements
- **Financial Advisory** – Budgeting, forecasting, and financial planning
- **Technology Consulting** – Digital transformation and IT strategy
- **HR & Organizational Development** – Talent management and organizational design

## 🏢 About Us

We partner with businesses of all sizes — from startups to enterprises — to solve complex challenges and unlock new opportunities. Our team brings deep industry expertise and a client-first approach to every engagement.

## 📞 Contact

| Channel | Details |
|--------|---------|
| 🌐 Website | [www.cwconsultations.com](https://www.cwconsultations.com) |
| 📧 Email | info@cwconsultations.com |
| 📍 Location | Colombo, Sri Lanka |

## 📄 License

© 2026 CW_Consultations. All rights reserved.

---

# Technical Guide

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
