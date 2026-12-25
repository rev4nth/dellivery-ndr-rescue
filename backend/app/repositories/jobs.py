from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import BackgroundJob

LEASE = timedelta(minutes=5)


class JobRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def enqueue(
        self, job_type: str, payload: dict, run_after: datetime, dedupe_key: str | None = None
    ) -> BackgroundJob | None:
        """Queue a job. A repeated dedupe key re-arms a finished job and is otherwise ignored."""
        if dedupe_key:
            existing = self.session.scalar(
                select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key)
            )
            if existing is not None:
                if existing.status in {"done", "failed"}:
                    existing.status, existing.attempts = "pending", 0
                    existing.run_after, existing.payload = run_after, payload
                return existing
        job = BackgroundJob(
            job_type=job_type, payload=payload, run_after=run_after, dedupe_key=dedupe_key
        )
        self.session.add(job)
        self.session.flush()
        return job

    def claim(self, job_type: str, now: datetime, limit: int) -> list[BackgroundJob]:
        """Take due jobs, including ones whose worker died and let the lease expire."""
        statement = (
            select(BackgroundJob)
            .where(
                BackgroundJob.job_type == job_type,
                BackgroundJob.run_after <= now,
                or_(
                    BackgroundJob.status == "pending",
                    (BackgroundJob.status == "running") & (BackgroundJob.locked_at < now - LEASE),
                ),
            )
            .order_by(BackgroundJob.run_after)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        jobs = list(self.session.scalars(statement))
        for job in jobs:
            job.status, job.locked_at = "running", now
            job.attempts += 1
        return jobs
