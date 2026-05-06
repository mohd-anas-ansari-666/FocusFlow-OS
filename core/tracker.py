"""
FocusFlow — Background Activity Tracker
Polls the active window every POLL_INTERVAL seconds, detects idle time,
categorizes apps, and persists sessions to SQLite.
"""
import sys
import time
import threading
import platform
import subprocess
import logging
from datetime import datetime, date, timedelta
from typing import Optional, Tuple

logger = logging.getLogger("focusflow.tracker")

POLL_INTERVAL   = 5          # seconds between polls
IDLE_THRESHOLD  = 120        # seconds before marking as idle
MIN_SESSION_S   = 3          # ignore sessions shorter than this

# ─────────────────────────────────────────────────────────────
# CATEGORY RULES  (app_name substring → category)
# ─────────────────────────────────────────────────────────────
CATEGORY_RULES = {
    # Productive – Deep Work
    "code": "Development",
    "vscode": "Development",
    "pycharm": "Development",
    "intellij": "Development",
    "xcode": "Development",
    "terminal": "Development",
    "iterm": "Development",
    "vim": "Development",
    "nvim": "Development",
    "emacs": "Development",
    "sublime": "Development",
    # Communication
    "slack": "Communication",
    "teams": "Communication",
    "zoom": "Communication",
    "meet": "Communication",
    "discord": "Communication",
    "mail": "Communication",
    "outlook": "Communication",
    "thunderbird": "Communication",
    "telegram": "Communication",
    "whatsapp": "Communication",
    # Productive – Writing/Docs
    "word": "Writing",
    "pages": "Writing",
    "notion": "Writing",
    "obsidian": "Writing",
    "docs": "Writing",
    "excel": "Spreadsheets",
    "sheets": "Spreadsheets",
    "numbers": "Spreadsheets",
    # Design
    "figma": "Design",
    "sketch": "Design",
    "photoshop": "Design",
    "illustrator": "Design",
    "affinity": "Design",
    # Distraction
    "youtube": "Entertainment",
    "netflix": "Entertainment",
    "twitch": "Entertainment",
    "reddit": "Social Media",
    "twitter": "Social Media",
    "instagram": "Social Media",
    "facebook": "Social Media",
    "tiktok": "Social Media",
    "chrome": "Browser",
    "firefox": "Browser",
    "safari": "Browser",
    "brave": "Browser",
    "edge": "Browser",
    # Reference
    "finder": "System",
    "explorer": "System",
    "system preferences": "System",
    "settings": "System",
    "spotify": "Music",
    "music": "Music",
}

PRODUCTIVE_CATEGORIES = {"Development", "Writing", "Spreadsheets", "Design", "Communication"}
DISTRACTED_CATEGORIES = {"Entertainment", "Social Media"}


def categorize(app_name: str) -> str:
    lower = app_name.lower()
    for keyword, cat in CATEGORY_RULES.items():
        if keyword in lower:
            return cat
    return "Other"


# ─────────────────────────────────────────────────────────────
# OS-SPECIFIC ACTIVE WINDOW DETECTION
# ─────────────────────────────────────────────────────────────

def get_active_window_macos() -> Tuple[str, str]:
    try:
        script = """
        tell application "System Events"
            set frontApp to name of first application process whose frontmost is true
            set frontWindow to ""
            try
                set frontWindow to name of front window of (first application process whose frontmost is true)
            end try
            return frontApp & "|" & frontWindow
        end tell
        """
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True, timeout=3
        )
        if result.returncode == 0:
            parts = result.stdout.strip().split("|", 1)
            return parts[0].strip(), parts[1].strip() if len(parts) > 1 else ""
    except Exception as e:
        logger.debug(f"macOS window error: {e}")
    return "Unknown", ""


def get_active_window_linux() -> Tuple[str, str]:
    try:
        # Get window ID
        wid = subprocess.run(
            ["xdotool", "getactivewindow"],
            capture_output=True, text=True, timeout=2
        ).stdout.strip()
        if not wid:
            return "Unknown", ""
        title = subprocess.run(
            ["xdotool", "getwindowname", wid],
            capture_output=True, text=True, timeout=2
        ).stdout.strip()
        pid = subprocess.run(
            ["xdotool", "getwindowpid", wid],
            capture_output=True, text=True, timeout=2
        ).stdout.strip()
        app_name = "Unknown"
        if pid:
            app_name = subprocess.run(
                ["ps", "-p", pid, "-o", "comm="],
                capture_output=True, text=True, timeout=2
            ).stdout.strip()
        return app_name, title
    except Exception as e:
        logger.debug(f"Linux window error: {e}")
    return "Unknown", ""


def get_active_window_windows() -> Tuple[str, str]:
    try:
        import ctypes
        import ctypes.wintypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value

        # Get process name
        pid = ctypes.wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
        app_name = "Unknown"
        if handle:
            name_buf = ctypes.create_unicode_buffer(260)
            ctypes.windll.psapi.GetModuleFileNameExW(handle, None, name_buf, 260)
            kernel32.CloseHandle(handle)
            import os
            app_name = os.path.basename(name_buf.value)
        return app_name, title
    except Exception as e:
        logger.debug(f"Windows window error: {e}")
    return "Unknown", ""


def get_active_window() -> Tuple[str, str]:
    os_name = platform.system()
    if os_name == "Darwin":
        return get_active_window_macos()
    elif os_name == "Linux":
        return get_active_window_linux()
    elif os_name == "Windows":
        return get_active_window_windows()
    return "Unknown", ""


def get_idle_time_seconds() -> float:
    """Return how many seconds the user has been idle."""
    os_name = platform.system()
    try:
        if os_name == "Darwin":
            result = subprocess.run(
                ["ioreg", "-c", "IOHIDSystem"],
                capture_output=True, text=True, timeout=3
            )
            for line in result.stdout.split("\n"):
                if "HIDIdleTime" in line:
                    idle_ns = int(line.split("=")[-1].strip())
                    return idle_ns / 1e9
        elif os_name == "Linux":
            result = subprocess.run(
                ["xprintidle"], capture_output=True, text=True, timeout=2
            )
            return int(result.stdout.strip()) / 1000.0
        elif os_name == "Windows":
            import ctypes
            class LASTINPUTINFO(ctypes.Structure):
                _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(lii)
            ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
            millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
            return millis / 1000.0
    except Exception:
        pass
    return 0.0


# ─────────────────────────────────────────────────────────────
# TRACKER CLASS
# ─────────────────────────────────────────────────────────────

class ActivityTracker:
    def __init__(self, session_factory):
        self.Session = session_factory
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # Current session state
        self._current_app: Optional[str] = None
        self._current_title: Optional[str] = None
        self._session_start: Optional[datetime] = None
        self._is_idle: bool = False

        # Live state (read by dashboard)
        self.live_app: str = "—"
        self.live_category: str = "—"
        self.live_session_s: float = 0.0
        self.live_idle: bool = False
        self.today_active_s: float = 0.0
        self.today_productive_s: float = 0.0

        self._load_today_stats()

    def _load_today_stats(self):
        session = self.Session()
        try:
            from data.models import AppSession
            today = date.today()
            sessions = session.query(AppSession).filter(AppSession.date == today).all()
            self.today_active_s = sum(s.duration_s for s in sessions if not s.is_idle)
            self.today_productive_s = sum(
                s.duration_s for s in sessions
                if not s.is_idle and s.category in PRODUCTIVE_CATEGORIES
            )
        finally:
            session.close()

    def _flush_session(self, ended_at: datetime):
        """Persist the current session to DB."""
        if not self._current_app or not self._session_start:
            return
        duration = (ended_at - self._session_start).total_seconds()
        if duration < MIN_SESSION_S:
            return

        session = self.Session()
        try:
            from data.models import AppSession
            cat = categorize(self._current_app)
            entry = AppSession(
                app_name=self._current_app,
                window_title=self._current_title or "",
                category=cat,
                started_at=self._session_start,
                ended_at=ended_at,
                duration_s=duration,
                is_idle=self._is_idle,
                date=self._session_start.date(),
            )
            session.add(entry)
            session.commit()
            if not self._is_idle:
                self.today_active_s += duration
                if cat in PRODUCTIVE_CATEGORIES:
                    self.today_productive_s += duration
        except Exception as e:
            logger.error(f"Error flushing session: {e}")
            session.rollback()
        finally:
            session.close()

    def _poll(self):
        while self._running:
            try:
                idle_secs = get_idle_time_seconds()
                is_idle = idle_secs >= IDLE_THRESHOLD
                app_name, title = get_active_window()

                now = datetime.utcnow()

                # Detect change: app switched OR idle state changed
                app_changed = app_name != self._current_app
                idle_changed = is_idle != self._is_idle

                if app_changed or idle_changed:
                    self._flush_session(now)
                    self._current_app = app_name
                    self._current_title = title
                    self._session_start = now
                    self._is_idle = is_idle

                # Update live state
                self.live_app = app_name
                self.live_category = categorize(app_name) if not is_idle else "Idle"
                self.live_session_s = (now - self._session_start).total_seconds() if self._session_start else 0
                self.live_idle = is_idle

            except Exception as e:
                logger.error(f"Tracker poll error: {e}")

            time.sleep(POLL_INTERVAL)

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._poll, daemon=True)
        self._thread.start()
        logger.info("Activity tracker started")

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)
        logger.info("Activity tracker stopped")

    def get_live_status(self) -> dict:
        return {
            "app": self.live_app,
            "category": self.live_category,
            "session_s": round(self.live_session_s),
            "idle": self.live_idle,
            "today_active_s": round(self.today_active_s),
            "today_productive_s": round(self.today_productive_s),
        }
