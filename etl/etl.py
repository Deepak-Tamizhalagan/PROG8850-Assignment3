# etl/etl.py
import os, csv, time
from datetime import datetime
import pymysql
from dotenv import load_dotenv

# --- env / config ------------------------------------------------------------
load_dotenv()  # reads .env if mounted; otherwise rely on env vars passed in

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "nyc311")
DB_USER = os.getenv("DB_USER", "appuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "apppass")

# CSV path defaults to the mounted file inside the container
DEFAULT_CSV = os.getenv("CSV_PATH", "/data/311_2023_01.csv")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "1000"))

EXPECTED_COLUMNS = [
    "Unique Key","Created Date","Closed Date","Agency","Complaint Type",
    "Descriptor","Borough","Incident Zip","Latitude","Longitude","Status"
]

# --- helpers -----------------------------------------------------------------
def parse_dt(s: str | None):
    if not s:
        return None
    s = s.strip()
    for fmt in ("%m/%d/%Y %I:%M:%S %p", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y %H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None  # invalid date

def clean_borough(b: str | None) -> str:
    if not b or not b.strip():
        return "UNKNOWN"
    return b.strip().upper()

def to_float(x: str | None):
    try:
        return float(x) if x not in (None, "", "NULL", "NaN") else None
    except ValueError:
        return None

def connect():
    return pymysql.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD,
        database=DB_NAME, charset="utf8mb4",
        cursorclass=pymysql.cursors.Cursor, autocommit=False
    )

def ensure_etl_runs_table():
    ddl = """
    CREATE TABLE IF NOT EXISTS etl_runs (
      run_id BIGINT AUTO_INCREMENT PRIMARY KEY,
      started_at DATETIME,
      finished_at DATETIME,
      file VARCHAR(255),
      rows_inserted INT,
      duration_seconds DECIMAL(10,2),
      rows_per_sec DECIMAL(10,2)
    );
    """
    with connect() as con, con.cursor() as cur:
        cur.execute(ddl)
        con.commit()

# --- core loader --------------------------------------------------------------
def load_csv(csv_path=DEFAULT_CSV):
    ensure_etl_runs_table()

    started = time.time()
    total_inserted = 0
    batch = []

    insert_sql = """
    INSERT INTO service_requests
      (id, created_date, closed_date, agency, complaint_type, descriptor,
       borough, incident_zip, latitude, longitude, status)
    VALUES
      (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE id = VALUES(id)  -- no-op => idempotent
    """

    with connect() as con, con.cursor() as cur, open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in EXPECTED_COLUMNS if c not in reader.fieldnames]
        if missing:
            raise RuntimeError(f"CSV missing expected columns: {missing}")

        for row in reader:
            # Unique Key -> id (skip if bad)
            try:
                uid = int((row.get("Unique Key") or "0").strip())
                if uid == 0:
                    continue
            except ValueError:
                continue

            # Parse / clean
            created = parse_dt(row.get("Created Date"))
            if created is None:
                # skip rows with invalid Created Date
                continue
            closed = parse_dt(row.get("Closed Date"))

            agency = (row.get("Agency") or "").strip()[:16]
            ctype  = (row.get("Complaint Type") or "").strip()[:128]
            desc   = (row.get("Descriptor") or "").strip()[:255]
            borough= clean_borough(row.get("Borough"))
            zipc   = (row.get("Incident Zip") or "").strip()[:16]
            lat    = to_float(row.get("Latitude"))
            lon    = to_float(row.get("Longitude"))
            status = (row.get("Status") or "").strip()[:32]

            batch.append((uid, created, closed, agency, ctype, desc,
                          borough, zipc, lat, lon, status))

            if len(batch) >= BATCH_SIZE:
                cur.executemany(insert_sql, batch)
                con.commit()
                total_inserted += len(batch)
                print(f"Inserted {total_inserted} rows…")
                batch.clear()

        # flush remainder
        if batch:
            cur.executemany(insert_sql, batch)
            con.commit()
            total_inserted += len(batch)
            batch.clear()

    duration = time.time() - started
    rps = total_inserted / duration if duration > 0 else 0.0
    print(f"Done. Inserted total {total_inserted} rows in {duration:.2f}s. (~{rps:.2f} rows/s)")

    # write ETL run record (best effort)
    try:
        with connect() as con2, con2.cursor() as cur2:
            cur2.execute(
                "INSERT INTO etl_runs (started_at, finished_at, file, rows_inserted, duration_seconds, rows_per_sec) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (datetime.fromtimestamp(started), datetime.now(), os.path.basename(csv_path),
                 total_inserted, round(duration, 2), round(rps, 2))
            )
            con2.commit()
    except Exception as e:
        print(f"[warn] failed to write etl_runs: {e}")

# --- entrypoint ---------------------------------------------------------------
if __name__ == "__main__":
    path = os.environ.get("CSV_PATH", DEFAULT_CSV)
    print(f"Loading CSV: {path}")
    load_csv(path)
