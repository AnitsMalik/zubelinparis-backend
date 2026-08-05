"""
setup_admin.py — Standalone script to create/update/verify the admin account in MySQL.

Usage (run from the 'parish' root directory):
    python -m backend.setup_admin                          # uses .env credentials
    python -m backend.setup_admin --email a@b.com --password Secret123   # custom
    python -m backend.setup_admin --verify                 # just check DB state

This script is independent of the server startup — it writes directly to the DB.
After running this, the admin will ALWAYS be in the database regardless of .env.
"""
import asyncio
import argparse
import os
import sys
import uuid
from datetime import datetime

# ── Load .env from backend folder first, then root ──────────────────────────
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(_THIS_DIR)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(_THIS_DIR, ".env"))   # backend/.env
    load_dotenv(os.path.join(_ROOT_DIR, ".env"))   # root .env
except ImportError:
    pass  # dotenv not installed — rely on actual env vars

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
import bcrypt

# ── DB connection ─────────────────────────────────────────────────────────────
MYSQL_URL = os.environ.get("MYSQL_URL", "mysql+aiomysql://root:root@127.0.0.1:3308/paris")

# ── Password helpers ──────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False

# ── Import ORM models ─────────────────────────────────────────────────────────
async def setup_admin(email: str, password: str, verify_only: bool = False):
    print("=" * 60)
    print("  ZUBELIN PARIS — Admin DB Setup")
    print("=" * 60)
    print(f"  DB : {MYSQL_URL.split('@')[-1]}")
    print(f"  Admin email : {email}")
    print("=" * 60)

    engine = create_async_engine(MYSQL_URL, echo=False)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    try:
        async with engine.begin() as conn:
            from sqlalchemy import text
            await conn.execute(text("SELECT 1"))   # ping
        print("[OK] Database connection OK")
    except Exception as e:
        print(f"[ERROR] Cannot connect to database: {e}")
        print()
        print("Troubleshooting:")
        print("  1. Is MySQL running?")
        print("  2. Check MYSQL_URL in backend/.env")
        print("  3. Run: python -m backend.create_db")
        await engine.dispose()
        sys.exit(1)

    # Import ORM models (using relative since we are inside the backend package)
    from database import Base, User

    # Create tables if they don't exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("[OK] Tables verified / created")

    async with SessionLocal() as session:
        # Lookup admin
        stmt = select(User).where(User.email == email.lower().strip())
        res = await session.execute(stmt)
        existing: User | None = res.scalar_one_or_none()

        if verify_only:
            print()
            if existing:
                pwd_ok = verify_password(password, existing.password_hash or "")
                print(f"[OK] Admin user FOUND in database")
                print(f"   user_id  : {existing.user_id}")
                print(f"   email    : {existing.email}")
                print(f"   name     : {existing.name}")
                print(f"   role     : {existing.role}")
                print(f"   password : {'[MATCHES]' if pwd_ok else '[DOES NOT MATCH] — run without --verify to fix'}")
            else:
                print(f"[FAIL] Admin user NOT found in database — run without --verify to create")
        else:
            if existing:
                # Update password + ensure role=admin
                pwd_ok = verify_password(password, existing.password_hash or "")
                existing.password_hash = hash_password(password)
                existing.role = "admin"
                if not existing.auth_providers or "password" not in existing.auth_providers:
                    existing.auth_providers = list(set((existing.auth_providers or []) + ["password"]))
                await session.commit()
                print()
                if pwd_ok:
                    print(f"[OK] Admin already exists — role confirmed as 'admin', password unchanged")
                else:
                    print(f"[OK] Admin found with WRONG password — password has been RESET to the provided one")
                print(f"   user_id  : {existing.user_id}")
                print(f"   email    : {existing.email}")
                print(f"   role     : admin")
            else:
                # Create fresh admin
                new_admin = User(
                    user_id=f"user_{uuid.uuid4().hex[:16]}",
                    email=email.lower().strip(),
                    name="ZUBELIN Admin",
                    password_hash=hash_password(password),
                    role="admin",
                    auth_providers=["password"],
                    created_at=datetime.utcnow(),
                )
                session.add(new_admin)
                await session.commit()
                print()
                print(f"[OK] Admin user CREATED in database")
                print(f"   user_id  : {new_admin.user_id}")
                print(f"   email    : {new_admin.email}")
                print(f"   role     : admin")

    await engine.dispose()
    print()
    print("=" * 60)
    print("  Done. You can now log in at /login with these credentials.")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Setup/verify admin account in the database")
    parser.add_argument("--email",    default=os.environ.get("ADMIN_EMAIL", "admin@zubelinparis.com"),
                        help="Admin email (default: ADMIN_EMAIL env var)")
    parser.add_argument("--password", default=os.environ.get("ADMIN_PASSWORD", "Zubelin#2026"),
                        help="Admin password (default: ADMIN_PASSWORD env var)")
    parser.add_argument("--verify",   action="store_true",
                        help="Only verify — do not modify the database")
    args = parser.parse_args()

    asyncio.run(setup_admin(
        email=args.email,
        password=args.password,
        verify_only=args.verify,
    ))


if __name__ == "__main__":
    main()
