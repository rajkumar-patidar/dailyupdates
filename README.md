# Daily Update

Daily Update is an Angular 22 application for viewing Neemuch mandi rates, daily movement, buying-range context, and recommendation signals. The bundled rates are a sample snapshot, not a live market feed.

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

The Flask API returns the contents of `public/assets/data/mandi-rates.json` at `GET /api/mandi-rates`. Its health endpoint is `GET /api/health`. Build the Angular frontend before running Flask if you also want Flask to serve the frontend:

```bash
npm run build
python -m api.app
```

The server listens on port `10000` by default, or the port provided by the `PORT` environment variable. It serves the compiled Angular frontend and API from one origin.

## Deploy to Render

The root `render.yaml` configures one Docker web service. In Render, create a Blueprint from this repository. The multi-stage `Dockerfile` builds Angular, installs the dependencies in `requirements.txt`, and starts Flask with Gunicorn. Render serves the site and API at the same host, so the Angular app requires no separate API URL or CORS setup.






py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m api.app

The API should be available at http://localhost:10000/api/mandi-rates. Check it with: