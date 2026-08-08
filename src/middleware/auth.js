const jwt = require('jsonwebtoken');
const { pool } = require('../db.js');

const JWT_SECRET = process.env.JWT_SECRET || '3444cf172f7683e1a343070e037871b982a4e65dec803282066c7e5a6ee3c62a';

async function getUserFromTokenOrSession(req) {
  let token = null;

  // 1. Check Authorization header
  const authHeader = req.headers.authorization;
  if (authHeader && authHeader.startsWith('Bearer ')) {
    token = authHeader.substring(7);
  }

  // 2. Check cookies
  if (!token && req.cookies) {
    token = req.cookies.access_token || req.cookies.session_token;
  }

  if (!token) return null;

  // Try decoding JWT
  try {
    const decoded = jwt.verify(token, JWT_SECRET);
    const userIdOrEmail = decoded.sub || decoded.user_id || decoded.email;

    if (userIdOrEmail) {
      const [rows] = await pool.query(
        'SELECT * FROM users WHERE user_id = ? OR email = ? LIMIT 1',
        [userIdOrEmail, userIdOrEmail]
      );
      if (rows.length > 0) {
        return rows[0];
      }
    }
  } catch (jwtErr) {
    // Not a valid JWT, attempt lookup in user_sessions table
  }

  // Check user_sessions table for token
  try {
    const [sessions] = await pool.query(
      'SELECT * FROM user_sessions WHERE session_token = ? AND expires_at > NOW() LIMIT 1',
      [token]
    );
    if (sessions.length > 0) {
      const [users] = await pool.query('SELECT * FROM users WHERE user_id = ? LIMIT 1', [
        sessions[0].user_id
      ]);
      if (users.length > 0) {
        return users[0];
      }
    }
  } catch (sessErr) {
    // Ignore error
  }

  return null;
}

async function authMiddleware(req, res, next) {
  const user = await getUserFromTokenOrSession(req);
  if (!user) {
    return res.status(401).json({ detail: 'Not authenticated. Session expired or missing.' });
  }
  req.user = user;
  next();
}

async function optionalAuthMiddleware(req, res, next) {
  const user = await getUserFromTokenOrSession(req);
  req.user = user || null;
  next();
}

async function adminOnlyMiddleware(req, res, next) {
  const user = await getUserFromTokenOrSession(req);
  if (!user) {
    return res.status(401).json({ detail: 'Not authenticated.' });
  }
  if (user.role !== 'admin') {
    return res.status(403).json({ detail: 'Forbidden. Admin privileges required.' });
  }
  req.user = user;
  next();
}

function createToken(payload, expiresIn = '7d') {
  return jwt.sign(payload, JWT_SECRET, { expiresIn });
}

module.exports = {
  getUserFromTokenOrSession,
  authMiddleware,
  optionalAuthMiddleware,
  adminOnlyMiddleware,
  createToken
};
