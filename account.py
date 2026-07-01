"""/api/account routes — orders, addresses, wishlist (MySQL / SQLAlchemy version)."""
from __future__ import annotations

import uuid
import re
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, update, delete, insert, desc
from sqlalchemy.ext.asyncio import AsyncSession

from .database import get_db, User, Address, Wishlist, PaymentTransaction, Product
from .auth import make_current_user_dep

class AddressIn(BaseModel):
    label: Optional[str] = Field(default=None, max_length=60)
    full_name: str = Field(min_length=1, max_length=120)
    line1: str = Field(min_length=1, max_length=180)
    line2: Optional[str] = Field(default=None, max_length=180)
    city: str = Field(min_length=1, max_length=120)
    state: Optional[str] = Field(default=None, max_length=100)
    district: Optional[str] = Field(default=None, max_length=100)
    postal_code: str = Field(min_length=1, max_length=20)
    country: str = Field(min_length=2, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=40)
    is_default: bool = False

class WishlistAddIn(BaseModel):
    slug: str = Field(min_length=1, max_length=80)

class CartItemIn(BaseModel):
    slug: str
    quantity: int

class UpdateOrderIn(BaseModel):
    items: List[CartItemIn]



def build_account_router() -> APIRouter:
    router = APIRouter(prefix="/account", tags=["account"])
    get_current_user = make_current_user_dep()

    # ------------- Orders -------------
    @router.get("/orders")
    async def list_orders(current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        stmt = select(PaymentTransaction).where(PaymentTransaction.user_id == current_user.user_id).order_by(desc(PaymentTransaction.created_at))
        res = await session.execute(stmt)
        txns = res.scalars().all()
        return [
            {
                "session_id": t.session_id,
                "amount": t.amount,
                "currency": t.currency,
                "status": t.status,
                "payment_status": t.payment_status,
                "items": t.items,
                "metadata": t.tx_metadata,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in txns
        ]

    @router.put("/orders/{session_id}")
    async def update_order(
        session_id: str,
        payload: UpdateOrderIn,
        current_user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db)
    ):
        stmt = select(PaymentTransaction).where(
            PaymentTransaction.session_id == session_id,
            PaymentTransaction.user_id == current_user.user_id
        )
        res = await session.execute(stmt)
        txn = res.scalar_one_or_none()
        if not txn:
            raise HTTPException(status_code=404, detail="Order not found.")
        
        if txn.payment_status != "unpaid":
            raise HTTPException(status_code=400, detail="Only unpaid orders can be modified.")
        
        if not payload.items:
            await session.delete(txn)
            await session.commit()
            return {"ok": True, "deleted": True}
        
        amount = 0
        for item in payload.items:
            match = re.match(r"^(.+)-(10ml|20ml|50ml|100ml)$", item.slug)
            if match:
                base_slug = match.group(1)
                size = match.group(2)
                stmt = select(Product).where(Product.slug == base_slug)
                res = await session.execute(stmt)
                prod = res.scalar_one_or_none()
                if not prod:
                    raise HTTPException(status_code=400, detail=f"Unknown product slug: {item.slug}")
                
                variants = prod.details.get("variants") if prod.details else None
                if variants and isinstance(variants, list):
                    var = next((v for v in variants if v.get("size") == size and v.get("enabled")), None)
                    if var:
                        var_price = float(var.get("price") or 0)
                        var_sale_price = float(var.get("sale_price") or 0) if var.get("sale_price") else None
                        item_price = var_sale_price if (var_sale_price and var_sale_price < var_price) else var_price
                    else:
                        raise HTTPException(status_code=400, detail=f"Size variant {size} not available for product: {base_slug}")
                else:
                    price_ratio = 1.0
                    if size == "10ml": price_ratio = 0.25
                    elif size == "20ml": price_ratio = 0.40
                    elif size == "50ml": price_ratio = 0.70
                    elif size == "100ml": price_ratio = 1.0
                    item_price = int(prod.price * price_ratio)
            else:
                stmt = select(Product).where(Product.slug == item.slug)
                res = await session.execute(stmt)
                prod = res.scalar_one_or_none()
                if not prod:
                    raise HTTPException(status_code=400, detail=f"Unknown product slug: {item.slug}")
                
                sale_price = prod.details.get("sale_price") if prod.details else None
                if sale_price and float(sale_price) < prod.price:
                    item_price = float(sale_price)
                else:
                    item_price = prod.price
                    
            amount += item_price * item.quantity
        
        txn.items = [item.model_dump() for item in payload.items]
        txn.amount = float(amount)
        txn.updated_at = datetime.utcnow()
        
        await session.commit()
        await session.refresh(txn)
        
        return {
            "session_id": txn.session_id,
            "amount": txn.amount,
            "currency": txn.currency,
            "status": txn.status,
            "payment_status": txn.payment_status,
            "items": txn.items,
            "metadata": txn.tx_metadata,
            "created_at": txn.created_at.isoformat() if txn.created_at else None,
        }

    @router.delete("/orders/{session_id}")
    async def delete_order(
        session_id: str,
        current_user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db)
    ):
        stmt = select(PaymentTransaction).where(
            PaymentTransaction.session_id == session_id,
            PaymentTransaction.user_id == current_user.user_id
        )
        res = await session.execute(stmt)
        txn = res.scalar_one_or_none()
        if not txn:
            raise HTTPException(status_code=404, detail="Order not found.")
        
        if txn.payment_status != "unpaid":
            raise HTTPException(status_code=400, detail="Only unpaid orders can be deleted.")
        
        await session.delete(txn)
        await session.commit()
        return {"ok": True}

    # ------------- Addresses -------------
    @router.get("/addresses")
    async def list_addresses(current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        stmt = select(Address).where(Address.user_id == current_user.user_id)
        res = await session.execute(stmt)
        addrs = res.scalars().all()
        return [
            {
                "id": a.id,
                "user_id": a.user_id,
                "label": a.label,
                "full_name": a.full_name,
                "line1": a.line1,
                "line2": a.line2,
                "city": a.city,
                "state": a.state,
                "district": a.district,
                "postal_code": a.postal_code,
                "country": a.country,
                "phone": a.phone,
                "is_default": a.is_default,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in addrs
        ]

    @router.post("/addresses")
    async def add_address(payload: AddressIn, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        if payload.is_default:
            await session.execute(
                update(Address).where(Address.user_id == current_user.user_id).values(is_default=False)
            )
        
        new_addr = Address(
            user_id=current_user.user_id,
            label=payload.label,
            full_name=payload.full_name,
            line1=payload.line1,
            line2=payload.line2,
            city=payload.city,
            state=payload.state,
            district=payload.district,
            postal_code=payload.postal_code,
            country=payload.country,
            phone=payload.phone,
            is_default=payload.is_default
        )
        session.add(new_addr)
        await session.commit()
        await session.refresh(new_addr)
        return {
            "id": new_addr.id,
            "user_id": new_addr.user_id,
            "label": new_addr.label,
            "full_name": new_addr.full_name,
            "line1": new_addr.line1,
            "line2": new_addr.line2,
            "city": new_addr.city,
            "state": new_addr.state,
            "district": new_addr.district,
            "postal_code": new_addr.postal_code,
            "country": new_addr.country,
            "phone": new_addr.phone,
            "is_default": new_addr.is_default,
            "created_at": new_addr.created_at.isoformat() if new_addr.created_at else None,
        }

    @router.put("/addresses/{address_id}")
    async def update_address(address_id: int, payload: AddressIn, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        stmt = select(Address).where(Address.id == address_id, Address.user_id == current_user.user_id)
        res = await session.execute(stmt)
        addr = res.scalar_one_or_none()
        if not addr: raise HTTPException(status_code=404, detail="Not found.")
        
        if payload.is_default:
            await session.execute(
                update(Address).where(Address.user_id == current_user.user_id).values(is_default=False)
            )
            
        addr.label = payload.label
        addr.full_name = payload.full_name
        addr.line1 = payload.line1
        addr.line2 = payload.line2
        addr.city = payload.city
        addr.state = payload.state
        addr.district = payload.district
        addr.postal_code = payload.postal_code
        addr.country = payload.country
        addr.phone = payload.phone
        addr.is_default = payload.is_default
        
        await session.commit()
        await session.refresh(addr)
        return {
            "id": addr.id,
            "user_id": addr.user_id,
            "label": addr.label,
            "full_name": addr.full_name,
            "line1": addr.line1,
            "line2": addr.line2,
            "city": addr.city,
            "state": addr.state,
            "district": addr.district,
            "postal_code": addr.postal_code,
            "country": addr.country,
            "phone": addr.phone,
            "is_default": addr.is_default,
            "created_at": addr.created_at.isoformat() if addr.created_at else None,
        }

    @router.delete("/addresses/{address_id}")
    async def delete_address(address_id: int, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        stmt = select(Address).where(Address.id == address_id, Address.user_id == current_user.user_id)
        res = await session.execute(stmt)
        addr = res.scalar_one_or_none()
        if not addr:
            raise HTTPException(status_code=404, detail="Not found.")
        await session.delete(addr)
        await session.commit()
        return {"ok": True}

    # ------------- Wishlist -------------
    @router.get("/wishlist")
    async def list_wishlist(current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        stmt = select(Wishlist).where(Wishlist.user_id == current_user.user_id).order_by(desc(Wishlist.created_at))
        res = await session.execute(stmt)
        items = res.scalars().all()
        return [{"slug": i.slug, "added_at": i.created_at.isoformat() if i.created_at else None} for i in items]

    @router.post("/wishlist")
    async def add_wishlist(payload: WishlistAddIn, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        stmt = select(Wishlist).where(Wishlist.user_id == current_user.user_id, Wishlist.slug == payload.slug)
        res = await session.execute(stmt)
        if res.scalar_one_or_none():
            return {"ok": True, "slug": payload.slug}
            
        new_item = Wishlist(user_id=current_user.user_id, slug=payload.slug)
        session.add(new_item)
        await session.commit()
        return {"ok": True}

    @router.delete("/wishlist")
    async def clear_wishlist(current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        await session.execute(
            delete(Wishlist).where(Wishlist.user_id == current_user.user_id)
        )
        await session.commit()
        return {"ok": True}

    @router.delete("/wishlist/{slug}")
    async def remove_wishlist(slug: str, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        await session.execute(
            delete(Wishlist).where(Wishlist.user_id == current_user.user_id, Wishlist.slug == slug)
        )
        await session.commit()
        return {"ok": True}

    return router
