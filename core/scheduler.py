"""
FocusFlow — Smart Scheduler
Handles:
  - Reminder firing (every minute check)
  - Daily summary generation (11:55 PM)
  - Habit streak calculation (midnight)
  - Motivational nudges (morning + afternoon)
"""
import logging
import threading
from datetime import datetime, date, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger("focusflow.scheduler")


class FocusScheduler:
    def __init__(self, session_factory, notifier):
        self.Session = session_factory
        self.notifier = notifier
        self._scheduler = BackgroundScheduler(timezone="UTC")
        self._setup_jobs()

    def _setup_jobs(self):
        # Check reminders every minute
        self._scheduler.add_job(
            self._check_reminders,
            trigger=IntervalTrigger(minutes=1),
            id="reminders",
            replace_existing=True,
        )
        # Daily summary at 11:55 PM
        self._scheduler.add_job(
            self._generate_daily_summary,
            trigger=CronTrigger(hour=23, minute=55),
            id="daily_summary",
            replace_existing=True,
        )
        # Recalculate streaks at midnight
        self._scheduler.add_job(
            self._update_habit_streaks,
            trigger=CronTrigger(hour=0, minute=1),
            id="habit_streaks",
            replace_existing=True,
        )
        # Morning greeting at 8 AM
        self._scheduler.add_job(
            self._morning_nudge,
            trigger=CronTrigger(hour=8, minute=0),
            id="morning_nudge",
            replace_existing=True,
        )
        # Afternoon check-in at 2 PM
        self._scheduler.add_job(
            self._afternoon_nudge,
            trigger=CronTrigger(hour=14, minute=0),
            id="afternoon_nudge",
            replace_existing=True,
        )

    def start(self):
        self._scheduler.start()
        logger.info("Scheduler started")

    def stop(self):
        self._scheduler.shutdown(wait=False)

    # ─────────────────────────────────────────────────────────
    # JOB HANDLERS
    # ─────────────────────────────────────────────────────────

    def _check_reminders(self):
        from data.models import Reminder
        session = self.Session()
        try:
            now = datetime.utcnow()
            # Find unfired reminders due in the past 2 minutes
            window_start = now - timedelta(minutes=2)
            due = session.query(Reminder).filter(
                Reminder.fired == False,
                Reminder.remind_at <= now,
                Reminder.remind_at >= window_start,
            ).all()
            for r in due:
                self.notifier.send(r.title, r.body or "Time to act!")
                if r.repeat == "none":
                    r.fired = True
                elif r.repeat == "daily":
                    r.remind_at = r.remind_at + timedelta(days=1)
                elif r.repeat == "weekly":
                    r.remind_at = r.remind_at + timedelta(weeks=1)
            session.commit()
        except Exception as e:
            logger.error(f"Reminder check error: {e}")
        finally:
            session.close()

    def _generate_daily_summary(self):
        from data.models import AppSession, DailySummary
        session = self.Session()
        try:
            today = date.today()
            sessions = session.query(AppSession).filter(AppSession.date == today).all()

            total_active = sum(s.duration_s for s in sessions if not s.is_idle)
            total_idle = sum(s.duration_s for s in sessions if s.is_idle)

            from core.tracker import PRODUCTIVE_CATEGORIES, DISTRACTED_CATEGORIES
            productive = sum(s.duration_s for s in sessions if s.category in PRODUCTIVE_CATEGORIES)
            distracted = sum(s.duration_s for s in sessions if s.category in DISTRACTED_CATEGORIES)

            # Top apps by time
            app_times: dict = {}
            for s in sessions:
                if not s.is_idle:
                    app_times[s.app_name] = app_times.get(s.app_name, 0) + s.duration_s
            top_apps = sorted(app_times.items(), key=lambda x: x[1], reverse=True)[:5]
            top_apps = [{"app": a, "seconds": round(s)} for a, s in top_apps]

            # Focus score: productive ratio of active time
            focus_score = (productive / total_active * 100) if total_active > 0 else 0

            # Upsert
            existing = session.query(DailySummary).filter(DailySummary.date == today).first()
            if existing:
                existing.total_active_s = total_active
                existing.total_idle_s = total_idle
                existing.productive_s = productive
                existing.distracted_s = distracted
                existing.top_apps = top_apps
                existing.focus_score = focus_score
            else:
                session.add(DailySummary(
                    date=today,
                    total_active_s=total_active,
                    total_idle_s=total_idle,
                    productive_s=productive,
                    distracted_s=distracted,
                    top_apps=top_apps,
                    focus_score=focus_score,
                ))
            session.commit()

            hrs = total_active / 3600
            self.notifier.send(
                "FocusFlow Daily Summary",
                f"Today: {hrs:.1f}h active, Focus Score {focus_score:.0f}/100"
            )
        except Exception as e:
            logger.error(f"Daily summary error: {e}")
        finally:
            session.close()

    def _update_habit_streaks(self):
        from data.models import Habit, HabitLog
        session = self.Session()
        try:
            yesterday = date.today() - timedelta(days=1)
            habits = session.query(Habit).filter(Habit.active == True).all()
            for habit in habits:
                log = session.query(HabitLog).filter(
                    HabitLog.habit_id == habit.id,
                    HabitLog.date == yesterday,
                ).first()
                if log and log.completed:
                    habit.streak += 1
                    if habit.streak > habit.best_streak:
                        habit.best_streak = habit.streak
                else:
                    habit.streak = 0
            session.commit()
        except Exception as e:
            logger.error(f"Habit streak error: {e}")
        finally:
            session.close()

    def _morning_nudge(self):
        from data.models import Task
        session = self.Session()
        try:
            today = date.today()
            due_today = session.query(Task).filter(
                Task.due_date == today,
                Task.status.in_(["todo", "in_progress"])
            ).count()
            msg = f"Good morning! You have {due_today} task(s) due today." if due_today \
                  else "Good morning! Your slate is clear — make it count! 💪"
            self.notifier.send("FocusFlow", msg)
        except Exception as e:
            logger.error(f"Morning nudge error: {e}")
        finally:
            session.close()

    def _afternoon_nudge(self):
        MESSAGES = [
            "Halfway through the day — how's your focus holding up?",
            "Afternoon check-in: take a 5-minute break if you need it.",
            "You're doing great — keep the momentum going!",
            "Remember to hydrate and stretch. Your best work is ahead.",
        ]
        import random
        self.notifier.send("FocusFlow", random.choice(MESSAGES))

    def trigger_daily_summary_now(self):
        """Call manually to force a summary generation."""
        threading.Thread(target=self._generate_daily_summary, daemon=True).start()
