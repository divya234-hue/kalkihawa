"""Create or update the database tables and the limited job user. Run it on YOUR computer only.

  .\\.venv\\Scripts\\python.exe scripts\\db_setup.py            (tables + job user)
  .\\.venv\\Scripts\\python.exe scripts\\db_setup.py --check    (show table counts and the job user's rights)

Reads from .env (never printed):
  DATABASE_ADMIN_URL      owner connection (local Docker, or later the Neon owner role)
  KALKIHAWA_JOB_PASSWORD  password for the limited user "kalkihawa_job" (SELECT and INSERT only)
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kalkihawa.live_db import JOB_ROLE, TABLES, VIEWS, apply_schema, connect, setup_job_role  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--check", action="store_true", help="only report, change nothing")
args = parser.parse_args()

url = os.getenv("DATABASE_ADMIN_URL")
if not url:
    sys.exit("DATABASE_ADMIN_URL is not set in .env")
conn = connect(url)
host, database = conn.info.host, conn.info.dbname
print(f"Connected to database '{database}' on host '{host}' as '{conn.info.user}'.")
if not args.check:
    password = os.getenv("KALKIHAWA_JOB_PASSWORD")
    if not password or len(password) < 16:
        sys.exit("KALKIHAWA_JOB_PASSWORD must be set in .env (at least 16 characters).")
    apply_schema(conn)
    setup_job_role(conn, password)
    print(f"Schema applied (db/schema.sql). Job user '{JOB_ROLE}' created/updated with SELECT and INSERT only.")
for table in TABLES:
    count = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    rights = conn.execute(
        "SELECT string_agg(privilege_type, ', ' ORDER BY privilege_type) FROM information_schema.role_table_grants "
        "WHERE grantee = %s AND table_name = %s", [JOB_ROLE, table]).fetchone()[0]
    print(f"  {table:17s} rows {count:6d}   {JOB_ROLE} may: {rights}")
for view in VIEWS:
    print(f"  {view:22s} (view) rows {conn.execute(f'SELECT count(*) FROM {view}').fetchone()[0]}")
conn.close()
