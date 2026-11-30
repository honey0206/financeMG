# Ledger - Personal Finance Management System

Ledger is a Flask and MySQL personal finance application built for a university DBMS project. It provides dashboard summaries, transaction and account CRUD, category and monthly budget management, and financial reports.

## Technologies

- HTML5, CSS3, Vanilla JavaScript
- Python 3 and Flask
- MySQL
- bcrypt password hashing and Flask-Session server-side sessions
- Chart.js
- `mysql-connector-python`

## Project structure

```text
DBMS Project/
├── backend/
│   ├── app.py
│   ├── database.py
│   ├── requirements.txt
│   ├── .env.example
│   └── personal_finance_db.sql
├── frontend/
│   ├── auth.html
│   ├── auth.css
│   ├── auth.js
│   ├── index.html
│   ├── style.css
│   └── app.js
├── personal_finance_db.sql
└── README.md
```

The original SQL backup is retained and is not modified.

## Database setup

1. Start MySQL Workbench/MySQL 8.
2. Import `backend/personal_finance_db.sql` or ensure the existing `personal_finance_db` database is available.
3. Do not recreate or drop the existing tables.

## Backend setup

From the project directory:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `DB_PASSWORD` and `FLASK_SECRET_KEY` in `backend\.env`. Generate a strong Flask key with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### First password for the existing account

The existing user has no password hash and is not assigned a default password. To enable the one-time setup screen:

1. Generate a separate high-entropy token using the command above and set it as `ACCOUNT_SETUP_TOKEN` in `backend\.env`.
2. Restart Flask and open `http://localhost:5000/login`.
3. Choose **Set password**, enter the existing account email, the setup token, and a new password.
4. After the password is set, remove `ACCOUNT_SETUP_TOKEN` from `.env` and restart Flask. Setup also refuses to overwrite an account that already has a password.

Passwords must contain at least 12 characters and fit bcrypt's 72-byte limit. Login sessions are stored server-side in `backend\.sessions`, expire after 12 hours, and use HttpOnly/SameSite cookies. Set `SESSION_COOKIE_SECURE=true` when serving the application over HTTPS.

Start the application:

```powershell
python app.py
```

Open `http://localhost:5000`.

## Notes

The Flask application serves the frontend directly and uses MySQL as the source of truth. Finance APIs are session-protected and scoped to the authenticated user's `user_id`. Calculated balances and budget utilization are derived from existing account, transaction, category, and budget records.
