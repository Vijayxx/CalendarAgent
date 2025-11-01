# Calendar Agent

Flask + Twilio WhatsApp assistant that uses Google Calendar and an LLM intent parser to answer scheduling questions, list upcoming events, and book new meetings for you.

## Key Pieces
- `app.py` — Flask webhook Twilio calls for WhatsApp messages. Uses OpenRouter (GPT-3.5) to classify the message, normalises dates with `dateparser`, and talks to Google Calendar via helpers below.
- `calendar_utils.py` — Google Calendar helpers for fetching events, formatting them for chat replies, and creating new events. Handles token refresh and timezone logic.
- `intents.py` — Thin wrapper around OpenRouter's chat completion API that converts natural language into a strict JSON intent schema.
- `calendar_agent.py` — Polling worker that checks for imminent events and sends proactive WhatsApp reminders (requires valid Twilio credentials).

## Prerequisites
- Python 3.10+ and `pip`
- A Google Cloud project with Calendar API enabled and a downloaded `credentials.json`
- Twilio WhatsApp sandbox or a verified WhatsApp-enabled number
- An OpenRouter account and API key

## Setup
1. Clone the repo and create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies (update `requirements.txt` if you track them):
   ```bash
   pip install flask twilio requests dateparser python-dateutil \
       google-auth google-auth-oauthlib google-api-python-client schedule
   ```
3. Place your Google OAuth client secrets at `credentials.json`. The first run will produce `token.json` after the OAuth dance.

## Environment Variables
- `OPENROUTER_API_KEY` — Required so `intents.py` can call the OpenRouter API.
- `USER_TZ` — Olson timezone string (defaults to `Asia/Kolkata`). Used for interpreting natural-language dates.
- `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` — Recommended replacements for the hard-coded values in `calendar_agent.py`.
- Any Twilio phone / WhatsApp numbers you plan to use. For production, inject them via environment variables instead of editing the script directly.

## Running the WhatsApp Webhook
1. Export the environment variables you need (at least `OPENROUTER_API_KEY` and optionally `USER_TZ`).
2. Start the Flask server:
   ```bash
   python app.py
   ```
   The app listens on port `6969`. Use a tunnel such as `ngrok` to expose `http://localhost:6969/whatsapp` to Twilio.
3. In the Twilio Console, configure the WhatsApp sandbox (or your number) to forward incoming messages to the tunnel URL.

## Running the Reminder Worker
`calendar_agent.py` polls Google Calendar every 10 minutes and sends WhatsApp reminders for events starting within the next 30 minutes. Update the Twilio credentials and phone numbers in the script (or load them from environment variables) and run:
```bash
python calendar_agent.py
```

## Behaviour Overview
- Natural language queries such as "what's on tomorrow evening?" or "add gym tomorrow at 6am" are sent to OpenRouter to extract a structured intent.
- Dates and datetimes are parsed with `dateparser`; missing times default to 8 PM local time.
- Responses are flirty by design—see `flirty()` in `app.py`—so adjust messaging copy if you want a different tone.
- Google Calendar API requests automatically refresh OAuth tokens and keep everything in your configured timezone.

## Security Notes
- Never commit `credentials.json`, `token.json`, or Twilio / OpenRouter secrets.
- Consider moving the Twilio credentials and WhatsApp numbers out of source files and into environment variables or a secrets manager before deploying.

## Development Tips
- When changing intent behaviors, update the system prompt in `intents.py`.
- Add tests or scripts to validate date parsing if you tweak defaults in `app.py` or `calendar_utils.py`.
- Use `USER_TZ` to simulate different user locales while developing.
