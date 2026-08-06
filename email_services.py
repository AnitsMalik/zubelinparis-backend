import os
import re
import json
import secrets
import asyncio
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy import select, func, or_, and_, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from database import (
    EmailTemplate, EmailCampaign, CampaignProduct, EmailSubscriber,
    EmailGroup, EmailLog, EmailSettings, EmailAnalytics, Product, User, NewsletterSignup
)

# ---------------------------------------------------------------------------
# 1. Responsive HTML Email Generator (Gmail, Outlook, Apple Mail, Dark Mode)
# ---------------------------------------------------------------------------

class ResponsiveEmailCompiler:
    """
    Compiles section definitions and database products into 100% compliant,
    table-based inline CSS HTML emails. Compatible with Gmail, Outlook, Apple Mail, Yahoo.
    """

    @staticmethod
    def render_campaign_html(
        sections: List[Dict[str, Any]],
        products: List[Dict[str, Any]] = None,
        context: Dict[str, Any] = None
    ) -> str:
        context = context or {}
        products = products or []

        # Global Brand Context Defaults
        brand_name = context.get("company", "Zubelin Maison De Joaillerie")
        website_url = context.get("website", "https://zubelin.com")
        unsubscribe_url = context.get("unsubscribe_url", f"{website_url}/unsubscribe")
        first_name = context.get("first_name", "Valued Customer")
        email = context.get("email", "")
        coupon = context.get("coupon", "ROYAL25")

        body_content_html = ""

        for sec in sections:
            sec_type = sec.get("type", "paragraph")
            
            if sec_type == "logo":
                body_content_html += f"""
                <tr>
                    <td align="center" style="padding: 24px 20px 12px 20px; background-color: #ffffff;">
                        <a href="{website_url}" target="_blank" style="text-decoration: none;">
                            <img src="{sec.get('url', 'https://pub-84196144e5424dfeb6714c33118cf411.r2.dev/zubelin-logo.png')}" alt="{brand_name}" width="160" style="display: block; width: 160px; max-width: 100%; height: auto; border: 0; outline: none;" />
                        </a>
                    </td>
                </tr>
                """

            elif sec_type == "hero_banner":
                body_content_html += f"""
                <tr>
                    <td align="center" style="padding: 0; background-color: #ffffff;">
                        <a href="{sec.get('cta_url', website_url)}" target="_blank" style="text-decoration: none;">
                            <img src="{sec.get('image_url', 'https://images.unsplash.com/photo-1611591475173-43544b8a2d5d?w=1000&q=80')}" alt="{sec.get('title', 'Exclusive Collection')}" width="600" style="display: block; width: 100%; max-width: 600px; height: auto; border: 0;" />
                        </a>
                    </td>
                </tr>
                """

            elif sec_type == "heading":
                title_text = sec.get("text", "Handcrafted Royal Jewellery")
                align = sec.get("align", "center")
                body_content_html += f"""
                <tr>
                    <td align="{align}" style="padding: 24px 30px 8px 30px; background-color: #ffffff;">
                        <h1 style="margin: 0; font-family: 'Cinzel', 'Georgia', serif; font-size: 24px; line-height: 32px; font-weight: 700; color: #831843; letter-spacing: 0.5px;">
                            {title_text}
                        </h1>
                    </td>
                </tr>
                """

            elif sec_type == "paragraph":
                text_content = sec.get("text", "Explore India's finest 22K micro gold-plated Kundan & Solitaire Jewellery.")
                align = sec.get("align", "left")
                body_content_html += f"""
                <tr>
                    <td align="{align}" style="padding: 8px 30px 20px 30px; background-color: #ffffff;">
                        <p style="margin: 0; font-family: 'Inter', 'Helvetica Neue', Helvetica, Arial, sans-serif; font-size: 14px; line-height: 22px; color: #374151;">
                            {text_content}
                        </p>
                    </td>
                </tr>
                """

            elif sec_type == "button":
                btn_text = sec.get("text", "Shop Collection Now")
                btn_url = sec.get("url", f"{website_url}/collection")
                body_content_html += f"""
                <tr>
                    <td align="center" style="padding: 16px 30px 24px 30px; background-color: #ffffff;">
                        <table border="0" cellspacing="0" cellpadding="0">
                            <tr>
                                <td align="center" style="border-radius: 8px; background-color: #BE185D;">
                                    <a href="{btn_url}" target="_blank" style="font-family: 'Inter', sans-serif; font-size: 14px; font-weight: 700; color: #ffffff; text-decoration: none; display: inline-block; padding: 14px 32px; border-radius: 8px; border: 1px solid #BE185D;">
                                        {btn_text}
                                    </a>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
                """

            elif sec_type == "divider":
                body_content_html += """
                <tr>
                    <td style="padding: 12px 30px; background-color: #ffffff;">
                        <hr style="border: 0; border-top: 1px solid #FBCFE8; margin: 0;" />
                    </td>
                </tr>
                """

            elif sec_type == "coupon":
                code = sec.get("code", coupon)
                disc = sec.get("discount", "25% OFF")
                min_spend = sec.get("min_spend", "₹1,000")
                body_content_html += f"""
                <tr>
                    <td align="center" style="padding: 16px 30px; background-color: #ffffff;">
                        <table border="0" cellspacing="0" cellpadding="0" width="100%" style="border: 2px dashed #BE185D; border-radius: 12px; background-color: #FFF0F5;">
                            <tr>
                                <td align="center" style="padding: 20px;">
                                    <span style="font-family: sans-serif; font-size: 11px; font-weight: 800; color: #831843; text-transform: uppercase; letter-spacing: 1.5px; display: block; margin-bottom: 4px;">SPECIAL PROMO OFFER</span>
                                    <div style="font-family: sans-serif; font-size: 26px; font-weight: 900; color: #BE185D; margin-bottom: 6px;">{disc}</div>
                                    <div style="font-family: monospace; font-size: 18px; font-weight: 700; color: #831843; background: #ffffff; display: inline-block; padding: 6px 18px; border-radius: 6px; border: 1px solid #FBCFE8; margin-bottom: 8px;">{code}</div>
                                    <span style="font-family: sans-serif; font-size: 11px; color: #9D174D; display: block;">Valid on orders above {min_spend}</span>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
                """

            elif sec_type == "product_grid":
                grid_products = products if products else sec.get("sample_products", [])
                items_html = ""

                for idx, prod in enumerate(grid_products[:4]):
                    p_img = prod.get("image") or prod.get("images", [""])[0] if isinstance(prod.get("images"), list) and prod.get("images") else "https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?w=500&q=80"
                    p_title = prod.get("title", prod.get("name", "Royal Kundan Necklace"))
                    p_price = float(prod.get("price", 1899))
                    p_slug = prod.get("slug", "product")
                    p_url = f"{website_url}/product/{p_slug}"
                    
                    disc_pct = int(prod.get("discount_percent", 25))
                    disc_price = round(p_price * (1 - disc_pct / 100)) if disc_pct > 0 else p_price

                    items_html += f"""
                    <td width="50%" valign="top" style="padding: 8px;">
                        <table border="0" cellspacing="0" cellpadding="0" width="100%" style="border: 1px solid #F3E8FF; border-radius: 12px; background: #ffffff; overflow: hidden;">
                            <tr>
                                <td align="center" style="padding: 0;">
                                    <a href="{p_url}" target="_blank">
                                        <img src="{p_img}" alt="{p_title}" width="260" style="display: block; width: 100%; height: 180px; object-fit: cover; border: 0;" />
                                    </a>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 12px; text-align: center;">
                                    <div style="font-family: sans-serif; font-size: 13px; font-weight: 700; color: #111827; height: 36px; overflow: hidden; margin-bottom: 6px;">{p_title}</div>
                                    <div style="font-family: sans-serif; font-size: 14px; font-weight: 800; color: #BE185D;">
                                        ₹{disc_price:,.0f} <span style="font-size: 11px; color: #9CA3AF; text-decoration: line-through; margin-left: 4px;">₹{p_price:,.0f}</span>
                                    </div>
                                    <a href="{p_url}" target="_blank" style="display: inline-block; margin-top: 8px; font-family: sans-serif; font-size: 11px; font-weight: 700; color: #831843; text-decoration: none; padding: 6px 14px; border: 1px solid #FBCFE8; border-radius: 6px; background-color: #FFF0F5;">
                                        Shop Now →
                                    </a>
                                </td>
                            </tr>
                        </table>
                    </td>
                    """

                    if (idx + 1) % 2 == 0 and idx < len(grid_products) - 1:
                        items_html += "</tr><tr>"

                body_content_html += f"""
                <tr>
                    <td style="padding: 16px 20px; background-color: #ffffff;">
                        <table border="0" cellspacing="0" cellpadding="0" width="100%">
                            <tr>
                                {items_html}
                            </tr>
                        </table>
                    </td>
                </tr>
                """

            elif sec_type == "footer":
                body_content_html += f"""
                <tr>
                    <td align="center" style="padding: 24px 30px; background-color: #FDF4F7; border-top: 1px solid #FBCFE8;">
                        <p style="margin: 0 0 8px 0; font-family: sans-serif; font-size: 12px; font-weight: 700; color: #831843;">{brand_name}</p>
                        <p style="margin: 0 0 12px 0; font-family: sans-serif; font-size: 11px; color: #6B7280; line-height: 16px;">
                            India's Choice for 22K Micro Gold Plated Kundan & Bridal Jewellery<br/>
                            100% Pan-India Free Delivery on orders above ₹999
                        </p>
                        <p style="margin: 0; font-family: sans-serif; font-size: 11px; color: #9CA3AF;">
                            Received this email because you subscribed on <a href="{website_url}" style="color: #BE185D; text-decoration: underline;">{website_url}</a>.<br/>
                            <a href="{unsubscribe_url}" style="color: #BE185D; text-decoration: underline;">Click here to Unsubscribe</a>
                        </p>
                    </td>
                </tr>
                """

        # Wrap in 100% Responsive HTML Master Skeleton
        full_html = f"""<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" lang="en">
<head>
    <meta http-equiv="Content-Type" content="text/html; charset=UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta name="color-scheme" content="light dark" />
    <meta name="supported-color-schemes" content="light dark" />
    <title>{context.get('subject', brand_name)}</title>
    <style type="text/css">
        @media only screen and (max-width: 600px) {{
            .main-table {{ width: 100% !important; }}
            .responsive-col {{ width: 100% !important; display: block !important; }}
        }}
        @media (prefers-color-scheme: dark) {{
            body, .bg-body {{ background-color: #111827 !important; }}
            .bg-card {{ background-color: #1F2937 !important; }}
            .text-dark {{ color: #F9FAFB !important; }}
        }}
    </style>
</head>
<body style="margin: 0; padding: 0; background-color: #F3F4F6; width: 100% !important; -webkit-text-size-adjust: 100%; -ms-text-size-adjust: 100%;">
    <center style="width: 100%; background-color: #F3F4F6;">
        <table border="0" cellpadding="0" cellspacing="0" width="100%" class="bg-body" style="background-color: #F3F4F6; padding: 20px 0;">
            <tr>
                <td align="center">
                    <table border="0" cellpadding="0" cellspacing="0" width="600" class="main-table bg-card" style="width: 600px; max-width: 600px; background-color: #ffffff; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);">
                        {body_content_html}
                    </table>
                </td>
            </tr>
        </table>
    </center>
</body>
</html>
"""
        # Interpolate variables
        full_html = full_html.replace("{{first_name}}", first_name)
        full_html = full_html.replace("{{email}}", email)
        full_html = full_html.replace("{{company}}", brand_name)
        full_html = full_html.replace("{{website}}", website_url)
        full_html = full_html.replace("{{coupon}}", coupon)
        return full_html


# ---------------------------------------------------------------------------
# 2. Campaign & Template Management Service
# ---------------------------------------------------------------------------

class CampaignService:
    @staticmethod
    async def get_all_campaigns(session: AsyncSession) -> List[Dict[str, Any]]:
        stmt = select(EmailCampaign).order_by(EmailCampaign.created_at.desc())
        res = await session.execute(stmt)
        campaigns = res.scalars().all()
        return [
            {
                "id": c.id,
                "campaign_id": c.campaign_id,
                "name": c.name,
                "type": c.campaign_type,
                "subject": c.subject,
                "preview_text": c.preview_text,
                "status": c.status,
                "target_filter": c.target_filter,
                "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
                "sent_at": c.sent_at.isoformat() if c.sent_at else None,
                "stats": {
                    "total_recipients": int(c.total_recipients),
                    "sent_count": int(c.sent_count),
                    "delivered_count": int(c.delivered_count),
                    "open_count": int(c.open_count),
                    "click_count": int(c.click_count),
                    "unsubscribe_count": int(c.unsubscribe_count),
                    "open_rate": round((c.open_count / c.sent_count * 100), 1) if c.sent_count > 0 else 0.0,
                    "click_rate": round((c.click_count / c.sent_count * 100), 1) if c.sent_count > 0 else 0.0
                },
                "sections": c.sections_json,
                "created_at": c.created_at.strftime("%Y-%m-%d %H:%M")
            }
            for c in campaigns
        ]

    @staticmethod
    async def create_campaign(session: AsyncSession, payload: Dict[str, Any]) -> EmailCampaign:
        cid = f"cmp_{secrets.token_hex(4)}"
        campaign = EmailCampaign(
            campaign_id=cid,
            name=payload.get("name", "Untitled Campaign"),
            campaign_type=payload.get("campaign_type", "Newsletter"),
            subject=payload.get("subject", "Exclusive Offer"),
            preview_text=payload.get("preview_text", ""),
            from_name=payload.get("from_name", "Zubelin Jewellery"),
            reply_email=payload.get("reply_email", "info@zubelin.com"),
            target_filter=payload.get("target_filter", "Everyone"),
            sections_json=payload.get("sections", []),
            product_selection=payload.get("product_selection", {}),
            status="Draft"
        )
        session.add(campaign)
        await session.commit()
        await session.refresh(campaign)
        return campaign


# ---------------------------------------------------------------------------
# 3. Subscriber & Audience Service (CSV Import/Export & Filtering)
# ---------------------------------------------------------------------------

class SubscriberService:
    @staticmethod
    async def get_subscribers(session: AsyncSession, filter_tag: str = "Everyone") -> List[Dict[str, Any]]:
        stmt = select(EmailSubscriber)
        if filter_tag == "Subscribers":
            stmt = stmt.where(EmailSubscriber.status == "Subscribed")
        elif filter_tag == "VIP":
            stmt = stmt.where(EmailSubscriber.total_spent >= 3000.0)

        res = await session.execute(stmt)
        subs = res.scalars().all()
        return [
            {
                "id": s.id,
                "email": s.email,
                "first_name": s.first_name or "",
                "last_name": s.last_name or "",
                "status": s.status,
                "groups": s.groups_json or ["Newsletter"],
                "total_orders": int(s.total_orders),
                "total_spent": float(s.total_spent),
                "created_at": s.created_at.strftime("%Y-%m-%d") if s.created_at else "2026-08-06"
            }
            for s in subs
        ]

    @staticmethod
    async def import_csv_subscribers(session: AsyncSession, csv_text: str) -> int:
        lines = csv_text.strip().split("\n")
        imported = 0
        for line in lines[1:]: # Skip header
            parts = [p.strip().strip('"') for p in line.split(",")]
            if parts and len(parts) >= 1 and "@" in parts[0]:
                email = parts[0].lower().strip()
                fname = parts[1] if len(parts) > 1 else ""
                lname = parts[2] if len(parts) > 2 else ""
                
                stmt = select(EmailSubscriber).where(EmailSubscriber.email == email)
                res = await session.execute(stmt)
                if not res.scalar_one_or_none():
                    sub = EmailSubscriber(
                        email=email,
                        first_name=fname,
                        last_name=lname,
                        status="Subscribed",
                        unsubscribe_token=secrets.token_hex(16)
                    )
                    session.add(sub)
                    imported += 1
        await session.commit()
        return imported


# ---------------------------------------------------------------------------
# 4. AI Marketing Copy Generator (Bonus Feature)
# ---------------------------------------------------------------------------

class AIMarketingAssistant:
    @staticmethod
    def generate_campaign_ideas(campaign_type: str) -> Dict[str, Any]:
        ideas = {
            "Newsletter": {
                "subjects": [
                    "✨ Unveil Royal Craftsmanship: New Jewellery Collection Live",
                    "👑 25% OFF Kundan & AD Jewellery | Royal Edition",
                    "Sparkle & Elegance: Handcrafted Indian Artistry Inside"
                ],
                "preheaders": ["Free Pan-India Delivery on orders above ₹999", "Code: ROYAL25 inside"],
                "headline": "Handcrafted Royalty For Every Occasion",
                "paragraph": "Experience India's finest 22K micro gold-plated Kundan, Polki & Solitaire Jewellery. Designed for celebrations that shine forever."
            },
            "Flash Sale": {
                "subjects": [
                    "⚡ 24-HOUR FLASH SALE: Extra 25% OFF Site-Wide!",
                    "🔥 Royal Solitaire Rings & Jhumkas Under ₹1,499",
                    "Ending Soon: Claim Your Exclusive Festive Discount Code"
                ],
                "preheaders": ["Use Promo Code: ROYAL25 at checkout", "Limited stock available"],
                "headline": "24-Hour Flash Sale - Extra 25% OFF",
                "paragraph": "Don't miss out on our biggest price drops of the season. Premium 22K gold-plated Kundan choker sets and earrings at unbeatable prices."
            },
            "Festival Offer": {
                "subjects": [
                    "🪔 Celebrate In Style: Royal Festive Jewellery Offer",
                    "✨ Special Festive Gift Inside: Extra 25% OFF Above ₹1,000",
                    "Shine Bright This Season With Premium Kundan Creations"
                ],
                "preheaders": ["Complimentary Express Delivery Pan-India", "Code: FESTIVE25"],
                "headline": "Celebrate Royal Traditions In Micro-Gold Elegance",
                "paragraph": "Adorn your celebrations with handcrafted temple Kundan and bridal choker sets. Order today for guaranteed festival delivery."
            }
        }
        return ideas.get(campaign_type, ideas["Newsletter"])
