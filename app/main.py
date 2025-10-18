# app/main.py
import os
import urllib.parse
from datetime import datetime
from flask import Flask, request, render_template, url_for
import pymysql

app = Flask(__name__)

# ---- DB config (via .env or defaults from docker-compose) -------------------
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "nyc311")
DB_USER = os.getenv("DB_USER", "appuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "apppass")

def get_conn():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )

# ---- Basic routes ------------------------------------------------------------
@app.get("/")
def home():
    return "NYC311 App is running. ✅  |  Try /search or /aggregate"

@app.get("/health")
def health():
    return {"status": "ok", "ts": datetime.utcnow().isoformat() + "Z"}

@app.get("/dbcheck")
def dbcheck():
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS rows_loaded FROM service_requests;")
        row = cur.fetchone()
    return f"DB OK. rows_loaded={row['rows_loaded']}"

# ---- Aggregate (complaints per borough) -------------------------------------
@app.get("/aggregate")
def aggregate():
    sql = """
      SELECT borough, COUNT(*) AS total
      FROM service_requests
      GROUP BY borough
      ORDER BY total DESC;
    """
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql)
        rows = cur.fetchall()
    return render_template("aggregate.html", rows=rows)

# ---- Helpers for the search page --------------------------------------------
def get_options():
    """Dropdown data for boroughs and complaint types."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT DISTINCT borough FROM service_requests ORDER BY borough;")
        boroughs = cur.fetchall()
        cur.execute("SELECT DISTINCT complaint_type FROM service_requests ORDER BY complaint_type;")
        ctypes = cur.fetchall()
    return boroughs, ctypes

# ---- Search with filters + pagination ---------------------------------------
@app.get("/search")
def search():
    # Filters (defaults to Jan 2023 since that’s our dataset slice)
    start = request.args.get("start") or "2023-01-01"
    end   = request.args.get("end") or "2023-01-31"
    borough = request.args.get("borough") or None
    ctype   = request.args.get("ctype") or None

    # Pagination
    page = max(int(request.args.get("page", 1)), 1)
    per_page = 10
    offset = (page - 1) * per_page

    # Build WHERE clause safely
    where = ["created_date BETWEEN %s AND %s"]
    args = [start, end]
    if borough:
        where.append("borough = %s")
        args.append(borough)
    if ctype:
        where.append("complaint_type = %s")
        args.append(ctype)
    where_sql = " WHERE " + " AND ".join(where)

    # Query total + page of rows
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS n FROM service_requests{where_sql};", args)
        total = cur.fetchone()["n"]

        cur.execute(
            f"""
            SELECT id, created_date, borough, complaint_type, status
            FROM service_requests
            {where_sql}
            ORDER BY created_date DESC
            LIMIT %s OFFSET %s;
            """,
            args + [per_page, offset],
        )
        rows = cur.fetchall()

    pages = max((total + per_page - 1) // per_page, 1)

    # Keep the current query string minus `page` for pager links
    qsd = request.args.to_dict(flat=True)
    qsd.pop("page", None)
    qs_no_page = urllib.parse.urlencode(qsd)

    boroughs, ctypes = get_options()
    return render_template(
        "index.html",
        rows=rows,
        total=total,
        page=page,
        pages=pages,
        boroughs=boroughs,
        ctypes=ctypes,
        qs_no_page=qs_no_page,
        request=request,  # so the template can read current filters
    )

# Optional: /index alias
@app.get("/index")
def index_redirect():
    return search()

# ---- Flask entrypoint hint (container runs with `python -m flask --app main:app`) ----
# no if __name__ == "__main__": block needed for Docker; local dev can still run:
#   FLASK_APP=main:app flask run --host=0.0.0.0 --port=5000
