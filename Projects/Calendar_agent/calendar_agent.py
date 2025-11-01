from __future__ import print_function
import datetime
import os
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from dateutil import parser
from datetime import datetime, timezone
from twilio.rest import Client
import schedule
import time
from google.auth.transport.requests import Request

SCOPES = ['https://www.googleapis.com/auth/calendar']

def main():
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())

    service = build('calendar', 'v3', credentials=creds)

    now = datetime.now(timezone.utc).isoformat()
    events_result = service.events().list(
        calendarId='primary', timeMin=now,
        maxResults=5, singleEvents=True,
        orderBy='startTime').execute()
    events = events_result.get('items', [])

    if not events:
        print("No upcoming events found.")
        return

    account_sid = os.getenv('TWILIO_ACCOUNT_SID')
    auth_token = os.getenv('TWILIO_AUTH_TOKEN')
    from_whatsapp_number = os.getenv('TWILIO_WHATSAPP_FROM')
    to_whatsapp_number = os.getenv('TWILIO_WHATSAPP_TO')

    missing = [
        name for name, value in (
            ('TWILIO_ACCOUNT_SID', account_sid),
            ('TWILIO_AUTH_TOKEN', auth_token),
            ('TWILIO_WHATSAPP_FROM', from_whatsapp_number),
            ('TWILIO_WHATSAPP_TO', to_whatsapp_number),
        ) if not value
    ]
    if missing:
        raise RuntimeError(f"Missing required Twilio environment variables: {', '.join(missing)}")

    client = Client(account_sid, auth_token)

    notify_window_minutes = 30  # ⏰ Change this as you like
    upcoming = []

    for event in events:
        start = event['start'].get('dateTime', event['start'].get('date'))
        start_dt = parser.parse(start)
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=timezone.utc)

        now_dt = datetime.now(timezone.utc)
        diff = (start_dt - now_dt).total_seconds() / 60

        if 0 <= diff <= notify_window_minutes:
            upcoming.append((event, start_dt))

    if not upcoming:
        print(f"No events in the next {notify_window_minutes} minutes 😴")
        return

    for event, start_dt in upcoming:
        pretty_date = start_dt.strftime("%B %d, %Y")
        pretty_time = start_dt.strftime("%I:%M %p")
        print(f"\n📅 {pretty_date}\n🕒 {pretty_time} — {event['summary']}")

        msg = f"You’ve got “{event['summary']}” at {pretty_time} on {pretty_date}"
        message = client.messages.create(
            body=msg,
            from_=from_whatsapp_number,
            to=to_whatsapp_number
        )
        print("✅ WhatsApp message sent!")

if __name__ == '__main__':
    schedule.every(10).minutes.do(main)

    print("⏳ Calendar agent is now active and watching 👀")
    while True:
        schedule.run_pending()
        time.sleep(1)
