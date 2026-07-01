import asyncio
import os
import sys
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

# Load environment variables (mimicking the app)
# If .env is not loaded automatically by your shell, you might need python-dotenv
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

async def verify_connection():
    url = os.environ.get("MYSQL_URL")
    if not url:
        print("ERROR: MYSQL_URL environment variable not found.")
        print("Please ensure your .env file exists and contains MYSQL_URL.")
        return

    print(f"Attempting to connect to: {url.split('@')[-1]} (password hidden)")
    
    try:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            # Try a simple query
            result = await conn.execute(text("SELECT 1"))
            if result.scalar() == 1:
                print("SUCCESS: Connection established.")
                
                # Check if the 'Paris' database exists
                db_name = url.split("/")[-1]
                print(f"SUCCESS: Database '{db_name}' is accessible.")
            
        await engine.dispose()
    except Exception as e:
        print("\nCONNECTION FAILED:")
        print(f"Error: {str(e)}")
        print("\nTroubleshooting tips:")
        print("1. Is your MySQL server running?")
        print("2. Is the username/password in MYSQL_URL correct?")
        print("3. Does the database exist? (Run 'python create_db.py' to create it)")
        print("4. Is MySQL allowing connections on port 3306?")

if __name__ == "__main__":
    asyncio.run(verify_connection())
