"""
FocusFlow — Flask Backend API
All REST endpoints + SocketIO live feed.
"""
import os
import sys
import logging
from datetime import datetime, date, timedelta
from flask import Flask, jsonify, request, render_template, abort
from flask_socketio import SocketIO, emit
import threading
import time

# Adjust path for sibling imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from data.models import (
    init_db, Session,
    Project, Task, Habit, HabitLog, Goal,
    Reminder, PlannerEntry, AppSession, DailySummary
)
from core.tracker import ActivityTracker, PRODUCTIVE_CATEGORIES, DISTRACTED_CATEGORIES
from core.scheduler import FocusScheduler
from notifications.notifier import Notifier

# ─────────────────────────────────────────────────────────────
# APP INIT
# ─────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), "templates"),
    static_folder=os.path.join(os.path.dirname(__file__), "static"),
)
app.config["SECRET_KEY"] = "focusflow-secret-2024"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# Initialize DB
init_db()

# Start background services
notifier = Notifier()
tracker = ActivityTracker(Session)
tracker.start()

scheduler = FocusScheduler(Session, notifier)
scheduler.start()

# ─────────────────────────────────────────────────────────────
# LIVE STATUS BROADCAST (every 5s via SocketIO)
# ─────────────────────────────────────────────────────────────

def _broadcast_live():
    while True:
        time.sleep(5)
        try:
            status = tracker.get_live_status()
            socketio.emit("live_status", status)
        except Exception:
            pass

threading.Thread(target=_broadcast_live, daemon=True).start()


# ─────────────────────────────────────────────────────────────
# MAIN DASHBOARD ROUTE
# ─────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ─────────────────────────────────────────────────────────────
# DASHBOARD DATA
# ─────────────────────────────────────────────────────────────

@app.route("/api/dashboard")
def dashboard():
    session = Session()
    try:
        today = date.today()
        now = datetime.now()

        # Today's summary
        summary = session.query(DailySummary).filter(DailySummary.date == today).first()

        # Active tasks due today or overdue
        urgent_tasks = session.query(Task).filter(
            Task.due_date <= today,
            Task.status.in_(["todo", "in_progress"])
        ).order_by(Task.priority.desc()).limit(5).all()

        # Habits for today
        habits = session.query(Habit).filter(Habit.active == True).all()
        habit_data = []
        for h in habits:
            log = session.query(HabitLog).filter(
                HabitLog.habit_id == h.id,
                HabitLog.date == today
            ).first()
            d = h.to_dict()
            d["done_today"] = log.completed if log else False
            habit_data.append(d)

        # Today's planner
        planner = session.query(PlannerEntry).filter(
            PlannerEntry.date == today
        ).order_by(PlannerEntry.start_time).all()

        # 7-day focus scores
        week_scores = []
        for i in range(6, -1, -1):
            d = today - timedelta(days=i)
            s = session.query(DailySummary).filter(DailySummary.date == d).first()
            week_scores.append({
                "date": str(d),
                "day": d.strftime("%a"),
                "score": round(s.focus_score, 1) if s else 0,
                "active_h": round(s.total_active_s / 3600, 1) if s else 0,
            })

        # Live tracker status
        live = tracker.get_live_status()

        # Goals progress
        goals = session.query(Goal).filter(Goal.completed == False).limit(4).all()

        # Greeting
        hour = now.hour
        if hour < 12:
            greeting = "Good morning"
        elif hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"

        return jsonify({
            "greeting": greeting,
            "today": str(today),
            "summary": summary.to_dict() if summary else {
                "focus_score": 0, "total_active_s": live["today_active_s"],
                "productive_s": live["today_productive_s"],
                "distracted_s": 0, "top_apps": []
            },
            "live": live,
            "urgent_tasks": [t.to_dict() for t in urgent_tasks],
            "habits": habit_data,
            "planner": [p.to_dict() for p in planner],
            "week_scores": week_scores,
            "goals": [g.to_dict() for g in goals],
        })
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# TIME TRACKING API
# ─────────────────────────────────────────────────────────────

@app.route("/api/tracking/today")
def tracking_today():
    session = Session()
    try:
        today = date.today()
        sessions = session.query(AppSession).filter(
            AppSession.date == today
        ).order_by(AppSession.started_at.desc()).all()

        # Aggregate by app
        by_app: dict = {}
        for s in sessions:
            if s.is_idle:
                continue
            key = s.app_name
            if key not in by_app:
                by_app[key] = {"app": key, "category": s.category, "seconds": 0, "sessions": 0}
            by_app[key]["seconds"] += s.duration_s
            by_app[key]["sessions"] += 1

        apps = sorted(by_app.values(), key=lambda x: x["seconds"], reverse=True)

        # By category
        by_cat: dict = {}
        for a in apps:
            c = a["category"]
            by_cat[c] = by_cat.get(c, 0) + a["seconds"]

        return jsonify({
            "by_app": apps,
            "by_category": [{"category": k, "seconds": round(v)} for k, v in
                            sorted(by_cat.items(), key=lambda x: x[1], reverse=True)],
            "live": tracker.get_live_status(),
        })
    finally:
        session.close()


@app.route("/api/tracking/history")
def tracking_history():
    days = int(request.args.get("days", 7))
    session = Session()
    try:
        end_date = date.today()
        start_date = end_date - timedelta(days=days - 1)
        summaries = session.query(DailySummary).filter(
            DailySummary.date >= start_date,
            DailySummary.date <= end_date,
        ).order_by(DailySummary.date).all()
        return jsonify([s.to_dict() for s in summaries])
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# TASKS API
# ─────────────────────────────────────────────────────────────

@app.route("/api/tasks", methods=["GET"])
def get_tasks():
    session = Session()
    try:
        status = request.args.get("status")
        project_id = request.args.get("project_id")
        q = session.query(Task)
        if status:
            q = q.filter(Task.status == status)
        if project_id:
            q = q.filter(Task.project_id == int(project_id))
        tasks = q.order_by(Task.due_date.asc().nullslast(), Task.priority.desc()).all()
        return jsonify([t.to_dict() for t in tasks])
    finally:
        session.close()


@app.route("/api/tasks", methods=["POST"])
def create_task():
    data = request.json
    session = Session()
    try:
        task = Task(
            title=data["title"],
            notes=data.get("notes", ""),
            priority=data.get("priority", "medium"),
            status=data.get("status", "todo"),
            project_id=data.get("project_id"),
            due_date=datetime.strptime(data["due_date"], "%Y-%m-%d").date() if data.get("due_date") else None,
            tags=data.get("tags", []),
        )
        session.add(task)
        session.commit()
        return jsonify(task.to_dict()), 201
    finally:
        session.close()


@app.route("/api/tasks/<int:task_id>", methods=["PATCH"])
def update_task(task_id):
    data = request.json
    session = Session()
    try:
        task = session.query(Task).get(task_id)
        if not task:
            abort(404)
        for field in ["title", "notes", "priority", "status", "project_id", "tags"]:
            if field in data:
                setattr(task, field, data[field])
        if "due_date" in data:
            task.due_date = datetime.strptime(data["due_date"], "%Y-%m-%d").date() if data["due_date"] else None
        if data.get("status") == "done" and not task.completed_at:
            task.completed_at = datetime.utcnow()
        session.commit()
        return jsonify(task.to_dict())
    finally:
        session.close()


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    session = Session()
    try:
        task = session.query(Task).get(task_id)
        if task:
            session.delete(task)
            session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# PROJECTS API
# ─────────────────────────────────────────────────────────────

@app.route("/api/projects", methods=["GET"])
def get_projects():
    session = Session()
    try:
        projects = session.query(Project).filter(Project.archived == False).all()
        return jsonify([p.to_dict() for p in projects])
    finally:
        session.close()


@app.route("/api/projects", methods=["POST"])
def create_project():
    data = request.json
    session = Session()
    try:
        p = Project(
            name=data["name"],
            description=data.get("description", ""),
            color=data.get("color", "#6366f1"),
        )
        session.add(p)
        session.commit()
        return jsonify(p.to_dict()), 201
    finally:
        session.close()


@app.route("/api/projects/<int:project_id>", methods=["PATCH"])
def update_project(project_id):
    data = request.json
    session = Session()
    try:
        p = session.query(Project).get(project_id)
        if not p:
            abort(404)
        for field in ["name", "description", "color", "archived"]:
            if field in data:
                setattr(p, field, data[field])
        session.commit()
        return jsonify(p.to_dict())
    finally:
        session.close()


@app.route("/api/projects/<int:project_id>", methods=["DELETE"])
def delete_project(project_id):
    session = Session()
    try:
        p = session.query(Project).get(project_id)
        if not p:
            abort(404)
        session.delete(p)
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# HABITS API
# ─────────────────────────────────────────────────────────────

@app.route("/api/habits", methods=["GET"])
def get_habits():
    session = Session()
    try:
        today = date.today()
        habits = session.query(Habit).filter(Habit.active == True).all()
        result = []
        for h in habits:
            d = h.to_dict()
            log = session.query(HabitLog).filter(
                HabitLog.habit_id == h.id,
                HabitLog.date == today
            ).first()
            d["done_today"] = log.completed if log else False
            # Last 7 days completion
            week_logs = []
            for i in range(6, -1, -1):
                day = today - timedelta(days=i)
                lg = session.query(HabitLog).filter(
                    HabitLog.habit_id == h.id, HabitLog.date == day
                ).first()
                week_logs.append({"date": str(day), "done": lg.completed if lg else False})
            d["week"] = week_logs
            result.append(d)
        return jsonify(result)
    finally:
        session.close()


@app.route("/api/habits", methods=["POST"])
def create_habit():
    data = request.json
    session = Session()
    try:
        h = Habit(
            name=data["name"],
            description=data.get("description", ""),
            frequency=data.get("frequency", "daily"),
            color=data.get("color", "#10b981"),
        )
        session.add(h)
        session.commit()
        return jsonify(h.to_dict()), 201
    finally:
        session.close()


@app.route("/api/habits/<int:habit_id>", methods=["PATCH"])
def update_habit(habit_id):
    data = request.json
    session = Session()
    try:
        h = session.query(Habit).get(habit_id)
        if not h:
            abort(404)
        for field in ["name", "description", "frequency", "color", "active"]:
            if field in data:
                setattr(h, field, data[field])
        session.commit()
        return jsonify(h.to_dict())
    finally:
        session.close()


@app.route("/api/habits/<int:habit_id>", methods=["DELETE"])
def delete_habit(habit_id):
    session = Session()
    try:
        h = session.query(Habit).get(habit_id)
        if not h:
            abort(404)
        session.delete(h)
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


@app.route("/api/habits/<int:habit_id>/log", methods=["POST"])
def log_habit(habit_id):
    data = request.json
    log_date = datetime.strptime(data.get("date", str(date.today())), "%Y-%m-%d").date()
    completed = data.get("completed", True)
    session = Session()
    try:
        existing = session.query(HabitLog).filter(
            HabitLog.habit_id == habit_id,
            HabitLog.date == log_date
        ).first()
        if existing:
            existing.completed = completed
        else:
            session.add(HabitLog(habit_id=habit_id, date=log_date, completed=completed))
        session.commit()
        return jsonify({"ok": True, "date": str(log_date), "completed": completed})
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# GOALS API
# ─────────────────────────────────────────────────────────────

@app.route("/api/goals", methods=["GET"])
def get_goals():
    session = Session()
    try:
        goals = session.query(Goal).order_by(Goal.completed, Goal.deadline).all()
        return jsonify([g.to_dict() for g in goals])
    finally:
        session.close()


@app.route("/api/goals", methods=["POST"])
def create_goal():
    data = request.json
    session = Session()
    try:
        g = Goal(
            title=data["title"],
            description=data.get("description", ""),
            target=data.get("target", 100),
            unit=data.get("unit", "%"),
            current=data.get("current", 0),
            deadline=datetime.strptime(data["deadline"], "%Y-%m-%d").date() if data.get("deadline") else None,
        )
        session.add(g)
        session.commit()
        return jsonify(g.to_dict()), 201
    finally:
        session.close()


@app.route("/api/goals/<int:goal_id>", methods=["PATCH"])
def update_goal(goal_id):
    data = request.json
    session = Session()
    try:
        g = session.query(Goal).get(goal_id)
        if not g:
            abort(404)
        for field in ["title", "current", "target", "unit", "completed"]:
            if field in data:
                setattr(g, field, data[field])
        session.commit()
        return jsonify(g.to_dict())
    finally:
        session.close()


@app.route("/api/goals/<int:goal_id>", methods=["DELETE"])
def delete_goal(goal_id):
    session = Session()
    try:
        g = session.query(Goal).get(goal_id)
        if not g:
            abort(404)
        session.delete(g)
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# REMINDERS API
# ─────────────────────────────────────────────────────────────

@app.route("/api/reminders", methods=["GET"])
def get_reminders():
    session = Session()
    try:
        reminders = session.query(Reminder).filter(
            Reminder.fired == False
        ).order_by(Reminder.remind_at).all()
        return jsonify([r.to_dict() for r in reminders])
    finally:
        session.close()


@app.route("/api/reminders", methods=["POST"])
def create_reminder():
    data = request.json
    session = Session()
    try:
        r = Reminder(
            title=data["title"],
            body=data.get("body", ""),
            remind_at=datetime.fromisoformat(data["remind_at"]),
            repeat=data.get("repeat", "none"),
        )
        session.add(r)
        session.commit()
        return jsonify(r.to_dict()), 201
    finally:
        session.close()


@app.route("/api/reminders/<int:rid>", methods=["DELETE"])
def delete_reminder(rid):
    session = Session()
    try:
        r = session.query(Reminder).get(rid)
        if r:
            session.delete(r)
            session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# PLANNER API
# ─────────────────────────────────────────────────────────────

@app.route("/api/planner", methods=["GET"])
def get_planner():
    d = request.args.get("date", str(date.today()))
    session = Session()
    try:
        target = datetime.strptime(d, "%Y-%m-%d").date()
        entries = session.query(PlannerEntry).filter(
            PlannerEntry.date == target
        ).order_by(PlannerEntry.start_time).all()
        return jsonify([e.to_dict() for e in entries])
    finally:
        session.close()


@app.route("/api/planner", methods=["POST"])
def create_planner_entry():
    data = request.json
    session = Session()
    try:
        e = PlannerEntry(
            date=datetime.strptime(data.get("date", str(date.today())), "%Y-%m-%d").date(),
            title=data["title"],
            start_time=data.get("start_time", "09:00"),
            end_time=data.get("end_time", "10:00"),
            category=data.get("category", "Work"),
            color=data.get("color", "#6366f1"),
            notes=data.get("notes", ""),
            task_id=data.get("task_id"),
        )
        session.add(e)
        session.commit()
        return jsonify(e.to_dict()), 201
    finally:
        session.close()


@app.route("/api/planner/<int:eid>", methods=["DELETE"])
def delete_planner_entry(eid):
    session = Session()
    try:
        e = session.query(PlannerEntry).get(eid)
        if e:
            session.delete(e)
            session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────
# UTILITY
# ─────────────────────────────────────────────────────────────

@app.route("/api/trigger/summary", methods=["POST"])
def trigger_summary():
    scheduler.trigger_daily_summary_now()
    return jsonify({"ok": True, "message": "Summary generation triggered"})


@app.route("/api/status")
def status():
    return jsonify({"status": "running", "tracker": tracker.get_live_status()})
