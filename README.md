# SaaS News Scheduler

Phase 1 establishes the local Python environment, SQLite schema and API health endpoint.
Phase 2 adds RSS collection and article storage. Phase 4 adds scheduled digests.

## Collect news

```powershell
.\.venv\Scripts\python.exe -m scripts.collect_news
```

The command seeds configured sources, fetches enabled feeds, and saves qualifying
articles in `data/news.db`. It prints the run status and counts. Source failures
are recorded in `runs`; a partial run still saves results from working feeds.
Edit `DEFAULT_FEEDS` and `KEYWORDS` in `app/collection.py` to adjust defaults.
Existing source settings are preserved when defaults are seeded.

Only entries with a publication time in the previous 24 hours are accepted.
URLs are normalized for duplicate detection. TechCrunch and Google Cloud are
currently disabled in the database after a timeout and an unreadable feed.
Feed timestamps and availability depend on publishers.

## Scheduled email digest

The Windows task `SaaS News Scheduler` runs every two hours while the user is
signed in. It collects and ranks news, then selects up to five distinct stories.
Without email settings it saves a preview in the database. The laptop must be
awake for timely runs. Missed runs start when Windows becomes available.

The job reads `NEWS_EMAIL_TO`, `NEWS_EMAIL_FROM`, `NEWS_SMTP_HOST`, and optionally
`NEWS_SMTP_PORT` (default 587), `NEWS_SMTP_USER` and `NEWS_SMTP_PASSWORD` from its
environment. Configure these for the scheduled account before enabling delivery.
The optional OpenAI summary settings described below also apply to scheduled runs.
Local extractive summaries are used by default. Avoid putting credentials in source
files. Mail service support and account configuration depend on the provider.

```powershell
.\.venv\Scripts\python.exe -m scripts.scheduled_run --preview
```

This runs the workflow and saves a digest without sending mail. Run history is
in `logs/scheduler.log` and digest records are in `data/news.db`.

## Process collected news

```powershell
.\.venv\Scripts\python.exe -m scripts.process_news
```

Collection also runs processing after fetching. Processing ranks recent articles
using topic matches, age and source priority. Similar titles are grouped using
token cosine similarity. The local extractive summarizer selects sentences from
the feed description and stores the result in `article_analysis`, preserving the
original description. It does not use a generative AI model or a paid API.
Story grouping is heuristic and can miss paraphrases or group similar headlines.
The command returns ranked articles and marks additional coverage as duplicates.

For optional generative summaries, set `NEWS_SUMMARY_PROVIDER` to `openai`,
`NEWS_SUMMARY_MODEL` to a model available to your API account, and
`OPENAI_API_KEY` to your key in the process environment. This sends article titles
and feed descriptions to the OpenAI Responses API and may incur charges.
Without this opt-in, processing uses local extractive summaries. API failures
are reported to the caller. The live API requires an account and has not been
verified without credentials.

## Windows setup

From the project directory, run the following in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/api/v1/health or http://127.0.0.1:8000/docs.
The database is stored in `data/news.db`. Tests use temporary databases.
Timestamps in the schema are UTC. Existing schema changes will require migrations.
