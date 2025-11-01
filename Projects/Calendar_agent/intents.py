import os
import json
import requests
import re

OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = "openai/gpt-3.5-turbo"  # OpenRouter model name

SYSTEM = """You are an intent parser for a calendar agent.
Output STRICT JSON ONLY with this schema:
{
  "action": "get_events_for_day" | "get_events_for_range" | "add_event" | "next_event" | "help" | "unknown",
  "title": string | null,
  "date": "YYYY-MM-DD" | null,
  "start_iso": "YYYY-MM-DDTHH:MM:SS±HH:MM" | null,
  "end_iso": "YYYY-MM-DDTHH:MM:SS±HH:MM" | null,
  "notes": string | null
}
Rules:
- If user asks "tomorrow", "today", "on Monday", resolve to a date in their timezone if provided in the user message; otherwise leave null.
- For "add" requests, fill title and start_iso (and end_iso if present). If duration is implied but no end provided, leave end_iso null.
- If asking "next event", set action "next_event".
- Never add extra text outside the JSON.
"""

def extract_intent(user_text: str, user_tz: str = "Asia/Kolkata") -> dict:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json",
    }
    messages = [
        {"role": "system", "content": SYSTEM + f"\nUser timezone: {user_tz}."},
        {"role": "user", "content": user_text}
    ]
    resp = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=headers,
        json={"model": MODEL, "messages": messages, "temperature": 0.2},
        timeout=15
    )
    resp.raise_for_status()
    txt = resp.json()["choices"][0]["message"]["content"].strip()
    # Extract only the JSON portion using regex
    match = re.search(r"\{.*\}", txt, re.S)
    if match:
        txt = match.group(0)
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        data = {"action": "unknown", "title": None, "date": None, "start_iso": None, "end_iso": None, "notes": None}
    return data