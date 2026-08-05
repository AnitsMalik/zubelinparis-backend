import os
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import String, DateTime, Boolean, Float, Text, ForeignKey, Column, Index, JSON, text, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

# ---------------------- Configuration ----------------------
MYSQL_URL = os.environ.get(
    "MYSQL_URL", "mysql+aiomysql://root:root@127.0.0.1:3308/zubelin_jewellery"
)

# Base engine for general operations
DB_POOL_SIZE = int(os.environ.get("DB_POOL_SIZE", "20"))
DB_MAX_OVERFLOW = int(os.environ.get("DB_MAX_OVERFLOW", "50"))

engine = create_async_engine(
    MYSQL_URL,
    echo=False,
    pool_size=DB_POOL_SIZE,
    max_overflow=DB_MAX_OVERFLOW,
    pool_recycle=3600,
)
AsyncSessionLocal = async_sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False
)

class Base(DeclarativeBase):
    pass

# ---------------------- Models ----------------------

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="customer")
    picture: Mapped[Optional[str]] = mapped_column(String(512))
    avatar: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    google_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, index=True, nullable=True)
    provider: Mapped[str] = mapped_column(String(20), default="email")
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    auth_providers: Mapped[list] = mapped_column(JSON, default=[]) 
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    addresses = relationship("Address", back_populates="user", cascade="all, delete-orphan")
    wishlists = relationship("Wishlist", back_populates="user", cascade="all, delete-orphan")
    transactions = relationship("PaymentTransaction", back_populates="user", cascade="all, delete-orphan")

class UserSession(Base):
    __tablename__ = "user_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(50), ForeignKey("users.user_id"), index=True)
    session_token: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="sessions")

class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(50), index=True)
    email: Mapped[str] = mapped_column(String(120), index=True)
    token: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    identifier: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    count: Mapped[int] = mapped_column(default=0)
    last_attempt: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Address(Base):
    __tablename__ = "addresses"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(50), ForeignKey("users.user_id"), index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    line1: Mapped[str] = mapped_column(String(255))
    line2: Mapped[Optional[str]] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[Optional[str]] = mapped_column(String(100))
    district: Mapped[Optional[str]] = mapped_column(String(100))
    postal_code: Mapped[str] = mapped_column(String(20))
    country: Mapped[str] = mapped_column(String(100))
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    label: Mapped[Optional[str]] = mapped_column(String(50))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="addresses")

class Wishlist(Base):
    __tablename__ = "wishlists"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(50), ForeignKey("users.user_id"), index=True)
    slug: Mapped[str] = mapped_column(String(100), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="wishlists")
    __table_args__ = (Index("idx_user_slug", "user_id", "slug", unique=True),)

class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(50), ForeignKey("users.user_id"), index=True)
    email: Mapped[Optional[str]] = mapped_column(String(120))
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(10), default="inr")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    payment_status: Mapped[str] = mapped_column(String(20), default="unpaid")
    items: Mapped[dict] = mapped_column(JSON)
    tx_metadata: Mapped[dict] = mapped_column("metadata", JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    user = relationship("User", back_populates="transactions")

class NewsletterSignup(Base):
    __tablename__ = "newsletter_signups"
    email: Mapped[str] = mapped_column(String(120), primary_key=True)
    source: Mapped[str] = mapped_column(String(50), default="website")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ContactMessage(Base):
    __tablename__ = "contact_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(120))
    subject: Mapped[Optional[str]] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    tagline: Mapped[Optional[str]] = mapped_column(String(255))
    price: Mapped[float] = mapped_column(Float)
    volume: Mapped[str] = mapped_column(String(50), default="100ml Eau de Parfum")
    family: Mapped[str] = mapped_column(String(50))
    intensity: Mapped[str] = mapped_column(String(50))
    season: Mapped[str] = mapped_column(String(50))
    notes: Mapped[dict] = mapped_column(JSON)  # Dict with keys: top, heart, base
    description: Mapped[str] = mapped_column(Text)
    image: Mapped[str] = mapped_column(String(512))
    images: Mapped[list] = mapped_column(JSON)  # List of additional image URLs
    accent: Mapped[str] = mapped_column(String(10), default="#D4AF37")
    edition: Mapped[str] = mapped_column(String(50), default="Signature")
    details: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class DiscountConfig(Base):
    __tablename__ = "discount_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    min_threshold: Mapped[float] = mapped_column(Float, default=1000.0)
    threshold_discount_percent: Mapped[float] = mapped_column(Float, default=25.0)
    base_discount_percent: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class DeliveryPincode(Base):
    __tablename__ = "delivery_pincodes"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    pincode: Mapped[str] = mapped_column(String(6), unique=True, index=True)
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(100))
    delivery_available: Mapped[bool] = mapped_column(Boolean, default=True)
    cod_available: Mapped[bool] = mapped_column(Boolean, default=True)
    delivery_days: Mapped[Optional[str]] = mapped_column(String(50), default="3-5 Business Days")
    status: Mapped[str] = mapped_column(String(10), default="Active")  # Active / Inactive
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ---------------------- Dependency & Init ----------------------
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        migrations = [
            "ALTER TABLE users ADD COLUMN avatar VARCHAR(512) NULL",
            "ALTER TABLE users ADD COLUMN google_id VARCHAR(100) NULL",
            "ALTER TABLE users ADD COLUMN provider VARCHAR(20) DEFAULT 'email'",
            "ALTER TABLE users ADD COLUMN last_login DATETIME NULL",
            "ALTER TABLE users ADD COLUMN email_verified TINYINT(1) DEFAULT 0",
            "ALTER TABLE users ADD COLUMN updated_at DATETIME NULL",
            "ALTER TABLE products ADD COLUMN details JSON NULL",
        ]
        for col_def in migrations:
            try:
                await conn.execute(text(col_def))
            except Exception:
                pass

    async with AsyncSessionLocal() as session:
        stmt = select(DiscountConfig).where(DiscountConfig.id == 1)
        res = await session.execute(stmt)
        cfg = res.scalar_one_or_none()
        if not cfg:
            cfg = DiscountConfig(
                id=1,
                min_threshold=1000.0,
                threshold_discount_percent=25.0,
                base_discount_percent=0.0,
                is_active=True
            )
            session.add(cfg)
        else:
            cfg.min_threshold = 1000.0
            cfg.threshold_discount_percent = 25.0
            cfg.base_discount_percent = 0.0
            cfg.is_active = True
        await session.commit()
