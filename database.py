import os
import pathlib
import sys
from sqlalchemy import create_engine

BASE = pathlib.Path(__file__).resolve().parent
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/conference_db"
)

for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len(prefix):]
        break

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

def run_script(path):
    sql = pathlib.Path(path).read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.exec_driver_sql(sql)
    return sql

def create_schema():
    return run_script(BASE / "schema.sql")

def seed():
    return run_script(BASE / "seed.sql")

def reset_database():
    create_schema()
    seed()

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "reset"
    {"reset": reset_database, "schema": create_schema, "seed": seed}[action]()
    print(f"Done: {action}")