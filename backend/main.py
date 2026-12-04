import os
import time
import sqlite3
from decimal import Decimal
from datetime import date, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import sqlglot
from sqlglot import exp

from db import get_connection, get_schema, run_query
from ai import generate_sql, fix_sql

app = FastAPI(title="AI SQL Generator")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_DB = os.path.join(BASE_DIR, "history.db")


# ---------- History (separate SQLite file, so the MySQL user stays read-only) ----------
def init_history():
    conn = sqlite3.connect(HISTORY_DB)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT, sql TEXT, success INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)"""
    )
    conn.commit()
    conn.close()


def save_history(question, sql, success):
    conn = sqlite3.connect(HISTORY_DB)
    conn.execute(
        "INSERT INTO history (question, sql, success) VALUES (?, ?, ?)",
        (question, sql, 1 if success else 0),
    )
    conn.commit()
    conn.close()


init_history()


# ---------- Safety layer ----------
BLOCKED = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
           exp.Alter, exp.Command, exp.TruncateTable)


def validate_sql(sql):
    """Returns (True, '') if safe, else (False, reason)."""
    try:
        statements = sqlglot.parse(sql, read="mysql")
    except Exception as e:
        return False, f"Could not parse SQL: {e}"

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        return False, "Only one SQL statement is allowed."

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery)):
        return False, "Only SELECT queries are allowed."
    if tree.find(*BLOCKED):
        return False, "Query contains a blocked operation."
    if tree.args.get("into"):
        return False, "SELECT ... INTO is not allowed."
    return True, ""


# ---------- Helpers ----------
def to_json_value(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return str(v)
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="ignore")
    return v


def get_schema_dict():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, COLUMN_KEY
           FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s
           ORDER BY TABLE_NAME, ORDINAL_POSITION""",
        (os.getenv("DB_NAME"),),
    )
    tables = {}
    for t, c, ty, key in cur.fetchall():
        tables.setdefault(t, []).append({"name": c, "type": ty, "key": key})
    cur.close()
    conn.close()
    return tables


# ---------- API ----------
class Ask(BaseModel):
    question: str
    previous_question: str = ""
    previous_sql: str = ""


CACHE = {}


@app.post("/ask")
def ask(body: Ask):
    question = body.question.strip()
    if not question:
        return {"success": False, "error": "Please type a question."}

    cache_key = question.lower()
    if not body.previous_sql and cache_key in CACHE:
        return CACHE[cache_key]

    try:
        schema = get_schema()
        context = ""
        if body.previous_sql:
            context = (f"Previous question: {body.previous_question}\n"
                       f"Previous SQL: {body.previous_sql}\n"
                       "If the new question is a follow-up, modify the previous SQL.\n")
        sql, explanation = generate_sql(question, schema, context)
    except Exception as e:
        return {"success": False, "error": f"AI error: {e}"}

    fixed = False
    last_error = ""

    for attempt in range(3):  # first try + up to 2 auto-fixes
        ok, reason = validate_sql(sql)
        if not ok:
            save_history(question, sql, False)
            return {"success": False, "sql": sql, "error": f"Blocked by safety layer: {reason}"}

        try:
            start = time.time()
            columns, rows = run_query(sql)
            elapsed = round((time.time() - start) * 1000, 1)

            save_history(question, sql, True)
            result = {
                "success": True,
                "sql": sql,
                "explanation": explanation or "Explanation not available.",
                "columns": columns,
                "rows": [[to_json_value(v) for v in r] for r in rows],
                "row_count": len(rows),
                "time_ms": elapsed,
                "auto_fixed": fixed,
            }
            if not body.previous_sql:
                CACHE[cache_key] = result
            return result
        except Exception as e:
            last_error = str(e)
            if attempt == 2:
                break
            try:
                sql, explanation = fix_sql(question, sql, last_error, schema)
                fixed = True
            except Exception as ai_err:
                last_error = f"{last_error} | AI fix failed: {ai_err}"
                break

    save_history(question, sql, False)
    return {"success": False, "sql": sql, "error": f"Query failed: {last_error}"}


@app.get("/schema")
def schema_endpoint():
    return get_schema_dict()


@app.get("/history")
def history_endpoint():
    conn = sqlite3.connect(HISTORY_DB)
    rows = conn.execute(
        "SELECT id, question, sql, success, created_at FROM history ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return [{"id": r[0], "question": r[1], "sql": r[2], "success": bool(r[3]), "time": r[4]} for r in rows]


@app.delete("/history")
def clear_history():
    conn = sqlite3.connect(HISTORY_DB)
    conn.execute("DELETE FROM history")
    conn.commit()
    conn.close()
    return {"cleared": True}


# ---------- Dashboard, data explorer, stats ----------
def fetch_rows(sql, params=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    cols = [c[0] for c in cur.description]
    rows = [[to_json_value(v) for v in r] for r in cur.fetchall()]
    cur.close()
    conn.close()
    return cols, rows


def one(sql):
    return fetch_rows(sql)[1][0][0]


@app.get("/api/dashboard")
def api_dashboard():
    try:
        sales = ("FROM orders o JOIN order_items oi ON o.order_id = oi.order_id "
                 "WHERE o.status <> 'Cancelled'")
        return {
            "kpi": {
                "customers": one("SELECT COUNT(*) FROM customers"),
                "orders": one("SELECT COUNT(*) FROM orders"),
                "products": one("SELECT COUNT(*) FROM products"),
                "employees": one("SELECT COUNT(*) FROM employees"),
                "revenue": one("SELECT COALESCE(SUM(oi.quantity * oi.unit_price), 0) " + sales),
            },
            "monthly": fetch_rows(
                "SELECT DATE_FORMAT(o.order_date, '%Y-%m') AS ym, "
                "ROUND(SUM(oi.quantity * oi.unit_price), 0) " + sales +
                " GROUP BY ym ORDER BY ym")[1],
            "category": fetch_rows(
                "SELECT c.category_name, ROUND(SUM(oi.quantity * oi.unit_price), 0) AS total "
                "FROM categories c JOIN products p ON c.category_id = p.category_id "
                "JOIN order_items oi ON p.product_id = oi.product_id "
                "JOIN orders o ON oi.order_id = o.order_id WHERE o.status <> 'Cancelled' "
                "GROUP BY c.category_name ORDER BY total DESC")[1],
            "status": fetch_rows(
                "SELECT status, COUNT(*) FROM orders GROUP BY status ORDER BY 2 DESC")[1],
            "payments": fetch_rows(
                "SELECT method, COUNT(*) FROM payments GROUP BY method ORDER BY 2 DESC")[1],
            "top_customers": fetch_rows(
                "SELECT c.name, ROUND(SUM(oi.quantity * oi.unit_price), 0) AS total "
                "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
                "JOIN order_items oi ON o.order_id = oi.order_id WHERE o.status <> 'Cancelled' "
                "GROUP BY c.customer_id, c.name ORDER BY total DESC LIMIT 5")[1],
            "salary": fetch_rows(
                "SELECT d.dept_name, ROUND(AVG(e.salary), 0) FROM departments d "
                "JOIN employees e ON d.dept_id = e.dept_id GROUP BY d.dept_name ORDER BY 2 DESC")[1],
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/tables")
def api_tables():
    schema = get_schema_dict()
    return [{"name": t, "columns": len(cols), "rows": one(f"SELECT COUNT(*) FROM `{t}`")}
            for t, cols in schema.items()]


@app.get("/api/table/{name}")
def api_table(name: str, page: int = 1, size: int = 15, search: str = "",
              sort: str = "", order: str = "asc"):
    schema = get_schema_dict()
    if name not in schema:  # whitelist: only real table names are ever used in SQL
        return {"error": "Unknown table"}
    cols = [c["name"] for c in schema[name]]
    size = max(1, min(size, 100))
    page = max(1, page)

    where, params = "", []
    if search.strip():
        where = " WHERE " + " OR ".join(f"CAST(`{c}` AS CHAR) LIKE %s" for c in cols)
        params = [f"%{search.strip()}%"] * len(cols)

    order_sql = ""
    if sort in cols:
        order_sql = f" ORDER BY `{sort}` {'DESC' if order.lower() == 'desc' else 'ASC'}"

    total = fetch_rows(f"SELECT COUNT(*) FROM `{name}`{where}", tuple(params) or None)[1][0][0]
    col_names, rows = fetch_rows(
        f"SELECT * FROM `{name}`{where}{order_sql} LIMIT %s OFFSET %s",
        tuple(params + [size, (page - 1) * size]))
    return {"columns": col_names, "rows": rows, "total": total, "page": page, "size": size}


@app.get("/api/stats")
def api_stats():
    conn = sqlite3.connect(HISTORY_DB)
    total = conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
    ok = conn.execute("SELECT COUNT(*) FROM history WHERE success = 1").fetchone()[0]
    daily = conn.execute(
        "SELECT substr(created_at, 1, 10) AS d, COUNT(*) FROM history "
        "GROUP BY d ORDER BY d DESC LIMIT 7").fetchall()
    conn.close()
    return {"total": total, "success": ok, "failed": total - ok,
            "daily": [[d, n] for d, n in daily]}

# Serves the frontend folder at http://127.0.0.1:8000/
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")
if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")