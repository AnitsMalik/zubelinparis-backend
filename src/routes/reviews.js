const express = require('express');
const fs = require('fs');
const path = require('path');
const multer = require('multer');
const { pool } = require('../db.js');
const { optionalAuthMiddleware, adminOnlyMiddleware } = require('../middleware/auth.js');

const router = express.Router();

const uploadDir = path.join(process.cwd(), 'uploads');
if (!fs.existsSync(uploadDir)) {
  fs.mkdirSync(uploadDir, { recursive: true });
}

const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, uploadDir),
  filename: (req, file, cb) => {
    const ext = path.extname(file.originalname) || '.jpg';
    cb(null, `rev_${Date.now()}_${Math.random().toString(36).substr(2, 6)}${ext}`);
  }
});
const upload = multer({ storage });

// GET REVIEWS FOR A PRODUCT
router.get('/products/:slug/reviews', async (req, res) => {
  try {
    const { slug } = req.params;
    const [reviews] = await pool.query(
      'SELECT * FROM product_reviews WHERE (product_slug = ? OR product_id = ?) AND status = "approved" ORDER BY is_featured DESC, created_at DESC',
      [slug, slug]
    );

    let totalRating = 0;
    const ratingBreakdown = { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0 };

    const mapped = reviews.map((r) => {
      const rating = parseInt(r.rating || 5, 10);
      totalRating += rating;
      if (ratingBreakdown[rating] !== undefined) {
        ratingBreakdown[rating] += 1;
      }
      return {
        id: r.id,
        user_name: r.anonymous ? 'Verified Shopper' : r.user_name,
        rating: r.rating,
        title: r.title,
        comment: r.comment,
        image_url: r.image_url,
        images: typeof r.images === 'string' ? (r.images.startsWith('[') ? JSON.parse(r.images) : r.images.split('\n')) : (r.images || []),
        video_url: r.video_url,
        recommend: Boolean(r.recommend),
        is_verified_buyer: Boolean(r.is_verified_buyer),
        is_featured: Boolean(r.is_featured),
        helpful_count: r.helpful_count,
        admin_reply: r.admin_reply,
        admin_reply_at: r.admin_reply_at,
        created_at: r.created_at
      };
    });

    const averageRating = reviews.length > 0 ? parseFloat((totalRating / reviews.length).toFixed(1)) : 5.0;

    return res.json({
      reviews: mapped,
      total_count: reviews.length,
      average_rating: averageRating,
      rating_breakdown: ratingBreakdown
    });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// SUBMIT REVIEW
const handlePostReview = async (req, res) => {
  try {
    const slug = req.params.slug || req.body.product_slug;
    const { rating, title, comment, user_name, user_email, recommend, anonymous } = req.body;

    if (!comment || !user_name) {
      return res.status(400).json({ detail: 'Comment and name are required.' });
    }

    let imageUrl = req.body.image_url || null;
    if (req.file) {
      const backendUrl = process.env.BACKEND_URL || 'http://localhost:8000';
      imageUrl = `${backendUrl}/uploads/${req.file.filename}`;
    }

    const userId = req.user ? req.user.id : null;

    const [result] = await pool.query(
      `INSERT INTO product_reviews (user_id, product_slug, user_name, user_email, rating, title, comment, image_url, recommend, anonymous, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved')`,
      [
        userId,
        slug,
        user_name,
        user_email || (req.user ? req.user.email : null),
        parseInt(rating || 5, 10),
        title || null,
        comment,
        imageUrl,
        recommend !== undefined ? (recommend ? 1 : 0) : 1,
        anonymous ? 1 : 0
      ]
    );

    const [inserted] = await pool.query('SELECT * FROM product_reviews WHERE id = ?', [result.insertId]);
    return res.json(inserted[0]);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
};

router.post('/reviews', optionalAuthMiddleware, upload.single('image_file'), handlePostReview);
router.post('/products/:slug/reviews', optionalAuthMiddleware, upload.single('image_file'), handlePostReview);

// UPDATE REVIEW
router.put('/reviews/:review_id', optionalAuthMiddleware, async (req, res) => {
  try {
    const { review_id } = req.params;
    const { rating, title, comment } = req.body;

    await pool.query(
      'UPDATE reviews SET rating = COALESCE(?, rating), title = COALESCE(?, title), comment = COALESCE(?, comment), updated_at = NOW() WHERE id = ?',
      [rating, title, comment, review_id]
    );

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// DELETE REVIEW
router.delete('/reviews/:review_id', optionalAuthMiddleware, async (req, res) => {
  try {
    const { review_id } = req.params;
    await pool.query('DELETE FROM product_reviews WHERE id = ?', [review_id]);
    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// MARK HELPFUL
router.post('/reviews/:review_id/helpful', async (req, res) => {
  try {
    const { review_id } = req.params;
    await pool.query('UPDATE product_reviews SET helpful_count = helpful_count + 1 WHERE id = ?', [review_id]);
    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// REPORT REVIEW
router.post('/reviews/:review_id/report', async (req, res) => {
  try {
    const { review_id } = req.params;
    const { reason, user_identifier } = req.body;

    await pool.query('UPDATE product_reviews SET report_count = report_count + 1 WHERE id = ?', [review_id]);
    await pool.query(
      'INSERT INTO review_reports (review_id, user_identifier, reason) VALUES (?, ?, ?)',
      [review_id, user_identifier || 'anonymous', reason || 'Inappropriate content']
    );

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: GET REVIEWS
router.get('/admin/reviews', adminOnlyMiddleware, async (req, res) => {
  try {
    const [reviews] = await pool.query('SELECT * FROM product_reviews ORDER BY created_at DESC');
    return res.json(reviews);
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: UPDATE REVIEW STATUS
router.put('/admin/reviews/:review_id/status', adminOnlyMiddleware, async (req, res) => {
  try {
    const { review_id } = req.params;
    const { status, is_featured } = req.body;

    await pool.query(
      'UPDATE product_reviews SET status = COALESCE(?, status), is_featured = COALESCE(?, is_featured), updated_at = NOW() WHERE id = ?',
      [status, is_featured !== undefined ? (is_featured ? 1 : 0) : null, review_id]
    );

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// ADMIN: REPLY TO REVIEW
router.post('/admin/reviews/:review_id/reply', adminOnlyMiddleware, async (req, res) => {
  try {
    const { review_id } = req.params;
    const { reply } = req.body;

    await pool.query(
      'UPDATE product_reviews SET admin_reply = ?, admin_reply_at = NOW() WHERE id = ?',
      [reply, review_id]
    );

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

module.exports = router;
