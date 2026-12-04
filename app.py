
import os
from dotenv import load_dotenv

load_dotenv()

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, jsonify, flash
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash, check_password_hash
from services.tomtom_service import get_live_traffic, TomTomServiceError
from config.database import get_db_connection, ensure_db_initialized
from analysis.hotspot_analysis import get_hotspot_data, get_high_traffic_data
from utils.prediction import predict_traffic, load_model

# ── App Setup ────────────────────────────────────────────────────────────────
# template_folder explicitly set so the app works on case-sensitive Linux hosts
app = Flask(__name__, template_folder="Templates")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

_is_production = bool(
    os.getenv("RAILWAY_ENVIRONMENT")
    or os.getenv("RAILWAY_PUBLIC_DOMAIN")
    or os.getenv("FLASK_ENV", "").lower() == "production"
)

_secret_key = os.getenv("SECRET_KEY")
if not _secret_key:
    if _is_production:
        app.logger.warning("SECRET_KEY is not set in production; using temporary fallback key.")
    _secret_key = "change_this_key_in_production"

app.secret_key = _secret_key
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = _is_production

try:
    ensure_db_initialized()
except Exception:
    app.logger.warning("Database initialization deferred until database becomes reachable.")


# ═══════════════════════════════════════════════════════════════════════════
# PUBLIC ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/health")
def health():
    db_status = "disconnected"
    ml_status = "unavailable"
    http_status = 200

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        db_status = "connected"
    except Exception:
        app.logger.exception("Health check DB error")
        http_status = 503
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    try:
        load_model()
        ml_status = "ready"
    except Exception:
        app.logger.exception("Health check ML error")
        http_status = 503

    return jsonify({
        "status": "ok" if http_status == 200 else "degraded",
        "database": db_status,
        "ml_model": ml_status,
    }), http_status


# ═══════════════════════════════════════════════════════════════════════════
# AUTH — REGISTER
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        name     = request.form.get("name",     "").strip()
        email    = request.form.get("email",    "").strip().lower()
        password = request.form.get("password", "")

        # ── Basic validation ──
        if not name or not email or not password:
            flash("All fields are required.", "error")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return redirect(url_for("register"))

        connection = None
        cursor     = None
        try:
            connection = get_db_connection()
            cursor     = connection.cursor(dictionary=True)

            # Check if email already registered
            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("Email already registered. Please login.", "error")
                return redirect(url_for("register"))

            # Hash password before storing (Step 2 — security fix)
            hashed_pw = generate_password_hash(password)

            cursor.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, hashed_pw)
            )
            connection.commit()
            flash("Account created successfully! Please login.", "success")
            return redirect(url_for("login"))

        except Exception:
            app.logger.exception("Registration error")
            flash("Registration failed. Please try again.", "error")
            return redirect(url_for("register"))

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("auth/register.html")


# ═══════════════════════════════════════════════════════════════════════════
# AUTH — LOGIN
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email    = request.form.get("email",    "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Email and password are required.", "error")
            return redirect(url_for("login"))

        connection = None
        cursor     = None
        user       = None

        try:
            connection = get_db_connection()
            cursor     = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cursor.fetchone()

        except Exception:
            app.logger.exception("Login DB error")
            flash("Login failed due to a server error. Please try again.", "error")
            return redirect(url_for("login"))

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

        if user:
            password_valid = False

            # ── Try hashed password (new users) ──
            try:
                password_valid = check_password_hash(user["password"], password)
            except Exception:
                password_valid = False

            # ── Fallback: plain-text match for old users → auto-upgrade hash ──
            if not password_valid and user["password"] == password:
                password_valid = True
                try:
                    new_hash = generate_password_hash(password)
                    upd_conn = get_db_connection()
                    upd_cur  = upd_conn.cursor()
                    upd_cur.execute(
                        "UPDATE users SET password = %s WHERE id = %s",
                        (new_hash, user["id"])
                    )
                    upd_conn.commit()
                    upd_cur.close()
                    upd_conn.close()
                    app.logger.info("Password upgraded to hash for user id=%s", user["id"])
                except Exception:
                    app.logger.warning("Password hash upgrade failed for user id=%s", user["id"])

            if password_valid:
                session["user_id"]    = user["id"]
                session["user_name"]  = user["name"]
                session["user_email"] = user["email"]
                flash(f"Welcome back, {user['name']}! 🚦", "success")
                return redirect(url_for("dashboard"))

        flash("Invalid email or password. Please try again.", "error")
        return redirect(url_for("login"))

    return render_template("auth/login.html")


# ═══════════════════════════════════════════════════════════════════════════
# AUTH — LOGOUT
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/logout")
def logout():
    name = session.get("user_name", "")
    session.clear()
    flash(f"Goodbye, {name}! You have been logged out safely.", "info")
    return redirect(url_for("login"))


# ═══════════════════════════════════════════════════════════════════════════
# DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor     = None
    try:
        connection = get_db_connection()
        cursor     = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT *
            FROM traffic_data
            ORDER BY date DESC, time DESC
        """)
        traffic_data = cursor.fetchall()

    except Exception:
        app.logger.exception("Dashboard DB error")
        traffic_data = []
        flash("Could not load traffic data. Please check your database connection.", "error")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    total_records  = len(traffic_data)
    total_vehicles = sum(row["vehicle_count"] or 0 for row in traffic_data)
    average_speed  = (
        round(
            sum(row["average_speed"] or 0 for row in traffic_data) / total_records, 2
        )
        if total_records > 0 else 0
    )
    high_hotspots = sum(1 for row in traffic_data if row["traffic_level"] == "High")

    return render_template(
        "dashboard/dashboard.html",
        traffic_data=traffic_data,
        total_records=total_records,
        total_vehicles=total_vehicles,
        average_speed=average_speed,
        high_hotspots=high_hotspots
    )


# ═══════════════════════════════════════════════════════════════════════════
# API — TRAFFIC MAP DATA
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/traffic-data")
def traffic_map_api():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    connection = None
    cursor     = None
    try:
        connection = get_db_connection()
        cursor     = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT
                location,
                AVG(vehicle_count)   AS vehicle_count,
                AVG(average_speed)   AS average_speed,
                AVG(traffic_density) AS traffic_density,
                MAX(traffic_level)   AS traffic_level,
                latitude,
                longitude
            FROM traffic_data
            WHERE latitude IS NOT NULL
              AND longitude IS NOT NULL
            GROUP BY location, latitude, longitude
        """)
        data = cursor.fetchall()
        for row in data:
            row["latitude"]  = float(row["latitude"])
            row["longitude"] = float(row["longitude"])
            if row.get("vehicle_count") is not None:
                row["vehicle_count"] = float(row["vehicle_count"])
            if row.get("average_speed") is not None:
                row["average_speed"] = float(row["average_speed"])
            if row.get("traffic_density") is not None:
                row["traffic_density"] = float(row["traffic_density"])
        return jsonify(data)

    except Exception:
        app.logger.exception("Traffic map API error")
        return jsonify({"error": "Database query failed"}), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# ═══════════════════════════════════════════════════════════════════════════
# API — LIVE TRAFFIC (TomTom → MySQL)
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/live-traffic")
def live_traffic_api():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    connection = None
    cursor     = None
    try:
        latitude  = 28.4744
        longitude = 77.5040
        location  = "Greater Noida"

        traffic = get_live_traffic(latitude, longitude)

        connection = get_db_connection()
        cursor     = connection.cursor()
        cursor.execute("""
            INSERT INTO traffic_data
                (location, date, time, vehicle_count, average_speed,
                 traffic_density, weather, accident, traffic_level,
                 latitude, longitude)
            VALUES (%s, CURDATE(), CURTIME(), NULL, %s, %s, NULL, 0, %s, %s, %s)
        """, (
            location,
            traffic["current_speed"],
            traffic["congestion"],
            traffic["traffic_level"],
            latitude,
            longitude
        ))
        connection.commit()

        return jsonify({
            "success" : True,
            "message" : "Live traffic data saved successfully!",
            "location": location,
            "traffic" : traffic
        })

    except TomTomServiceError as error:
        if connection and connection.is_connected():
            connection.rollback()
        app.logger.warning("Live traffic API warning: %s", error)
        return jsonify({"success": False, "error": str(error)}), 502

    except Exception:
        if connection and connection.is_connected():
            connection.rollback()
        app.logger.exception("Live traffic error")
        return jsonify({
            "success": False,
            "error": "Failed to fetch or save live traffic data."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# ═══════════════════════════════════════════════════════════════════════════
# API — LATEST LIVE TRAFFIC (for dashboard display)
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/latest-live-traffic")
def latest_live_traffic():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    connection = None
    cursor     = None
    try:
        connection = get_db_connection()
        cursor     = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id, location, date, time, average_speed,
                   traffic_density, traffic_level, latitude, longitude
            FROM traffic_data
            ORDER BY id DESC
            LIMIT 1
        """)
        record = cursor.fetchone()

        if not record:
            return jsonify({"success": False, "message": "No traffic record found"}), 404

        record["date"] = str(record["date"])
        record["time"] = str(record["time"])
        return jsonify({"success": True, "traffic": record})

    except Exception:
        app.logger.exception("Latest traffic fetch error")
        return jsonify({"success": False, "error": "Failed to load latest traffic record."}), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# ═══════════════════════════════════════════════════════════════════════════
# API — TRAFFIC ANALYTICS (for Chart.js)
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/api/traffic-analytics")
def traffic_analytics():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    connection = None
    cursor     = None
    try:
        connection = get_db_connection()
        cursor     = connection.cursor(dictionary=True)

        # 1. Traffic level distribution
        cursor.execute("""
            SELECT traffic_level, COUNT(*) AS total
            FROM traffic_data
            GROUP BY traffic_level
        """)
        level_data = cursor.fetchall()

        # 2. Average speed by traffic level
        cursor.execute("""
            SELECT traffic_level, ROUND(AVG(average_speed), 2) AS avg_speed
            FROM traffic_data
            GROUP BY traffic_level
        """)
        speed_data = cursor.fetchall()

        for row in speed_data:
            if row.get("avg_speed") is not None:
                row["avg_speed"] = float(row["avg_speed"])

        # 3. Daily records – last 7 days
        cursor.execute("""
            SELECT DATE(date) AS traffic_date, COUNT(*) AS total
            FROM traffic_data
            WHERE date >= CURDATE() - INTERVAL 6 DAY
            GROUP BY DATE(date)
            ORDER BY traffic_date ASC
        """)
        daily_data = cursor.fetchall()
        for row in daily_data:
            row["traffic_date"] = str(row["traffic_date"])

        return jsonify({
            "success": True,
            "levels" : level_data,
            "speeds" : speed_data,
            "daily"  : daily_data
        })

    except Exception:
        app.logger.exception("Traffic analytics error")
        return jsonify({"success": False, "error": "Failed to load traffic analytics."}), 500

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# ═══════════════════════════════════════════════════════════════════════════
# HOTSPOTS
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/hotspots")
def hotspots():
    if "user_id" not in session:
        return redirect(url_for("login"))

    try:
        hotspot_data      = get_hotspot_data()
        high_traffic_data = get_high_traffic_data()
    except Exception:
        app.logger.exception("Hotspot page error")
        hotspot_data      = []
        high_traffic_data = []
        flash("Could not load hotspot data. Please try again later.", "error")

    return render_template(
        "dashboard/hotspots.html",
        hotspot_data=hotspot_data,
        high_traffic_data=high_traffic_data
    )


# ═══════════════════════════════════════════════════════════════════════════
# TRAFFIC PREDICTION (ML)
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/predict", methods=["GET", "POST"])
def predict():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        try:
            vehicle_count   = int(request.form["vehicle_count"])
            average_speed   = float(request.form["average_speed"])
            traffic_density = float(request.form["traffic_density"])
            weather         = request.form["weather"]
            accident        = int(request.form["accident"])

            if vehicle_count < 0:
                raise ValueError("Vehicle count must be 0 or greater.")
            if not 0 <= average_speed <= 200:
                raise ValueError("Average speed must be between 0 and 200 km/h.")
            if not 0 <= traffic_density <= 100:
                raise ValueError("Traffic density must be between 0 and 100.")
            if weather not in ["Clear", "Rainy", "Foggy", "Cloudy"]:
                raise ValueError("Please select a valid weather option.")
            if accident not in [0, 1]:
                raise ValueError("Please select a valid accident option.")

            prediction = predict_traffic(
                vehicle_count, average_speed,
                traffic_density, weather, accident
            )
            return render_template("predict.html", prediction=prediction)

        except (ValueError, TypeError) as e:
            return render_template("predict.html", error=str(e) or "Please enter valid values.")

        except Exception:
            app.logger.exception("Prediction error")
            return render_template(
                "predict.html",
                error="Prediction failed. Please check the trained model files."
            )

    return render_template("predict.html")


# ═══════════════════════════════════════════════════════════════════════════
# TRAFFIC REPORTS
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/reports")
def reports():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor     = None
    try:
        connection = get_db_connection()
        cursor     = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT location, date, time, vehicle_count,
                   average_speed, traffic_density, traffic_level
            FROM traffic_data
            ORDER BY date DESC, time DESC
        """)
        traffic_records = cursor.fetchall()

    except Exception:
        app.logger.exception("Reports error")
        traffic_records = []
        flash("Could not load traffic records. Please try again.", "error")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return render_template("reports.html", traffic_records=traffic_records)


# ═══════════════════════════════════════════════════════════════════════════
# LIVE MAP PAGE (previously unlinked template — now has a route)
# ═══════════════════════════════════════════════════════════════════════════

@app.route("/live-map")
def live_map():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard/live_map.html")


# ═══════════════════════════════════════════════════════════════════════════
# RUN
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Use FLASK_DEBUG=True in .env for local development; never True in production
    debug_mode = os.getenv("FLASK_DEBUG", "False").lower() == "true"
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
