"""Lazily-created WPILib alerts for pykit's built-in fault conditions (AdvantageKit "built-in alerts")."""

import contextlib

from wpiutil import Alert

ALERT_GROUP = "pykit"


class FaultAlert:
    """A MEDIUM-level alert that is only constructed the first time it is activated."""

    def __init__(self, alert_id: str, text: str) -> None:
        self.alert_id = alert_id
        self.text = text
        self._alert: Alert | None = None

    def set(self, active: bool) -> None:
        """Activate or clear the alert. Failures to talk to the alert system are ignored."""
        if self._alert is None:
            if not active:
                return
            try:
                self._alert = Alert(
                    ALERT_GROUP, self.alert_id, self.text, Alert.Level.MEDIUM
                )
            except Exception:  # pylint: disable=broad-exception-caught
                return
        with contextlib.suppress(Exception):
            self._alert.set(active)
