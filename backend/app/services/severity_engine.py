"""Deterministic demo score for an already detected event. Never dispatches."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

Level = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]
Magnitude = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class Signals(BaseModel):
    model_config = ConfigDict(extra="forbid")
    impact_g: Magnitude
    speed_drop_kmh: Magnitude
    rollover: StrictBool
    local_hour: int = Field(strict=True, ge=0, le=23)
    vulnerable_road_user: StrictBool


class Assessment(BaseModel):
    severity_score: int
    severity_level: Level
    reasons: list[str]


# Illustrative thresholds, not calibrated on crash or injury data.
IMPACT = ((5, 55), (4, 48), (3, 34), (2, 18))
SPEED_DROP = ((60, 37), (35, 28), (20, 18), (10, 8))


def assess(signals: Signals) -> Assessment:
    score = 0
    reasons = []
    for value, bands, label in (
        (signals.impact_g, IMPACT, "Impact (g)"),
        (signals.speed_drop_kmh, SPEED_DROP, "Speed drop (km/h)"),
    ):
        for threshold, points in bands:
            if value >= threshold:
                score += points
                reasons.append(f"{label} >= {threshold} (+{points})")
                break

    for condition, points, label in (
        (signals.rollover, 25, "Rollover"),
        (signals.local_hour >= 22 or signals.local_hour < 6, 5, "Night"),
        (signals.vulnerable_road_user, 10, "Vulnerable road user"),
    ):
        if condition:
            score += points
            reasons.append(f"{label} (+{points})")

    level: Level
    if score >= 80:
        level = "CRITICAL"
    elif score >= 55:
        level = "HIGH"
    elif score >= 25:
        level = "MODERATE"
    else:
        level = "LOW"
    return Assessment(
        severity_score=min(100, score),
        severity_level=level,
        reasons=reasons or ["No demo thresholds met"],
    )
