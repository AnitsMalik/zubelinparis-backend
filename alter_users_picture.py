import asyncio
import os
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

async def migrate():
    url = os.environ.get("MYSQL_URL")
    if not url:
        print("ERROR: MYSQL_URL not found in environment.")
        return
        
    print(f"Connecting to MySQL to alter 'users.picture' column...")
    engine = create_async_engine(url)
    
    async with engine.begin() as conn:
        # Alter columns on users
        await conn.execute(text("ALTER TABLE users MODIFY COLUMN picture VARCHAR(512) DEFAULT NULL"))
        print("SUCCESS: Altered users table 'picture' column to VARCHAR(512) DEFAULT NULL.")
        
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(migrate())
