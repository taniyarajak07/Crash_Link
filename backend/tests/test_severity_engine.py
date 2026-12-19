import asyncio

import httpx
import pytest
from pydantic import ValidationError

from app.config import settings
from app.services.gemini_service import generate_intake_summary
from app.services.severity_engine import Signals, assess, evaluate_severity


def sample(**changes):
    defaults = dict(
        impact_g=2.2, speed_drop_kmh=12, rollover_flag=False,
        vulnerable_road_user_flag=False, hour_of_day=12,
    )
    return Signals(**(defaults | changes))


def test_phone_drop():
    signals = sample(impact_g=7, speed_drop_kmh=0, hour_of_day=23)
    result = evaluate_severity(signals)
    assert (result.severity_level, result.severity_score) == ("LOW", 0)
    assert "phone drop" in result.reasons[0]
    assert assess(signals).severity_score == 60  # Already confirmed in Track B.


def test_minor_bump():
    result = evaluate_severity(sample())
    assert (result.severity_level, result.severity_score) == ("MODERATE", 26)
    assert len(result.reasons) == 2


def test_highway_rollover():
    highway = sample(
        impact_g=3, speed_drop_kmh=20, rollover_flag=True, corridor_risk_multiplier=1.25
    )
    result = evaluate_severity(highway)
    assert (result.severity_level, result.severity_score) == ("CRITICAL", 96)
    assert "Corridor" in result.reasons[-1]
    assert evaluate_severity(highway) == result
    extreme = sample(
        impact_g=7, speed_drop_kmh=80, rollover_flag=True, corridor_risk_multiplier=1.5
    )
    assert evaluate_severity(extreme).severity_score == 100


@pytest.mark.parametrize("hour,score", [(21, 52), (22, 57), (0, 57), (5, 57), (6, 52)])
def test_night_vru_crash(hour, score):
    signals = sample(
        impact_g=3, speed_drop_kmh=12, vulnerable_road_user_flag=True, hour_of_day=hour
    )
    result = evaluate_severity(signals)
    assert result.severity_score == score
    assert result.severity_level == ("HIGH" if score == 57 else "MODERATE")
    assert any("Vulnerable" in reason for reason in result.reasons)


@pytest.mark.parametrize("flag", ["rollover_flag", "vulnerable_road_user_flag"])
def test_flags_prevent_phone_drop_suppression(flag):
    result = evaluate_severity(sample(impact_g=6, speed_drop_kmh=0, **{flag: True}))
    assert result.severity_score >= 55


@pytest.mark.parametrize("invalid", [
    {"hour_of_day": -1}, {"hour_of_day": 24}, {"speed_drop_kmh": -1},
    {"impact_g": float("nan")}, {"rollover_flag": "true"},
    {"corridor_risk_multiplier": 0}, {"corridor_risk_multiplier": float("inf")},
])
def test_invalid_inputs(invalid):
    with pytest.raises(ValidationError):
        sample(**invalid)


def summary(key, handler):
    signals = sample()
    result = evaluate_severity(signals)
    before = result.model_dump()
    text = asyncio.run(
        generate_intake_summary(
            signals, result, api_key=key, transport=httpx.MockTransport(handler)
        )
    )
    assert len(text.splitlines()) == 2
    assert text.startswith("DEMO ONLY | MODERATE 26/100 | ")
    assert result.model_dump() == before
    return text


def test_gemini_text_only():
    def answer(request):
        assert request.headers["x-goog-api-key"] == "test-key"
        assert "test-key" not in str(request.url)
        assert b'"tools"' not in request.content
        return httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP",
            "content": {"parts": [{"text": "Impact 2.2 g, drop 12 km/h.\nNo flags reported."}]},
        }]})

    assert summary("test-key", answer).endswith("\nNo flags reported.")


def test_missing_key_and_failures_use_same_template(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    expected = summary(None, lambda _: pytest.fail("Missing key must skip HTTP"))
    assert "Impact 2.2 g" in expected

    def timeout(request):
        raise httpx.ReadTimeout("offline", request=request)

    for handler in (
        timeout,
        lambda _: httpx.Response(429),
        lambda _: httpx.Response(200, text="invalid JSON"),
        lambda _: httpx.Response(200, json={"candidates": []}),
        lambda _: httpx.Response(200, json={"candidates": [{"finishReason": "SAFETY"}]}),
        lambda _: httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP", "content": {"parts": [{"text": "Only one line"}]},
        }]}),
        lambda _: httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP", "content": {"parts": [{"functionCall": {}}]},
        }]}),
    ):
        assert summary("test-key", handler) == expected
