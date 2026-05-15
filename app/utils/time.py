from datetime import datetime


def duration_seconds(started_at: datetime, completed_at: datetime) -> float:
    return round((completed_at - started_at).total_seconds(), 3)

