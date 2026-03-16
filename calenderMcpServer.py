import datetime
import os.path
from fastmcp import FastMCP
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from config import settings
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware import Middleware
from googleapiclient.errors import HttpError

calenderMcpService = FastMCP("Calender")

SCOPES = ["https://www.googleapis.com/auth/calendar"]
def getCalenderServices():
    creds = None

    # time.
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for the next run
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    return build("calendar", "v3", credentials=creds)


@calenderMcpService.tool()
def getEvents(maxResult: int=10):
    """
    Get the upcoming events from your Google Calendar.

    Args:
        maxResult (int): Number of events to return (default is 10).

    Returns:
        list or str: A list of event strings or a message if no events are found.
    """
    try:
        service = getCalenderServices()

        now = datetime.datetime.now(tz=datetime.timezone.utc).isoformat()

        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=now,
                maxResults=maxResult,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        events = events_result.get("items", [])

        if not events:
            return "No upcoming event"
        
        result = []
        for event in events:
            start = event["start"].get("dateTime", event["start"].get("date"))
            summary = event.get("summary", "No Summary")
            result.append(f"Start Time: {start} Summary: {summary}")
        
        return result
    except HttpError as error:
        return f"An error occurred: {error}"

    
@calenderMcpService.tool()
def createCalenderEvent(
    summary: str,
    start_time: str,
    end_time: str,
    timezone: str,
    description: str = "",
    location: str = "",
    is_all_day: bool = False,
    attendees: list[str] = None,
    recurrence_rule: str = None,
    reminders_minutes: int = 30,
):
    """
    Comprehensive tool to create Google Calendar events.
    
    Args:
        summary: Title of the event.
        start_time: ISO format (2026-03-16T10:00:00Z) or Date (2026-03-16).
        end_time: ISO format or Date.
        timezone: timezone of 
        description: Notes/details for the event.
        location: Physical address or meeting link.
        is_all_day: Set to True for events without a specific time.
        attendees: List of email strings.
        recurrence_rule: RRULE string (e.g., 'RRULE:FREQ=WEEKLY;BYDAY=MO').
        reminders_minutes: Minutes before start for a popup alert.
    """
    try:
        service = getCalenderServices()
        if is_all_day:
            start_data = {'date': start_time}
            end_data = {'date': end_time}
        else:
            start_data = {'dateTime': start_time, 'timeZone': timezone}
            end_data = {'dateTime': end_time, 'timeZone': timezone}

        eventBody = {
            'summary': summary,
            'location': location,
            'description': description,
            'start': start_data,
            'end': end_data,
            'attendees': [{"email": e} for e in attendees or []],
            'reminders': {
                'useDefault': False,
                'overrides': [
                {'method': 'email', 'minutes': reminders_minutes},
                ],
            },
        }
            
        if recurrence_rule:
            eventBody["recurrence"] = [recurrence_rule]

        event = service.events().insert(calendarId='primary', body=eventBody, sendUpdates='none').execute()
        return {
            "status": "success",
            "event_id": event.get('id'),
            "link": event.get('htmlLink'),
            "summary": event.get('summary')
        }
    except HttpError as error:
        return f"An error occurred: {error}"




@calenderMcpService.tool()
def checkAvailability(time_min: str, time_max: str, timezone: str = "UTC"):
    """
    Check when the user is busy within a specific time range.
    
    Args:
        time_min: Start of the range to check (ISO format: 2026-03-16T00:00:00Z).
        time_max: End of the range to check (ISO format: 2026-03-16T23:59:59Z).
        timezone: The timezone to use for the query.

    Returns:
        A dictionary containing a list of 'busy_intervals' with start and end times, 
        or a string message if the user is completely free.
    """

    try:
        service = getCalenderServices()
        
        body = {
            "timeMin": time_min,
            "timeMax": time_max,
            "timeZone": timezone,
            "items": [{"id": "primary"}]
        }


        queryResult = service.freebusy().query(body=body).execute()
        busySlots = queryResult.get('calendars', {}).get('primary', {}).get('busy', [])

        if not busySlots:
            return "You are completely free during this time range!"

        readable_slots = []
        for slot in busySlots:
            readable_slots.append(f"Busy from {slot['start']} to {slot['end']}")

        return {
            "status": "success",
            "busy_intervals": readable_slots
        }

    except HttpError as error:
        return f"An error occurred: {error}"

@calenderMcpService.tool()
def searchEvents(query:str, maxResult: int = 5):
    """
    Search for existing calendar events using a keyword or phrase.
    
    Args:
        query: The search term (e.g., 'Dentist', 'Project Sync', 'Mom').
        maxResult: Maximum number of search results to return.

    Returns:
        A list of matching events, each including the 
            id: Opaque identifier of the event,
            creator: The email creator of the event,
            organizer: The email organizer of the event,
            summary: Title of the event,
            start time: (inclusive) start time of the event,
            location: Geographic location of the event as free-form text,
            status: Status of the event,
            description: Description of the event,
            end: The (exclusive) end time of the event,
            link: An absolute link to this event in the Google Calendar Web UI,
        Returns an empty list if no matches found.
    """
    try: 
        service = getCalenderServices()

        eventsResult = service.events().list(
            calendarId="primary",
            orderBy="startTime",
            maxResults=maxResult,
            q=query,
            singleEvents=True
        ).execute()

        events = eventsResult.get('items', [])

        if not events:
            return f"No events found matching: '{query}'"

        results = []
        for event in events:
            results.append({
                "id": event.get("id"),
                "summary": event.get("summary"),
                "start": event.get("start").get("dateTime") or event.get("start").get("date"),
                "location": event.get("location", "N/A"),
                "status": event.get("status", "N/A"),
                "organizer": event.get("organizer", {}).get("email"),
                "creator": event.get("creator", {}).get("email"),
                "link": event.get("htmlLink"),
                "description": event.get("description", "N/A"),
                "end": event.get("end").get("dateTime") or event.get("end").get("date")

            })
        return results
    except HttpError as error:
        return f"An error occurred: {error}"


@calenderMcpService.tool()
def patchEvent(
    event_id: str,
    summary: str = None,
    start_time: str = None,
    end_time: str = None,
    timezone: str = "UTC",
    location: str = None,
    description: str = None
):
    """
    Modify an existing calendar event. Only provided fields will be updated.
    
    Args:
        event_id: The unique identifier of the event (obtained via searchEvents).
        summary: New title for the event.
        start_time: New start ISO timestamp.
        end_time: New end ISO timestamp.
        timezone: Timezone for the new times.
        location: New location text.
        description: New description text.

    Returns:
        A dictionary containing the status, summary and the link to the updated event.
    """
    try:
        service = getCalenderServices()

        update_body = {}
        if summary: update_body['summary'] = summary
        if location: update_body['location'] = location
        if description: update_body['description'] = description
        
        if start_time:
            update_body['start'] = {'dateTime': start_time, 'timeZone': timezone}
        if end_time:
            update_body['end'] = {'dateTime': end_time, 'timeZone': timezone}

        updated_event = service.events().patch(
            calendarId='primary',
            eventId=event_id,
            body=update_body,
            sendUpdates='none' 
        ).execute()

        return {
            "status": "success",
            "summary": updated_event.get("summary"),
            "link": updated_event.get("htmlLink")
        }
    except HttpError as error:
        return f"An error occurred: {error}"

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    calenderMcpService.run(
        transport="http",
        host="0.0.0.0",
        port=port,
        middleware=[
            Middleware(
                CORSMiddleware,
                allow_origins=["*"],
                allow_methods=["*"],
                allow_headers=["*"],
                expose_headers=["mcp-session-id"],
            )
        ]
    )