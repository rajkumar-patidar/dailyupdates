# Daily Update

Daily Update is an Angular 22 application for viewing Neemuch mandi rates, estimated crop arrivals in bags, daily movement, buying-range context, and recommendation signals. The mandi table shows the chart's estimated-arrival column in place of grade notes, and its market snapshot displays the auction chart date. The bundled rates are a sample snapshot, not a live market feed.

## Run locally

Install the frontend dependencies and Python packages:

```bash
npm install
pip install -r requirements.txt
```

Start the API in one terminal:

```bash
python -m api.app
```

Start Angular in a second terminal with `npm start`. The app is available at `http://localhost:4200/`; the `/api` requests are proxied to Flask on port `10000`.

Build the Angular app with `npm run build`. Run its unit tests with `npm test -- --watch=false`.

## Python API

The Flask API serves Neemuch rates from `public/assets/data/mandi-rates.json` at `GET /api/mandi-rates`, and Mandsaur rates from `public/assets/data/mandsaur-mandi-rates.json` at `GET /api/mandsaur-rates`. Their refresh endpoints are `GET /api/refresh-mandi` and `GET /api/refresh-mandsaur`, respectively. The Angular mandi page defaults to Neemuch and its Mandsaur tab reads only the Mandsaur JSON. The health endpoint is `GET /api/health`. Build the Angular frontend before running Flask if you also want Flask to serve the frontend:

```bash
npm run build
python -m api.app
```

The server listens on port `10000` by default, or the port provided by the `PORT` environment variable. It serves the compiled Angular frontend and API from one origin.

## Research MCP server

`api.research_mcp` is a standalone MCP server using stdio transport. The workspace configuration is in `.vscode/mcp.json`; after installing dependencies, open that file in VS Code and start the `daily-update-research` server from the MCP controls. Its tools are:

- `get_current_datetime(timezone_name)`: returns the current date, time, timezone and UTC offset. The timezone defaults to `Asia/Kolkata`; use an IANA name such as `America/New_York` for another location.
- `get_current_weather(location)`: geocodes a city/place and returns current conditions, observation time, timezone, temperature, humidity, precipitation and wind.

Weather data comes from Open-Meteo's public geocoding and forecast APIs and requires no API key. A weather lookup sends the requested place name to Open-Meteo. The server limits each HTTP request to 10 seconds. Install Python dependencies with `pip install -r requirements.txt` before starting the MCP server.

These tools are available to MCP hosts, but are not yet connected to the website's `POST /api/chat`; that endpoint still sends conversation text directly to Gemini. Connecting an MCP client and adding tool-selection/result handling to the chat backend is a separate integration step.

## Scheduled mandi rates POC on Render

The public `GET /api/refresh-mandi` endpoint fetches the dated mandi chart image embedded in the Neemuch article at `https://dailymandibhav.net/neemuch-mandi-bhav/`. Gemini transcribes the chart image only; it does not search the web or generate unsupported rates. The API validates the extracted rows and atomically replaces `public/assets/data/mandi-rates.json`. By default, it rejects charts more than seven days old, future-dated charts, and invalid transcriptions, leaving the previous JSON in place. Set `MANDI_MAX_CHART_AGE_DAYS=0` in local `.env` only when testing with an older chart; future dates are still rejected. It is limited to three calls per IP per day and checks the source on every call, even when saved rates already have today's date. The existing `GET /api/mandi-rates` endpoint reads that file on each request, so Angular needs no change. The source currently publishes a dated chart image rather than a PDF, and the scheduled job calls the Flask endpoint directly; an MCP server is not part of this flow.

Set these environment variables on the Render web service:

- `GEMINI_API_KEY`: your Gemini API key.

The extractor instructions are in `api/gemini_service.py`. Estimated bag arrivals and prices come from the chart; previous-day change and the app's grade/buying-band/recommendation fields are retained from a matching saved commodity when available. New commodities use `0`, `N/A`, and `HOLD` where the chart does not provide those fields. A modal outside the reported min/max by at most 2% is preserved and flagged in `gradeNote`; larger conflicts are rejected. No prompt environment variable is required.

For a proof of concept, create a separate Cron Job from this repository in the Render Dashboard for each market. Use the Python runtime, build command `true`, and start command `python -m api.trigger_mandi_refresh`. Set the schedule to `30 0 * * *` (Render schedules use UTC, so this is 6:00 AM India time). For Neemuch, set `MANDI_REFRESH_URL` to `https://dailyupdates-pfv9.onrender.com/api/refresh-mandi`; for Mandsaur, create a second job and set it to `https://dailyupdates-pfv9.onrender.com/api/refresh-mandsaur`. Each job calls the web service, which writes only to that market's JSON file; it does not try to write its own separate filesystem.

You can test the endpoint manually with PowerShell before creating the schedule:

```powershell
Invoke-RestMethod -Method Get -Uri 'https://dailyupdates-pfv9.onrender.com/api/refresh-mandi'
Invoke-RestMethod -Method Get -Uri 'https://dailyupdates-pfv9.onrender.com/api/refresh-mandsaur'
```

This endpoint is public and triggers a billable Gemini call when rates are stale; the per-IP limit is only best-effort abuse control. This POC writes to the web service's ephemeral filesystem. It can serve the new file while that instance is running, but Render restarts or redeploys can restore the bundled sample. Render Cron Jobs are separately billed; check the current price before creating one. For durable updates, move the file to persistent or shared storage.

## Deploy to Render

The root `render.yaml` configures one Docker web service. In Render, create a Blueprint from this repository. The multi-stage `Dockerfile` builds Angular, installs the dependencies in `requirements.txt`, and starts Flask with Gunicorn. Render serves the site and API at the same host, so the Angular app requires no separate API URL or CORS setup.








## Gemini chat POC

Copy `.env.example` to `.env` and set `GEMINI_API_KEY` from Google AI Studio. The key is read only by Flask and must never be added to Angular code or committed. `.env` is ignored by Git. On Render, set `GEMINI_API_KEY` as a private environment variable in the service settings; `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`.

Restart the Python API after changing `.env`, then open `/chat` in the Angular app. The page sends recent conversation messages to `POST /api/chat`; the server validates them and calls Gemini. The browser does not persist chat history.

The POC accepts at most 12 recent messages, limits each message to 4,000 characters, and applies 10 requests/minute and 60/hour per IP plus a 100-request daily application-wide limit. Limits use in-memory storage by default, so they reset on restart and do not coordinate across multiple instances. Configure `CHAT_RATE_LIMIT_STORAGE` with a shared Redis URL before scaling. This anonymous setup is best-effort abuse control, not authentication; use identity verification and a shared rate-limit store before opening it to untrusted public traffic. Provider quota and billing limits should also be configured in Google AI Studio/Google Cloud.

Run the API checks without calling Gemini:

```powershell
.\.venv\Scripts\python.exe -m unittest api.test_app
```



py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m api.app

The API should be available at `http://localhost:10000/api/mandi-rates`. Check it with:


git add .
git status
git commit -m "Add Gemini chatbot"
git push -u origin main


https://aistudio.google.com/rate-limit?timeRange=last-28-days&project=default-demo-app-9c530