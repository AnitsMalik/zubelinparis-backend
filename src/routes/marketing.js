const express = require('express');
const crypto = require('crypto');
const { Resend } = require('resend');
const { pool } = require('../db.js');
const { adminOnlyMiddleware } = require('../middleware/auth.js');

const router = express.Router();

function getResendClient() {
  const apiKey = process.env.RESEND_API_KEY;
  if (apiKey && apiKey !== 're_REPLACE_ME') {
    return new Resend(apiKey);
  }
  return null;
}

// EMAIL HTML COMPILER
function compileEmailHtml(sections = [], context = {}) {
  const brandName = context.company || 'Zubelin Maison De Joaillerie';
  const websiteUrl = context.website || 'https://zubelin.com';

  let bodyHtml = '';

  for (const sec of sections) {
    const secType = sec.type || 'paragraph';

    if (secType === 'logo') {
      bodyHtml += `
        <tr>
          <td align="center" style="padding: 24px 20px 12px 20px; background-color: #ffffff;">
            <a href="${websiteUrl}" target="_blank" style="text-decoration: none;">
              <img src="${sec.url || 'https://pub-84196144e5424dfeb6714c33118cf411.r2.dev/zubelin-logo.png'}" alt="${brandName}" width="160" style="display: block; width: 160px; max-width: 100%; height: auto; border: 0;" />
            </a>
          </td>
        </tr>
      `;
    } else if (secType === 'hero_banner') {
      bodyHtml += `
        <tr>
          <td style="padding: 0;">
            <img src="${sec.image_url || 'https://images.unsplash.com/photo-1599643477877-530eb83abc8e?w=1000'}" alt="Banner" width="600" style="display: block; width: 100%; max-width: 600px; height: auto; border: 0;" />
            <div style="padding: 24px 20px; background: #1a1a1a; color: #ffffff; text-align: center;">
              <h1 style="color: #D4AF37; margin: 0 0 10px 0; font-size: 24px;">${sec.headline || 'Exclusive Collection'}</h1>
              <p style="margin: 0; font-size: 15px; color: #dddddd;">${sec.subheadline || ''}</p>
            </div>
          </td>
        </tr>
      `;
    } else if (secType === 'paragraph' || secType === 'text') {
      bodyHtml += `
        <tr>
          <td style="padding: 20px; font-family: sans-serif; font-size: 15px; line-height: 1.6; color: #333333; background: #ffffff;">
            ${sec.content || sec.text || ''}
          </td>
        </tr>
      `;
    } else if (secType === 'coupon_banner') {
      bodyHtml += `
        <tr>
          <td align="center" style="padding: 24px; background-color: #fdfbf7; border: 2px dashed #D4AF37; margin: 20px;">
            <span style="font-size: 12px; text-transform: uppercase; letter-spacing: 2px; color: #888;">SPECIAL OFFER</span>
            <h2 style="color: #D4AF37; margin: 8px 0; font-size: 28px; font-weight: bold;">${sec.coupon_code || 'ROYAL25'}</h2>
            <p style="margin: 0; font-size: 14px; color: #555;">${sec.discount_text || 'Use code at checkout for special savings'}</p>
          </td>
        </tr>
      `;
    } else if (secType === 'button') {
      bodyHtml += `
        <tr>
          <td align="center" style="padding: 24px 20px; background: #ffffff;">
            <a href="${sec.url || websiteUrl}" target="_blank" style="background-color: #D4AF37; color: #ffffff; padding: 14px 28px; text-decoration: none; font-weight: bold; border-radius: 4px; display: inline-block;">
              ${sec.text || sec.label || 'Shop Collection'}
            </a>
          </td>
        </tr>
      `;
    }
  }

  return `
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>${brandName}</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f4f4f4; font-family: Arial, sans-serif;">
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f4f4f4;">
        <tr>
          <td align="center" style="padding: 20px 0;">
            <table role="presentation" width="600" cellspacing="0" cellpadding="0" border="0" style="background-color: #ffffff; max-width: 600px; width: 100%;">
              ${bodyHtml}
              <tr>
                <td style="padding: 30px 20px; background-color: #1a1a1a; color: #888888; font-size: 12px; text-align: center;">
                  <p style="margin: 0 0 10px 0;">© ${new Date().getFullYear()} ${brandName}. All rights reserved.</p>
                  <p style="margin: 0;"><a href="${websiteUrl}" style="color: #D4AF37; text-decoration: none;">Visit Store</a> | <a href="${websiteUrl}/unsubscribe" style="color: #888888;">Unsubscribe</a></p>
                </td>
              </tr>
            </table>
          </td>
        </tr>
      </table>
    </body>
    </html>
  `;
}

// NEWSLETTER SUBSCRIBE
router.post('/newsletter/subscribe', async (req, res) => {
  try {
    const { email } = req.body;
    if (!email) return res.status(400).json({ detail: 'Email is required.' });

    const cleanEmail = String(email).toLowerCase().trim();
    await pool.query(
      'INSERT IGNORE INTO newsletter_signups (email, source) VALUES (?, "website")',
      [cleanEmail]
    );

    const token = crypto.randomBytes(16).toString('hex');
    await pool.query(
      'INSERT IGNORE INTO email_subscribers (email, status, unsubscribe_token) VALUES (?, "Subscribed", ?)',
      [cleanEmail, token]
    );

    return res.json({ ok: true, message: 'Subscribed to newsletter successfully!' });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: GET NEWSLETTER SUBSCRIBERS
router.get('/admin/newsletter/subscribers', adminOnlyMiddleware, async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT * FROM newsletter_signups ORDER BY created_at DESC');
    return res.json(rows);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: EMAIL CAMPAIGNS
router.get('/admin/email/campaigns', adminOnlyMiddleware, async (req, res) => {
  try {
    const [campaigns] = await pool.query('SELECT * FROM email_campaigns ORDER BY created_at DESC');
    return res.json(
      campaigns.map((c) => ({
        ...c,
        sections_json: typeof c.sections_json === 'string' ? JSON.parse(c.sections_json || '[]') : (c.sections_json || []),
        product_selection: typeof c.product_selection === 'string' ? JSON.parse(c.product_selection || '{}') : (c.product_selection || {})
      }))
    );
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.post('/admin/email/campaigns', adminOnlyMiddleware, async (req, res) => {
  try {
    const body = req.body;
    const campaignId = `camp_${Date.now()}`;
    const sectionsJson = JSON.stringify(body.sections_json || []);
    const productSelection = JSON.stringify(body.product_selection || {});

    const [result] = await pool.query(
      `INSERT INTO email_campaigns (campaign_id, name, campaign_type, subject, preview_text, from_name, reply_email, status, target_filter, sections_json, product_selection) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [
        campaignId,
        body.name || 'New Campaign',
        body.campaign_type || 'Newsletter',
        body.subject || 'Exclusive News from Zubelin',
        body.preview_text || '',
        body.from_name || 'Zubelin Jewellery',
        body.reply_email || 'info@zubelin.com',
        body.status || 'Draft',
        body.target_filter || 'Everyone',
        sectionsJson,
        productSelection
      ]
    );

    const [inserted] = await pool.query('SELECT * FROM email_campaigns WHERE id = ?', [result.insertId]);
    return res.json(inserted[0]);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: RENDER EMAIL PREVIEW
router.post('/admin/email/builder/render-preview', adminOnlyMiddleware, async (req, res) => {
  try {
    const { sections, context } = req.body;
    const html = compileEmailHtml(sections || [], context || {});
    return res.json({ html });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: SEND EMAIL VIA RESEND
router.post('/admin/marketing/send-email', adminOnlyMiddleware, async (req, res) => {
  try {
    const { recipient_email, subject, html_content, campaign_id } = req.body;
    if (!recipient_email || !subject) {
      return res.status(400).json({ detail: 'Recipient email and subject are required.' });
    }

    const resend = getResendClient();
    const senderEmail = process.env.SENDER_EMAIL || 'info@zubelin.com';

    let resendId = null;
    let status = 'Sent';

    if (resend) {
      try {
        const response = await resend.emails.send({
          from: `Zubelin Jewellery <${senderEmail}>`,
          to: recipient_email,
          subject,
          html: html_content || '<p>Hello from Zubelin Paris!</p>'
        });
        resendId = response.data?.id || null;
      } catch (sendErr) {
        status = 'Failed';
      }
    } else {
      console.log(`[DEV EMAIL] To: ${recipient_email} | Subject: ${subject}`);
    }

    await pool.query(
      `INSERT INTO email_logs (campaign_id, email, subject, status, resend_id) VALUES (?, ?, ?, ?, ?)`,
      [campaign_id || null, recipient_email, subject, status, resendId]
    );

    return res.json({ ok: true, status, resend_id: resendId });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: EMAIL SUBSCRIBERS
router.get('/admin/email/subscribers', adminOnlyMiddleware, async (req, res) => {
  try {
    const [subscribers] = await pool.query('SELECT * FROM email_subscribers ORDER BY created_at DESC');
    return res.json(subscribers);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.post('/admin/email/subscribers/import-csv', adminOnlyMiddleware, async (req, res) => {
  try {
    const { emails } = req.body;
    if (!emails || !Array.isArray(emails)) {
      return res.status(400).json({ detail: 'Array of email strings required.' });
    }

    let count = 0;
    for (const email of emails) {
      const clean = String(email).toLowerCase().trim();
      if (clean.includes('@')) {
        const token = crypto.randomBytes(16).toString('hex');
        await pool.query(
          'INSERT IGNORE INTO email_subscribers (email, status, unsubscribe_token) VALUES (?, "Subscribed", ?)',
          [clean, token]
        );
        count++;
      }
    }

    return res.json({ ok: true, imported_count: count });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

module.exports = router;
