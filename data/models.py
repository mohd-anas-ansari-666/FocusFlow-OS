"""
FocusFlow — Database Models
All SQLAlchemy ORM models for the application.
"""
from datetime import datetime, date
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Boolean,
    DateTime, Date, Text, ForeignKey, JSON
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
import os

Base = declarative_base()

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "focusflow.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
ENGINE = create_engine(f"sqlite:///{DB_PATH}", echo=False, connect_args={"check_same_thread": False})
Session = sessionmaker(bind=ENGINE)


# ─────────────────────────────────────────────────────────────
# TIME TRACKING
# ─────────────────────────────────────────────────────────────

class AppSession(Base):
    """Represents a single focused session in one application/window."""
    __tablename__ = "app_sessions"

    id          = Column(Integer, primary_key=True)
    app_name    = Column(String(200), nullable=False)
    window_title= Column(String(500), default="")
    category    = Column(String(100), default="Uncategorized")
    started_at  = Column(DateTime, default=datetime.utcnow)
    ended_at    = Column(DateTime, nullable=True)
    duration_s  = Column(Float, default=0.0)       # seconds
    is_idle     = Column(Boolean, default=False)
    date        = Column(Date, default=date.today)

    def to_dict(self):
        return {
            "id": self.id,
            "app_name": self.app_name,
            "window_title": self.window_title,
            "category": self.category,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "duration_s": self.duration_s,
            "is_idle": self.is_idle,
            "date": str(self.date),
        }


class DailySummary(Base):
    """Aggregated per-day productivity summary."""
    __tablename__ = "daily_summaries"

    id                  = Column(Integer, primary_key=True)
    date                = Column(Date, unique=True, default=date.today)
    total_active_s      = Column(Float, default=0.0)
    total_idle_s        = Column(Float, default=0.0)
    productive_s        = Column(Float, default=0.0)
    distracted_s        = Column(Float, default=0.0)
    top_apps            = Column(JSON, default=list)
    focus_score         = Column(Float, default=0.0)   # 0–100

    def to_dict(self):
        return {
            "date": str(self.date),
            "total_active_s": self.total_active_s,
            "total_idle_s": self.total_idle_s,
            "productive_s": self.productive_s,
            "distracted_s": self.distracted_s,
            "top_apps": self.top_apps or [],
            "focus_score": round(self.focus_score, 1),
        }


# ─────────────────────────────────────────────────────────────
# TASKS & PROJECTS
# ─────────────────────────────────────────────────────────────

class Project(Base):
    __tablename__ = "projects"

    id          = Column(Integer, primary_key=True)
    name        = Column(String(200), nullable=False)
    description = Column(Text, default="")
    color       = Column(String(20), default="#6366f1")
    created_at  = Column(DateTime, default=datetime.utcnow)
    archived    = Column(Boolean, default=False)
    tasks       = relationship("Task", back_populates="project", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "color": self.color,
            "archived": self.archived,
            "task_count": len(self.tasks),
            "done_count": sum(1 for t in self.tasks if t.status == "done"),
        }


class Task(Base):
    __tablename__ = "tasks"

    id          = Column(Integer, primary_key=True)
    project_id  = Column(Integer, ForeignKey("projects.id"), nullable=True)
    title       = Column(String(500), nullable=False)
    notes       = Column(Text, default="")
    priority    = Column(String(20), default="medium")  # low / medium / high / urgent
    status      = Column(String(20), default="todo")    # todo / in_progress / done / cancelled
    due_date    = Column(Date, nullable=True)
    created_at  = Column(DateTime, default=datetime.utcnow)
    completed_at= Column(DateTime, nullable=True)
    tags        = Column(JSON, default=list)
    project     = relationship("Project", back_populates="tasks")

    def to_dict(self):
        return {
            "id": self.id,
            "project_id": self.project_id,
            "project_name": self.project.name if self.project else None,
            "project_color": self.project.color if self.project else "#94a3b8",
            "title": self.title,
            "notes": self.notes,
            "priority": self.priority,
            "status": self.status,
            "due_date": str(self.due_date) if self.due_date else None,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "tags": self.tags or [],
        }


# ─────────────────────────────────────────────────────────────
# GOALS & HABITS
# ─────────────────────────────────────────────────────────────

class Goal(Base):
    __tablename__ = "goals"

    id          = Column(Integer, primary_key=True)
    title       = Column(String(300), nullable=False)
    description = Column(Text, default="")
    target      = Column(Float, default=100.0)
    unit        = Column(String(50), default="%")
    current     = Column(Float, default=0.0)
    deadline    = Column(Date, nullable=True)
    created_at  = Column(DateTime, default=datetime.utcnow)
    completed   = Column(Boolean, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "target": self.target,
            "unit": self.unit,
            "current": self.current,
            "progress_pct": round((self.current / self.target * 100) if self.target else 0, 1),
            "deadline": str(self.deadline) if self.deadline else None,
            "completed": self.completed,
        }


class Habit(Base):
    __tablename__ = "habits"

    id          = Column(Integer, primary_key=True)
    name        = Column(String(200), nullable=False)
    description = Column(Text, default="")
    frequency   = Column(String(20), default="daily")   # daily / weekdays / weekly
    target_days = Column(JSON, default=list)             # [0,1,2,3,4] = Mon-Fri
    color       = Column(String(20), default="#10b981")
    created_at  = Column(DateTime, default=datetime.utcnow)
    active      = Column(Boolean, default=True)
    streak      = Column(Integer, default=0)
    best_streak = Column(Integer, default=0)
    logs        = relationship("HabitLog", back_populates="habit", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "frequency": self.frequency,
            "color": self.color,
            "active": self.active,
            "streak": self.streak,
            "best_streak": self.best_streak,
        }


class HabitLog(Base):
    __tablename__ = "habit_logs"

    id          = Column(Integer, primary_key=True)
    habit_id    = Column(Integer, ForeignKey("habits.id"))
    date        = Column(Date, default=date.today)
    completed   = Column(Boolean, default=False)
    notes       = Column(String(300), default="")
    habit       = relationship("Habit", back_populates="logs")

    def to_dict(self):
        return {
            "id": self.id,
            "habit_id": self.habit_id,
            "date": str(self.date),
            "completed": self.completed,
        }


# ─────────────────────────────────────────────────────────────
# REMINDERS
# ─────────────────────────────────────────────────────────────

class Reminder(Base):
    __tablename__ = "reminders"

    id          = Column(Integer, primary_key=True)
    title       = Column(String(300), nullable=False)
    body        = Column(Text, default="")
    remind_at   = Column(DateTime, nullable=False)
    repeat      = Column(String(20), default="none")   # none / daily / weekly
    fired       = Column(Boolean, default=False)
    created_at  = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "body": self.body,
            "remind_at": self.remind_at.isoformat(),
            "repeat": self.repeat,
            "fired": self.fired,
        }


# ─────────────────────────────────────────────────────────────
# PLANNER ENTRIES (Daily Schedule Blocks)
# ─────────────────────────────────────────────────────────────

class PlannerEntry(Base):
    __tablename__ = "planner_entries"

    id          = Column(Integer, primary_key=True)
    date        = Column(Date, default=date.today)
    title       = Column(String(300), nullable=False)
    start_time  = Column(String(5), default="09:00")   # "HH:MM"
    end_time    = Column(String(5), default="10:00")
    category    = Column(String(100), default="Work")
    color       = Column(String(20), default="#6366f1")
    task_id     = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    notes       = Column(Text, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "date": str(self.date),
            "title": self.title,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "category": self.category,
            "color": self.color,
            "task_id": self.task_id,
            "notes": self.notes,
        }


def init_db():
    """Create all tables and seed defaults if empty."""
    Base.metadata.create_all(ENGINE)
    session = Session()
    # Seed a default project if none exist
    if session.query(Project).count() == 0:
        session.add_all([
            Project(name="Personal", color="#10b981", description="Personal tasks and errands"),
            Project(name="Work", color="#6366f1", description="Professional projects"),
        ])
        session.commit()
    if session.query(Habit).count() == 0:
        session.add_all([
            Habit(name="Morning Exercise", color="#f59e0b", frequency="daily", streak=0),
            Habit(name="Read 30 mins", color="#3b82f6", frequency="daily", streak=0),
            Habit(name="Drink 8 glasses of water", color="#06b6d4", frequency="daily", streak=0),
        ])
        session.commit()
    session.close()
    return ENGINE, Session
