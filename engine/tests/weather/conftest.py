from unittest.mock import patch

import pytest


@pytest.fixture
def http():
    with patch("app.services.weather_service.requests.get") as get:
        get.return_value.json.return_value = {
            "timezone": "Europe/Sarajevo",
            "current": {
                "time": "2026-01-31T23:45", "temperature_2m": -2,
                "wind_speed_10m": 15, "precipitation": 0, "visibility": 750,
            },
            "daily": {
                "time": ["2026-01-31", "2026-02-01", "2026-02-02", "2026-02-03"],
                "temperature_2m_min": [-5, -4, -3, -2],
                "temperature_2m_max": [1, 2, 3, 4],
                "wind_speed_10m_max": [30, 25, 20, 15],
                "precipitation_sum": [0, 1.5, 2, 3],
            },
        }
        yield get
