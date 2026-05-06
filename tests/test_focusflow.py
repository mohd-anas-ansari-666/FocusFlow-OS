"""
FocusFlow — Test Suite
Run with: python -m pytest tests/ -v
"""
import sys
import os
import pytest
from datetime import date, datetime, timedelta

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Use in-memory DB for tests
os.environ["FOCUSFLOW_TEST"] = "1"

# Patch DB path before importing models
import data.models as models_module
models_module.DB_PATH = ":memory:"
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
models_module.ENGINE = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
models_module.Session = sessionmaker(bind=models_module.ENGINE)

from data.models import (
    Base, Project, Task, Habit, HabitLog,
    Goal, Reminder, PlannerEntry, AppSession, DailySummary,
    init_db
)

# ─────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────

@pytest.fixture(scope="session", autouse=True)
def setup_db():
    Base.metadata.create_all(models_module.ENGINE)
    yield
    Base.metadata.drop_all(models_module.ENGINE)

@pytest.fixture
def session():
    s = models_module.Session()
    yield s
    s.rollback()
    s.close()


# ─────────────────────────────────────────────────────────────
# CATEGORIZATION TESTS
# ─────────────────────────────────────────────────────────────

def test_categorize_vscode():
    from core.tracker import categorize
    assert categorize("Visual Studio Code") == "Development"

def test_categorize_youtube():
    from core.tracker import categorize
    assert categorize("YouTube") == "Entertainment"

def test_categorize_slack():
    from core.tracker import categorize
    assert categorize("Slack") == "Communication"

def test_categorize_unknown():
    from core.tracker import categorize
    result = categorize("SomeObscureApp123")
    assert isinstance(result, str)
    assert len(result) > 0

def test_categorize_case_insensitive():
    from core.tracker import categorize
    assert categorize("YOUTUBE") == "Entertainment"
    assert categorize("vscode") == "Development"


# ─────────────────────────────────────────────────────────────
# MODEL TESTS
# ─────────────────────────────────────────────────────────────

def test_create_project(session):
    p = Project(name="Test Project", color="#ff0000")
    session.add(p)
    session.commit()
    assert p.id is not None
    assert p.name == "Test Project"
    d = p.to_dict()
    assert d["name"] == "Test Project"
    assert d["task_count"] == 0


def test_create_task(session):
    p = Project(name="Work")
    session.add(p)
    session.flush()
    t = Task(title="Write tests", project_id=p.id, priority="high")
    session.add(t)
    session.commit()
    assert t.id is not None
    d = t.to_dict()
    assert d["title"] == "Write tests"
    assert d["priority"] == "high"
    assert d["status"] == "todo"


def test_task_completion(session):
    t = Task(title="Complete me")
    session.add(t)
    session.flush()
    assert t.completed_at is None
    t.status = "done"
    t.completed_at = datetime.utcnow()
    session.commit()
    assert t.to_dict()["status"] == "done"


def test_create_habit(session):
    h = Habit(name="Exercise", frequency="daily", color="#ff5733")
    session.add(h)
    session.commit()
    assert h.id is not None
    assert h.streak == 0
    assert h.best_streak == 0


def test_habit_log(session):
    h = Habit(name="Read", frequency="daily")
    session.add(h)
    session.flush()
    log = HabitLog(habit_id=h.id, date=date.today(), completed=True)
    session.add(log)
    session.commit()
    assert log.completed is True
    d = log.to_dict()
    assert d["completed"] is True


def test_create_goal(session):
    g = Goal(title="Run 100km", target=100.0, unit="km", current=25.0)
    session.add(g)
    session.commit()
    d = g.to_dict()
    assert d["progress_pct"] == 25.0
    assert d["unit"] == "km"


def test_goal_progress_capped(session):
    g = Goal(title="Fully done", target=50.0, current=50.0)
    session.add(g)
    session.commit()
    assert g.to_dict()["progress_pct"] == 100.0


def test_create_reminder(session):
    future = datetime.utcnow() + timedelta(hours=2)
    r = Reminder(title="Take a break", remind_at=future, repeat="daily")
    session.add(r)
    session.commit()
    d = r.to_dict()
    assert d["fired"] is False
    assert d["repeat"] == "daily"


def test_app_session(session):
    s = AppSession(
        app_name="VSCode",
        category="Development",
        started_at=datetime.utcnow() - timedelta(minutes=30),
        ended_at=datetime.utcnow(),
        duration_s=1800.0,
        date=date.today()
    )
    session.add(s)
    session.commit()
    d = s.to_dict()
    assert d["duration_s"] == 1800.0
    assert d["category"] == "Development"


def test_planner_entry(session):
    e = PlannerEntry(
        date=date.today(),
        title="Deep Work",
        start_time="09:00",
        end_time="11:00",
        category="Work",
    )
    session.add(e)
    session.commit()
    d = e.to_dict()
    assert d["start_time"] == "09:00"
    assert d["title"] == "Deep Work"


def test_daily_summary(session):
    ds = DailySummary(
        date=date.today(),
        total_active_s=14400.0,
        productive_s=10800.0,
        focus_score=75.0,
        top_apps=[{"app": "VSCode", "seconds": 7200}],
    )
    session.add(ds)
    session.commit()
    d = ds.to_dict()
    assert d["focus_score"] == 75.0
    assert len(d["top_apps"]) == 1


# ─────────────────────────────────────────────────────────────
# FLASK API TESTS
# ─────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    """Create a test Flask client with patched services."""
    # Mock tracker and scheduler so no background threads start
    import unittest.mock as mock
    with mock.patch("core.tracker.ActivityTracker.start"), \
         mock.patch("core.scheduler.FocusScheduler.start"), \
         mock.patch("notifications.notifier.Notifier.send"):
        from ui.app import app
        app.config["TESTING"] = True
        with app.test_client() as c:
            yield c


def test_status_endpoint(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    data = r.get_json()
    assert data["status"] == "running"


def test_get_projects_empty(client):
    r = client.get("/api/projects")
    assert r.status_code == 200
    assert isinstance(r.get_json(), list)


def test_create_and_get_project(client):
    r = client.post("/api/projects", json={"name": "API Test Project", "color": "#abc123"})
    assert r.status_code == 201
    data = r.get_json()
    assert data["name"] == "API Test Project"

    r2 = client.get("/api/projects")
    names = [p["name"] for p in r2.get_json()]
    assert "API Test Project" in names


def test_create_task_api(client):
    r = client.post("/api/tasks", json={
        "title": "API task test",
        "priority": "high",
        "due_date": str(date.today()),
    })
    assert r.status_code == 201
    d = r.get_json()
    assert d["title"] == "API task test"
    task_id = d["id"]

    r2 = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert r2.status_code == 200
    assert r2.get_json()["status"] == "done"

    r3 = client.delete(f"/api/tasks/{task_id}")
    assert r3.status_code == 200


def test_create_habit_api(client):
    r = client.post("/api/habits", json={"name": "Morning Walk", "color": "#22c55e"})
    assert r.status_code == 201
    hid = r.get_json()["id"]

    r2 = client.post(f"/api/habits/{hid}/log", json={"completed": True})
    assert r2.status_code == 200
    assert r2.get_json()["completed"] is True


def test_create_goal_api(client):
    r = client.post("/api/goals", json={
        "title": "Test Goal",
        "target": 50,
        "unit": "books",
    })
    assert r.status_code == 201
    gid = r.get_json()["id"]

    r2 = client.patch(f"/api/goals/{gid}", json={"current": 25})
    assert r2.status_code == 200
    assert r2.get_json()["progress_pct"] == 50.0


def test_create_reminder_api(client):
    future = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    r = client.post("/api/reminders", json={
        "title": "Test Reminder",
        "remind_at": future,
        "repeat": "none",
    })
    assert r.status_code == 201


def test_planner_api(client):
    r = client.post("/api/planner", json={
        "title": "Test Block",
        "start_time": "10:00",
        "end_time": "11:00",
        "category": "Work",
    })
    assert r.status_code == 201
    eid = r.get_json()["id"]

    r2 = client.get(f"/api/planner?date={date.today()}")
    assert r2.status_code == 200

    r3 = client.delete(f"/api/planner/{eid}")
    assert r3.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
