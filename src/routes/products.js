const express = require('express');
const fs = require('fs');
const path = require('path');
const multer = require('multer');
const { pool } = require('../db.js');
const { adminOnlyMiddleware } = require('../middleware/auth.js');

const router = express.Router();

// Multer storage for image uploads
const uploadDir = path.join(process.cwd(), 'uploads');
if (!fs.existsSync(uploadDir)) {
  fs.mkdirSync(uploadDir, { recursive: true });
}

const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, uploadDir);
  },
  filename: (req, file, cb) => {
    const ext = path.extname(file.originalname) || '.jpg';
    cb(null, `img_${Date.now()}_${Math.random().toString(36).substr(2, 6)}${ext}`);
  }
});
const upload = multer({ storage });

async function ensureSeedProducts() {
  try {
    const [rows] = await pool.query('SELECT COUNT(*) as count FROM products');
    if (rows[0].count === 0) {
      const seedPath = path.join(process.cwd(), 'products_seed.json');
      if (fs.existsSync(seedPath)) {
        const seedData = JSON.parse(fs.readFileSync(seedPath, 'utf8'));
        for (const item of seedData) {
          const prodId = item.product_id || item.details?.sku || `prod_${Date.now()}_${Math.random().toString(36).substr(2, 4)}`;
          const slug = item.slug || item.name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
          await pool.query(
            `INSERT INTO products (product_id, slug, name, tagline, price, volume, family, intensity, season, notes, description, image, images, accent, edition, details) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
            [
              prodId,
              slug,
              item.name,
              item.tagline || '',
              item.price || 0,
              item.volume || '1 Piece',
              item.family || 'Jewellery',
              item.intensity || 'Gold Plated',
              item.season || 'Regular',
              JSON.stringify(item.notes || {}),
              item.description || '',
              item.image || '',
              JSON.stringify(item.images || []),
              item.accent || '#D4AF37',
              item.edition || 'Signature',
              JSON.stringify(item.details || {})
            ]
          );
        }
        console.log(`Seeded ${seedData.length} products from products_seed.json.`);
      }
    }
  } catch (err) {
    console.error('Seed products error:', err);
  }
}

// GET ALL PRODUCTS (Public)
router.get('/products', async (req, res) => {
  try {
    await ensureSeedProducts();
    const [products] = await pool.query('SELECT * FROM products ORDER BY id DESC');

    const mapped = products.map((p) => ({
      id: p.id,
      product_id: p.product_id || `prod_${p.id}`,
      slug: p.slug,
      name: p.name,
      tagline: p.tagline,
      price: p.price,
      volume: p.volume,
      family: p.family,
      intensity: p.intensity,
      season: p.season,
      notes: typeof p.notes === 'string' ? JSON.parse(p.notes || '{}') : (p.notes || {}),
      description: p.description,
      image: p.image,
      images: typeof p.images === 'string' ? JSON.parse(p.images || '[]') : (p.images || []),
      accent: p.accent,
      edition: p.edition,
      details: typeof p.details === 'string' ? JSON.parse(p.details || '{}') : (p.details || {})
    }));

    return res.json(mapped);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// GET PRODUCT BY SLUG (Public)
router.get('/products/:slug', async (req, res) => {
  try {
    const { slug } = req.params;
    const [products] = await pool.query(
      'SELECT * FROM products WHERE slug = ? OR product_id = ? OR id = ? LIMIT 1',
      [slug, slug, isNaN(slug) ? 0 : parseInt(slug, 10)]
    );

    if (products.length === 0) {
      return res.status(404).json({ detail: 'Product not found' });
    }

    const p = products[0];
    return res.json({
      id: p.id,
      product_id: p.product_id || `prod_${p.id}`,
      slug: p.slug,
      name: p.name,
      tagline: p.tagline,
      price: p.price,
      volume: p.volume,
      family: p.family,
      intensity: p.intensity,
      season: p.season,
      notes: typeof p.notes === 'string' ? JSON.parse(p.notes || '{}') : (p.notes || {}),
      description: p.description,
      image: p.image,
      images: typeof p.images === 'string' ? JSON.parse(p.images || '[]') : (p.images || []),
      accent: p.accent,
      edition: p.edition,
      details: typeof p.details === 'string' ? JSON.parse(p.details || '{}') : (p.details || {})
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: GET PRODUCTS
router.get('/admin/products', adminOnlyMiddleware, async (req, res) => {
  try {
    const [products] = await pool.query('SELECT * FROM products ORDER BY id DESC');
    return res.json(
      products.map((p) => ({
        id: p.id,
        product_id: p.product_id || `prod_${p.id}`,
        slug: p.slug,
        name: p.name,
        tagline: p.tagline,
        price: p.price,
        volume: p.volume,
        family: p.family,
        intensity: p.intensity,
        season: p.season,
        notes: typeof p.notes === 'string' ? JSON.parse(p.notes || '{}') : (p.notes || {}),
        description: p.description,
        image: p.image,
        images: typeof p.images === 'string' ? JSON.parse(p.images || '[]') : (p.images || []),
        accent: p.accent,
        edition: p.edition,
        details: typeof p.details === 'string' ? JSON.parse(p.details || '{}') : (p.details || {})
      }))
    );
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: ADD PRODUCT
router.post('/admin/products', adminOnlyMiddleware, upload.single('image_file'), async (req, res) => {
  try {
    const body = req.body;
    let mainImageUrl = body.image || '';

    if (req.file) {
      const backendUrl = process.env.BACKEND_URL || 'http://localhost:8000';
      mainImageUrl = `${backendUrl}/uploads/${req.file.filename}`;
    }

    const slug = body.slug || body.name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    const productId = body.product_id || `prod_${Date.now()}`;
    const images = typeof body.images === 'string' ? JSON.parse(body.images || '[]') : (body.images || []);
    const details = typeof body.details === 'string' ? JSON.parse(body.details || '{}') : (body.details || {});
    const notes = typeof body.notes === 'string' ? JSON.parse(body.notes || '{}') : (body.notes || {});

    const [result] = await pool.query(
      `INSERT INTO products (product_id, slug, name, tagline, price, volume, family, intensity, season, notes, description, image, images, accent, edition, details) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [
        productId,
        slug,
        body.name,
        body.tagline || '',
        parseFloat(body.price || 0),
        body.volume || '1 Piece',
        body.family || 'Jewellery',
        body.intensity || 'Gold Plated',
        body.season || 'Regular',
        JSON.stringify(notes),
        body.description || '',
        mainImageUrl,
        JSON.stringify(images),
        body.accent || '#D4AF37',
        body.edition || 'Signature',
        JSON.stringify(details)
      ]
    );

    const [newP] = await pool.query('SELECT * FROM products WHERE id = ?', [result.insertId]);
    return res.json(newP[0]);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: UPDATE PRODUCT
router.put('/admin/products/:id', adminOnlyMiddleware, upload.single('image_file'), async (req, res) => {
  try {
    const { id } = req.params;
    const body = req.body;

    const [existing] = await pool.query('SELECT * FROM products WHERE id = ? OR product_id = ? LIMIT 1', [id, id]);
    if (existing.length === 0) {
      return res.status(404).json({ detail: 'Product not found' });
    }

    const p = existing[0];
    let mainImageUrl = body.image || p.image;

    if (req.file) {
      const backendUrl = process.env.BACKEND_URL || 'http://localhost:8000';
      mainImageUrl = `${backendUrl}/uploads/${req.file.filename}`;
    }

    const images = body.images !== undefined ? (typeof body.images === 'string' ? JSON.parse(body.images) : body.images) : p.images;
    const details = body.details !== undefined ? (typeof body.details === 'string' ? JSON.parse(body.details) : body.details) : p.details;
    const notes = body.notes !== undefined ? (typeof body.notes === 'string' ? JSON.parse(body.notes) : body.notes) : p.notes;

    await pool.query(
      `UPDATE products SET name = COALESCE(?, name), tagline = COALESCE(?, tagline), price = COALESCE(?, price), volume = COALESCE(?, volume), family = COALESCE(?, family), intensity = COALESCE(?, intensity), season = COALESCE(?, season), description = COALESCE(?, description), image = ?, images = ?, accent = COALESCE(?, accent), edition = COALESCE(?, edition), details = ?, notes = ? WHERE id = ?`,
      [
        body.name || null,
        body.tagline || null,
        body.price !== undefined ? parseFloat(body.price) : null,
        body.volume || null,
        body.family || null,
        body.intensity || null,
        body.season || null,
        body.description || null,
        mainImageUrl,
        JSON.stringify(images),
        body.accent || null,
        body.edition || null,
        JSON.stringify(details),
        JSON.stringify(notes),
        p.id
      ]
    );

    const [updated] = await pool.query('SELECT * FROM products WHERE id = ?', [p.id]);
    return res.json(updated[0]);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: DELETE PRODUCT
router.delete('/admin/products/:id', adminOnlyMiddleware, async (req, res) => {
  try {
    const { id } = req.params;
    await pool.query('DELETE FROM products WHERE id = ? OR product_id = ?', [id, id]);
    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// CMS: GET CATEGORIES
router.get('/cms/categories', async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT value FROM site_settings WHERE `key` = "cms_categories" LIMIT 1');
    if (rows.length > 0 && rows[0].value) {
      return res.json(JSON.parse(rows[0].value));
    }
    return res.json([
      { key: 'necklaces', title: 'Necklaces', count: 24, image: 'https://images.unsplash.com/photo-1599643477877-530eb83abc8e?auto=format&fit=crop&q=80&w=600' },
      { key: 'earrings', title: 'Earrings', count: 18, image: 'https://images.unsplash.com/photo-1630019852942-f89202989a59?auto=format&fit=crop&q=80&w=600' },
      { key: 'bangles', title: 'Bangles & Bracelets', count: 15, image: 'https://images.unsplash.com/photo-1611591475777-233cd7542d88?auto=format&fit=crop&q=80&w=600' }
    ]);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// CMS: GET HERITAGE
router.get('/cms/heritage', async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT value FROM site_settings WHERE `key` = "cms_heritage" LIMIT 1');
    if (rows.length > 0 && rows[0].value) {
      return res.json(JSON.parse(rows[0].value));
    }
    return res.json({
      title: 'Centuries of Royal Indian Artistry',
      description: 'Zubelin brings timeless elegance to modern women, inspired by Mughal & Rajput royal jewelry.'
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: SAVE CMS CATEGORIES
router.post('/admin/cms/categories', adminOnlyMiddleware, async (req, res) => {
  try {
    const jsonStr = JSON.stringify(req.body);
    await pool.query(
      'INSERT INTO site_settings (`key`, value) VALUES ("cms_categories", ?) ON DUPLICATE KEY UPDATE value = ?',
      [jsonStr, jsonStr]
    );
    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: SAVE CMS HERITAGE
router.post('/admin/cms/heritage', adminOnlyMiddleware, async (req, res) => {
  try {
    const jsonStr = JSON.stringify(req.body);
    await pool.query(
      'INSERT INTO site_settings (`key`, value) VALUES ("cms_heritage", ?) ON DUPLICATE KEY UPDATE value = ?',
      [jsonStr, jsonStr]
    );
    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

module.exports = router;
