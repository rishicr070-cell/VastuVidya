"""Prepare the loopback-only Windows demo. Idempotent after the first start."""
import json
import os
import secrets

import psycopg

from backend.config import DATABASE_URL, ROOT, hash_password
from backend.seed import bootstrap, prepare

credentials_path = ROOT / ".local" / "demo-credentials.json"


def create_database():
    with psycopg.connect(DATABASE_URL, dbname="postgres", autocommit=True) as db:
        if db.execute("SELECT 1 FROM pg_database WHERE datname = 'vastuvidya'").fetchone() is None:
            db.execute("CREATE DATABASE vastuvidya")


def configure():
    create_database()
    credentials = json.loads(credentials_path.read_text()) if credentials_path.exists() else {
        "admin": secrets.token_urlsafe(18),
        "editor": secrets.token_urlsafe(18),
    }
    for account, password in credentials.items():
        os.environ[f"VASTU_{account.upper()}_PASSWORD"] = password
    with psycopg.connect(DATABASE_URL) as db:
        initialized = db.execute("SELECT to_regclass('water_structure')").fetchone()[0] is not None
    if not initialized:
        data, _ = prepare()
        bootstrap(data)
    with psycopg.connect(DATABASE_URL) as db:
        schema = (ROOT / "backend" / "schema.sql").read_text(encoding="utf-8")
        marker = "CREATE OR REPLACE TRIGGER audit_publications"
        db.execute(marker + schema.split(marker, 1)[1])
        if initialized and not credentials_path.exists():
            for account, password in credentials.items():
                db.execute("""
                  INSERT INTO app_user (username,password_hash,role) VALUES (%s,%s,%s)
                  ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash
                """, (account, hash_password(password), account))
            db.execute("DELETE FROM app_session")
    credentials_path.write_text(json.dumps(credentials, indent=2) + "\n")
    print("Local editor credentials: .local/demo-credentials.json")


if __name__ == "__main__":
    configure()

