import os
import pickle
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MODEL_PATH   = os.path.join(BASE_DIR, "models", "traffic_model.pkl")
FEATURE_PATH = os.path.join(BASE_DIR, "models", "feature_columns.pkl")

# ── Module-level cache ───────────────────────────────────────────────────────
# The model is loaded from disk ONCE and reused on every prediction request.
# This avoids the slowness of re-reading the .pkl file each time.
_model           = None
_feature_columns = None


def load_model():
    """
    Load the trained RandomForest model and feature columns from disk.
    Uses module-level caching so the files are only read once at startup.
    """
    global _model, _feature_columns

    if _model is None:
        with open(MODEL_PATH, "rb") as f:
            _model = pickle.load(f)
        with open(FEATURE_PATH, "rb") as f:
            _feature_columns = pickle.load(f)

    return _model, _feature_columns


def predict_traffic(vehicle_count, average_speed, traffic_density, weather, accident):
    """
    Predict traffic level using the cached RandomForest model.

    Parameters
    ----------
    vehicle_count   : int
    average_speed   : float
    traffic_density : float
    weather         : str   ('Clear', 'Rainy', 'Foggy', 'Cloudy')
    accident        : int   (0 or 1)

    Returns
    -------
    str : 'Low', 'Medium', or 'High'
    """
    model, feature_columns = load_model()

    input_data = pd.DataFrame([{
        "vehicle_count"  : vehicle_count,
        "average_speed"  : average_speed,
        "traffic_density": traffic_density,
        "accident"       : int(accident)
    }])

    # One-hot encode the weather column to match training format
    input_data["weather_" + weather] = 1

    # Align columns with what the model was trained on (fills missing with 0)
    input_data = input_data.reindex(columns=feature_columns, fill_value=0)

    return model.predict(input_data)[0]