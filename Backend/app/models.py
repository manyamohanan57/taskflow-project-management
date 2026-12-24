from datetime import UTC, datetime

PHONE_PATTERN = r"^\+[1-9][0-9]{7,14}$"

ROLES = ("admin", "manager", "developer")
PRIORITIES = ("Low", "Medium", "High", "Critical")
STATUSES = ("Pending", "In Progress", "In Review", "Completed")
PROJECT_STATUSES = ("Planning", "Active", "On Hold", "Completed")


def now():
    return datetime.now(UTC)
