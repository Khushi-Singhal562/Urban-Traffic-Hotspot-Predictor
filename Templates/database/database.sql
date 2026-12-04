-- ============================================================
-- Urban Traffic Hotspot Predictor — Database Schema
-- MCA Final Year Project | Khushi Singhal
-- ============================================================

-- Note for Railway MySQL:
-- Railway automatically provisions a database (typically named `railway`)
-- and sets MYSQLDATABASE / DB_NAME. When running in Railway's Query tab,
-- you do NOT need CREATE DATABASE or USE statements.
-- For local MySQL Workbench setup, uncomment the two lines below:
-- CREATE DATABASE IF NOT EXISTS urban_traffic_db;
-- USE urban_traffic_db;

-- ============================================================
-- TABLE: users
-- Stores registered user accounts
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100)  NOT NULL,
    email      VARCHAR(100)  UNIQUE NOT NULL,
    password   VARCHAR(255)  NOT NULL,          -- Stored as Werkzeug hash
    role       VARCHAR(20)   DEFAULT 'user',
    created_at TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- TABLE: traffic_data
-- Stores all traffic records (live + historical)
-- ============================================================
CREATE TABLE IF NOT EXISTS traffic_data (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    location        VARCHAR(150)  NOT NULL,
    date            DATE          NOT NULL,
    time            TIME          NOT NULL,
    vehicle_count   INT,
    average_speed   FLOAT,
    traffic_density FLOAT,
    weather         VARCHAR(50),
    accident        BOOLEAN       DEFAULT FALSE,
    traffic_level   VARCHAR(20),
    latitude        DECIMAL(9,6),               -- GPS latitude  (e.g. 28.474400)
    longitude       DECIMAL(9,6),               -- GPS longitude (e.g. 77.504000)
    created_at      TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- INDEXES — MySQL 8+ compatible (run once on a new database)
-- Note: app.py also creates tables and indexes automatically
-- on startup if they do not exist.
-- ============================================================
-- CREATE INDEX idx_traffic_level ON traffic_data (traffic_level);
-- CREATE INDEX idx_traffic_date  ON traffic_data (date);
-- CREATE INDEX idx_traffic_loc   ON traffic_data (location);
