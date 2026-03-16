# Calendar MCP Server

A **Model Context Protocol (MCP)** server that provides a full suite of Google Calendar tools, built with [FastMCP](https://github.com/jlowin/fastmcp) and served over HTTP. This server enables AI agents (such as Claude) to read, create, search, update, and check availability on a Google Calendar in real time.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Google OAuth2 Authentication](#google-oauth2-authentication)
- [Running the Server](#running-the-server)
- [MCP Tools Reference](#mcp-tools-reference)
  - [getEvents](#getevents)
  - [createCalenderEvent](#createcalenderevent)
  - [checkAvailability](#checkavailability)
  - [searchEvents](#searchevents)
  - [patchEvent](#patchevent)
- [Dependencies](#dependencies)
- [Deployment](#deployment)
- [Environment Variables](#environment-variables)

---

## Overview

This server exposes **5 Google Calendar tools** over an HTTP MCP endpoint. It is designed to be consumed by AI agent frameworks (e.g., Claude Agent SDK, LangChain, or any MCP-compatible client). It uses the Google Calendar API v3 and authenticates with OAuth2 credentials.

- **Protocol:** Model Context Protocol (MCP) over HTTP
- **Transport:** HTTP (Streamable HTTP via FastMCP)
- **Default Port:** `10000`
- **Google API:** Google Calendar v3
- **Python Version:** 3.10+

---

## Features

- **Get upcoming events** from your primary Google Calendar
- **Create new events** with full support for attendees, recurrence rules, all-day events, reminders, location, and timezone
- **Check availability** — query free/busy time slots within any time range
- **Search events** by keyword or phrase across your entire calendar
- **Patch/update existing events** — selectively update any field without overwriting others
- **Auto token refresh** — OAuth2 credentials are automatically refreshed when expired
- **CORS enabled** — accepts cross-origin requests from any origin
- **Configurable port** — reads `PORT` from environment variables for deployment flexibility

---

## Project Structure

```
calenderMcpServer/
├── calenderMcpServer.py   # Main server file — all MCP tools and server startup
├── config.py              # Pydantic settings — loads and validates environment variables
├── pyproject.toml         # Project metadata and dependencies (uv/pip)
├── uv.lock                # Locked dependency versions
├── .python-version        # Specifies Python 3.10
├── .env                   # Environment variables (not committed to git)
├── .gitignore             # Ignores .env, token.json, credentials.json
├── credentials.json       # Google OAuth2 client credentials (not committed)
└── token.json             # OAuth2 access/refresh token (not committed)
```

---

## Prerequisites

- Python **3.10** or higher
- A Google Cloud project with the **Google Calendar API** enabled
- OAuth2 **Desktop App** credentials (`credentials.json`) downloaded from Google Cloud Console
- [`uv`](https://github.com/astral-sh/uv) package manager (recommended) or `pip`

---

## Installation

### Using `uv` (recommended)

```bash
# Clone the repository
git clone https://github.com/moksh555/CalenderMcpServer.git
cd CalenderMcpServer

# Install dependencies
uv sync
```

### Using `pip`

```bash
pip install fastmcp>=3.1.1 \
            google-api-python-client>=2.192.0 \
            google-auth-httplib2>=0.3.0 \
            google-auth-oauthlib>=1.3.0 \
            pathlib>=1.0.1 \
            pydantic>=2.12.5 \
            pydantic-settings
```

---

## Configuration

Create a `.env` file in the project root with the following variables:

```env
GMAIL_CREDENTIAL_PATH=/path/to/credentials.json
GMAIL_TOKEN_PATH=/path/to/token.json
```

| Variable                  | Required | Description                                                  |
|---------------------------|----------|--------------------------------------------------------------|
| `GMAIL_TOKEN_PATH`        | Yes      | Absolute path to the `token.json` OAuth2 token file         |
| `GMAIL_CREDENTIAL_PATH`   | Yes      | Absolute path to the `credentials.json` OAuth2 file         |

> **Note:** The variable names use the `GMAIL_` prefix for historical/shared-config reasons, but they control the **Calendar** OAuth credentials.

The `config.py` file uses **Pydantic Settings** to load these values:

```python
class Settings(BaseSettings):
    GMAIL_TOKEN_PATH: str
    GMAIL_CREDENTIAL_PATH: str

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
```

---

## Google OAuth2 Authentication

This server uses the `https://www.googleapis.com/auth/calendar` OAuth2 scope, which grants full read/write access to Google Calendar.

### Step-by-step Setup

1. **Enable the Google Calendar API** in your [Google Cloud Console](https://console.cloud.google.com/).
2. Navigate to **APIs & Services → Credentials**.
3. Create **OAuth 2.0 Client ID** credentials of type **Desktop App**.
4. Download the credentials as `credentials.json` and place it in the project root.
5. **First-time token generation:** Run the server locally once. It will open a browser window asking you to log in and authorize the app. A `token.json` file will be created automatically.
6. On subsequent runs, the server reads `token.json` and **automatically refreshes** the access token when it expires using the stored `refresh_token`.

### Token Flow (inside `getCalenderServices()`)

```python
SCOPES = ["https://www.googleapis.com/auth/calendar"]

def getCalenderServices():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())          # Auto-refresh expired token
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)  # Browser-based login
        with open("token.json", "w") as token:
            token.write(creds.to_json())       # Persist refreshed token
    return build("calendar", "v3", credentials=creds)
```

> **For cloud deployment (e.g., Render):** Upload `token.json` as a **secret file** at the path specified by `GMAIL_TOKEN_PATH`. The server will read it from there. No browser is available in production, so the token must be pre-generated locally.

---

## Running the Server

```bash
# Using uv
uv run python calenderMcpServer.py

# Using python directly
python calenderMcpServer.py
```

The server starts on `http://0.0.0.0:10000` by default. To run on a different port, set the `PORT` environment variable:

```bash
PORT=8080 python calenderMcpServer.py
```

The MCP endpoint will be available at:
```
http://localhost:10000/mcp
```

---

## MCP Tools Reference

The server registers the following 5 tools with the MCP framework under the name `"Calender"`.

---

### `getEvents`

Fetches upcoming events from the primary Google Calendar, ordered by start time, starting from the current moment.

**Parameters:**

| Parameter   | Type  | Default | Description                          |
|-------------|-------|---------|--------------------------------------|
| `maxResult` | `int` | `10`    | Number of upcoming events to return  |

**Returns:**
- A `list` of strings, each formatted as `"Start Time: <ISO datetime> Summary: <title>"`
- `"No upcoming event"` if the calendar is empty

**Example Response:**
```json
[
  "Start Time: 2026-03-17T10:00:00+05:30 Summary: Team Standup",
  "Start Time: 2026-03-18T14:00:00+05:30 Summary: Client Review"
]
```

---

### `createCalenderEvent`

Creates a new event on the primary Google Calendar with comprehensive options including attendees, recurrence, reminders, and all-day support.

**Parameters:**

| Parameter           | Type          | Required | Default  | Description                                                                 |
|---------------------|---------------|----------|----------|-----------------------------------------------------------------------------|
| `summary`           | `str`         | Yes      | —        | Title of the event                                                          |
| `start_time`        | `str`         | Yes      | —        | ISO 8601 datetime (`2026-03-16T10:00:00Z`) or date (`2026-03-16`) for all-day |
| `end_time`          | `str`         | Yes      | —        | ISO 8601 datetime or date (must be after `start_time`)                      |
| `timezone`          | `str`         | Yes      | —        | IANA timezone string (e.g., `"Asia/Kolkata"`, `"UTC"`, `"America/New_York"`) |
| `description`       | `str`         | No       | `""`     | Notes or details for the event                                              |
| `location`          | `str`         | No       | `""`     | Physical address or meeting link                                            |
| `is_all_day`        | `bool`        | No       | `False`  | Set `True` to create an all-day event (uses `date` instead of `dateTime`)  |
| `attendees`         | `list[str]`   | No       | `None`   | List of attendee email addresses                                            |
| `recurrence_rule`   | `str`         | No       | `None`   | RRULE string (e.g., `"RRULE:FREQ=WEEKLY;BYDAY=MO"`)                        |
| `reminders_minutes` | `int`         | No       | `30`     | Minutes before the event to send an email reminder                         |

**Returns:**
```json
{
  "status": "success",
  "event_id": "abc123xyz",
  "link": "https://www.google.com/calendar/event?eid=...",
  "summary": "Team Standup"
}
```

**Example — Timed Event with Attendees:**
```json
{
  "summary": "Project Kickoff",
  "start_time": "2026-03-20T09:00:00Z",
  "end_time": "2026-03-20T10:00:00Z",
  "timezone": "Asia/Kolkata",
  "description": "Kickoff meeting for Q2 project",
  "location": "Zoom: https://zoom.us/j/123",
  "attendees": ["alice@example.com", "bob@example.com"],
  "reminders_minutes": 15
}
```

**Example — All-Day Recurring Event:**
```json
{
  "summary": "Weekly Review",
  "start_time": "2026-03-23",
  "end_time": "2026-03-23",
  "timezone": "UTC",
  "is_all_day": true,
  "recurrence_rule": "RRULE:FREQ=WEEKLY;BYDAY=MO"
}
```

---

### `checkAvailability`

Queries the Google Calendar Free/Busy API to determine which time slots within a given range are already occupied on the primary calendar.

**Parameters:**

| Parameter  | Type  | Required | Default | Description                                               |
|------------|-------|----------|---------|-----------------------------------------------------------|
| `time_min` | `str` | Yes      | —       | Start of the range in ISO 8601 format (e.g., `2026-03-16T00:00:00Z`) |
| `time_max` | `str` | Yes      | —       | End of the range in ISO 8601 format (e.g., `2026-03-16T23:59:59Z`)   |
| `timezone` | `str` | No       | `"UTC"` | IANA timezone string for interpreting the times           |

**Returns:**
- `"You are completely free during this time range!"` if no busy slots exist
- A dictionary with busy intervals:
```json
{
  "status": "success",
  "busy_intervals": [
    "Busy from 2026-03-16T10:00:00Z to 2026-03-16T11:00:00Z",
    "Busy from 2026-03-16T14:00:00Z to 2026-03-16T15:30:00Z"
  ]
}
```

---

### `searchEvents`

Searches all events on the primary calendar using a full-text query, returning rich metadata for each match.

**Parameters:**

| Parameter   | Type  | Required | Default | Description                                                          |
|-------------|-------|----------|---------|----------------------------------------------------------------------|
| `query`     | `str` | Yes      | —       | Search term or phrase (e.g., `"Dentist"`, `"Project Sync"`, `"Mom"`) |
| `maxResult` | `int` | No       | `5`     | Maximum number of results to return                                  |

**Returns:**
A `list` of event objects, each containing:

| Field         | Type  | Description                                      |
|---------------|-------|--------------------------------------------------|
| `id`          | `str` | Unique opaque event identifier                   |
| `summary`     | `str` | Event title                                      |
| `start`       | `str` | Start datetime (ISO) or date                     |
| `end`         | `str` | End datetime (ISO) or date                       |
| `location`    | `str` | Location text or `"N/A"`                         |
| `status`      | `str` | Event status (e.g., `"confirmed"`)               |
| `organizer`   | `str` | Organizer's email address                        |
| `creator`     | `str` | Creator's email address                          |
| `link`        | `str` | Google Calendar Web UI URL for the event         |
| `description` | `str` | Event description or `"N/A"`                     |

Returns `"No events found matching: '<query>'"` if there are no results.

---

### `patchEvent`

Partially updates an existing calendar event. Only the fields that are explicitly provided will be modified — all other fields on the event remain unchanged. Use `searchEvents` first to retrieve the `event_id`.

**Parameters:**

| Parameter     | Type  | Required | Default | Description                                          |
|---------------|-------|----------|---------|------------------------------------------------------|
| `event_id`    | `str` | Yes      | —       | The unique event ID (obtained from `searchEvents`)   |
| `summary`     | `str` | No       | `None`  | New title for the event                              |
| `start_time`  | `str` | No       | `None`  | New start time in ISO 8601 format                    |
| `end_time`    | `str` | No       | `None`  | New end time in ISO 8601 format                      |
| `timezone`    | `str` | No       | `"UTC"` | Timezone for the new start/end times                 |
| `location`    | `str` | No       | `None`  | New location text                                    |
| `description` | `str` | No       | `None`  | New description text                                 |

**Returns:**
```json
{
  "status": "success",
  "summary": "Updated Event Title",
  "link": "https://www.google.com/calendar/event?eid=..."
}
```

---

## Dependencies

Declared in `pyproject.toml`:

| Package                      | Version    | Purpose                                        |
|------------------------------|------------|------------------------------------------------|
| `fastmcp`                    | `>=3.1.1`  | MCP server framework (HTTP transport, tool registry) |
| `google-api-python-client`   | `>=2.192.0`| Google Calendar API v3 client                  |
| `google-auth-httplib2`       | `>=0.3.0`  | HTTP adapter for Google Auth                   |
| `google-auth-oauthlib`       | `>=1.3.0`  | OAuth2 flow for credential generation          |
| `pathlib`                    | `>=1.0.1`  | Path utilities for locating `.env` file        |
| `pydantic`                   | `>=2.12.5` | Data validation                                |
| `pydantic-settings`          | (transitive)| Environment variable loading via `.env`        |

**Implicit dependencies** (used by `calenderMcpServer.py`):
- `starlette` — CORS middleware (installed as a FastMCP dependency)
- `datetime` — Standard library, for generating the `timeMin` value in `getEvents`

---

## Environment Variables

| Variable                | Source       | Description                                               |
|-------------------------|--------------|-----------------------------------------------------------|
| `GMAIL_TOKEN_PATH`      | `.env` file  | Path to `token.json` (OAuth2 access + refresh token)      |
| `GMAIL_CREDENTIAL_PATH` | `.env` file  | Path to `credentials.json` (OAuth2 client ID + secret)    |
| `PORT`                  | System env   | HTTP port the server listens on (default: `10000`)         |

---

## Deployment

This server is designed for deployment on platforms like **Render**, **Railway**, or **Fly.io**.

### Render Deployment

1. Push this repository to GitHub.
2. Create a new **Web Service** on Render pointing to this repo.
3. Set the **Start Command** to:
   ```bash
   python calenderMcpServer.py
   ```
4. Add the following **Secret Files** in Render's environment settings:
   - `credentials.json` at path `/etc/secrets/credentials.json`
   - `token.json` at path `/etc/secrets/token.json`
5. Add the following **Environment Variables**:
   ```
   GMAIL_CREDENTIAL_PATH=/etc/secrets/credentials.json
   GMAIL_TOKEN_PATH=/etc/secrets/token.json
   ```

> **Important:** Generate `token.json` locally first (by running the server once and completing the browser OAuth2 flow), then upload it as a secret file. The production server does not have browser access.

### MCP Client Configuration

To connect an MCP client (e.g., Claude Agent SDK):

```python
mcpServers = {
    "Google-Calender": {
        "type": "http",
        "url": "https://your-render-service.onrender.com/mcp",
    }
}
```
