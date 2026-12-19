"""Optional, text-only intake summary. No database, status or alert dependencies."""

import asyncio

import httpx

from ..config import settings
from .severity_engine import Assessment, Signals

URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    "models/gemini-3.1-flash-lite:generateContent"
)


def _two_lines(response: httpx.Response) -> str:
    response.raise_for_status()
    candidate = response.json()["candidates"][0]
    if candidate.get("finishReason") != "STOP":
        raise ValueError("Incomplete or blocked candidate")
    parts = candidate["content"]["parts"]
    text = "".join(part["text"] for part in parts if not part.get("thought"))
    lines = [line.strip() for line in text.strip().splitlines()]
    if len(lines) != 2 or any(not line or len(line) > 160 for line in lines):
        raise ValueError("Expected two short lines")
    return "\n".join(lines)


async def generate_intake_summary(
    signals: Signals,
    assessment: Assessment,
    *,
    api_key: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """Return two display lines. The score and level always come from Python."""
    header = f"DEMO ONLY | {assessment.severity_level} {assessment.severity_score}/100 | "
    fallback = (
        f"Impact {signals.impact_g:g} g, speed drop {signals.speed_drop_kmh:g} km/h.\n"
        f"Rollover flag {signals.rollover_flag}, VRU flag {signals.vulnerable_road_user_flag}, "
        f"local hour {signals.hour_of_day:02d}, corridor x{signals.corridor_risk_multiplier:g}."
    )
    key = (settings.gemini_api_key if api_key is None else api_key).strip()
    if not key:
        return header + fallback

    # Only six validated telemetry fields leave this process. No tools are enabled.
    prompt = (
        "Summarize the reported demo telemetry in exactly two short plain-text lines. "
        "Line one: impact and speed drop, with units. Line two: reported flags and "
        "local context. No diagnosis, severity, recommendations, actions or status.\n"
        + signals.model_dump_json()
    )
    try:
        async with asyncio.timeout(6):
            async with httpx.AsyncClient(timeout=4, transport=transport) as client:
                response = await client.post(
                    URL,
                    headers={"x-goog-api-key": key},
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
            return header + _two_lines(response)
    except (httpx.HTTPError, TimeoutError, ValueError, LookupError, TypeError, AttributeError):
        return header + fallback
