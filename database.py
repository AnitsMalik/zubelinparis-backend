import os
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import String, DateTime, Boolean, Float, Text, ForeignKey, Column, Index, JSON, Integer, text, select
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

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    invoice_number: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(50), ForeignKey("users.user_id"), index=True, nullable=True)
    customer_name: Mapped[str] = mapped_column(String(120), default="")
    customer_email: Mapped[str] = mapped_column(String(120), index=True, default="")
    customer_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    billing_address: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    shipping_address: Mapped[dict] = mapped_column(JSON)
    order_items: Mapped[list] = mapped_column(JSON)
    total_quantity: Mapped[int] = mapped_column(Integer, default=1)
    subtotal: Mapped[float] = mapped_column(Float, default=0.0)
    coupon_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    coupon_discount: Mapped[float] = mapped_column(Float, default=0.0)
    gst_amount: Mapped[float] = mapped_column(Float, default=0.0)
    shipping_charge: Mapped[float] = mapped_column(Float, default=0.0)
    total_amount: Mapped[float] = mapped_column(Float, default=0.0)
    payment_method: Mapped[str] = mapped_column(String(30), default="razorpay")
    payment_status: Mapped[str] = mapped_column(String(20), default="paid")
    order_status: Mapped[str] = mapped_column(String(30), default="Processing")
    tracking_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    carrier: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user = relationship("User", foreign_keys=[user_id])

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
    product_id: Mapped[Optional[str]] = mapped_column(String(50), unique=True, index=True, nullable=True)
    slug: Mapped[Optional[str]] = mapped_column(String(100), unique=True, index=True, nullable=True)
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


# ---------------------- Email Marketing Engine Models ----------------------

class EmailTemplate(Base):
    __tablename__ = "email_templates"
    id: Mapped[int] = mapped_column(primary_key=True)
    template_key: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(50), default="General") # Welcome, Festival, Abandoned Cart, Launch, etc.
    subject: Mapped[str] = mapped_column(String(200), default="")
    preview_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sections_json: Mapped[dict] = mapped_column(JSON, default={}) # Drag & drop layout tree
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class EmailCampaign(Base):
    __tablename__ = "email_campaigns"
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150))
    campaign_type: Mapped[str] = mapped_column(String(50), default="Newsletter") # Newsletter, Flash Sale, Launch, Festival, etc.
    subject: Mapped[str] = mapped_column(String(250))
    preview_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    from_name: Mapped[str] = mapped_column(String(100), default="Zubelin Jewellery")
    reply_email: Mapped[str] = mapped_column(String(120), default="info@zubelin.com")
    status: Mapped[str] = mapped_column(String(30), default="Draft") # Draft, Scheduled, Sending, Sent, Cancelled
    target_filter: Mapped[str] = mapped_column(String(50), default="Everyone") # Everyone, Customers, Subscribers, VIP, 30_Days
    sections_json: Mapped[dict] = mapped_column(JSON, default={})
    product_selection: Mapped[dict] = mapped_column(JSON, default={}) # { mode: 'best_sellers' | 'category' | 'manual', ids: [] }
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # KPIs & Metrics
    total_recipients: Mapped[int] = mapped_column(Float, default=0)
    sent_count: Mapped[int] = mapped_column(Float, default=0)
    delivered_count: Mapped[int] = mapped_column(Float, default=0)
    open_count: Mapped[int] = mapped_column(Float, default=0)
    click_count: Mapped[int] = mapped_column(Float, default=0)
    unsubscribe_count: Mapped[int] = mapped_column(Float, default=0)
    bounce_count: Mapped[int] = mapped_column(Float, default=0)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class CampaignProduct(Base):
    __tablename__ = "campaign_products"
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[str] = mapped_column(String(50), index=True)
    product_slug: Mapped[str] = mapped_column(String(120))
    display_order: Mapped[int] = mapped_column(Float, default=0)

class EmailSubscriber(Base):
    __tablename__ = "email_subscribers"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    last_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Subscribed") # Subscribed, Unsubscribed, Bounced
    groups_json: Mapped[list] = mapped_column(JSON, default=["Newsletter"])
    city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(80), default="India")
    total_orders: Mapped[int] = mapped_column(Float, default=0)
    total_spent: Mapped[float] = mapped_column(Float, default=0.0)
    last_order_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    unsubscribe_token: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class EmailGroup(Base):
    __tablename__ = "email_groups"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    member_count: Mapped[int] = mapped_column(Float, default=0)

class EmailLog(Base):
    __tablename__ = "email_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(50), index=True, nullable=True)
    email: Mapped[str] = mapped_column(String(120), index=True)
    subject: Mapped[str] = mapped_column(String(250))
    status: Mapped[str] = mapped_column(String(30), default="Queued") # Queued, Sent, Delivered, Opened, Clicked, Failed
    resend_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    opened_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    clicked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class EmailSettings(Base):
    __tablename__ = "email_settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    resend_api_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[str] = mapped_column(String(120), default="info@zubelin.com")
    sender_name: Mapped[str] = mapped_column(String(100), default="Zubelin Jewellery")
    reply_to: Mapped[str] = mapped_column(String(120), default="info@zubelin.com")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class EmailAnalytics(Base):
    __tablename__ = "email_analytics"
    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[str] = mapped_column(String(20), unique=True, index=True) # YYYY-MM-DD
    total_sent: Mapped[int] = mapped_column(Float, default=0)
    total_delivered: Mapped[int] = mapped_column(Float, default=0)
    total_opened: Mapped[int] = mapped_column(Float, default=0)
    total_clicked: Mapped[int] = mapped_column(Float, default=0)
    total_unsubscribed: Mapped[int] = mapped_column(Float, default=0)

class ProductReview(Base):
    __tablename__ = "product_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    order_item_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    product_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    product_slug: Mapped[str] = mapped_column(String(120), index=True)
    user_name: Mapped[str] = mapped_column(String(100))
    user_email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    rating: Mapped[int] = mapped_column(Integer, default=5)
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    comment: Mapped[str] = mapped_column(Text)
    image_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    images: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # JSON or newline separated URLs
    video_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    recommend: Mapped[bool] = mapped_column(Boolean, default=True)
    anonymous: Mapped[bool] = mapped_column(Boolean, default=False)
    is_verified_buyer: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(20), default="approved") # "pending", "approved", "rejected", "hidden"
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    admin_reply: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_reply_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    helpful_count: Mapped[int] = mapped_column(Integer, default=0)
    report_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ReviewImage(Base):
    __tablename__ = "review_images"
    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(Integer, index=True)
    image_url: Mapped[str] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ReviewHelpful(Base):
    __tablename__ = "review_helpful"
    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(Integer, index=True)
    user_identifier: Mapped[str] = mapped_column(String(100), index=True) # User ID or IP address
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ReviewReport(Base):
    __tablename__ = "review_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(Integer, index=True)
    user_identifier: Mapped[str] = mapped_column(String(100))
    reason: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="pending") # "pending", "resolved"
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ---------------------- STEP 14 Database Models ----------------------

class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), index=True)
    product_slug: Mapped[str] = mapped_column(String(120), index=True)
    product_name: Mapped[str] = mapped_column(String(255))
    product_image: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    taxable_value: Mapped[float] = mapped_column(Float, default=0.0)
    gst_rate: Mapped[float] = mapped_column(Float, default=3.0)
    total_price: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), index=True)
    previous_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    new_status: Mapped[str] = mapped_column(String(50))
    changed_by: Mapped[str] = mapped_column(String(50), default="system")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True)
    payment_method: Mapped[str] = mapped_column(String(50), default="razorpay")
    payment_status: Mapped[str] = mapped_column(String(30), default="paid")
    transaction_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    gateway_response: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class ShippingDetail(Base):
    __tablename__ = "shipping_details"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), index=True)
    carrier: Mapped[str] = mapped_column(String(100), default="Blue Dart Express")
    tracking_number: Mapped[str] = mapped_column(String(100), index=True)
    awb_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    estimated_delivery: Mapped[Optional[str]] = mapped_column(String(100), default="3-5 Business Days")
    shipping_status: Mapped[str] = mapped_column(String(50), default="In Transit")
    live_tracking_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    shipped_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

class OrderReturn(Base):
    __tablename__ = "returns"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    reason: Mapped[str] = mapped_column(String(255))
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inspection_images: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Return Requested")
    refund_amount: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class OrderRefund(Base):
    __tablename__ = "refunds"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), index=True)
    return_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    refund_method: Mapped[str] = mapped_column(String(50), default="Original Payment Method")
    refund_status: Mapped[str] = mapped_column(String(30), default="Processed")
    transaction_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    processed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    order_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(20), default="Email")
    notification_type: Mapped[str] = mapped_column(String(50), default="Order Placed")
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="Sent")
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Coupon(Base):
    __tablename__ = "coupons"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    discount_percent: Mapped[float] = mapped_column(Float, default=10.0)
    max_discount: Mapped[float] = mapped_column(Float, default=500.0)
    min_order_amount: Mapped[float] = mapped_column(Float, default=999.0)
    usage_limit: Mapped[int] = mapped_column(Integer, default=100)
    used_count: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
class SiteSetting(Base):
    __tablename__ = "site_settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    value: Mapped[Optional[str]] = mapped_column(Text(length=16777215), nullable=True)  # MEDIUMTEXT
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
            "ALTER TABLE products ADD COLUMN product_id VARCHAR(50) NULL",
            "ALTER TABLE product_reviews ADD COLUMN user_id INT NULL",
            "ALTER TABLE product_reviews ADD COLUMN order_id VARCHAR(100) NULL",
            "ALTER TABLE product_reviews ADD COLUMN order_item_id VARCHAR(100) NULL",
            "ALTER TABLE product_reviews ADD COLUMN product_id VARCHAR(100) NULL",
            "ALTER TABLE product_reviews ADD COLUMN images TEXT NULL",
            "ALTER TABLE product_reviews ADD COLUMN video_url VARCHAR(512) NULL",
            "ALTER TABLE product_reviews ADD COLUMN recommend TINYINT(1) DEFAULT 1",
            "ALTER TABLE product_reviews ADD COLUMN anonymous TINYINT(1) DEFAULT 0",
            "ALTER TABLE product_reviews ADD COLUMN status VARCHAR(20) DEFAULT 'approved'",
            "ALTER TABLE product_reviews ADD COLUMN is_featured TINYINT(1) DEFAULT 0",
            "ALTER TABLE product_reviews ADD COLUMN admin_reply TEXT NULL",
            "ALTER TABLE product_reviews ADD COLUMN admin_reply_at DATETIME NULL",
            "ALTER TABLE product_reviews ADD COLUMN report_count INT DEFAULT 0",
            "ALTER TABLE product_reviews ADD COLUMN updated_at DATETIME NULL"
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
