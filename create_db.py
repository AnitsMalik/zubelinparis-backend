import asyncio
import os
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

async def create_db():
    url = os.environ.get("MYSQL_URL")
    if not url:
        print("ERROR: MYSQL_URL not found in environment.")
        return
    
    # Split by the last slash to get the base URL and the database name
    base_url, db_name = url.rsplit("/", 1)
    base_url = base_url + "/"
    
    print(f"Connecting to MySQL server to ensure database '{db_name}' exists...")
    engine = create_async_engine(base_url)
    
    async with engine.begin() as conn:
        await conn.execute(text(f"CREATE DATABASE IF NOT EXISTS {db_name}"))
        print(f"Database '{db_name}' created or already exists.")
    
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(create_db())
