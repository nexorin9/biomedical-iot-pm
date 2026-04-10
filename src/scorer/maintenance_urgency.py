"""Maintenance urgency scoring for equipment.

Calculates the urgency of maintenance based on how overdue a device is
relative to its maintenance cycle.
"""

from datetime import datetime, timedelta
from typing import Optional


class MaintenanceUrgencyScorer:
    """Calculate equipment maintenance urgency score.

    Urgency is computed based on how far past the maintenance due date
    the device is, relative to its maintenance cycle.

    Scoring bands (based on overdue_ratio = days_since_last_maint / cycle_days):
    - overdue_ratio <= 1.0: not yet due, score = 0
    - 1.0 < overdue_ratio <= 1.2: 0-20% overdue, score = 0.1
    - 1.2 < overdue_ratio <= 1.5: 20-50% overdue, score = 0.3
    - 1.5 < overdue_ratio <= 2.0: 50-100% overdue, score = 0.6
    - overdue_ratio > 2.0: >100% overdue, score = 1.0
    """

    def score(
        self,
        device_id: str,
        last_maintenance_date: datetime,
        maintenance_cycle_days: int,
        current_date: Optional[datetime] = None,
    ) -> float:
        """Calculate maintenance urgency score for a device.

        Args:
            device_id: Device identifier.
            last_maintenance_date: Date of the last completed maintenance.
            maintenance_cycle_days: Expected days between maintenance.
            current_date: Reference date for calculation. Defaults to now.

        Returns:
            Urgency score between 0 and 1.
            Higher scores indicate more urgent maintenance needed.
        """
        if current_date is None:
            current_date = datetime.now()

        days_since = (current_date - last_maintenance_date).days

        # Handle zero or negative cycle (edge case)
        if maintenance_cycle_days <= 0:
            if days_since > 0:
                return 1.0  # Overdue with no defined cycle = max urgency
            return 0.0

        # Not yet due (within cycle)
        if days_since < maintenance_cycle_days:
            return 0.0

        overdue_ratio = days_since / maintenance_cycle_days

        # Apply scoring bands based on how far past the cycle
        # overdue_ratio = 1.0 means exactly at due date
        # overdue_ratio > 1.0 means past due
        if overdue_ratio <= 1.2:
            return 0.1
        elif overdue_ratio <= 1.5:
            return 0.3
        elif overdue_ratio <= 2.0:
            return 0.6
        else:
            return 1.0

    def get_next_maintenance_date(
        self,
        device_id: str,
        last_maintenance_date: datetime,
        cycle_days: int,
    ) -> datetime:
        """Calculate the next scheduled maintenance date.

        Args:
            device_id: Device identifier.
            last_maintenance_date: Date of the last completed maintenance.
            cycle_days: Maintenance cycle in days.

        Returns:
            Next scheduled maintenance date.
        """
        return last_maintenance_date + timedelta(days=cycle_days)

    def get_days_until_due(
        self,
        last_maintenance_date: datetime,
        maintenance_cycle_days: int,
        current_date: Optional[datetime] = None,
    ) -> int:
        """Calculate days until next maintenance is due.

        Args:
            last_maintenance_date: Date of the last completed maintenance.
            maintenance_cycle_days: Maintenance cycle in days.
            current_date: Reference date. Defaults to now.

        Returns:
            Days until maintenance is due (negative if overdue).
        """
        if current_date is None:
            current_date = datetime.now()

        next_due = self.get_next_maintenance_date(
            "", last_maintenance_date, maintenance_cycle_days
        )
        return (next_due - current_date).days

    def get_overdue_percentage(
        self,
        last_maintenance_date: datetime,
        maintenance_cycle_days: int,
        current_date: Optional[datetime] = None,
    ) -> float:
        """Calculate how overdue the maintenance is as a percentage.

        Args:
            last_maintenance_date: Date of the last completed maintenance.
            maintenance_cycle_days: Maintenance cycle in days.
            current_date: Reference date. Defaults to now.

        Returns:
            Overdue percentage (0.0 if not overdue, positive if overdue).
        """
        if current_date is None:
            current_date = datetime.now()

        days_since = (current_date - last_maintenance_date).days
        overdue_ratio = days_since / maintenance_cycle_days

        if overdue_ratio <= 1.0:
            return 0.0
        return (overdue_ratio - 1.0) * 100.0
