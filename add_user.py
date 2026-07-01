import asyncio
import uuid
import sys
from datetime import datetime, timezone
from .database import AsyncSessionLocal, engine, init_db, User
from auth import hash_password

async def add_user(name, email, password):
    print(f"Connecting to database to add user: {email}...")
    await init_db()
    
    async with AsyncSessionLocal() as session:
        # Create new user record
        new_user = User(
            user_id=f"user_{uuid.uuid4().hex[:16]}",
            email=email.lower().strip(),
            name=name,
            password_hash=hash_password(password),
            role="customer",
            auth_providers=["password"],
            created_at=datetime.utcnow()
        )
        
        session.add(new_user)
        try:
            await session.commit()
            print(f"SUCCESS: User '{name}' ({email}) created successfully.")
        except Exception as e:
            await session.rollback()
            print(f"ERROR: Could not create user. (Email might already exist). {e}")
    
    await engine.dispose()

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python add_user.py \"Name\" \"email@example.com\" \"password123\"")
    else:
        asyncio.run(add_user(sys.argv[1], sys.argv[2], sys.argv[3]))
