import express from 'express';
import cors from 'cors';
import cookieParser from 'cookie-parser';
import dotenv from 'dotenv';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

import { initDb } from './db.js';
import authRouter from './routes/auth.js';
import accountRouter from './routes/account.js';
import productsRouter from './routes/products.js';
import ordersRouter from './routes/orders.js';
import reviewsRouter from './routes/reviews.js';
import marketingRouter from './routes/marketing.js';
import adminRouter from './routes/admin.js';

dotenv.config();

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
function getPort() {
  const envPort = process.env.PORT;
  if (!envPort) return 8000;
  if (typeof envPort === 'string' && (envPort.startsWith('/') || envPort.startsWith('\\\\'))) {
    return envPort;
  }
  const parsed = parseInt(envPort, 10);
  return isNaN(parsed) ? envPort : parsed;
}
const PORT = getPort();

// Middleware
app.use(cookieParser());
app.use(express.json({ limit: '50mb' }));
app.use(express.urlencoded({ extended: true, limit: '50mb' }));

// CORS setup matching FastAPI backend
const allowedOrigins = [
  'http://localhost:3000',
  'http://127.0.0.1:3000',
  'http://localhost:3001',
  'http://127.0.0.1:3001',
  'http://localhost:3002',
  'http://127.0.0.1:3002',
  'http://localhost:5173',
  'http://127.0.0.1:5173',
  'http://localhost:8000',
  'http://127.0.0.1:8000'
];

if (process.env.FRONTEND_URL) {
  allowedOrigins.push(process.env.FRONTEND_URL);
}

app.use(
  cors({
    origin: (origin, callback) => {
      // allow requests with no origin (like mobile apps, curl, or same-origin)
      if (!origin || allowedOrigins.includes(origin) || process.env.CORS_ORIGINS === '*') {
        return callback(null, true);
      }
      return callback(null, true);
    },
    credentials: true,
    methods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'PATCH'],
    allowedHeaders: ['Content-Type', 'Authorization', 'X-Requested-With', 'X-Google-Credential']
  })
);

// Serve static uploads
const uploadsPath = path.join(process.cwd(), 'uploads');
if (!fs.existsSync(uploadsPath)) {
  fs.mkdirSync(uploadsPath, { recursive: true });
}
app.use('/uploads', express.static(uploadsPath));

// Static logo endpoint matching Python backend
app.get('/logo_main.png', (req, res) => {
  const logoPath = path.join(process.cwd(), 'logo_main.png');
  if (fs.existsSync(logoPath)) {
    return res.sendFile(logoPath);
  }
  return res.redirect('https://pub-84196144e5424dfeb6714c33118cf411.r2.dev/zubelin-logo.png');
});

// Health check / root status
app.get('/', (req, res) => {
  res.json({ message: 'ZUBELIN PARIS Node.js Express API Server Running', status: 'healthy' });
});
app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', engine: 'Node.js Express' });
});

// Mount Routers with `/api` prefix to ensure full frontend compatibility
app.use('/api/auth', authRouter);
app.use('/api/account', accountRouter);
app.use('/api', productsRouter);
app.use('/api', ordersRouter);
app.use('/api', reviewsRouter);
app.use('/api', marketingRouter);
app.use('/api', adminRouter);

// Global Error Handler
app.use((err, req, res, next) => {
  console.error('Unhandled error:', err);
  res.status(err.status || 500).json({
    detail: err.message || 'Internal Server Error'
  });
});

// Start Express Server FIRST so Hostinger / Reverse Proxy detects process as healthy immediately
const server = app.listen(PORT, () => {
  console.log(`====================================================`);
  console.log(`  ZUBELIN PARIS Node.js Express Backend`);
  console.log(`  Listening on ${PORT}`);
  console.log(`  API Base URL: /api`);
  console.log(`====================================================`);

  // Initialize DB asynchronously in background so DB connection issues don't kill the server process
  initDb().catch((err) => {
    console.error('Non-fatal DB init error (will retry on incoming requests):', err);
  });
});

server.on('error', (err) => {
  console.error('Server listen error:', err);
});

process.on('uncaughtException', (err) => {
  console.error('Uncaught Exception caught:', err?.message || err);
});

process.on('unhandledRejection', (reason, promise) => {
  console.error('Unhandled Rejection caught:', reason);
});
