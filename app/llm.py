from __future__ import annotations

from groq import Groq
from app.config import GROQ_API_KEY, GROQ_MODEL, SYSTEM_PROMPT

_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


def get_reply(conversation: list[dict]) -> str:
    """conversation: list of {"role": "user"|"assistant", "content": str}, no system msg."""
    if _client is None:
        return "I'm sorry, I'm having trouble connecting right now. Please call back shortly."

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + conversation
    resp = _client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.6,
        max_tokens=150,
    )
    return resp.choices[0].message.content.strip()


def detect_booking_intent(conversation: list[dict]) -> dict | None:
    """Ask the LLM to extract booking details as JSON if the conversation contains one, else None."""
    if _client is None:
        return None

    extraction_prompt = (
        "Given this phone conversation, determine if the caller wants to book an appointment "
        "and enough details have been collected (name, phone, reason, preferred time). "
        "Respond ONLY with valid JSON: "
        '{"ready": true/false, "name": "", "phone": "", "reason": "", "preferred_time": "", "urgent": true/false} '
        "If not enough info yet, set ready to false."
    )
    messages = (
        [{"role": "system", "content": extraction_prompt}]
        + conversation
        + [{"role": "user", "content": "Extract booking JSON now."}]
    )
    resp = _client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0,
        max_tokens=200,
        response_format={"type": "json_object"},
    )
    import json

    try:
        data = json.loads(resp.choices[0].message.content)
    except (json.JSONDecodeError, TypeError):
        return None
    return data if data.get("ready") else None
