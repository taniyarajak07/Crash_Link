"""Illustrative CrashLink rules. No clinical validation or dispatch effects."""

from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StrictBool

Level = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]
Magnitude = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class Signals(BaseModel):
    # Track B's existing /api/severity clients use the shorter aliases.
    model_config = ConfigDict(extra="forbid", frozen=True)
    impact_g: Magnitude
    speed_drop_kmh: Magnitude
    rollover_flag: StrictBool = Field(
        validation_alias=AliasChoices("rollover_flag", "rollover")
    )
    vulnerable_road_user_flag: StrictBool = Field(
        validation_alias=AliasChoices("vulnerable_road_user_flag", "vulnerable_road_user")
    )
    hour_of_day: int = Field(
        strict=True, ge=0, le=23, validation_alias=AliasChoices("hour_of_day", "local_hour")
    )
    corridor_risk_multiplier: float = Field(
        default=1.0, strict=True, gt=0, allow_inf_nan=False
    )


class Assessment(BaseModel):
    severity_score: int = Field(ge=0, le=100)
    severity_level: Level
    reasons: list[str]


# Descending bands. Only the highest matching band per signal contributes.
IMPACT = ((5, 55), (4, 48), (3, 34), (2, 18))
SPEED_DROP = ((60, 37), (35, 28), (20, 18), (10, 8))


def evaluate_severity(signals: Signals) -> Assessment:
    """Screen raw telemetry before applying the confirmed-incident rules."""
    if (
        signals.impact_g >= 2
        and signals.speed_drop_kmh < 5
        and not signals.rollover_flag
        and not signals.vulnerable_road_user_flag
    ):
        return Assessment(
            severity_level="LOW",
            severity_score=0,
            reasons=["Possible phone drop. Isolated impact with <5 km/h speed loss."],
        )
    return assess(signals)


def assess(signals: Signals) -> Assessment:
    """Score an already-confirmed incident, as required by Track B."""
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

    night = signals.hour_of_day >= 22 or signals.hour_of_day < 6
    for condition, points, label in (
        (signals.rollover_flag, 25, "Rollover"),
        (night, 5, "Night"),
        (signals.vulnerable_road_user_flag, 10, "Vulnerable road user"),
    ):
        if condition:
            score += points
            reasons.append(f"{label} (+{points})")

    multiplier = signals.corridor_risk_multiplier
    weighted = int(min(100, score * multiplier) + 0.5)
    if multiplier != 1:
        reasons.append(f"Corridor risk x{multiplier:g} ({score} -> {weighted})")

    level: Level
    if weighted >= 80:
        level = "CRITICAL"
    elif weighted >= 55:
        level = "HIGH"
    elif weighted >= 25:
        level = "MODERATE"
    else:
        level = "LOW"
    return Assessment(
        severity_score=weighted,
        severity_level=level,
        reasons=reasons or ["No demo thresholds met"],
    )
