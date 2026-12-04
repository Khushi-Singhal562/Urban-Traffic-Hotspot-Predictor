# 🚦 Urban Traffic Hotspot Predictor

**MCA Final Year Project | Khushi Singhal**

A full-stack intelligent traffic monitoring and prediction system for smart cities. Built with Flask, MySQL, Machine Learning, TomTom Live Traffic API, and Leaflet interactive maps.

---

## 🌟 Features

| Feature | Description |
|---------|-------------|
| 🔐 User Auth | Secure registration & login with Werkzeug password hashing |
| 📊 Dashboard | Real-time traffic stats, analytics charts (Chart.js), and live map |
| 🗺️ Interactive Map | Leaflet.js map with traffic markers from database |
| 🤖 ML Prediction | RandomForest model predicts traffic level (Low / Medium / High) |
| 🔴 Hotspot Detection | Identifies high-traffic locations and patterns |
| 📄 Reports | Filterable traffic data reports with search and level filter |
| 🌐 TomTom API | Live traffic feed from TomTom Flow API saved to database |
| ⚠️ Alert System | Flash alerts for traffic anomalies |

---

## 🛠️ Tech Stack

- **Backend**: Python, Flask
- **Database**: MySQL (local) / Cloud MySQL (Railway / Aiven)
- **ML**: scikit-learn (RandomForestClassifier)
- **Frontend**: HTML5, CSS3, Bootstrap 5, Chart.js, Leaflet.js
- **API**: TomTom Traffic Flow API
- **Deployment**: Railway (Gunicorn + Railpack)

---

## ⚙️ Local Setup

```bash
# 1. Clone the repository
git clone https://github.com/Khushi-Singhal562/Urban-Traffic-Hotspot-Predictor.git
cd Urban-Traffic-Hotspot-Predictor

# 2. Create and activate virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
copy .env.example .env
# Then edit .env with your MySQL credentials and TomTom API key

# 5. Run the application (tables are created automatically on startup)
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## 🚂 Deploy on Railway

**Required Environment Variables on Railway:**

| Variable | Description |
|----------|-------------|
| `SECRET_KEY` | Long random string for Flask sessions |
| `DB_HOST` or `MYSQLHOST` | Railway MySQL host (e.g. `${{MySQL.MYSQLHOST}}`) |
| `DB_USER` or `MYSQLUSER` | Railway MySQL username (`${{MySQL.MYSQLUSER}}`) |
| `DB_PASSWORD` or `MYSQLPASSWORD` | Railway MySQL password (`${{MySQL.MYSQLPASSWORD}}`) |
| `DB_NAME` or `MYSQLDATABASE` | Database name (`${{MySQL.MYSQLDATABASE}}`) |
| `DB_PORT` or `MYSQLPORT` | Port (`${{MySQL.MYSQLPORT}}`) |
| `TOMTOM_API_KEY` | Your TomTom developer API key |

---

## 📁 Project Structure

```
Urban Traffic/
├── app.py                    ← Flask routes & application
├── Procfile                  ← Render deployment
├── runtime.txt               ← Python version for Render
├── requirements.txt          ← Python dependencies
├── .env.example              ← Environment variable template
├── config/
│   └── database.py           ← MySQL connection (cloud-ready)
├── services/
│   └── tomtom_service.py     ← TomTom Live Traffic API
├── analysis/
│   └── hotspot_analysis.py   ← Hotspot analytics
├── utils/
│   └── prediction.py         ← ML prediction (cached)
├── models/
│   ├── traffic_model.pkl     ← Trained RandomForest model
│   └── feature_columns.pkl   ← Model feature columns
├── static/
│   └── css/
│       ├── base.css          ← Global design system
│       └── auth.css          ← Auth page styles
└── Templates/
    ├── base.html             ← Shared layout
    ├── home.html
    ├── about.html
    ├── predict.html
    ├── reports.html
    ├── auth/
    │   ├── login.html
    │   └── register.html
    ├── dashboard/
    │   ├── dashboard.html
    │   ├── hotspots.html
    │   └── live_map.html
    └── database/
        └── database.sql
```

---

## 🔒 Security

- Passwords hashed with `werkzeug.security` (pbkdf2:sha256)
- All secrets in environment variables — never hardcoded
- SQL injection prevention via parameterized queries
- Session management with secure `SECRET_KEY`

---

*Developed for MCA Final Year Project | 2024-25*
