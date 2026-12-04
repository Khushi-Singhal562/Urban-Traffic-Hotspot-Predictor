import os
import threading
from urllib.parse import urlparse, unquote
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

_db_init_lock = threading.Lock()
_db_initialized = False


def _get_db_config():
    """
    Resolve MySQL connection settings from custom DB_* variables,
    Railway's native MYSQL* variables, or MYSQL_URL / DATABASE_URL.
    """
    host = os.getenv("DB_HOST") or os.getenv("MYSQLHOST")
    user = os.getenv("DB_USER") or os.getenv("MYSQLUSER")
    password = os.getenv("DB_PASSWORD")
    if password is None:
        password = os.getenv("MYSQLPASSWORD")
    database = os.getenv("DB_NAME") or os.getenv("MYSQLDATABASE")
    port_raw = os.getenv("DB_PORT") or os.getenv("MYSQLPORT") or "3306"

    db_url = os.getenv("MYSQL_URL") or os.getenv("DATABASE_URL")
    if db_url and not all([host, user, password is not None, database]):
        parsed = urlparse(db_url)
        if parsed.scheme.startswith("mysql"):
            host = host or parsed.hostname
            user = user or (unquote(parsed.username) if parsed.username else None)
            if password is None and parsed.password is not None:
                password = unquote(parsed.password)
            database = database or (parsed.path.lstrip("/") if parsed.path else None)
            if parsed.port and not (os.getenv("DB_PORT") or os.getenv("MYSQLPORT")):
                port_raw = str(parsed.port)

    missing = [
        name for name, val in [
            ("DB_HOST / MYSQLHOST", host),
            ("DB_USER / MYSQLUSER", user),
            ("DB_PASSWORD / MYSQLPASSWORD", password),
            ("DB_NAME / MYSQLDATABASE", database),
        ]
        if not val
    ]
    if missing:
        raise ValueError(
            "Missing database configuration environment variables: "
            + ", ".join(missing)
        )

    connect_kwargs = {
        "host": host,
        "user": user,
        "password": password,
        "database": database,
        "port": int(port_raw),
        "connection_timeout": 30,
    }

    db_ssl = os.getenv("DB_SSL")
    if db_ssl is not None:
        if db_ssl.lower() == "true":
            connect_kwargs["ssl_disabled"] = False
        elif db_ssl.lower() == "false":
            connect_kwargs["ssl_disabled"] = True

    return connect_kwargs


def _create_raw_connection():
    return mysql.connector.connect(**_get_db_config())


def init_db():
    """
    Idempotently create required tables, columns, and indexes if missing.
    Never drops, truncates, or modifies existing records.
    """
    global _db_initialized
    with _db_init_lock:
        if _db_initialized:
            return

        connection = None
        cursor = None
        try:
            connection = _create_raw_connection()
            cursor = connection.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id         INT AUTO_INCREMENT PRIMARY KEY,
                    name       VARCHAR(100)  NOT NULL,
                    email      VARCHAR(100)  UNIQUE NOT NULL,
                    password   VARCHAR(255)  NOT NULL,
                    role       VARCHAR(20)   DEFAULT 'user',
                    created_at TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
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
                    latitude        DECIMAL(9,6),
                    longitude       DECIMAL(9,6),
                    created_at      TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Ensure latitude/longitude exist on pre-existing databases
            cursor.execute("""
                SELECT COLUMN_NAME
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'traffic_data'
                  AND COLUMN_NAME IN ('latitude', 'longitude')
            """)
            existing_cols = {row[0] for row in cursor.fetchall()}
            if "latitude" not in existing_cols:
                cursor.execute(
                    "ALTER TABLE traffic_data ADD COLUMN latitude DECIMAL(9,6) AFTER traffic_level"
                )
            if "longitude" not in existing_cols:
                cursor.execute(
                    "ALTER TABLE traffic_data ADD COLUMN longitude DECIMAL(9,6) AFTER latitude"
                )

            # Ensure indexes exist using MySQL 8+ compatible metadata checks
            indexes = {
                "idx_traffic_level": "CREATE INDEX idx_traffic_level ON traffic_data (traffic_level)",
                "idx_traffic_date": "CREATE INDEX idx_traffic_date ON traffic_data (date)",
                "idx_traffic_loc": "CREATE INDEX idx_traffic_loc ON traffic_data (location)",
            }
            cursor.execute("""
                SELECT DISTINCT INDEX_NAME
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'traffic_data'
            """)
            existing_indexes = {row[0] for row in cursor.fetchall()}
            for idx_name, ddl in indexes.items():
                if idx_name not in existing_indexes:
                    cursor.execute(ddl)

            connection.commit()
            _db_initialized = True
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()


def ensure_db_initialized():
    """Run init_db() once per process if not yet initialized."""
    if not _db_initialized:
        init_db()


def get_db_connection():
    """
    Returns a MySQL connection using environment variables.
    Automatically ensures required tables exist on first successful connection.
    """
    ensure_db_initialized()
    return _create_raw_connection()
