const express = require('express');
const crypto = require('crypto');
const { pool } = require('../db.js');
const { authMiddleware, optionalAuthMiddleware } = require('../middleware/auth.js');

const router = express.Router();

// GET USER ORDERS
router.get('/orders', authMiddleware, async (req, res) => {
  try {
    const [txns] = await pool.query(
      'SELECT * FROM payment_transactions WHERE user_id = ? ORDER BY created_at DESC',
      [req.user.user_id]
    );

    const [orders] = await pool.query(
      'SELECT * FROM orders WHERE user_id = ? OR customer_email = ? ORDER BY created_at DESC',
      [req.user.user_id, req.user.email]
    );

    const mappedTxns = txns.map((t) => ({
      session_id: t.session_id,
      amount: t.amount,
      currency: t.currency,
      status: t.status,
      payment_status: t.payment_status,
      items: typeof t.items === 'string' ? JSON.parse(t.items || '[]') : (t.items || []),
      metadata: typeof t.metadata === 'string' ? JSON.parse(t.metadata || '{}') : (t.metadata || {}),
      created_at: t.created_at
    }));

    const mappedOrders = orders.map((o) => ({
      order_number: o.order_number,
      invoice_number: o.invoice_number,
      session_id: o.session_id || o.order_number,
      total_amount: o.total_amount,
      payment_status: o.payment_status,
      order_status: o.order_status,
      items: typeof o.order_items === 'string' ? JSON.parse(o.order_items || '[]') : (o.order_items || []),
      shipping_address: typeof o.shipping_address === 'string' ? JSON.parse(o.shipping_address || '{}') : (o.shipping_address || {}),
      created_at: o.created_at
    }));

    return res.json({ transactions: mappedTxns, orders: mappedOrders });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// UPDATE ORDER BY SESSION ID
router.put('/orders/:session_id', authMiddleware, async (req, res) => {
  try {
    const { session_id } = req.params;
    const { status, payment_status } = req.body;

    await pool.query(
      'UPDATE payment_transactions SET status = COALESCE(?, status), payment_status = COALESCE(?, payment_status), updated_at = NOW() WHERE session_id = ? AND user_id = ?',
      [status, payment_status, session_id, req.user.user_id]
    );

    await pool.query(
      'UPDATE orders SET order_status = COALESCE(?, order_status), payment_status = COALESCE(?, payment_status), updated_at = NOW() WHERE (session_id = ? OR order_number = ?) AND (user_id = ? OR customer_email = ?)',
      [status, payment_status, session_id, session_id, req.user.user_id, req.user.email]
    );

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// CANCEL ORDER BY SESSION ID
router.delete('/orders/:session_id', authMiddleware, async (req, res) => {
  try {
    const { session_id } = req.params;

    await pool.query(
      'UPDATE payment_transactions SET status = "cancelled", updated_at = NOW() WHERE session_id = ? AND user_id = ?',
      [session_id, req.user.user_id]
    );

    await pool.query(
      'UPDATE orders SET order_status = "Cancelled", updated_at = NOW() WHERE (session_id = ? OR order_number = ?) AND (user_id = ? OR customer_email = ?)',
      [session_id, session_id, req.user.user_id, req.user.email]
    );

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// CREATE SAMPLE ORDER
router.post('/orders/sample', authMiddleware, async (req, res) => {
  try {
    const sessionId = `ZBL-${Date.now().toString(36).toUpperCase()}-${crypto.randomBytes(3).toString('hex').toUpperCase()}`;
    const orderNum = `ORD-${Date.now().toString(36).toUpperCase()}`;
    const invNum = `INV-${Date.now().toString(36).toUpperCase()}`;

    const items = [
      {
        slug: 'royal-kundan-necklace-set',
        name: 'Royal Kundan Choker Necklace Set',
        price: 2499,
        quantity: 1,
        image: 'https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?auto=format&fit=crop&q=80&w=600'
      }
    ];

    const metadata = {
      customer_name: req.user.name || 'Valued Customer',
      address_details: {
        full_name: req.user.name || 'Valued Customer',
        line1: '123 Royal Heritage Lane',
        city: 'Jaipur',
        state: 'Rajasthan',
        postal_code: '302001',
        country: 'India',
        phone: '+91 9876543210'
      },
      payment_method: 'Razorpay Online'
    };

    await pool.query(
      `INSERT INTO payment_transactions (session_id, user_id, email, amount, currency, status, payment_status, items, metadata) VALUES (?, ?, ?, ?, 'inr', 'completed', 'paid', ?, ?)`,
      [sessionId, req.user.user_id, req.user.email, 2499, JSON.stringify(items), JSON.stringify(metadata)]
    );

    await pool.query(
      `INSERT INTO orders (order_number, invoice_number, session_id, user_id, customer_name, customer_email, shipping_address, order_items, total_quantity, subtotal, total_amount, payment_status, order_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 2499, 2499, 'paid', 'Processing')`,
      [orderNum, invNum, sessionId, req.user.user_id, req.user.name || 'Valued Customer', req.user.email, JSON.stringify(metadata.address_details), JSON.stringify(items)]
    );

    return res.json({
      ok: true,
      order: {
        session_id: sessionId,
        order_number: orderNum,
        amount: 2499,
        items
      }
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// GET ORDER INVOICE HTML / PRINT
router.get('/orders/:session_id/invoice', optionalAuthMiddleware, async (req, res) => {
  try {
    const { session_id } = req.params;
    const cleanId = session_id.replace('ZBL-', '').replace('ZBL', '').trim();

    const [txns] = await pool.query(
      'SELECT * FROM payment_transactions WHERE session_id = ? OR session_id LIKE ? LIMIT 1',
      [session_id, `%${cleanId}%`]
    );

    let txn = txns[0];
    if (!txn) {
      const [orders] = await pool.query(
        'SELECT * FROM orders WHERE order_number = ? OR session_id = ? OR invoice_number = ? OR session_id LIKE ? OR order_number LIKE ? LIMIT 1',
        [session_id, session_id, session_id, `%${cleanId}%`, `%${cleanId}%`]
      );
      if (orders[0]) {
        const o = orders[0];
        txn = {
          session_id: o.session_id || o.order_number,
          user_id: o.user_id || 'guest',
          email: o.customer_email,
          amount: o.total_amount,
          currency: 'inr',
          status: 'completed',
          payment_status: o.payment_status || 'paid',
          items: typeof o.order_items === 'string' ? JSON.parse(o.order_items || '[]') : (o.order_items || []),
          metadata: {
            customer_name: o.customer_name,
            payment_method: o.payment_method || 'Razorpay Online Payment',
            address_details: typeof o.shipping_address === 'string' ? JSON.parse(o.shipping_address || '{}') : (o.shipping_address || {})
          },
          created_at: o.created_at
        };
      }
    }

    const items = txn ? (typeof txn.items === 'string' ? JSON.parse(txn.items || '[]') : txn.items) : [];
    const metadata = txn ? (typeof txn.metadata === 'string' ? JSON.parse(txn.metadata || '{}') : txn.metadata) : {};
    const address = metadata.address_details || {};
    const amount = txn ? txn.amount : 0;
    const dateStr = txn && txn.created_at ? new Date(txn.created_at).toLocaleDateString('en-IN') : new Date().toLocaleDateString('en-IN');

    const html = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <title>Invoice - ZUBELIN PARIS</title>
        <style>
          body { font-family: 'Helvetica Neue', Arial, sans-serif; margin: 40px; color: #1a1a1a; background: #fff; }
          .header { display: flex; justify-content: space-between; border-bottom: 2px solid #D4AF37; padding-bottom: 20px; }
          .logo { font-size: 24px; font-weight: bold; letter-spacing: 2px; color: #1a1a1a; }
          .title { font-size: 28px; font-weight: 300; color: #D4AF37; }
          .details-grid { display: flex; justify-content: space-between; margin: 30px 0; }
          .box { width: 48%; font-size: 14px; line-height: 1.6; }
          table { width: 100%; border-collapse: collapse; margin-top: 30px; }
          th { background: #f8f8f8; border-bottom: 2px solid #ddd; padding: 12px; text-align: left; font-size: 13px; text-transform: uppercase; }
          td { border-bottom: 1px solid #eee; padding: 14px 12px; font-size: 14px; }
          .total-box { margin-top: 30px; text-align: right; font-size: 18px; font-weight: bold; color: #1a1a1a; }
          .footer { margin-top: 60px; text-align: center; font-size: 12px; color: #888; border-top: 1px solid #eee; padding-top: 20px; }
        </style>
      </head>
      <body>
        <div class="header">
          <div>
            <div class="logo">ZUBELIN PARIS</div>
            <div style="font-size: 12px; color: #666; margin-top: 4px;">Maison De Joaillerie</div>
          </div>
          <div style="text-align: right;">
            <div class="title">INVOICE</div>
            <div style="font-size: 13px; color: #555; margin-top: 4px;">Session: ${session_id}</div>
            <div style="font-size: 13px; color: #555;">Date: ${dateStr}</div>
          </div>
        </div>

        <div class="details-grid">
          <div class="box">
            <strong>BILLED TO:</strong><br>
            ${metadata.customer_name || address.full_name || 'Customer'}<br>
            ${txn ? txn.email : ''}<br>
            ${address.line1 || ''} ${address.line2 || ''}<br>
            ${address.city || ''}, ${address.state || ''} - ${address.postal_code || ''}<br>
            ${address.country || ''}
          </div>
          <div class="box" style="text-align: right;">
            <strong>PAYMENT INFO:</strong><br>
            Payment Method: ${metadata.payment_method || 'Online Payment'}<br>
            Payment Status: <span style="color: green; font-weight: bold;">${(txn?.payment_status || 'PAID').toUpperCase()}</span><br>
            Currency: INR (₹)
          </div>
        </div>

        <table>
          <thead>
            <tr>
              <th>Item Description</th>
              <th>Qty</th>
              <th>Unit Price</th>
              <th style="text-align: right;">Total</th>
            </tr>
          </thead>
          <tbody>
            ${
              items.map((i) => `
                <tr>
                  <td>${i.name || i.title || i.slug}</td>
                  <td>${i.quantity || 1}</td>
                  <td>₹${(i.price || amount).toLocaleString('en-IN')}</td>
                  <td style="text-align: right;">₹${((i.price || amount) * (i.quantity || 1)).toLocaleString('en-IN')}</td>
                </tr>
              `).join('') || `
                <tr>
                  <td>Jewellery Items Order</td>
                  <td>1</td>
                  <td>₹${amount.toLocaleString('en-IN')}</td>
                  <td style="text-align: right;">₹${amount.toLocaleString('en-IN')}</td>
                </tr>
              `
            }
          </tbody>
        </table>

        <div class="total-box">
          Total Amount Paid: ₹${amount.toLocaleString('en-IN')}
        </div>

        <div class="footer">
          Thank you for shopping with ZUBELIN PARIS.<br>
          For support or returns, email info@zubelin.com or visit https://zubelin.com
        </div>

        <script>
          if (window.location.search.includes('print=true')) {
            window.print();
          }
        </script>
      </body>
      </html>
    `;

    res.setHeader('Content-Type', 'text/html');
    return res.send(html);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADDRESSES CRUD
router.get('/addresses', authMiddleware, async (req, res) => {
  try {
    const [rows] = await pool.query(
      'SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC, created_at DESC',
      [req.user.user_id]
    );
    return res.json(rows);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.post('/addresses', authMiddleware, async (req, res) => {
  try {
    const { full_name, line1, line2, city, state, district, postal_code, country, phone, label, is_default } = req.body;
    if (!full_name || !line1 || !city || !postal_code || !country) {
      return res.status(400).json({ detail: 'Required address fields missing.' });
    }

    if (is_default) {
      await pool.query('UPDATE addresses SET is_default = 0 WHERE user_id = ?', [req.user.user_id]);
    }

    const [result] = await pool.query(
      `INSERT INTO addresses (user_id, full_name, line1, line2, city, state, district, postal_code, country, phone, label, is_default) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [req.user.user_id, full_name, line1, line2 || null, city, state || null, district || null, postal_code, country, phone || null, label || null, is_default ? 1 : 0]
    );

    const [inserted] = await pool.query('SELECT * FROM addresses WHERE id = ?', [result.insertId]);
    return res.json(inserted[0]);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.put('/addresses/:id', authMiddleware, async (req, res) => {
  try {
    const { id } = req.params;
    const { full_name, line1, line2, city, state, district, postal_code, country, phone, label, is_default } = req.body;

    if (is_default) {
      await pool.query('UPDATE addresses SET is_default = 0 WHERE user_id = ?', [req.user.user_id]);
    }

    await pool.query(
      `UPDATE addresses SET full_name = COALESCE(?, full_name), line1 = COALESCE(?, line1), line2 = COALESCE(?, line2), city = COALESCE(?, city), state = COALESCE(?, state), district = COALESCE(?, district), postal_code = COALESCE(?, postal_code), country = COALESCE(?, country), phone = COALESCE(?, phone), label = COALESCE(?, label), is_default = COALESCE(?, is_default) WHERE id = ? AND user_id = ?`,
      [full_name, line1, line2, city, state, district, postal_code, country, phone, label, is_default !== undefined ? (is_default ? 1 : 0) : null, id, req.user.user_id]
    );

    const [updated] = await pool.query('SELECT * FROM addresses WHERE id = ?', [id]);
    return res.json(updated[0]);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.delete('/addresses/:id', authMiddleware, async (req, res) => {
  try {
    const { id } = req.params;
    await pool.query('DELETE FROM addresses WHERE id = ? AND user_id = ?', [id, req.user.user_id]);
    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// WISHLIST CRUD
router.get('/wishlist', authMiddleware, async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT slug FROM wishlists WHERE user_id = ?', [req.user.user_id]);
    return res.json({ wishlist: rows.map((r) => r.slug) });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.post('/wishlist', authMiddleware, async (req, res) => {
  try {
    const { slug } = req.body;
    if (!slug) return res.status(400).json({ detail: 'Product slug required.' });

    await pool.query(
      'INSERT IGNORE INTO wishlists (user_id, slug) VALUES (?, ?)',
      [req.user.user_id, slug]
    );

    const [rows] = await pool.query('SELECT slug FROM wishlists WHERE user_id = ?', [req.user.user_id]);
    return res.json({ wishlist: rows.map((r) => r.slug) });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.delete('/wishlist', authMiddleware, async (req, res) => {
  try {
    await pool.query('DELETE FROM wishlists WHERE user_id = ?', [req.user.user_id]);
    return res.json({ wishlist: [] });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

router.delete('/wishlist/:slug', authMiddleware, async (req, res) => {
  try {
    const { slug } = req.params;
    await pool.query('DELETE FROM wishlists WHERE user_id = ? AND slug = ?', [req.user.user_id, slug]);

    const [rows] = await pool.query('SELECT slug FROM wishlists WHERE user_id = ?', [req.user.user_id]);
    return res.json({ wishlist: rows.map((r) => r.slug) });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

module.exports = router;
