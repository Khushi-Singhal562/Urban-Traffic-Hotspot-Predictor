import os
import sys
import pickle

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

from config.database import get_db_connection


# ── Load data from MySQL ──────────────────────────────────────────────────────
connection = get_db_connection()

query = """
SELECT
    vehicle_count,
    average_speed,
    traffic_density,
    weather,
    accident,
    traffic_level
FROM traffic_data
"""

df = pd.read_sql(query, connection)
connection.close()

print("Traffic Data:")
print(df)
print("\nTotal Records:", len(df))

# ── Preprocessing ─────────────────────────────────────────────────────────────
df["accident"] = df["accident"].astype(int)
df = pd.get_dummies(df, columns=["weather"], dtype=int)

# Features and target
X = df.drop("traffic_level", axis=1)
y = df["traffic_level"]

# ── Train / Test Split ────────────────────────────────────────────────────────
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# ── Train Model ───────────────────────────────────────────────────────────────
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# ── Evaluate ──────────────────────────────────────────────────────────────────
y_pred   = model.predict(X_test)
accuracy = accuracy_score(y_test, y_pred)

print("\nModel Accuracy:", round(accuracy * 100, 2), "%")
print("\nClassification Report:")
print(classification_report(y_test, y_pred, zero_division=0))

# ── Save Model & Feature Columns ──────────────────────────────────────────────
os.makedirs("models", exist_ok=True)

with open("models/traffic_model.pkl", "wb") as f:
    pickle.dump(model, f)

with open("models/feature_columns.pkl", "wb") as f:
    pickle.dump(X.columns.tolist(), f)

print("\nModel trained and saved successfully!")
print("  → models/traffic_model.pkl")
print("  → models/feature_columns.pkl")
