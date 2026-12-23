"""Create or update the database tables and the limited job user. Run it on YOUR computer only.

  .\\.venv\\Scripts\\python.exe scripts\\db_setup.py            (tables + job user + API user)
  .\\.venv\\Scripts\\python.exe scripts\\db_setup.py --check    (show table counts and the job user's rights)

Reads from .env (never printed):
  DATABASE_ADMIN_URL      owner connection (local Docker, or later the Neon owner role)
  KALKIHAWA_JOB_PASSWORD  password for the limited user "kalkihawa_job" (SELECT and INSERT only)
  KALKIHAWA_API_PASSWORD  password for the read-only API user "kalkihawa_api" (SELECT only)
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kalkihawa.live_db import (  # noqa: E402
    API_ROLE, JOB_ROLE, TABLES, VIEWS, apply_schema, connect, setup_api_role, setup_job_role)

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
    passwords = {name: os.getenv(name) for name in ("KALKIHAWA_JOB_PASSWORD", "KALKIHAWA_API_PASSWORD")}
    for name, password in passwords.items():
        if not password or len(password) < 16:
            sys.exit(f"{name} must be set in .env (at least 16 characters).")
    apply_schema(conn)
    setup_job_role(conn, passwords["KALKIHAWA_JOB_PASSWORD"])
    setup_api_role(conn, passwords["KALKIHAWA_API_PASSWORD"])
    print(f"Schema applied (db/schema.sql). Job user '{JOB_ROLE}' created/updated with SELECT and INSERT only.")
    print(f"API user '{API_ROLE}' created/updated with SELECT only (read-only sessions).")
for table in TABLES:
    count = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    rights = [conn.execute(
        "SELECT string_agg(privilege_type, ', ' ORDER BY privilege_type) FROM information_schema.role_table_grants "
        "WHERE grantee = %s AND table_name = %s", [role, table]).fetchone()[0] for role in (JOB_ROLE, API_ROLE)]
    print(f"  {table:17s} rows {count:6d}   {JOB_ROLE} may: {str(rights[0]):14s}  {API_ROLE} may: {rights[1]}")
for view in VIEWS:
    print(f"  {view:22s} (view) rows {conn.execute(f'SELECT count(*) FROM {view}').fetchone()[0]}")
conn.close()
