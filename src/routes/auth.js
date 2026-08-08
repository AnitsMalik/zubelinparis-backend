const express = require('express');
const bcrypt = require('bcryptjs');
const crypto = require('crypto');
const jwt = require('jsonwebtoken');
const { pool } = require('../db.js');
const { authMiddleware, createToken, getUserFromTokenOrSession } = require('../middleware/auth.js');

const router = express.Router();
const JWT_SECRET = process.env.JWT_SECRET || '3444cf172f7683e1a343070e037871b982a4e65dec803282066c7e5a6ee3c62a';

function publicUser(user) {
  return {
    id: user.user_id || `user_${user.id}`,
    user_id: user.user_id,
    email: user.email,
    name: user.name || '',
    role: user.role || 'customer',
    picture: user.picture || user.avatar || null,
    avatar: user.avatar || user.picture || null,
    provider: user.provider || 'email',
    email_verified: Boolean(user.email_verified),
    created_at: user.created_at,
    updated_at: user.updated_at
  };
}

function setJwtCookies(res, accessToken, refreshToken) {
  const isSecure = process.env.SECURE_COOKIES === 'true';
  res.cookie('access_token', accessToken, {
    httpOnly: true,
    secure: isSecure,
    sameSite: 'lax',
    maxAge: 7 * 24 * 3600 * 1000
  });
  if (refreshToken) {
    res.cookie('refresh_token', refreshToken, {
      httpOnly: true,
      secure: isSecure,
      sameSite: 'lax',
      maxAge: 30 * 24 * 3600 * 1000
    });
  }
}

function clearAuthCookies(res) {
  res.clearCookie('access_token');
  res.clearCookie('refresh_token');
  res.clearCookie('session_token');
}

// REGISTER
router.post('/register', async (req, res) => {
  try {
    const { name, email, password } = req.body;
    if (!email || !password || !name) {
      return res.status(400).json({ detail: 'Name, email, and password are required.' });
    }

    const cleanEmail = String(email).toLowerCase().trim();
    const [existing] = await pool.query('SELECT * FROM users WHERE email = ? LIMIT 1', [cleanEmail]);
    if (existing.length > 0) {
      return res.status(400).json({ detail: 'Account already exists.' });
    }

    const userId = `user_${crypto.randomBytes(8).toString('hex')}`;
    const passwordHash = await bcrypt.hash(password, 10);
    const authProviders = JSON.stringify(['password']);

    await pool.query(
      `INSERT INTO users (user_id, email, name, password_hash, role, auth_providers) VALUES (?, ?, ?, ?, 'customer', ?)`,
      [userId, cleanEmail, name.trim(), passwordHash, authProviders]
    );

    const [newUsers] = await pool.query('SELECT * FROM users WHERE user_id = ? LIMIT 1', [userId]);
    const user = newUsers[0];

    const accessToken = createToken({ sub: userId, email: cleanEmail, role: user.role }, '7d');
    const refreshToken = createToken({ sub: userId, type: 'refresh' }, '30d');

    setJwtCookies(res, accessToken, refreshToken);
    return res.json(publicUser(user));
  } catch (err) {
    console.error('Register error:', err);
    return res.status(500).json({ detail: err.message || 'Server error' });
  }
});

// LOGIN
router.post('/login', async (req, res) => {
  try {
    const { email, password } = req.body;
    if (!email || !password) {
      return res.status(400).json({ detail: 'Email and password are required.' });
    }

    const cleanEmail = String(email).toLowerCase().trim();
    const [users] = await pool.query('SELECT * FROM users WHERE email = ? LIMIT 1', [cleanEmail]);
    const user = users[0];

    if (user && user.password_hash) {
      const match = await bcrypt.compare(password, user.password_hash);
      if (match) {
        // Update last login
        await pool.query('UPDATE users SET last_login = NOW() WHERE id = ?', [user.id]);

        const accessToken = createToken({ sub: user.user_id, email: cleanEmail, role: user.role }, '7d');
        const refreshToken = createToken({ sub: user.user_id, type: 'refresh' }, '30d');

        setJwtCookies(res, accessToken, refreshToken);
        return res.json(publicUser(user));
      }
    }

    return res.status(401).json({ detail: 'Invalid email or password.' });
  } catch (err) {
    console.error('Login error:', err);
    return res.status(500).json({ detail: err.message || 'Server error' });
  }
});

// LOGOUT
router.post('/logout', async (req, res) => {
  try {
    const token = req.cookies?.session_token;
    if (token) {
      await pool.query('DELETE FROM user_sessions WHERE session_token = ?', [token]);
    }
    clearAuthCookies(res);
    return res.json({ ok: true });
  } catch (err) {
    clearAuthCookies(res);
    return res.json({ ok: true });
  }
});

// REFRESH TOKEN
router.post('/refresh', async (req, res) => {
  try {
    const refreshToken = req.cookies?.refresh_token;
    if (!refreshToken) {
      return res.status(401).json({ detail: 'Missing refresh token.' });
    }

    let payload;
    try {
      payload = jwt.verify(refreshToken, JWT_SECRET);
      if (payload.type !== 'refresh') {
        return res.status(401).json({ detail: 'Invalid token type.' });
      }
    } catch (e) {
      return res.status(401).json({ detail: 'Invalid refresh token.' });
    }

    const [users] = await pool.query('SELECT * FROM users WHERE user_id = ? LIMIT 1', [payload.sub]);
    const user = users[0];
    if (!user) {
      return res.status(401).json({ detail: 'User not found.' });
    }

    const newAccessToken = createToken({ sub: user.user_id, email: user.email, role: user.role }, '7d');
    const newRefreshToken = createToken({ sub: user.user_id, type: 'refresh' }, '30d');

    setJwtCookies(res, newAccessToken, newRefreshToken);
    return res.json(publicUser(user));
  } catch (err) {
    return res.status(501).json({ detail: err.message });
  }
});

// ME (Current User)
router.get('/me', authMiddleware, async (req, res) => {
  return res.json(publicUser(req.user));
});

// UPDATE ME
router.put('/me', authMiddleware, async (req, res) => {
  try {
    const { name, picture, avatar } = req.body;
    const updates = [];
    const params = [];

    if (name !== undefined && name !== null) {
      updates.push('name = ?');
      params.push(String(name).trim());
    }
    if (picture !== undefined) {
      updates.push('picture = ?');
      params.push(picture);
    }
    if (avatar !== undefined) {
      updates.push('avatar = ?');
      params.push(avatar);
    }

    if (updates.length > 0) {
      params.push(req.user.id);
      await pool.query(`UPDATE users SET ${updates.join(', ')} WHERE id = ?`, params);
    }

    const [updated] = await pool.query('SELECT * FROM users WHERE id = ? LIMIT 1', [req.user.id]);
    return res.json(publicUser(updated[0]));
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// CHANGE PASSWORD
router.post('/change-password', authMiddleware, async (req, res) => {
  try {
    const { current_password, new_password } = req.body;
    if (!current_password || !new_password) {
      return res.status(400).json({ detail: 'Current and new password are required.' });
    }

    if (!req.user.password_hash) {
      return res.status(400).json({ detail: 'Password not set for this account.' });
    }

    const match = await bcrypt.compare(current_password, req.user.password_hash);
    if (!match) {
      return res.status(400).json({ detail: 'Current password incorrect.' });
    }

    const newHash = await bcrypt.hash(new_password, 10);
    await pool.query('UPDATE users SET password_hash = ? WHERE id = ?', [newHash, req.user.id]);

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// FORGOT PASSWORD
router.post('/forgot-password', async (req, res) => {
  try {
    const { email } = req.body;
    if (!email) return res.status(400).json({ detail: 'Email is required.' });

    const cleanEmail = String(email).toLowerCase().trim();
    const [users] = await pool.query('SELECT * FROM users WHERE email = ? LIMIT 1', [cleanEmail]);
    const user = users[0];

    if (user) {
      const token = crypto.randomBytes(24).toString('hex');
      const expiresAt = new Date(Date.now() + 24 * 3600 * 1000); // 24 hrs

      await pool.query(
        `INSERT INTO password_reset_tokens (user_id, email, token, expires_at) VALUES (?, ?, ?, ?)`,
        [user.user_id, cleanEmail, token, expiresAt]
      );

      const frontendUrl = process.env.FRONTEND_URL || 'http://localhost:3000';
      const resetUrl = `${frontendUrl}/reset-password?token=${token}`;

      return res.json({ ok: true, dev_reset_url: resetUrl, message: 'Password reset link generated.' });
    }

    return res.json({ ok: true, message: 'Email sent if account exists.' });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// RESET PASSWORD
router.post('/reset-password', async (req, res) => {
  try {
    const { token, password } = req.body;
    if (!token || !password) {
      return res.status(400).json({ detail: 'Token and new password are required.' });
    }

    const [tokens] = await pool.query(
      'SELECT * FROM password_reset_tokens WHERE token = ? AND used = 0 AND expires_at > NOW() LIMIT 1',
      [token]
    );

    const rec = tokens[0];
    if (!rec) {
      return res.status(400).json({ detail: 'Invalid or expired token.' });
    }

    const newHash = await bcrypt.hash(password, 10);
    await pool.query('UPDATE users SET password_hash = ? WHERE user_id = ?', [newHash, rec.user_id]);
    await pool.query('UPDATE password_reset_tokens SET used = 1, used_at = NOW() WHERE id = ?', [rec.id]);

    return res.json({ ok: true });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

// GOOGLE AUTH / SESSION
const googleAuthHandler = async (req, res) => {
  try {
    const body = req.body || {};
    const credential = req.headers['x-google-credential'] || body.credential || body.google_token || body.token;
    const userInfo = body.user_info || body.user || {};

    let email = userInfo.email || body.email;
    let name = userInfo.name || body.name || 'Google User';
    let picture = userInfo.picture || body.picture || null;
    let googleId = userInfo.sub || body.google_id || null;

    if (!email && credential) {
      try {
        const decoded = jwt.decode(credential);
        if (decoded && decoded.email) {
          email = decoded.email;
          name = decoded.name || name;
          picture = decoded.picture || picture;
          googleId = decoded.sub || googleId;
        }
      } catch (e) {}
    }

    if (!email) {
      return res.status(400).json({ detail: 'Google account email missing.' });
    }

    const cleanEmail = String(email).toLowerCase().trim();
    const [existing] = await pool.query('SELECT * FROM users WHERE email = ? OR google_id = ? LIMIT 1', [cleanEmail, googleId]);

    let user = existing[0];
    if (!user) {
      const userId = `user_${crypto.randomBytes(8).toString('hex')}`;
      await pool.query(
        `INSERT INTO users (user_id, email, name, picture, google_id, provider, email_verified, auth_providers) VALUES (?, ?, ?, ?, ?, 'google', 1, ?)`,
        [userId, cleanEmail, name, picture, googleId, JSON.stringify(['google'])]
      );
      const [newU] = await pool.query('SELECT * FROM users WHERE user_id = ? LIMIT 1', [userId]);
      user = newU[0];
    } else {
      await pool.query(
        `UPDATE users SET last_login = NOW(), picture = COALESCE(?, picture), google_id = COALESCE(?, google_id) WHERE id = ?`,
        [picture, googleId, user.id]
      );
    }

    const accessToken = createToken({ sub: user.user_id, email: user.email, role: user.role }, '7d');
    const refreshToken = createToken({ sub: user.user_id, type: 'refresh' }, '30d');

    setJwtCookies(res, accessToken, refreshToken);
    return res.json(publicUser(user));
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
};

router.post('/google', googleAuthHandler);
router.post('/google-session', googleAuthHandler);

// CLEAR LOCKOUT (ADMIN)
router.post('/clear-lockout', async (req, res) => {
  try {
    await pool.query('DELETE FROM login_attempts');
    return res.json({ ok: true, message: 'Login lockouts cleared.' });
  } catch (err) {
    return res.status(500).json({ detail: err.message });
  }
});

module.exports = router;
