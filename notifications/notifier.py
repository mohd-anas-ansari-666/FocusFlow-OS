"""
FocusFlow — Notification System
Cross-platform desktop notifications via plyer,
with a fallback to logging.
"""
import logging
import platform

logger = logging.getLogger("focusflow.notifier")


class Notifier:
    def __init__(self):
        self._available = self._check_plyer()

    def _check_plyer(self) -> bool:
        try:
            from plyer import notification
            return True
        except ImportError:
            return False

    def send(self, title: str, message: str, timeout: int = 8):
        """Send a desktop notification."""
        logger.info(f"[NOTIFY] {title}: {message}")
        if not self._available:
            return
        try:
            from plyer import notification
            notification.notify(
                title=title[:64],
                message=message[:256],
                app_name="FocusFlow",
                timeout=timeout,
            )
        except Exception as e:
            logger.warning(f"Notification failed: {e}")
