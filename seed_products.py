import os
import sys
import json
import asyncio
from sqlalchemy import select

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import AsyncSessionLocal, Product, init_db

async def seed_products():
    json_path = r"C:\Users\Anit Malik\.gemini\antigravity-ide\brain\486a8939-ffde-413c-9f60-540f2f38f082\scratch\products.json"
    if not os.path.exists(json_path):
        print(f"Error: JSON catalog file not found at {json_path}")
        return
        
    with open(json_path, "r", encoding="utf-8") as f:
        products = json.load(f)
        
    async with AsyncSessionLocal() as session:
        for p in products:
            stmt = select(Product).where(Product.slug == p["slug"])
            res = await session.execute(stmt)
            existing = res.scalar_one_or_none()
            
            if not existing:
                new_prod = Product(
                    slug=p["slug"],
                    name=p["name"],
                    tagline=p.get("tagline"),
                    price=float(p["price"]),
                    volume=p.get("volume", "100ml Eau de Parfum"),
                    family=p.get("family"),
                    intensity=p.get("intensity"),
                    season=p.get("season"),
                    notes=p.get("notes", {}),
                    description=p.get("description", ""),
                    image=p.get("image"),
                    images=p.get("images", []),
                    accent=p.get("accent", "#D4AF37"),
                    edition=p.get("edition", "Signature")
                )
                session.add(new_prod)
                print(f"Seeding product: {p['name']}")
        await session.commit()
    print("Database seeding completed.")

async def main():
    print("Initializing database tables...")
    await init_db()
    print("Seeding catalog...")
    await seed_products()

if __name__ == "__main__":
    asyncio.run(main())
