import os
import re
import secrets
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

import bcrypt
from flask import Flask, jsonify, redirect, request, send_from_directory, session
from flask_session import Session
from mysql.connector import Error, IntegrityError

from database import cursor


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND = os.path.join(ROOT, "frontend")
app = Flask(__name__, static_folder=FRONTEND, static_url_path="")
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32),
    SESSION_TYPE="filesystem",
    SESSION_FILE_DIR=os.path.join(os.path.dirname(__file__), ".sessions"),
    SESSION_FILE_THRESHOLD=500,
    SESSION_PERMANENT=True,
    SESSION_USE_SIGNER=True,
    SESSION_COOKIE_NAME="ledger_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes"),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
)
Session(app)


def decimal(value):
    return float(value or 0)


def iso_date(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def error(message, status=400):
    return jsonify({"error": message}), status


def body_value(key, expected=int, required=True):
    data = request.get_json(silent=True) or {}
    value = data.get(key)
    if required and (value is None or value == ""):
        return None, f"{key.replace('_', ' ').title()} is required"
    if value is None or value == "":
        return None, None
    try:
        return expected(value), None
    except (TypeError, ValueError):
        return None, f"Invalid {key.replace('_', ' ')}"


@app.route("/")
def index():
    if not session.get("user_id"):
        return redirect("/login")
    return send_from_directory(FRONTEND, "index.html")


@app.route("/login")
def login_page():
    if session.get("user_id"):
        return redirect("/")
    return send_from_directory(FRONTEND, "auth.html")


@app.before_request
def protect_finance_pages_and_api():
    if request.path.startswith("/api/auth/"):
        return None
    if request.path in ("/", "/index.html") and not session.get("user_id"):
        return redirect("/login")
    if request.path.startswith("/api/") and not session.get("user_id"):
        return error("Please sign in to continue.", 401)
    return None


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.path.startswith("/api/") or request.path in ("/", "/index.html", "/login"):
        response.headers["Cache-Control"] = "no-store"
    return response


def valid_password(password):
    if not isinstance(password, str):
        return False
    try:
        encoded = password.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return len(password) >= 12 and len(encoded) <= 72


def password_matches(password, stored_hash, user_id):
    if not stored_hash:
        return False
    try:
        encoded_password = password.encode("utf-8")
        if len(encoded_password) > 72:
            return False
        return bcrypt.checkpw(encoded_password, stored_hash.encode("ascii"))
    except (UnicodeEncodeError, ValueError, TypeError):
        app.logger.warning("Stored password hash is invalid for user_id=%s", user_id)
        return False


def establish_session(user_id):
    session.clear()
    session["user_id"] = int(user_id)
    session.permanent = True
    app.session_interface.regenerate(session)


@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    if not isinstance(name, str) or not isinstance(email, str):
        return error("Name and email are required.")
    name, email = name.strip(), email.strip().lower()
    if not name or len(name) > 100:
        return error("Name must contain 1 to 100 characters.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 150:
        return error("Enter a valid email address.")
    if not valid_password(password):
        return error("Password must be at least 12 characters and no more than 72 UTF-8 bytes.")
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    with cursor() as (cur, conn):
        cur.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
            (name, email, password_hash),
        )
        conn.commit()
        return jsonify({"message": "Registration successful. Sign in to continue."}), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return error("Email and password are required.", 400)
    with cursor() as (cur, conn):
        cur.execute(
            "SELECT user_id, password_hash FROM users WHERE email=%s",
            (email.strip().lower(),),
        )
        user = cur.fetchone()
    if not user or not password_matches(password, user["password_hash"], user["user_id"]):
        return error(
            "Invalid email or password. Existing accounts may need to use password setup.",
            401,
        )
    establish_session(user["user_id"])
    return jsonify({"message": "Signed in successfully."})


@app.route("/api/auth/setup-existing", methods=["POST"])
def setup_existing_account():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")
    provided_token = data.get("setup_token")
    expected_token = app.config.get("ACCOUNT_SETUP_TOKEN") or os.getenv("ACCOUNT_SETUP_TOKEN", "")
    if (
        not isinstance(expected_token, str)
        or len(expected_token) < 32
        or not isinstance(provided_token, str)
        or not secrets.compare_digest(provided_token, expected_token)
    ):
        return error("Password setup is not enabled or the setup token is invalid.", 403)
    if not isinstance(email, str) or not valid_password(password):
        return error("Enter the account email and a valid new password.")
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    with cursor() as (cur, conn):
        cur.execute(
            "SELECT user_id FROM users WHERE email=%s AND password_hash IS NULL",
            (email.strip().lower(),),
        )
        user = cur.fetchone()
        if not user:
            return error("No passwordless account is available for that email.", 409)
        cur.execute(
            "UPDATE users SET password_hash=%s WHERE user_id=%s AND password_hash IS NULL",
            (password_hash, user["user_id"]),
        )
        if cur.rowcount != 1:
            conn.rollback()
            return error("Account password setup has already been completed.", 409)
        conn.commit()
    establish_session(user["user_id"])
    return jsonify({"message": "Password set. You are signed in."})


@app.route("/api/auth/me")
def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return error("Please sign in to continue.", 401)
    with cursor() as (cur, conn):
        cur.execute("SELECT user_id, name, email FROM users WHERE user_id=%s", (user_id,))
        user = cur.fetchone()
    if not user:
        session.clear()
        return error("Your session is no longer valid. Please sign in again.", 401)
    return jsonify(user)


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return "", 204


@app.route("/api/dashboard")
def dashboard():
    user_id = session["user_id"]
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    month_date = month + "-01"
    with cursor() as (cur, conn):
        cur.execute("""
            SELECT (
              (SELECT COALESCE(SUM(opening_balance),0) FROM accounts WHERE user_id=%s)
              + COALESCE((SELECT SUM(t.amount) FROM transactions t JOIN categories c
                 ON c.category_id=t.category_id AND c.user_id=t.user_id
                 WHERE t.user_id=%s AND c.category_type='Income'),0)
              - COALESCE((SELECT SUM(t.amount) FROM transactions t JOIN categories c
                 ON c.category_id=t.category_id AND c.user_id=t.user_id
                 WHERE t.user_id=%s AND c.category_type='Expense'),0)
            ) AS total_balance
        """, (user_id, user_id, user_id))
        balance = decimal(cur.fetchone()["total_balance"])

        cur.execute("""
            SELECT c.category_type, COALESCE(SUM(t.amount),0) total
            FROM transactions t JOIN categories c
              ON c.category_id=t.category_id AND c.user_id=t.user_id
            WHERE t.user_id=%s GROUP BY c.category_type
        """, (user_id,))
        totals = {r["category_type"]: decimal(r["total"]) for r in cur.fetchall()}

        cur.execute("""
            SELECT COALESCE(SUM(t.amount),0) total
            FROM transactions t JOIN categories c
              ON c.category_id=t.category_id AND c.user_id=t.user_id
            WHERE t.user_id=%s AND c.category_type='Expense'
              AND t.transaction_date >= %s
              AND t.transaction_date < DATE_ADD(%s, INTERVAL 1 MONTH)
        """, (user_id, month_date, month_date))
        month_expenses = decimal(cur.fetchone()["total"])

        cur.execute("""
            SELECT COALESCE(SUM(budget_amount),0) total
            FROM budgets WHERE user_id=%s AND category_id IS NULL
              AND budget_month=%s
        """, (user_id, month_date))
        overall = decimal(cur.fetchone()["total"])

        cur.execute("""
            SELECT t.transaction_id, t.transaction_date, t.description, t.amount,
                   c.category_name, c.category_type, a.account_name
            FROM transactions t
            JOIN categories c ON c.category_id=t.category_id AND c.user_id=t.user_id
            JOIN accounts a ON a.account_id=t.account_id AND a.user_id=t.user_id
            WHERE t.user_id=%s ORDER BY t.transaction_date DESC, t.transaction_id DESC LIMIT 6
        """, (user_id,))
        recent = cur.fetchall()
        for r in recent:
            r["amount"] = decimal(r["amount"])
            r["transaction_date"] = iso_date(r["transaction_date"])

    return jsonify({
        "balance": balance,
        "income": totals.get("Income", 0),
        "expenses": totals.get("Expense", 0),
        "month_expenses": month_expenses,
        "remaining_budget": overall - month_expenses,
        "recent_transactions": recent,
    })


@app.route("/api/accounts", methods=["GET", "POST"])
def accounts():
    user_id = session["user_id"]
    if request.method == "GET":
        with cursor() as (cur, conn):
            cur.execute("""
                SELECT a.account_id, a.account_name, a.account_type, a.opening_balance,
                       COALESCE(SUM(CASE WHEN c.category_type='Income' THEN t.amount ELSE 0 END),0) -
                       COALESCE(SUM(CASE WHEN c.category_type='Expense' THEN t.amount ELSE 0 END),0)
                       + a.opening_balance AS current_balance
                FROM accounts a
                LEFT JOIN transactions t ON t.account_id=a.account_id AND t.user_id=a.user_id
                LEFT JOIN categories c ON c.category_id=t.category_id AND c.user_id=a.user_id
                WHERE a.user_id=%s GROUP BY a.account_id ORDER BY a.account_name
            """, (user_id,))
            rows = cur.fetchall()
            for r in rows:
                r["opening_balance"] = decimal(r["opening_balance"])
                r["current_balance"] = decimal(r["current_balance"])
            return jsonify(rows)

    data = request.get_json(silent=True) or {}
    name = str(data.get("account_name", "")).strip()
    kind = str(data.get("account_type", "")).strip()
    try:
        opening = Decimal(str(data.get("opening_balance", 0)))
    except InvalidOperation:
        return error("Opening balance must be a valid number")
    if not name or kind not in ("Cash", "Bank", "Savings", "Other"):
        return error("Account name and a valid account type are required")
    if opening < 0:
        return error("Opening balance cannot be negative")
    with cursor() as (cur, conn):
        cur.execute("INSERT INTO accounts (user_id, account_name, account_type, opening_balance) VALUES (%s,%s,%s,%s)",
                    (user_id, name, kind, opening))
        conn.commit()
        return jsonify({"account_id": cur.lastrowid}), 201


@app.route("/api/accounts/<int:account_id>", methods=["PUT", "DELETE"])
def account_detail(account_id):
    user_id = session["user_id"]
    if request.method == "DELETE":
        with cursor() as (cur, conn):
            cur.execute("SELECT COUNT(*) count FROM transactions WHERE account_id=%s AND user_id=%s",
                        (account_id, user_id))
            if cur.fetchone()["count"]:
                return error("Cannot delete an account with existing transactions", 409)
            cur.execute("DELETE FROM accounts WHERE account_id=%s AND user_id=%s", (account_id, user_id))
            if cur.rowcount == 0:
                return error("Account not found", 404)
            conn.commit()
        return "", 204

    data = request.get_json(silent=True) or {}
    name = str(data.get("account_name", "")).strip()
    kind = str(data.get("account_type", "")).strip()
    try:
        opening = Decimal(str(data.get("opening_balance", 0)))
    except InvalidOperation:
        return error("Opening balance must be a valid number")
    if not name or kind not in ("Cash", "Bank", "Savings", "Other"):
        return error("Account name and a valid account type are required")
    if opening < 0:
        return error("Opening balance cannot be negative")
    with cursor() as (cur, conn):
        cur.execute("""
            UPDATE accounts SET account_name=%s, account_type=%s, opening_balance=%s
            WHERE account_id=%s AND user_id=%s
        """, (name, kind, opening, account_id, user_id))
        if cur.rowcount == 0:
            cur.execute("SELECT 1 FROM accounts WHERE account_id=%s AND user_id=%s", (account_id, user_id))
            if not cur.fetchone():
                return error("Account not found", 404)
        conn.commit()
    return jsonify({"account_id": account_id})


@app.route("/api/categories", methods=["GET", "POST"])
def categories():
    user_id = session["user_id"]
    if request.method == "GET":
        with cursor() as (cur, conn):
            cur.execute("SELECT category_id, category_name, category_type FROM categories WHERE user_id=%s ORDER BY category_type, category_name",
                        (user_id,))
            return jsonify(cur.fetchall())
    data = request.get_json(silent=True) or {}
    name = str(data.get("category_name", "")).strip()
    kind = str(data.get("category_type", "")).strip().title()
    if not name or kind not in ("Income", "Expense"):
        return error("Category name and type are required")
    with cursor() as (cur, conn):
        cur.execute("INSERT INTO categories (user_id, category_name, category_type) VALUES (%s,%s,%s)",
                    (user_id, name, kind))
        conn.commit()
        return jsonify({"category_id": cur.lastrowid}), 201


@app.route("/api/categories/<int:category_id>", methods=["PUT", "DELETE"])
def category_detail(category_id):
    user_id = session["user_id"]
    if request.method == "DELETE":
        with cursor() as (cur, conn):
            cur.execute("SELECT COUNT(*) c FROM transactions WHERE category_id=%s AND user_id=%s",
                        (category_id, user_id))
            if cur.fetchone()["c"]:
                return error("Cannot delete a category used by transactions", 409)
            cur.execute("SELECT COUNT(*) c FROM budgets WHERE category_id=%s AND user_id=%s",
                        (category_id, user_id))
            if cur.fetchone()["c"]:
                return error("Cannot delete a category used by budgets", 409)
            cur.execute("DELETE FROM categories WHERE category_id=%s AND user_id=%s", (category_id, user_id))
            if cur.rowcount == 0:
                return error("Category not found", 404)
            conn.commit()
        return "", 204
    data = request.get_json(silent=True) or {}
    name = str(data.get("category_name", "")).strip()
    kind = str(data.get("category_type", "")).strip().title()
    if not name or kind not in ("Income", "Expense"):
        return error("Category name and type are required")
    with cursor() as (cur, conn):
        cur.execute("SELECT COUNT(*) c FROM transactions WHERE category_id=%s AND user_id=%s",
                    (category_id, user_id))
        if cur.fetchone()["c"]:
            cur.execute("SELECT category_type FROM categories WHERE category_id=%s AND user_id=%s",
                        (category_id, user_id))
            old = cur.fetchone()
            if old and old["category_type"] != kind:
                return error("Cannot change the type of a category used by transactions", 409)
        cur.execute("UPDATE categories SET category_name=%s, category_type=%s WHERE category_id=%s AND user_id=%s",
                    (name, kind, category_id, user_id))
        if cur.rowcount == 0:
            cur.execute("SELECT 1 FROM categories WHERE category_id=%s AND user_id=%s", (category_id, user_id))
            if not cur.fetchone():
                return error("Category not found", 404)
        conn.commit()
    return jsonify({"category_id": category_id})


@app.route("/api/transactions", methods=["GET", "POST"])
def transactions():
    user_id = session["user_id"]
    if request.method == "GET":
        q = request.args.get("q", "").strip()
        kind = request.args.get("type")
        category_id = request.args.get("category_id")
        account_id = request.args.get("account_id")
        month = request.args.get("month")
        sort = request.args.get("sort", "date_desc")
        sql = """
            SELECT t.transaction_id, t.transaction_date, t.description, t.amount,
                   t.account_id, t.category_id, c.category_name, c.category_type,
                   a.account_name
            FROM transactions t
            JOIN categories c ON c.category_id=t.category_id AND c.user_id=t.user_id
            JOIN accounts a ON a.account_id=t.account_id AND a.user_id=t.user_id
            WHERE t.user_id=%s
        """
        params = [user_id]
        if q:
            sql += " AND (t.description LIKE %s OR c.category_name LIKE %s)"
            params += [f"%{q}%", f"%{q}%"]
        if kind in ("Income", "Expense"):
            sql += " AND c.category_type=%s"
            params.append(kind)
        if category_id:
            sql += " AND t.category_id=%s"
            params.append(category_id)
        if account_id:
            sql += " AND t.account_id=%s"
            params.append(account_id)
        if month:
            sql += " AND DATE_FORMAT(t.transaction_date, '%%Y-%%m')=%s"
            params.append(month)
        if sort == "amount_asc":
            sql += " ORDER BY t.amount ASC"
        elif sort == "amount_desc":
            sql += " ORDER BY t.amount DESC"
        else:
            sql += " ORDER BY t.transaction_date DESC, t.transaction_id DESC"
        with cursor() as (cur, conn):
            cur.execute(sql, params)
            rows = cur.fetchall()
            for r in rows:
                r["amount"] = decimal(r["amount"])
                r["type"] = r.pop("category_type")
                r["transaction_date"] = iso_date(r["transaction_date"])
            return jsonify(rows)

    data = request.get_json(silent=True) or {}
    try:
        amount = Decimal(str(data.get("amount")))
        account_id = int(data["account_id"])
        category_id = int(data["category_id"])
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return error("Amount, account, and category are required")
    transaction_date = str(data.get("transaction_date", "")).strip()
    description = str(data.get("description", "")).strip()
    if amount <= 0:
        return error("Amount must be greater than zero")
    try:
        date.fromisoformat(transaction_date)
    except ValueError:
        return error("A valid transaction date is required")
    with cursor() as (cur, conn):
        cur.execute("SELECT category_type FROM categories WHERE category_id=%s AND user_id=%s",
                    (category_id, user_id))
        category = cur.fetchone()
        if not category:
            return error("Invalid category", 404)
        cur.execute("SELECT account_id FROM accounts WHERE account_id=%s AND user_id=%s", (account_id, user_id))
        if not cur.fetchone():
            return error("Invalid account", 404)
        cur.execute("""
            INSERT INTO transactions (user_id, account_id, category_id, amount, transaction_date, description)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (user_id, account_id, category_id, amount, transaction_date, description or None))
        conn.commit()
        return jsonify({"transaction_id": cur.lastrowid}), 201


@app.route("/api/transactions/<int:transaction_id>", methods=["GET", "PUT", "DELETE"])
def transaction_detail(transaction_id):
    user_id = session["user_id"]
    if request.method == "DELETE":
        with cursor() as (cur, conn):
            cur.execute("DELETE FROM transactions WHERE transaction_id=%s AND user_id=%s",
                        (transaction_id, user_id))
            if cur.rowcount == 0:
                return error("Transaction not found", 404)
            conn.commit()
        return "", 204

    if request.method == "GET":
        with cursor() as (cur, conn):
            cur.execute("""
                SELECT t.transaction_id, t.account_id, t.category_id, t.amount,
                       t.transaction_date, t.description, c.category_type
                FROM transactions t JOIN categories c
                  ON c.category_id=t.category_id AND c.user_id=t.user_id
                WHERE t.transaction_id=%s AND t.user_id=%s
            """, (transaction_id, user_id))
            row = cur.fetchone()
            if not row:
                return error("Transaction not found", 404)
            row["amount"] = decimal(row["amount"])
            row["type"] = row.pop("category_type")
            row["transaction_date"] = iso_date(row["transaction_date"])
            return jsonify(row)

    data = request.get_json(silent=True) or {}
    try:
        amount = Decimal(str(data.get("amount")))
        account_id = int(data["account_id"])
        category_id = int(data["category_id"])
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return error("Amount, account, and category are required")
    transaction_date = str(data.get("transaction_date", "")).strip()
    description = str(data.get("description", "")).strip()
    if amount <= 0:
        return error("Amount must be greater than zero")
    try:
        date.fromisoformat(transaction_date)
    except ValueError:
        return error("A valid transaction date is required")
    with cursor() as (cur, conn):
        cur.execute("SELECT category_id FROM categories WHERE category_id=%s AND user_id=%s",
                    (category_id, user_id))
        if not cur.fetchone():
            return error("Invalid category", 404)
        cur.execute("SELECT account_id FROM accounts WHERE account_id=%s AND user_id=%s",
                    (account_id, user_id))
        if not cur.fetchone():
            return error("Invalid account", 404)
        cur.execute("""
            UPDATE transactions SET account_id=%s, category_id=%s, amount=%s,
            transaction_date=%s, description=%s
            WHERE transaction_id=%s AND user_id=%s
        """, (account_id, category_id, amount, transaction_date, description or None, transaction_id, user_id))
        if cur.rowcount == 0:
            cur.execute("SELECT 1 FROM transactions WHERE transaction_id=%s AND user_id=%s",
                        (transaction_id, user_id))
            if not cur.fetchone():
                return error("Transaction not found", 404)
        conn.commit()
    return jsonify({"transaction_id": transaction_id})


@app.route("/api/budgets", methods=["GET", "POST"])
def budgets():
    user_id = session["user_id"]
    month = request.args.get("month")
    if request.method == "GET":
        sql = """
            SELECT b.budget_id, b.category_id, b.budget_month, b.budget_amount,
                   c.category_name
            FROM budgets b LEFT JOIN categories c
              ON c.category_id=b.category_id AND c.user_id=b.user_id
            WHERE b.user_id=%s
        """
        params = [user_id]
        if month:
            sql += " AND b.budget_month=%s"
            params.append(month + "-01")
        sql += " ORDER BY b.budget_month DESC, c.category_name"
        with cursor() as (cur, conn):
            cur.execute(sql, params)
            rows = cur.fetchall()
            for r in rows:
                r["budget_amount"] = decimal(r["budget_amount"])
                r["budget_month"] = iso_date(r["budget_month"])
            return jsonify(rows)

    data = request.get_json(silent=True) or {}
    try:
        amount = Decimal(str(data.get("budget_amount")))
        month = str(data["budget_month"]).strip()
        date.fromisoformat(month + "-01")
    except (KeyError, ValueError, TypeError, InvalidOperation):
        return error("Budget month and amount are required")
    category_id = data.get("category_id")
    if category_id in ("", None):
        category_id = None
    else:
        category_id = int(category_id)
    if amount <= 0:
        return error("Budget amount must be greater than zero")
    with cursor() as (cur, conn):
        budget_date = month + "-01"
        if category_id:
            cur.execute("SELECT category_id, category_type FROM categories WHERE category_id=%s AND user_id=%s",
                        (category_id, user_id))
            cat = cur.fetchone()
            if not cat or cat["category_type"] != "Expense":
                return error("Category must be a valid expense category")
            cur.execute("SELECT budget_id FROM budgets WHERE user_id=%s AND category_id=%s AND budget_month=%s",
                        (user_id, category_id, budget_date))
            if cur.fetchone():
                return error("A budget already exists for this category and month", 409)
        else:
            cur.execute("SELECT budget_id FROM budgets WHERE user_id=%s AND category_id IS NULL AND budget_month=%s",
                        (user_id, budget_date))
            if cur.fetchone():
                return error("An overall budget already exists for this month", 409)
        cur.execute("""
            INSERT INTO budgets (user_id, category_id, budget_month, budget_amount)
            VALUES (%s,%s,%s,%s)
        """, (user_id, category_id, budget_date, amount))
        conn.commit()
        return jsonify({"budget_id": cur.lastrowid}), 201


@app.route("/api/budgets/<int:budget_id>", methods=["PUT", "DELETE"])
def budget_detail(budget_id):
    user_id = session["user_id"]
    if request.method == "DELETE":
        with cursor() as (cur, conn):
            cur.execute("DELETE FROM budgets WHERE budget_id=%s AND user_id=%s", (budget_id, user_id))
            if cur.rowcount == 0:
                return error("Budget not found", 404)
            conn.commit()
        return "", 204
    data = request.get_json(silent=True) or {}
    try:
        amount = Decimal(str(data.get("budget_amount")))
        month = str(data["budget_month"]).strip()
        date.fromisoformat(month + "-01")
    except (KeyError, ValueError, TypeError, InvalidOperation):
        return error("Budget month and amount are required")
    category_id = data.get("category_id")
    category_id = None if category_id in ("", None) else int(category_id)
    if amount <= 0:
        return error("Budget amount must be greater than zero")
    budget_date = month + "-01"
    with cursor() as (cur, conn):
        if category_id:
            cur.execute("SELECT category_type FROM categories WHERE category_id=%s AND user_id=%s",
                        (category_id, user_id))
            cat = cur.fetchone()
            if not cat or cat["category_type"] != "Expense":
                return error("Category must be a valid expense category")
            cur.execute("SELECT budget_id FROM budgets WHERE user_id=%s AND category_id=%s AND budget_month=%s AND budget_id<>%s",
                        (user_id, category_id, budget_date, budget_id))
            if cur.fetchone():
                return error("A budget already exists for this category and month", 409)
        else:
            cur.execute("SELECT budget_id FROM budgets WHERE user_id=%s AND category_id IS NULL AND budget_month=%s AND budget_id<>%s",
                        (user_id, budget_date, budget_id))
            if cur.fetchone():
                return error("An overall budget already exists for this month", 409)
        cur.execute("""
            UPDATE budgets SET category_id=%s, budget_month=%s, budget_amount=%s
            WHERE budget_id=%s AND user_id=%s
        """, (category_id, budget_date, amount, budget_id, user_id))
        if cur.rowcount == 0:
            cur.execute("SELECT 1 FROM budgets WHERE budget_id=%s AND user_id=%s", (budget_id, user_id))
            if not cur.fetchone():
                return error("Budget not found", 404)
        conn.commit()
    return jsonify({"budget_id": budget_id})


@app.route("/api/budgets/utilization")
def budget_utilization():
    user_id = session["user_id"]
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    month_date = month + "-01"
    with cursor() as (cur, conn):
        cur.execute("""
            SELECT b.budget_id, b.category_id, b.budget_month, b.budget_amount,
                   c.category_name
            FROM budgets b LEFT JOIN categories c
              ON c.category_id=b.category_id AND c.user_id=b.user_id
            WHERE b.user_id=%s AND b.budget_month=%s
        """, (user_id, month_date))
        rows = cur.fetchall()
        for r in rows:
            allocated = decimal(r["budget_amount"])
            if r["category_id"]:
                cur.execute("""
                    SELECT COALESCE(SUM(t.amount),0) actual
                    FROM transactions t JOIN categories c
                      ON c.category_id=t.category_id AND c.user_id=t.user_id
                    WHERE t.user_id=%s AND t.category_id=%s AND c.category_type='Expense'
                      AND t.transaction_date >= %s
                      AND t.transaction_date < DATE_ADD(%s, INTERVAL 1 MONTH)
                """, (user_id, r["category_id"], month_date, month_date))
            else:
                cur.execute("""
                    SELECT COALESCE(SUM(t.amount),0) actual
                    FROM transactions t JOIN categories c
                      ON c.category_id=t.category_id AND c.user_id=t.user_id
                    WHERE t.user_id=%s AND c.category_type='Expense'
                      AND t.transaction_date >= %s
                      AND t.transaction_date < DATE_ADD(%s, INTERVAL 1 MONTH)
                """, (user_id, month_date, month_date))
            actual = decimal(cur.fetchone()["actual"])
            r["budget_amount"] = allocated
            r["budget_month"] = iso_date(r["budget_month"])
            r["actual_expenses"] = actual
            r["remaining_budget"] = allocated - actual
            r["percentage_used"] = round(actual / allocated * 100, 2) if allocated else 0
            r["status"] = "Budget Exceeded" if actual > allocated else "Within Budget"
        return jsonify(rows)


@app.route("/api/reports")
def reports():
    user_id = session["user_id"]
    month = request.args.get("month")
    year = request.args.get("year")
    if month:
        month_date = month + "-01"
        start = month_date
        end_sql = "DATE_ADD(%s, INTERVAL 1 MONTH)"
        params = [start]
    else:
        year = year or str(date.today().year)
        start = year + "-01-01"
        end_sql = "DATE_ADD(%s, INTERVAL 1 YEAR)"
        params = [start]
    with cursor() as (cur, conn):
        cur.execute("""
            SELECT c.category_type, COALESCE(SUM(t.amount),0) total
            FROM transactions t JOIN categories c
              ON c.category_id=t.category_id AND c.user_id=t.user_id
            WHERE t.user_id=%s AND t.transaction_date >= %s
              AND t.transaction_date < """ + end_sql + """
            GROUP BY c.category_type
        """, [user_id, start, start])
        totals = {r["category_type"]: decimal(r["total"]) for r in cur.fetchall()}

        cur.execute("""
            SELECT c.category_name, COALESCE(SUM(t.amount),0) total
            FROM transactions t JOIN categories c
              ON c.category_id=t.category_id AND c.user_id=t.user_id
            WHERE t.user_id=%s AND c.category_type='Expense'
              AND t.transaction_date >= %s AND t.transaction_date < """ + end_sql + """
            GROUP BY c.category_id, c.category_name ORDER BY total DESC
        """, [user_id, start, start])
        category_expenses = cur.fetchall()
        for r in category_expenses:
            r["total"] = decimal(r["total"])

        cur.execute("""
            SELECT DATE_FORMAT(t.transaction_date,'%%Y-%%m') month,
                   c.category_type, COALESCE(SUM(t.amount),0) total
            FROM transactions t JOIN categories c
              ON c.category_id=t.category_id AND c.user_id=t.user_id
            WHERE t.user_id=%s AND t.transaction_date >= %s
              AND t.transaction_date < """ + end_sql + """
            GROUP BY month,c.category_type ORDER BY month
        """, [user_id, start, start])
        monthly = cur.fetchall()
        for r in monthly:
            r["total"] = decimal(r["total"])

        cur.execute("""
            SELECT a.account_id, a.account_name, a.opening_balance,
                   COALESCE(SUM(CASE WHEN c.category_type='Income' THEN t.amount ELSE 0 END),0) -
                   COALESCE(SUM(CASE WHEN c.category_type='Expense' THEN t.amount ELSE 0 END),0)
                   + a.opening_balance current_balance
            FROM accounts a
            LEFT JOIN transactions t ON t.account_id=a.account_id AND t.user_id=a.user_id
            LEFT JOIN categories c ON c.category_id=t.category_id AND c.user_id=a.user_id
            WHERE a.user_id=%s GROUP BY a.account_id ORDER BY a.account_name
        """, (user_id,))
        accounts = cur.fetchall()
        for r in accounts:
            r["opening_balance"] = decimal(r["opening_balance"])
            r["current_balance"] = decimal(r["current_balance"])

    income = totals.get("Income", 0)
    expenses = totals.get("Expense", 0)
    return jsonify({
        "income": income,
        "expenses": expenses,
        "savings": income - expenses,
        "category_expenses": category_expenses,
        "monthly": monthly,
        "accounts": accounts,
    })


@app.errorhandler(IntegrityError)
def integrity_error(error):
    return jsonify({"error": "Duplicate record or database constraint violation"}), 409


@app.errorhandler(Error)
def database_error(error):
    app.logger.exception("Database error")
    if error.errno == 1045:
        message = "Database authentication failed. Verify backend/.env credentials and restart Flask."
    elif error.errno == 1049:
        message = "The configured MySQL database was not found."
    else:
        message = "Database operation failed. Check the Flask terminal for diagnostic details."
    return jsonify({"error": message}), 500


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
