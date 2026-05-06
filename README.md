# FocusFlow — Personal Productivity OS

> A fully automated productivity system that silently runs in the background from the moment your laptop powers on. It tracks your time, monitors what you work on, manages your tasks and habits, fires smart reminders, and shows everything on a clean local dashboard — with zero cloud dependency.

---

## Table of Contents

1. [What It Does](#what-it-does)
2. [Screenshots / Dashboard Overview](#dashboard-overview)
3. [Quick Start](#quick-start)
4. [Installation (Full)](#installation-full)
5. [Auto-Start on Boot](#auto-start-on-boot)
6. [Project Structure](#project-structure)
7. [Architecture](#architecture)
8. [Feature Reference](#feature-reference)
   - [Time Tracking](#time-tracking)
   - [Activity Categorization](#activity-categorization)
   - [Task Manager](#task-manager)
   - [Habit Tracker](#habit-tracker)
   - [Goals](#goals)
   - [Daily Planner](#daily-planner)
   - [Reminders](#reminders)
   - [Dashboard](#dashboard)
9. [API Reference](#api-reference)
10. [Configuration & Customization](#configuration--customization)
11. [How to Add New Features](#how-to-add-new-features)
    - [Adding a new API endpoint](#1-adding-a-new-api-endpoint)
    - [Adding a new database model](#2-adding-a-new-database-model)
    - [Adding a new dashboard panel](#3-adding-a-new-dashboard-panel)
    - [Adding a new scheduled job](#4-adding-a-new-scheduled-job)
    - [Adding new app categories](#5-adding-new-app-categories)
12. [Known Missing / Incomplete Features & How to Fix Them](#known-missing--incomplete-features--how-to-fix-them)
13. [Running Tests](#running-tests)
14. [Packaging as a Standalone App](#packaging-as-a-standalone-app)
15. [Troubleshooting](#troubleshooting)

---

## What It Does

| Feature | How it works |
|---|---|
| **Auto Time Tracking** | Polls the active window every 5 seconds using OS APIs — no manual timers |
| **Activity Categorization** | Rule-based engine maps app names to 10+ categories (Development, Communication, Entertainment, etc.) |
| **Task & Project Management** | Full CRUD with priorities, due dates, project grouping, and status tracking |
| **Habit Tracking** | Daily/weekly habits with streaks, 7-day history dots, and one-tap check-off |
| **Goals** | Progress bars with custom units (%, km, books, etc.) and deadlines |
| **Daily Planner** | Time-block schedule per day, linked to tasks |
| **Smart Reminders** | Desktop notifications at set times; supports daily/weekly repeat |
| **Live Dashboard** | Real-time app tracking, focus score ring, 7-day chart — all via WebSocket |
| **Motivational Nudges** | Morning greeting with task count, afternoon check-in, evening summary |

---

## Dashboard Overview

```
┌─────────────┬─────────────────────────────────────────────────┐
│  FocusFlow  │  Good morning, Founder 👋                       │
│  ─────────  │  Thursday, April 16 2026                        │
│  Dashboard  │                                                  │
│  Tracking   │  ┌──Currently Tracking──────────────────────┐  │
│  Tasks      │  │  Visual Studio Code  [Development]        │  │
│  Habits     │  │  Session: 42m · Today: 3.2h          ◉72  │  │
│  Goals      │  └───────────────────────────────────────────┘  │
│  Planner    │                                                  │
│  Reminders  │  Active Today  Productive  Tasks Due  Streak    │
│             │  3.2h          2.1h        2           5🔥      │
│  ● Tracking │                                                  │
└─────────────┴─────────────────────────────────────────────────┘
```

The dashboard updates live every 5 seconds via WebSocket — no manual refresh needed.

---

## Quick Start

```bash
# 1. Unzip (or clone)
cd focusflow

# 2. Install dependencies (Python 3.9+ required)
pip install -r requirements.txt

# 3. Run
python main.py
# → Browser opens automatically at http://localhost:5000
```

That's it. Tracking begins immediately. The SQLite database is created at `data/focusflow.db` on first run.

---

## Installation (Full)

### Requirements

- Python 3.9 or higher
- pip
- macOS, Linux, or Windows

### Step 1 — Clone or unzip the project

```bash
unzip focusflow.zip
cd focusflow
```

### Step 2 — (Recommended) Create a virtual environment

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Run

```bash
python main.py
```

The app will:
- Initialize the SQLite database at `data/focusflow.db`
- Start the background activity tracker
- Start the scheduler (reminders, daily summaries, habit streaks)
- Open `http://localhost:5000` in your default browser

### Linux: Additional system dependencies for window tracking

```bash
# Ubuntu / Debian
sudo apt install xdotool xprintidle

# Arch
sudo pacman -S xdotool
```

### macOS: Accessibility permissions

When first running, macOS will ask for **Accessibility** permission (for reading the active window). Go to:
`System Preferences → Privacy & Security → Accessibility` → enable your Terminal or Python.

---

## Auto-Start on Boot

Run the installer script once and FocusFlow will launch automatically every time you log in:

```bash
python scripts/install_autostart.py
```

To remove auto-start:

```bash
python scripts/install_autostart.py uninstall
```

What this does per OS:

| OS | Method |
|---|---|
| **macOS** | Creates `~/Library/LaunchAgents/com.focusflow.app.plist` |
| **Linux** | Creates `~/.config/autostart/focusflow.desktop` + optional systemd user service |
| **Windows** | Adds a `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` registry key |

---

## Project Structure

```
focusflow/
│
├── main.py                     ← Entry point. Run this.
├── requirements.txt
├── setup.py                    ← For pip install -e .
├── focusflow.spec              ← PyInstaller build config
│
├── core/
│   ├── tracker.py              ← Background window/idle poller + categorizer
│   └── scheduler.py            ← APScheduler jobs (reminders, summaries, streaks)
│
├── data/
│   └── models.py               ← All SQLAlchemy models + DB init
│
├── notifications/
│   └── notifier.py             ← Cross-platform desktop notifications (plyer)
│
├── ui/
│   ├── app.py                  ← Flask app + all REST API routes + SocketIO
│   └── templates/
│       └── index.html          ← Full single-page dashboard (HTML/CSS/JS)
│
├── scripts/
│   └── install_autostart.py    ← OS-specific boot integration
│
└── tests/
    └── test_focusflow.py       ← 24 pytest tests
```

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        LAPTOP OS                             │
│                                                              │
│  ┌─────────────────────┐    ┌──────────────────────────┐    │
│  │   ActivityTracker   │    │     FocusScheduler        │    │
│  │  (core/tracker.py)  │    │  (core/scheduler.py)      │    │
│  │                     │    │                            │    │
│  │  Polls every 5s:    │    │  Jobs:                     │    │
│  │  - Active window    │    │  - Reminder check (1/min)  │    │
│  │  - Idle time        │    │  - Daily summary (11:55pm) │    │
│  │  - Categorize app   │    │  - Habit streaks (midnight)│    │
│  │  - Flush to SQLite  │    │  - Morning nudge (8am)     │    │
│  └─────────┬───────────┘    │  - Afternoon nudge (2pm)   │    │
│            │                └──────────┬───────────────────┘  │
│            │                           │                      │
│            ▼                           ▼                      │
│  ┌─────────────────────────────────────────────────────┐     │
│  │              SQLite Database                         │     │
│  │           data/focusflow.db                          │     │
│  │  app_sessions · daily_summaries · tasks · projects   │     │
│  │  habits · habit_logs · goals · reminders · planner   │     │
│  └─────────────────────┬───────────────────────────────┘     │
│                         │                                     │
│            ┌────────────▼────────────┐                       │
│            │    Flask + SocketIO     │                       │
│            │     (ui/app.py)         │                       │
│            │  REST API on :5000      │                       │
│            │  WebSocket live feed    │                       │
│            └────────────┬────────────┘                       │
│                         │                                     │
│            ┌────────────▼────────────┐                       │
│            │   Browser Dashboard     │                       │
│            │   localhost:5000        │                       │
│            │   (index.html)          │                       │
│            └─────────────────────────┘                       │
│                                                              │
│            ┌─────────────────────────┐                       │
│            │   Desktop Notifications  │                       │
│            │   (notifications/)       │                       │
│            └─────────────────────────┘                       │
└──────────────────────────────────────────────────────────────┘
```

Data flow: Tracker writes → SQLite ← Flask reads → Browser. SocketIO pushes live status every 5 seconds without the browser polling.

---

## Feature Reference

### Time Tracking

The tracker (`core/tracker.py`) runs in a daemon thread and polls every **5 seconds**. It detects:

- **Active application name** — via OS-native APIs (AppleScript on macOS, xdotool on Linux, Win32 API on Windows)
- **Window title** — for sub-app context (e.g. which file is open)
- **Idle time** — if the user hasn't touched keyboard/mouse for 120 seconds, the session is marked idle and not counted as productive time

Every time the active app changes (or idle state flips), the current session is written to `app_sessions` with its exact duration.

**Configurable constants in `core/tracker.py`:**

```python
POLL_INTERVAL  = 5    # seconds between polls — lower = more accurate, higher = less CPU
IDLE_THRESHOLD = 120  # seconds of no input before marking idle
MIN_SESSION_S  = 3    # sessions shorter than this are ignored (noise filter)
```

### Activity Categorization

Apps are categorized by matching their name (case-insensitive, substring match) against the `CATEGORY_RULES` dict in `core/tracker.py`. Categories include:

- `Development` — VSCode, PyCharm, Terminal, Vim, etc.
- `Communication` — Slack, Teams, Zoom, Mail, Discord
- `Writing` — Notion, Obsidian, Word, Pages
- `Spreadsheets` — Excel, Google Sheets, Numbers
- `Design` — Figma, Sketch, Photoshop
- `Entertainment` — YouTube, Netflix, Twitch
- `Social Media` — Reddit, Twitter, Instagram
- `Browser` — Chrome, Firefox, Safari, Brave
- `Music` — Spotify, Apple Music
- `System` — Finder, Settings

Categories are split into **productive** (`Development`, `Writing`, `Spreadsheets`, `Design`, `Communication`) and **distracted** (`Entertainment`, `Social Media`) for the focus score calculation.

### Task Manager

- Create tasks with title, notes, priority (low / medium / high / urgent), due date, and project
- Filter by status: All / To Do / In Progress / Done
- Click the checkbox to mark done/undone
- Tasks past their due date highlight in red
- Completed tasks record a `completed_at` timestamp

### Habit Tracker

- Create habits with name, frequency (daily / weekdays / weekly), and color
- One-tap check-off for today
- 7-day dot history shows completion at a glance
- Streak counter updates at midnight via the scheduler
- Best streak is preserved even if current streak breaks
- **Delete** removes the habit and all its log history

### Goals

- Set a title, target value, unit (%, km, books, pages — anything), and optional deadline
- Update progress with the `+ Progress` button — enter the new current value
- Progress bar and percentage auto-calculate
- Goals marked complete when `current >= target`
- Delete goals you no longer need

### Daily Planner

- Add color-coded time blocks per day (title, start time, end time, category)
- Navigate between days with the date picker
- Blocks are ordered chronologically
- Can be linked to a specific task (optional)

### Reminders

- Set a title, optional message body, exact datetime, and repeat (none / daily / weekly)
- The scheduler checks every minute and fires due reminders as desktop notifications
- Repeating reminders auto-advance their `remind_at` date rather than being marked fired
- Delete a reminder to cancel it

### Dashboard

The dashboard aggregates everything into one view:

- **Live tracker card** — current app, category, session time, today's total with a focus score ring
- **4 stat cards** — Active hours, Productive hours, Tasks due, Best habit streak
- **Today's task list** — top 5 due/overdue tasks with inline check-off
- **Habit summary** — all active habits with streak and check button
- **7-day focus chart** — bar chart of daily focus scores
- **Goals** — top 4 active goals with progress bars

---

## API Reference

All endpoints are JSON. Base URL: `http://localhost:5000`

### Dashboard & Status

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/dashboard` | Full dashboard data payload |
| `GET` | `/api/status` | Health check + live tracker status |
| `POST` | `/api/trigger/summary` | Force-generate today's daily summary |

### Time Tracking

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/tracking/today` | Today's app usage aggregated by app and category |
| `GET` | `/api/tracking/history?days=7` | Last N days of daily summaries |

### Tasks

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/tasks?status=todo&project_id=1` | List tasks (filterable) |
| `POST` | `/api/tasks` | Create task |
| `PATCH` | `/api/tasks/:id` | Update task fields |
| `DELETE` | `/api/tasks/:id` | Delete task |

### Projects

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/projects` | List active projects |
| `POST` | `/api/projects` | Create project |
| `PATCH` | `/api/projects/:id` | Update project (name, color, archived) |
| `DELETE` | `/api/projects/:id` | Delete project (also deletes its tasks) |

### Habits

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/habits` | List habits with today's log + 7-day history |
| `POST` | `/api/habits` | Create habit |
| `PATCH` | `/api/habits/:id` | Update habit (name, color, active, etc.) |
| `DELETE` | `/api/habits/:id` | Delete habit + all logs |
| `POST` | `/api/habits/:id/log` | Log completion for a date |

### Goals

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/goals` | List all goals |
| `POST` | `/api/goals` | Create goal |
| `PATCH` | `/api/goals/:id` | Update progress or any field |
| `DELETE` | `/api/goals/:id` | Delete goal |

### Planner

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/planner?date=2026-04-16` | Get time blocks for a date |
| `POST` | `/api/planner` | Create time block |
| `DELETE` | `/api/planner/:id` | Delete time block |

### Reminders

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/reminders` | List unfired reminders |
| `POST` | `/api/reminders` | Create reminder |
| `DELETE` | `/api/reminders/:id` | Delete reminder |

---

## Configuration & Customization

### Change the port

In `main.py`:

```python
PORT = 5000   # change to any free port
```

### Change poll interval or idle threshold

In `core/tracker.py`:

```python
POLL_INTERVAL  = 5    # seconds — lower = more granular tracking
IDLE_THRESHOLD = 120  # seconds without input = idle
```

### Change scheduled job times

In `core/scheduler.py`, find the job you want to change and adjust the `CronTrigger`:

```python
# Morning nudge currently at 8:00 AM — change to 7:30:
self._scheduler.add_job(
    self._morning_nudge,
    trigger=CronTrigger(hour=7, minute=30),   # ← edit here
    id="morning_nudge",
    replace_existing=True,
)
```

### Change the database location

In `data/models.py`:

```python
DB_PATH = "/your/custom/path/focusflow.db"
```

---

## How to Add New Features

This section walks through every layer of the stack so you can add anything confidently.

---

### 1. Adding a new API endpoint

All routes live in `ui/app.py`. The pattern is always the same:

```python
# GET example — list something
@app.route("/api/notes", methods=["GET"])
def get_notes():
    session = Session()
    try:
        notes = session.query(Note).order_by(Note.created_at.desc()).all()
        return jsonify([n.to_dict() for n in notes])
    finally:
        session.close()

# POST example — create something
@app.route("/api/notes", methods=["POST"])
def create_note():
    data = request.json
    session = Session()
    try:
        note = Note(title=data["title"], body=data.get("body", ""))
        session.add(note)
        session.commit()
        return jsonify(note.to_dict()), 201
    finally:
        session.close()

# DELETE example
@app.route("/api/notes/<int:note_id>", methods=["DELETE"])
def delete_note(note_id):
    session = Session()
    try:
        note = session.query(Note).get(note_id)
        if not note:
            abort(404)
        session.delete(note)
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()
```

Rules to follow:
- Always open `Session()` at the top and close it in `finally`
- Return `jsonify(...)` — never raw dicts
- Use `abort(404)` for not-found cases
- Return `201` for successful creates, `200` for everything else

---

### 2. Adding a new database model

All models are in `data/models.py`. Add your model class, give it a `to_dict()` method, and register it in `init_db()`:

```python
class Note(Base):
    __tablename__ = "notes"

    id         = Column(Integer, primary_key=True)
    title      = Column(String(300), nullable=False)
    body       = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    pinned     = Column(Boolean, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "body": self.body,
            "created_at": self.created_at.isoformat(),
            "pinned": self.pinned,
        }
```

Then make sure `init_db()` at the bottom of `models.py` will create it — it already calls `Base.metadata.create_all(ENGINE)` which picks up all `Base` subclasses automatically. No migration step needed during development.

After adding the model, import it at the top of `ui/app.py`:

```python
from data.models import (
    ..., Note   # ← add it here
)
```

---

### 3. Adding a new dashboard panel

Three steps: add the nav item, add the HTML panel, add the JS load function.

**Step A — Add nav item in `index.html`** (inside the sidebar section):

```html
<div class="nav-item" data-panel="notes" onclick="switchPanel('notes',this)">
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
    <path d="M14,2H6A2,2,0,0,0,4,4V20a2,2,0,0,0,2,2H18a2,2,0,0,0,2-2V8Z"/>
    <polyline points="14,2 14,8 20,8"/>
  </svg>
  Notes
</div>
```

**Step B — Add the panel div** (after the last `</div><!-- /panel -->` in the main area):

```html
<div class="panel" id="panel-notes">
  <div class="page-header">
    <div class="greeting">Quick <span class="name">Notes</span></div>
    <div class="subline" style="display:flex;gap:10px;align-items:center;margin-top:8px">
      <button class="btn btn-primary btn-sm" onclick="openModal('note')">+ New Note</button>
    </div>
  </div>
  <div class="card" id="notes-list"></div>
</div>
```

**Step C — Add the JS load function** (in the `<script>` block):

```javascript
async function loadNotes() {
  const notes = await api('GET', '/api/notes');
  const el = document.getElementById('notes-list');
  el.innerHTML = notes.map(n => `
    <div class="task-item">
      <div style="flex:1">
        <div style="font-size:14px;font-weight:500">${n.title}</div>
        <div style="font-size:12px;color:var(--muted)">${n.body}</div>
      </div>
      <button class="btn btn-danger btn-sm" onclick="deleteNote(${n.id})">✕</button>
    </div>
  `).join('');
}

async function deleteNote(id) {
  await api('DELETE', `/api/notes/${id}`);
  loadNotes();
  toast('Note deleted');
}
```

**Step D — Wire it into `switchPanel`**:

```javascript
// In the switchPanel function, add:
else if (name === 'notes') loadNotes();
```

---

### 4. Adding a new scheduled job

Open `core/scheduler.py` and add your job inside `_setup_jobs()`:

```python
# Run every day at 6 PM
self._scheduler.add_job(
    self._evening_review,
    trigger=CronTrigger(hour=18, minute=0),
    id="evening_review",
    replace_existing=True,
)
```

Then add the handler method on the class:

```python
def _evening_review(self):
    from data.models import Task
    session = self.Session()
    try:
        from datetime import date
        today = date.today()
        done_today = session.query(Task).filter(
            Task.status == "done",
            Task.completed_at >= datetime.combine(today, datetime.min.time())
        ).count()
        self.notifier.send(
            "FocusFlow Evening Review",
            f"You completed {done_today} task(s) today. Great work!"
        )
    finally:
        session.close()
```

You can also use `IntervalTrigger` for recurring jobs:

```python
from apscheduler.triggers.interval import IntervalTrigger

self._scheduler.add_job(
    self._sync_something,
    trigger=IntervalTrigger(minutes=30),
    id="sync_job",
)
```

---

### 5. Adding new app categories

Open `core/tracker.py` and add entries to `CATEGORY_RULES`:

```python
CATEGORY_RULES = {
    # ... existing rules ...

    # Add new ones — key is a substring to match (case-insensitive)
    "postman": "Development",
    "tableplus": "Development",
    "bear": "Writing",
    "craft": "Writing",
    "linear": "Project Management",
    "jira": "Project Management",
}
```

Then if you want the new category to count as productive, add it to `PRODUCTIVE_CATEGORIES`:

```python
PRODUCTIVE_CATEGORIES = {
    "Development", "Writing", "Spreadsheets",
    "Design", "Communication",
    "Project Management",    # ← add here
}
```

---

## Known Missing / Incomplete Features & How to Fix Them

Below is an honest audit of what was missing after the initial build, with exact code to fix each one.

---

### ✅ Fixed in this update: Delete Habit

**The problem:** The Habits panel had no delete button.

**What was added:**

In `ui/app.py`, two new routes were added:

```python
@app.route("/api/habits/<int:habit_id>", methods=["DELETE"])
def delete_habit(habit_id):
    session = Session()
    try:
        h = session.query(Habit).get(habit_id)
        if not h:
            abort(404)
        session.delete(h)      # cascade deletes HabitLogs too
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()
```

In `index.html`, the habit row now includes:

```html
<button class="btn btn-danger btn-sm" onclick="deleteHabit(${h.id})">✕</button>
```

And the JS handler:

```javascript
async function deleteHabit(id) {
  if (!confirm('Delete this habit and all its history?')) return;
  await api('DELETE', `/api/habits/${id}`);
  loadHabitsPanel();
  toast('Habit deleted');
}
```

---

### ✅ Fixed in this update: Delete Goal

Same fix applied — `DELETE /api/goals/:id` endpoint added and delete button wired into the Goals panel.

---

### ✅ Fixed in this update: Delete / Archive Project

`DELETE /api/projects/:id` and `PATCH /api/projects/:id` (for archiving) added to `ui/app.py`.

---

### ⚠️ Not yet implemented: Edit existing Task title/notes

Currently you can change a task's status or mark it done, but there's no edit form. To add it:

**1. Add an Edit button** in the task row in `loadTasks()`:

```javascript
<button class="btn btn-ghost btn-sm" onclick="openEditTask(${t.id}, '${t.title.replace(/'/g,"\\'")}')">Edit</button>
```

**2. Add JS handler:**

```javascript
function openEditTask(id, currentTitle) {
  const newTitle = prompt('Edit task title:', currentTitle);
  if (!newTitle || !newTitle.trim()) return;
  api('PATCH', `/api/tasks/${id}`, { title: newTitle.trim() })
    .then(() => { loadTasks(); toast('Task updated'); });
}
```

For a full edit modal, follow the same pattern as the task creation modal — duplicate it, pre-fill the fields, and call `PATCH` instead of `POST`.

---

### ⚠️ Not yet implemented: Edit Habit name/color

The `PATCH /api/habits/:id` backend endpoint exists. To wire the frontend:

**Add an edit button** next to the delete button in `loadHabitsPanel()`:

```javascript
<button class="btn btn-ghost btn-sm" onclick="editHabit(${h.id}, '${h.name}', '${h.color}')">Edit</button>
```

**Add JS handler:**

```javascript
async function editHabit(id, currentName, currentColor) {
  const name = prompt('Habit name:', currentName);
  if (!name) return;
  await api('PATCH', `/api/habits/${id}`, { name });
  loadHabitsPanel();
  toast('Habit updated');
}
```

---

### ⚠️ Not yet implemented: Edit Reminder

The reminder edit endpoint doesn't exist yet. To add it:

**Backend** (`ui/app.py`):

```python
@app.route("/api/reminders/<int:rid>", methods=["PATCH"])
def update_reminder(rid):
    data = request.json
    session = Session()
    try:
        r = session.query(Reminder).get(rid)
        if not r:
            abort(404)
        for field in ["title", "body", "repeat"]:
            if field in data:
                setattr(r, field, data[field])
        if "remind_at" in data:
            r.remind_at = datetime.fromisoformat(data["remind_at"])
        session.commit()
        return jsonify(r.to_dict())
    finally:
        session.close()
```

---

### ⚠️ Not yet implemented: Pause / Resume Tracking

Sometimes you want to stop tracking (lunch, personal call). To add a pause button:

**Backend** (`ui/app.py`):

```python
@app.route("/api/tracking/pause", methods=["POST"])
def pause_tracking():
    tracker._running = False
    return jsonify({"paused": True})

@app.route("/api/tracking/resume", methods=["POST"])
def resume_tracking():
    tracker.start()
    return jsonify({"paused": False})
```

**Frontend** — add a button to the live card:

```html
<button class="btn btn-ghost btn-sm" id="pause-btn" onclick="togglePause()">⏸ Pause</button>
```

```javascript
let _paused = false;
async function togglePause() {
  _paused = !_paused;
  await api('POST', _paused ? '/api/tracking/pause' : '/api/tracking/resume');
  document.getElementById('pause-btn').textContent = _paused ? '▶ Resume' : '⏸ Pause';
  toast(_paused ? 'Tracking paused' : 'Tracking resumed');
}
```

---

### ⚠️ Not yet implemented: Export Data

To export all sessions as CSV:

**Backend** (`ui/app.py`):

```python
import csv
import io
from flask import Response

@app.route("/api/export/sessions.csv")
def export_sessions():
    session = Session()
    try:
        sessions = session.query(AppSession).order_by(AppSession.started_at).all()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["date", "app", "category", "started_at", "ended_at", "duration_s", "idle"])
        for s in sessions:
            writer.writerow([
                s.date, s.app_name, s.category,
                s.started_at, s.ended_at, round(s.duration_s), s.is_idle
            ])
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=sessions.csv"}
        )
    finally:
        session.close()
```

**Frontend** — just link to it:

```html
<a href="/api/export/sessions.csv" class="btn btn-ghost btn-sm">⬇ Export CSV</a>
```

---

### ⚠️ Not yet implemented: Browser URL Tracking (Chrome/Firefox)

Currently if you use Chrome all day, it just says "Browser" — it doesn't know you were on YouTube vs GitHub. To get URL-level tracking, you need a browser extension that POSTs the active URL to your local server.

**Backend** — add a receiver endpoint:

```python
@app.route("/api/tracking/url", methods=["POST"])
def track_url():
    data = request.json
    url = data.get("url", "")
    title = data.get("title", "")
    # Re-categorize based on URL domain
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.replace("www.", "")
    # Use existing CATEGORY_RULES on the domain string
    from core.tracker import categorize
    category = categorize(domain)
    # Store or update the current session category
    tracker.live_category = category
    return jsonify({"ok": True, "category": category})
```

Then build or install a browser extension that sends the current tab URL to `http://localhost:5000/api/tracking/url` on tab change.

---

## Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
pip install pytest-cov
python -m pytest tests/ --cov=. --cov-report=term-missing
```

Current test coverage: 24 tests across categorization logic, all 9 data models, and all major API endpoints.

To add a test for a new feature, follow the pattern in `tests/test_focusflow.py`:

```python
def test_create_note_api(client):
    r = client.post("/api/notes", json={"title": "Test note", "body": "Hello"})
    assert r.status_code == 201
    assert r.get_json()["title"] == "Test note"
```

---

## Packaging as a Standalone App

### Using PyInstaller (recommended)

```bash
pip install pyinstaller
pyinstaller focusflow.spec
```

This produces `dist/FocusFlow/` — a self-contained folder you can zip and distribute. No Python required on the target machine.

### Using pip install

```bash
pip install -e .

# Then run from anywhere:
focusflow
```

### As a macOS .app

After PyInstaller build, use [create-dmg](https://github.com/create-dmg/create-dmg):

```bash
brew install create-dmg
create-dmg --app-drop-link 600 185 FocusFlow.dmg dist/FocusFlow/
```

---

## Troubleshooting

**Browser doesn't open automatically**
Run `python main.py` then open `http://localhost:5000` manually.

**Port 5000 already in use**
Change `PORT = 5000` in `main.py` to any other port (e.g. `5100`).

**"No module named X" error**
Make sure you installed dependencies: `pip install -r requirements.txt`

**Active window always shows "Unknown" on macOS**
Grant Accessibility permission: `System Preferences → Privacy & Security → Accessibility` → add your Terminal.

**Active window always shows "Unknown" on Linux**
Install xdotool: `sudo apt install xdotool xprintidle`

**Notifications not appearing**
plyer uses OS-native notification systems. On Linux, make sure `libnotify` is installed: `sudo apt install libnotify-bin`

**Database is corrupted or you want a fresh start**
```bash
rm data/focusflow.db
python main.py   # creates a fresh DB
```

**Scheduler jobs not firing at the right time**
The scheduler uses UTC internally. The cron times in `scheduler.py` are in UTC. Adjust them to match your timezone offset. For example if you're UTC+5:30, set morning nudge to `hour=2, minute=30` (8:00 AM IST = 2:30 AM UTC).
