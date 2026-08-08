const express = require('express');
const { pool } = require('../db.js');
const { adminOnlyMiddleware } = require('../middleware/auth.js');

const router = express.Router();

// PUBLIC: GET DISCOUNT SETTINGS
router.get('/discount-settings', async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT * FROM discount_configs WHERE id = 1 LIMIT 1');
    if (rows.length > 0) {
      const cfg = rows[0];
      return res.json({
        min_threshold: cfg.min_threshold,
        threshold_discount_percent: cfg.threshold_discount_percent,
        base_discount_percent: cfg.base_discount_percent,
        is_active: Boolean(cfg.is_active)
      });
    }
    return res.json({
      min_threshold: 1000.0,
      threshold_discount_percent: 25.0,
      base_discount_percent: 0.0,
      is_active: true
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: GET DISCOUNT SETTINGS
router.get('/admin/discount-settings', adminOnlyMiddleware, async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT * FROM discount_configs WHERE id = 1 LIMIT 1');
    if (rows.length > 0) {
      const cfg = rows[0];
      return res.json({
        min_threshold: cfg.min_threshold,
        threshold_discount_percent: cfg.threshold_discount_percent,
        base_discount_percent: cfg.base_discount_percent,
        is_active: Boolean(cfg.is_active)
      });
    }
    return res.json({
      min_threshold: 1000.0,
      threshold_discount_percent: 25.0,
      base_discount_percent: 0.0,
      is_active: true
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: UPDATE DISCOUNT SETTINGS
router.put('/admin/discount-settings', adminOnlyMiddleware, async (req, res) => {
  try {
    const { min_threshold, threshold_discount_percent, base_discount_percent, is_active } = req.body;

    await pool.query(
      `INSERT INTO discount_configs (id, min_threshold, threshold_discount_percent, base_discount_percent, is_active) VALUES (1, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE min_threshold = VALUES(min_threshold), threshold_discount_percent = VALUES(threshold_discount_percent), base_discount_percent = VALUES(base_discount_percent), is_active = VALUES(is_active)`,
      [
        min_threshold !== undefined ? parseFloat(min_threshold) : 1000.0,
        threshold_discount_percent !== undefined ? parseFloat(threshold_discount_percent) : 25.0,
        base_discount_percent !== undefined ? parseFloat(base_discount_percent) : 0.0,
        is_active !== undefined ? (is_active ? 1 : 0) : 1
      ]
    );

    return res.json({ ok: true, message: 'Discount settings updated successfully.' });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// CONTACT FORM SUBMISSION
router.post('/contact', async (req, res) => {
  try {
    const { name, email, subject, message } = req.body;
    if (!name || !email || !message) {
      return res.status(400).json({ detail: 'Name, email, and message are required.' });
    }

    await pool.query(
      'INSERT INTO contact_messages (name, email, subject, message) VALUES (?, ?, ?, ?)',
      [name, email, subject || null, message]
    );

    return res.json({ ok: true, message: 'Your message has been sent successfully!' });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// CHECK PINCODE SERVICEABILITY
router.get('/pincode/check/:pincode', async (req, res) => {
  try {
    const { pincode } = req.params;
    const cleanPincode = String(pincode).trim();

    const [rows] = await pool.query('SELECT * FROM delivery_pincodes WHERE pincode = ? LIMIT 1', [cleanPincode]);
    if (rows.length > 0) {
      const pin = rows[0];
      return res.json({
        serviceable: Boolean(pin.delivery_available),
        pincode: pin.pincode,
        city: pin.city,
        state: pin.state,
        cod_available: Boolean(pin.cod_available),
        estimated_days: pin.delivery_days || '3-5 Business Days'
      });
    }

    // Default fallback serviceability check
    if (cleanPincode.length === 6 && !isNaN(cleanPincode)) {
      return res.json({
        serviceable: true,
        pincode: cleanPincode,
        city: 'All India Serviceable',
        state: 'India',
        cod_available: true,
        estimated_days: '3-5 Business Days'
      });
    }

    return res.status(400).json({ serviceable: false, detail: 'Invalid or non-serviceable pincode.' });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: GET PINCODES
router.get('/admin/pincodes', adminOnlyMiddleware, async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT * FROM delivery_pincodes ORDER BY pincode ASC');
    return res.json(rows);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: SAVE PINCODE
router.post('/admin/pincodes', adminOnlyMiddleware, async (req, res) => {
  try {
    const { pincode, city, state, delivery_available, cod_available, delivery_days } = req.body;
    if (!pincode || !city || !state) {
      return res.status(400).json({ detail: 'Pincode, city, and state are required.' });
    }

    await pool.query(
      `INSERT INTO delivery_pincodes (pincode, city, state, delivery_available, cod_available, delivery_days) VALUES (?, ?, ?, ?, ?, ?) ON DUPLICATE KEY UPDATE city = VALUES(city), state = VALUES(state), delivery_available = VALUES(delivery_available), cod_available = VALUES(cod_available), delivery_days = VALUES(delivery_days)`,
      [pincode, city, state, delivery_available ? 1 : 0, cod_available ? 1 : 0, delivery_days || '3-5 Business Days']
    );

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: METRICS DASHBOARD
router.get('/admin/metrics', adminOnlyMiddleware, async (req, res) => {
  try {
    const [revRows] = await pool.query('SELECT SUM(total_amount) as revenue, COUNT(*) as count FROM orders WHERE payment_status = "paid"');
    const [custRows] = await pool.query('SELECT COUNT(*) as count FROM users WHERE role = "customer"');
    const [prodRows] = await pool.query('SELECT COUNT(*) as count FROM products');
    const [revPendingRows] = await pool.query('SELECT COUNT(*) as count FROM product_reviews WHERE status = "pending"');

    const totalRevenue = revRows[0]?.revenue || 0;
    const totalOrders = revRows[0]?.count || 0;
    const totalCustomers = custRows[0]?.count || 0;
    const totalProducts = prodRows[0]?.count || 0;
    const pendingReviews = revPendingRows[0]?.count || 0;

    return res.json({
      revenue: totalRevenue,
      orders: totalOrders,
      customers: totalCustomers,
      products: totalProducts,
      pending_reviews: pendingReviews
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: REPORTS
router.get('/admin/reports', adminOnlyMiddleware, async (req, res) => {
  try {
    const period = req.query.period || 'month';
    const [orders] = await pool.query('SELECT total_amount, created_at FROM orders WHERE payment_status = "paid"');

    const totalRevenue = orders.reduce((acc, o) => acc + (o.total_amount || 0), 0);
    const totalOrders = orders.length;

    return res.json({
      period,
      total_revenue: totalRevenue,
      total_orders: totalOrders,
      average_order_value: totalOrders > 0 ? parseFloat((totalRevenue / totalOrders).toFixed(2)) : 0
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

module.exports = router;
