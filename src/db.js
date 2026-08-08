const mysql = require('mysql2/promise');
const dotenv = require('dotenv');
const bcrypt = require('bcryptjs');

dotenv.config();

function parseMysqlUrl(urlStr) {
  if (!urlStr) return null;
  // Handle formats like mysql+aiomysql://root:root@127.0.0.1:3308/zubelin_jewellery or mysql://...
  const match = urlStr.match(/^mysql(?:\+[a-z0-9]+)?:\/\/([^:]+):([^@]+)@([^:]+):(\d+)\/([^?]+)/);
  if (match) {
    return {
      user: match[1],
      password: match[2],
      host: match[3],
      port: parseInt(match[4], 10),
      database: match[5]
    };
  }
  return null;
}

const parsedUrl = parseMysqlUrl(process.env.MYSQL_URL);

const dbConfig = {
  host: parsedUrl?.host || process.env.DB_HOST || '127.0.0.1',
  port: parsedUrl?.port || parseInt(process.env.DB_PORT || '3308', 10),
  user: parsedUrl?.user || process.env.DB_USER || 'root',
  password: parsedUrl?.password || process.env.DB_PASSWORD || 'root',
  database: parsedUrl?.database || process.env.DB_NAME || 'zubelin_jewellery',
  waitForConnections: true,
  connectionLimit: 20,
  queueLimit: 0,
  multipleStatements: true
};

const pool = mysql.createPool(dbConfig);

async function initDb() {
  let connection;
  try {
    connection = await pool.getConnection();
    console.log('Initializing MySQL Database Schema...');

    // 1. Users
    await connection.query(`
      CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id VARCHAR(50) UNIQUE NOT NULL,
        email VARCHAR(120) UNIQUE NOT NULL,
        name VARCHAR(120) DEFAULT '',
        password_hash VARCHAR(255),
        role VARCHAR(20) DEFAULT 'customer',
        picture VARCHAR(512),
        avatar VARCHAR(512) NULL,
        google_id VARCHAR(100) UNIQUE NULL,
        provider VARCHAR(20) DEFAULT 'email',
        last_login DATETIME NULL,
        email_verified TINYINT(1) DEFAULT 0,
        auth_providers JSON NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_user_id (user_id),
        INDEX idx_email (email)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 2. User Sessions
    await connection.query(`
      CREATE TABLE IF NOT EXISTS user_sessions (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id VARCHAR(50) NOT NULL,
        session_token VARCHAR(255) UNIQUE NOT NULL,
        expires_at DATETIME NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_session_user_id (user_id),
        INDEX idx_session_token (session_token)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 3. Password Reset Tokens
    await connection.query(`
      CREATE TABLE IF NOT EXISTS password_reset_tokens (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id VARCHAR(50) NOT NULL,
        email VARCHAR(120) NOT NULL,
        token VARCHAR(255) UNIQUE NOT NULL,
        expires_at DATETIME NOT NULL,
        used TINYINT(1) DEFAULT 0,
        used_at DATETIME NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_reset_user_id (user_id),
        INDEX idx_reset_token (token)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 4. Login Attempts
    await connection.query(`
      CREATE TABLE IF NOT EXISTS login_attempts (
        id INT AUTO_INCREMENT PRIMARY KEY,
        identifier VARCHAR(255) UNIQUE NOT NULL,
        count INT DEFAULT 0,
        last_attempt DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_identifier (identifier)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 5. Addresses
    await connection.query(`
      CREATE TABLE IF NOT EXISTS addresses (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id VARCHAR(50) NOT NULL,
        full_name VARCHAR(120) NOT NULL,
        line1 VARCHAR(255) NOT NULL,
        line2 VARCHAR(255) NULL,
        city VARCHAR(100) NOT NULL,
        state VARCHAR(100) NULL,
        district VARCHAR(100) NULL,
        postal_code VARCHAR(20) NOT NULL,
        country VARCHAR(100) NOT NULL,
        phone VARCHAR(20) NULL,
        label VARCHAR(50) NULL,
        is_default TINYINT(1) DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_address_user (user_id)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 6. Wishlists
    await connection.query(`
      CREATE TABLE IF NOT EXISTS wishlists (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id VARCHAR(50) NOT NULL,
        slug VARCHAR(100) NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY idx_user_slug (user_id, slug)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 7. Payment Transactions
    await connection.query(`
      CREATE TABLE IF NOT EXISTS payment_transactions (
        id INT AUTO_INCREMENT PRIMARY KEY,
        session_id VARCHAR(255) UNIQUE NOT NULL,
        user_id VARCHAR(50) NULL,
        email VARCHAR(120) NULL,
        amount DOUBLE NOT NULL,
        currency VARCHAR(10) DEFAULT 'inr',
        status VARCHAR(20) DEFAULT 'pending',
        payment_status VARCHAR(20) DEFAULT 'unpaid',
        items JSON NULL,
        metadata JSON NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME NULL
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 8. Orders
    await connection.query(`
      CREATE TABLE IF NOT EXISTS orders (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_number VARCHAR(50) UNIQUE NOT NULL,
        invoice_number VARCHAR(50) UNIQUE NOT NULL,
        session_id VARCHAR(255) NULL,
        user_id VARCHAR(50) NULL,
        customer_name VARCHAR(120) DEFAULT '',
        customer_email VARCHAR(120) DEFAULT '',
        customer_phone VARCHAR(30) NULL,
        billing_address JSON NULL,
        shipping_address JSON NULL,
        order_items JSON NULL,
        total_quantity INT DEFAULT 1,
        subtotal DOUBLE DEFAULT 0.0,
        coupon_code VARCHAR(50) NULL,
        coupon_discount DOUBLE DEFAULT 0.0,
        gst_amount DOUBLE DEFAULT 0.0,
        shipping_charge DOUBLE DEFAULT 0.0,
        total_amount DOUBLE DEFAULT 0.0,
        payment_method VARCHAR(30) DEFAULT 'razorpay',
        payment_status VARCHAR(20) DEFAULT 'paid',
        order_status VARCHAR(30) DEFAULT 'Processing',
        tracking_number VARCHAR(100) NULL,
        carrier VARCHAR(100) NULL,
        notes TEXT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_order_num (order_number),
        INDEX idx_order_email (customer_email)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 9. Order Items
    await connection.query(`
      CREATE TABLE IF NOT EXISTS order_items (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_number VARCHAR(50) NOT NULL,
        product_slug VARCHAR(120) NOT NULL,
        product_name VARCHAR(255) NOT NULL,
        product_image VARCHAR(512) NULL,
        unit_price DOUBLE DEFAULT 0.0,
        quantity INT DEFAULT 1,
        taxable_value DOUBLE DEFAULT 0.0,
        gst_rate DOUBLE DEFAULT 3.0,
        total_price DOUBLE DEFAULT 0.0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_item_order (order_number)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 10. Order Status History
    await connection.query(`
      CREATE TABLE IF NOT EXISTS order_status_history (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_number VARCHAR(50) NOT NULL,
        previous_status VARCHAR(50) NULL,
        new_status VARCHAR(50) NOT NULL,
        changed_by VARCHAR(50) DEFAULT 'system',
        notes TEXT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_history_order (order_number)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 11. Payments
    await connection.query(`
      CREATE TABLE IF NOT EXISTS payments (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_number VARCHAR(50) NOT NULL,
        session_id VARCHAR(255) NULL,
        payment_method VARCHAR(50) DEFAULT 'razorpay',
        payment_status VARCHAR(30) DEFAULT 'paid',
        transaction_id VARCHAR(100) NULL,
        amount DOUBLE DEFAULT 0.0,
        currency VARCHAR(10) DEFAULT 'INR',
        gateway_response JSON NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_payment_order (order_number)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 12. Shipping Details
    await connection.query(`
      CREATE TABLE IF NOT EXISTS shipping_details (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_number VARCHAR(50) NOT NULL,
        carrier VARCHAR(100) DEFAULT 'Blue Dart Express',
        tracking_number VARCHAR(100) NOT NULL,
        awb_code VARCHAR(100) NULL,
        estimated_delivery VARCHAR(100) DEFAULT '3-5 Business Days',
        shipping_status VARCHAR(50) DEFAULT 'In Transit',
        live_tracking_url VARCHAR(512) NULL,
        shipped_at DATETIME NULL,
        delivered_at DATETIME NULL,
        INDEX idx_ship_order (order_number)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 13. Returns & Refunds
    await connection.query(`
      CREATE TABLE IF NOT EXISTS returns (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_number VARCHAR(50) NOT NULL,
        user_id VARCHAR(50) NULL,
        reason VARCHAR(255) NOT NULL,
        comments TEXT NULL,
        inspection_images JSON NULL,
        status VARCHAR(30) DEFAULT 'Return Requested',
        refund_amount DOUBLE DEFAULT 0.0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS refunds (
        id INT AUTO_INCREMENT PRIMARY KEY,
        order_number VARCHAR(50) NOT NULL,
        return_id INT NULL,
        amount DOUBLE DEFAULT 0.0,
        refund_method VARCHAR(50) DEFAULT 'Original Payment Method',
        refund_status VARCHAR(30) DEFAULT 'Processed',
        transaction_id VARCHAR(100) NULL,
        processed_at DATETIME DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 14. Notifications & Coupons
    await connection.query(`
      CREATE TABLE IF NOT EXISTS notifications (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id VARCHAR(50) NULL,
        email VARCHAR(120) NULL,
        phone VARCHAR(30) NULL,
        order_number VARCHAR(50) NULL,
        channel VARCHAR(20) DEFAULT 'Email',
        notification_type VARCHAR(50) DEFAULT 'Order Placed',
        message TEXT NOT NULL,
        status VARCHAR(20) DEFAULT 'Sent',
        sent_at DATETIME DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS coupons (
        id INT AUTO_INCREMENT PRIMARY KEY,
        code VARCHAR(50) UNIQUE NOT NULL,
        discount_percent DOUBLE DEFAULT 10.0,
        max_discount DOUBLE DEFAULT 500.0,
        min_order_amount DOUBLE DEFAULT 999.0,
        usage_limit INT DEFAULT 100,
        used_count INT DEFAULT 0,
        is_active TINYINT(1) DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        expires_at DATETIME NULL
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 15. Newsletter & Contact Messages
    await connection.query(`
      CREATE TABLE IF NOT EXISTS newsletter_signups (
        email VARCHAR(120) PRIMARY KEY,
        source VARCHAR(50) DEFAULT 'website',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS contact_messages (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(120) NOT NULL,
        email VARCHAR(120) NOT NULL,
        subject VARCHAR(255) NULL,
        message TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 16. Products
    await connection.query(`
      CREATE TABLE IF NOT EXISTS products (
        id INT AUTO_INCREMENT PRIMARY KEY,
        product_id VARCHAR(50) UNIQUE NULL,
        slug VARCHAR(100) UNIQUE NULL,
        name VARCHAR(120) NOT NULL,
        tagline VARCHAR(255) NULL,
        price DOUBLE NOT NULL,
        volume VARCHAR(50) DEFAULT '100ml Eau de Parfum',
        family VARCHAR(50) NOT NULL,
        intensity VARCHAR(50) NOT NULL,
        season VARCHAR(50) NOT NULL,
        notes JSON NULL,
        description TEXT NOT NULL,
        image VARCHAR(512) NOT NULL,
        images JSON NULL,
        accent VARCHAR(10) DEFAULT '#D4AF37',
        edition VARCHAR(50) DEFAULT 'Signature',
        details JSON NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_prod_id (product_id),
        INDEX idx_prod_slug (slug)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 17. Discount Configs & Pincodes & Site Settings
    await connection.query(`
      CREATE TABLE IF NOT EXISTS discount_configs (
        id INT PRIMARY KEY,
        min_threshold DOUBLE DEFAULT 1000.0,
        threshold_discount_percent DOUBLE DEFAULT 25.0,
        base_discount_percent DOUBLE DEFAULT 0.0,
        is_active TINYINT(1) DEFAULT 1,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS delivery_pincodes (
        id INT AUTO_INCREMENT PRIMARY KEY,
        pincode VARCHAR(6) UNIQUE NOT NULL,
        city VARCHAR(100) NOT NULL,
        state VARCHAR(100) NOT NULL,
        delivery_available TINYINT(1) DEFAULT 1,
        cod_available TINYINT(1) DEFAULT 1,
        delivery_days VARCHAR(50) DEFAULT '3-5 Business Days',
        status VARCHAR(10) DEFAULT 'Active',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_pincode (pincode)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS site_settings (
        id INT AUTO_INCREMENT PRIMARY KEY,
        \`key\` VARCHAR(100) UNIQUE NOT NULL,
        value MEDIUMTEXT NULL,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_setting_key (\`key\`)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 18. Email Marketing Models
    await connection.query(`
      CREATE TABLE IF NOT EXISTS email_templates (
        id INT AUTO_INCREMENT PRIMARY KEY,
        template_key VARCHAR(50) UNIQUE NOT NULL,
        name VARCHAR(120) NOT NULL,
        category VARCHAR(50) DEFAULT 'General',
        subject VARCHAR(200) DEFAULT '',
        preview_text VARCHAR(255) NULL,
        sections_json JSON NULL,
        is_default TINYINT(1) DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS email_campaigns (
        id INT AUTO_INCREMENT PRIMARY KEY,
        campaign_id VARCHAR(50) UNIQUE NOT NULL,
        name VARCHAR(150) NOT NULL,
        campaign_type VARCHAR(50) DEFAULT 'Newsletter',
        subject VARCHAR(250) NOT NULL,
        preview_text VARCHAR(255) NULL,
        from_name VARCHAR(100) DEFAULT 'Zubelin Jewellery',
        reply_email VARCHAR(120) DEFAULT 'info@zubelin.com',
        status VARCHAR(30) DEFAULT 'Draft',
        target_filter VARCHAR(50) DEFAULT 'Everyone',
        sections_json JSON NULL,
        product_selection JSON NULL,
        scheduled_at DATETIME NULL,
        sent_at DATETIME NULL,
        total_recipients INT DEFAULT 0,
        sent_count INT DEFAULT 0,
        delivered_count INT DEFAULT 0,
        open_count INT DEFAULT 0,
        click_count INT DEFAULT 0,
        unsubscribe_count INT DEFAULT 0,
        bounce_count INT DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS campaign_products (
        id INT AUTO_INCREMENT PRIMARY KEY,
        campaign_id VARCHAR(50) NOT NULL,
        product_slug VARCHAR(120) NOT NULL,
        display_order DOUBLE DEFAULT 0
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS email_subscribers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        email VARCHAR(120) UNIQUE NOT NULL,
        first_name VARCHAR(80) NULL,
        last_name VARCHAR(80) NULL,
        status VARCHAR(30) DEFAULT 'Subscribed',
        groups_json JSON NULL,
        city VARCHAR(80) NULL,
        state VARCHAR(80) NULL,
        country VARCHAR(80) DEFAULT 'India',
        total_orders INT DEFAULT 0,
        total_spent DOUBLE DEFAULT 0.0,
        last_order_at DATETIME NULL,
        unsubscribe_token VARCHAR(64) NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS email_groups (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) UNIQUE NOT NULL,
        description VARCHAR(255) NULL,
        member_count INT DEFAULT 0
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS email_logs (
        id INT AUTO_INCREMENT PRIMARY KEY,
        campaign_id VARCHAR(50) NULL,
        email VARCHAR(120) NOT NULL,
        subject VARCHAR(250) NOT NULL,
        status VARCHAR(30) DEFAULT 'Queued',
        resend_id VARCHAR(100) NULL,
        error_message TEXT NULL,
        opened_at DATETIME NULL,
        clicked_at DATETIME NULL,
        sent_at DATETIME DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS email_settings (
        id INT AUTO_INCREMENT PRIMARY KEY,
        resend_api_key VARCHAR(255) NULL,
        sender_email VARCHAR(120) DEFAULT 'info@zubelin.com',
        sender_name VARCHAR(100) DEFAULT 'Zubelin Jewellery',
        reply_to VARCHAR(120) DEFAULT 'info@zubelin.com',
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS email_analytics (
        id INT AUTO_INCREMENT PRIMARY KEY,
        date VARCHAR(20) UNIQUE NOT NULL,
        total_sent INT DEFAULT 0,
        total_delivered INT DEFAULT 0,
        total_opened INT DEFAULT 0,
        total_clicked INT DEFAULT 0,
        total_unsubscribed INT DEFAULT 0
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 19. Product Reviews & Related Tables
    await connection.query(`
      CREATE TABLE IF NOT EXISTS product_reviews (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NULL,
        order_id VARCHAR(100) NULL,
        order_item_id VARCHAR(100) NULL,
        product_id VARCHAR(100) NULL,
        product_slug VARCHAR(120) NOT NULL,
        user_name VARCHAR(100) NOT NULL,
        user_email VARCHAR(120) NULL,
        rating INT DEFAULT 5,
        title VARCHAR(200) NULL,
        comment TEXT NOT NULL,
        image_url VARCHAR(512) NULL,
        images TEXT NULL,
        video_url VARCHAR(512) NULL,
        recommend TINYINT(1) DEFAULT 1,
        anonymous TINYINT(1) DEFAULT 0,
        is_verified_buyer TINYINT(1) DEFAULT 1,
        status VARCHAR(20) DEFAULT 'approved',
        is_featured TINYINT(1) DEFAULT 0,
        admin_reply TEXT NULL,
        admin_reply_at DATETIME NULL,
        helpful_count INT DEFAULT 0,
        report_count INT DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_review_slug (product_slug)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS review_images (
        id INT AUTO_INCREMENT PRIMARY KEY,
        review_id INT NOT NULL,
        image_url VARCHAR(512) NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_rev_img (review_id)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS review_helpful (
        id INT AUTO_INCREMENT PRIMARY KEY,
        review_id INT NOT NULL,
        user_identifier VARCHAR(100) NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_rev_help (review_id)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    await connection.query(`
      CREATE TABLE IF NOT EXISTS review_reports (
        id INT AUTO_INCREMENT PRIMARY KEY,
        review_id INT NOT NULL,
        user_identifier VARCHAR(100) NOT NULL,
        reason VARCHAR(255) NOT NULL,
        status VARCHAR(20) DEFAULT 'pending',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_rev_rep (review_id)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    `);

    // 20. Seed Default Admin & Discount Config
    const adminEmail = process.env.ADMIN_EMAIL || 'admin@zubelin.com';
    const adminPassword = process.env.ADMIN_PASSWORD || 'Zubelin#2026';

    const [adminRows] = await connection.query('SELECT * FROM users WHERE email = ?', [adminEmail]);
    if (adminRows.length === 0) {
      const hashed = await bcrypt.hash(adminPassword, 10);
      const userId = 'usr_' + Date.now().toString(36);
      await connection.query(
        `INSERT INTO users (user_id, email, name, password_hash, role, email_verified) VALUES (?, ?, ?, ?, 'admin', 1)`,
        [userId, adminEmail, 'Zubelin Admin', hashed]
      );
      console.log(`Default Admin Account Created: ${adminEmail}`);
    } else {
      // Ensure admin password is standard hash
      const hashed = await bcrypt.hash(adminPassword, 10);
      await connection.query(
        `UPDATE users SET password_hash = ?, role = 'admin', email_verified = 1 WHERE email = ?`,
        [hashed, adminEmail]
      );
    }

    const [cfgRows] = await connection.query('SELECT * FROM discount_configs WHERE id = 1');
    if (cfgRows.length === 0) {
      await connection.query(
        `INSERT INTO discount_configs (id, min_threshold, threshold_discount_percent, base_discount_percent, is_active) VALUES (1, 1000.0, 25.0, 0.0, 1)`
      );
    } else {
      await connection.query(
        `UPDATE discount_configs SET min_threshold = 1000.0, threshold_discount_percent = 25.0, base_discount_percent = 0.0, is_active = 1 WHERE id = 1`
      );
    }

    console.log('Database initialization completed successfully.');
  } catch (err) {
    console.error('Error during database initialization:', err);
  } finally {
    if (connection) {
      connection.release();
    }
  }
}

module.exports = { pool, initDb };
