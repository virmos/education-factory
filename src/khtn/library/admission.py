"""Shared provider grants and resumable backpressure, never process-local counters."""

from khtn.domain.errors import DomainError
from khtn.persistence import jobs


class CapacityWait(DomainError):
    def __init__(self, code, seconds):
        super().__init__(code, "Đang chờ hạn mức AI; tác vụ đã lưu và sẽ tự tiếp tục.", 503)
        self.retry_after = seconds


def defer(c, job, exc):
    jobs.fence(c, job)
    c.execute(
        "UPDATE durable_jobs SET state='RETRY',attempts=greatest(0,attempts-1),lease_token=NULL,lease_until=NULL,error_code=%s,available_at=clock_timestamp()+%s*interval '1 second',updated_at=clock_timestamp(),metrics=metrics || jsonb_build_object('capacity_waits',COALESCE((metrics->>'capacity_waits')::integer,0)+1,'capacity_retry_after_seconds',%s) WHERE tenant_id=%s AND id=%s",
        (exc.code, exc.retry_after, exc.retry_after, job["tenant_id"], job["id"]),
    )
