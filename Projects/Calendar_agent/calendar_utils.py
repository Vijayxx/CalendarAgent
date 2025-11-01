from __future__ import annotations
import os
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo
from dateutil import parser

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

USER_TZ = os.getenv("USER_TZ", "Asia/Kolkata")
SCOPES = ['https://www.googleapis.com/auth/calendar']

def _get_creds() -> Credentials:
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return creds

def _service():
    return build('calendar', 'v3', credentials=_get_creds(), cache_discovery=False)

def _fmt(dt: datetime) -> str:
    # pretty “03:30 AM, August 31 (Sat)”
    return dt.strftime("%I:%M %p, %B %d (%a)")

def get_next_event():
    svc = _service()
    now = datetime.now(ZoneInfo("UTC")).isoformat()
    res = svc.events().list(
        calendarId='primary',
        timeMin=now,
        maxResults=1,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    items = res.get('items', [])
    if not items:
        return ("No upcoming events 😴", "")
    ev = items[0]
    summary = ev.get('summary', 'No title')

    start_raw = ev['start'].get('dateTime') or ev['start'].get('date')  # all-day support
    start_dt = parser.isoparse(start_raw)
    # ensure in user TZ
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=ZoneInfo(USER_TZ))
    pretty = _fmt(start_dt.astimezone(ZoneInfo(USER_TZ)))
    return (summary, pretty)

def get_events_for_day(date_str: str):
    """
    date_str: 'YYYY-MM-DD' (user's local date)
    Returns list[dict]: [{summary, start_local, is_all_day}]
    """
    tz = ZoneInfo(USER_TZ)
    day = parser.isoparse(date_str).date()
    start = datetime.combine(day, time.min, tz)
    end = start + timedelta(days=1)

    svc = _service()
    res = svc.events().list(
        calendarId='primary',
        timeMin=start.isoformat(),
        timeMax=end.isoformat(),
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    items = res.get('items', [])

    out = []
    for ev in items:
        summary = ev.get('summary', 'No title')
        start_raw = ev['start'].get('dateTime') or ev['start'].get('date')  # supports all-day
        is_all_day = 'date' in ev['start']
        dt = parser.isoparse(start_raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=tz)
        out.append({
            "summary": summary,
            "start_local": dt.astimezone(tz),
            "is_all_day": is_all_day
        })
    return out

def get_events_between(start_iso: str, end_iso: str):
    """
    start_iso/end_iso: ISO 8601 strings with timezone (e.g., '2025-08-31T09:00:00+05:30')
    """
    svc = _service()
    res = svc.events().list(
        calendarId='primary',
        timeMin=start_iso,
        timeMax=end_iso,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    items = res.get('items', [])
    tz = ZoneInfo(USER_TZ)
    out = []
    for ev in items:
        summary = ev.get('summary', 'No title')
        start_raw = ev['start'].get('dateTime') or ev['start'].get('date')
        is_all_day = 'date' in ev['start']
        dt = parser.isoparse(start_raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=tz)
        out.append({
            "summary": summary,
            "start_local": dt.astimezone(tz),
            "is_all_day": is_all_day
        })
    return out

def add_event(summary: str, start_iso: str, end_iso: str | None = None, description: str | None = None):
    """
    Creates a timed event. If end_iso is None, defaults to 1 hour.
    Times must include timezone offset; we keep USER_TZ for rendering.
    Returns html link.
    """
    if end_iso is None:
        start_dt = parser.isoparse(start_iso)
        end_dt = start_dt + timedelta(hours=1)
        end_iso = end_dt.isoformat()

    body = {
        "summary": summary,
        "start": {"dateTime": start_iso},
        "end":   {"dateTime": end_iso},
    }
    if description:
        body["description"] = description

    link = _service().events().insert(calendarId='primary', body=body).execute().get('htmlLink')
    return link

def format_events_list(events: list[dict]) -> str:
    if not events:
        return "No events in that window, sugar 😘"
    lines = []
    for ev in events:
        if ev["is_all_day"]:
            lines.append(f"📅 All day — {ev['summary']}")
        else:
            lines.append(f"🕒 {_fmt(ev['start_local'])} — {ev['summary']}")
    return "\n".join(lines)