import asyncio
import os
import uuid
from datetime import datetime, timezone
from sqlalchemy import select

# Import our database and auth helpers
# Note: Using relative imports inside a script needs care, 
# so we'll just replicate the logic or ensure PYTHONPATH is set.
from .database import AsyncSessionLocal, engine, init_db, User
from auth import hash_password

async def seed_test_user():
    print("Connecting to database...")
    # 1. Initialize tables
    await init_db()
    
    async with AsyncSessionLocal() as session:
        # 2. Check if user already exists
        email = "test@zubelinparis.com"
        stmt = select(User).where(User.email == email)
        res = await session.execute(stmt)
        if res.scalar_one_or_none():
            print(f"User {email} already exists.")
            return  

        # 3. Create new user
        new_user = User(
            user_id=f"user_{uuid.uuid4().hex[:16]}",
            email=email,
            name="Test Voyageur",
            password_hash=hash_password("Password123"),
            role="customer",
            auth_providers=["password"],
            created_at=datetime.utcnow()
        )
        
        session.add(new_user)
        await session.commit()
        print(f"SUCCESS: Created test user record.")
        print(f"Email: {email}")
        print("Password: Password123")
    
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(seed_test_user())
