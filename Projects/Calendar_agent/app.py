from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
import os
import traceback
import dateparser
from datetime import datetime


from intents import extract_intent
from calendar_utils import (
    get_next_event, get_events_for_day, get_events_between,
    add_event, format_events_list
)


USER_TZ = os.getenv("USER_TZ", "Asia/Kolkata")

app = Flask(__name__)

def flirty(text: str) -> str:
    # keep your signature tone 😉
    return f"{text} 😏"

@app.route("/whatsapp", methods=['POST'])
def whatsapp():
    incoming = (request.form.get('Body') or "").strip()
    resp = MessagingResponse()
    msg = resp.message()

    try:
        intent = extract_intent(incoming, USER_TZ)
        action = intent.get("action", "unknown")
        print("INTENT:", intent)

        # normalize natural language dates into ISO strings
        if intent.get("date"):
            raw_date = intent["date"]
            parsed = dateparser.parse(
                raw_date,
                settings={
                    'TIMEZONE': USER_TZ,
                    'RETURN_AS_TIMEZONE_AWARE': True,
                    'PREFER_DATES_FROM': 'future',
                    'RELATIVE_BASE': datetime.now(),
                    'STRICT_PARSING': True
                }
            )
            if parsed:
                today = datetime.now().date()
                current_year = today.year

                # Force override year if parser drops a past year (e.g., 2023)
                if parsed.year < current_year:
                    parsed = parsed.replace(year=current_year)

                # Ensure always future
                while parsed.date() < today:
                    parsed = parsed.replace(year=parsed.year + 1)

                print(f"DEBUG raw: {raw_date}, parsed fixed: {parsed.isoformat()}")
                intent["date"] = parsed.strftime("%Y-%m-%d")

                # Default time if missing
                if not intent.get("start_iso"):
                    parsed = parsed.replace(hour=20, minute=0, second=0)
                    intent["start_iso"] = parsed.isoformat()

        if intent.get("start_iso"):
            parsed = dateparser.parse(
                intent["start_iso"],
                settings={'TIMEZONE': USER_TZ, 'RETURN_AS_TIMEZONE_AWARE': True, 'PREFER_DATES_FROM': 'future'}
            )
            if parsed:
                intent["start_iso"] = parsed.isoformat()
        if intent.get("end_iso"):
            parsed = dateparser.parse(
                intent["end_iso"],
                settings={'TIMEZONE': USER_TZ, 'RETURN_AS_TIMEZONE_AWARE': True, 'PREFER_DATES_FROM': 'future'}
            )
            if parsed:
                intent["end_iso"] = parsed.isoformat()

        if action == "next_event":
            summary, pretty = get_next_event()
            if pretty:
                msg.body(flirty(f"Next up: {summary} at {pretty}"))
            else:
                msg.body(flirty(summary))

        elif action == "get_events_for_day" and intent.get("date"):
            events = get_events_for_day(intent["date"])
            msg.body(flirty(format_events_list(events)))

        elif action == "get_events_for_range" and intent.get("start_iso") and intent.get("end_iso"):
            events = get_events_between(intent["start_iso"], intent["end_iso"])
            msg.body(flirty(format_events_list(events)))

        elif action == "add_event" and intent.get("title") and intent.get("start_iso"):
            link = add_event(intent["title"], intent["start_iso"], intent.get("end_iso"), intent.get("notes"))
            msg.body(flirty(f"Booked it: {intent['title']} — {link}"))

        elif "next event" in incoming.lower():
            # simple fallback when LLM hiccups
            summary, pretty = get_next_event()
            if pretty:
                msg.body(flirty(f"Next up: {summary} at {pretty}"))
            else:
                msg.body(flirty(summary))

        else:
            msg.body("Tell me ‘next event’, ‘what’s on 2025-09-01’, ‘events between 7–10pm’, or ‘add gym at 6am tomorrow’. 😘")

    except Exception as e:
        print("ERROR:", e)
        traceback.print_exc()
        msg.body("I got a little shy there… try again in a moment 😅")

    return str(resp)

if __name__ == "__main__":
    app.run(debug=True, port=6969)