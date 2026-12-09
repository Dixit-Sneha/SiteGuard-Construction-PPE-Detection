from __future__ import annotations

from app.core.config import Settings


def test_defaults():
    s = Settings()
    assert s.APP_ENV == "dev"
    assert s.DETECTION_CONFIDENCE == 0.5
    assert s.ALERT_COOLDOWN_SECONDS == 10
    assert s.MODEL_PATH == "Model/ppe.pt"


def test_env_override(monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("DETECTION_CONFIDENCE", "0.7")
    monkeypatch.setenv("ALERT_COOLDOWN_SECONDS", "30")
    s = Settings()
    assert s.APP_ENV == "prod"
    assert abs(s.DETECTION_CONFIDENCE - 0.7) < 1e-9
    assert s.ALERT_COOLDOWN_SECONDS == 30


def test_database_url_default():
    s = Settings()
    assert "sqlite" in s.DATABASE_URL
