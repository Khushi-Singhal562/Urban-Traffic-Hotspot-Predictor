import os
import requests
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class TomTomServiceError(Exception):
    """Sanitized exception for TomTom API failures without exposing secrets."""


def get_live_traffic(latitude, longitude):
    api_key = os.getenv("TOMTOM_API_KEY")
    if not api_key:
        raise TomTomServiceError("TOMTOM_API_KEY environment variable is not configured.")

    url = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
    params = {
        "key": api_key,
        "point": f"{latitude},{longitude}",
        "unit": "kmph",
    }

    try:
        response = requests.get(url, params=params, timeout=20)
        response.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise TomTomServiceError("TomTom API request timed out.") from exc
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        raise TomTomServiceError(f"TomTom API returned HTTP status {status}.") from exc
    except requests.exceptions.RequestException as exc:
        raise TomTomServiceError("Unable to reach TomTom live traffic service.") from exc

    data = response.json()

    if "flowSegmentData" not in data:
        raise TomTomServiceError("TomTom response did not include flowSegmentData.")

    flow = data["flowSegmentData"]

    if "currentSpeed" not in flow:
        raise TomTomServiceError("TomTom response did not include currentSpeed.")

    current_speed = flow["currentSpeed"]
    free_flow_speed = flow.get("freeFlowSpeed", 0)

    if free_flow_speed > 0:
        congestion = ((free_flow_speed - current_speed) / free_flow_speed) * 100
        congestion = max(0, min(100, congestion))
    else:
        congestion = 0

    if congestion >= 60:
        traffic_level = "High"
    elif congestion >= 30:
        traffic_level = "Medium"
    else:
        traffic_level = "Low"

    return {
        "current_speed": current_speed,
        "free_flow_speed": free_flow_speed,
        "congestion": round(congestion, 2),
        "traffic_level": traffic_level,
        "confidence": flow.get("confidence"),
        "road_closure": flow.get("roadClosure"),
    }
