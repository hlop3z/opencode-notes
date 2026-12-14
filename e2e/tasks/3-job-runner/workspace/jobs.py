"""Run async jobs that depend on each other.

    results = await run_jobs(jobs, limit=3)

`jobs` maps a name to a `Job`. `run_jobs` returns a dict mapping every name to a
`Result`, in the same order as `jobs`.

Rules:

1. Before anything runs, raise ValueError if a job needs an unknown job, if the
   dependencies contain a cycle, or if limit < 1. The message for a cycle names
   every job in the cycle and no job outside it.
2. `job.run` is an async function that receives a dict mapping the name of each
   job in `needs` to that job's value.
3. A job starts as soon as everything it needs is done and fewer than `limit`
   attempts are running. It never waits for unrelated jobs. When several jobs
   are ready, they start in the order of `jobs`.
4. An attempt that raises Exception, or takes longer than `timeout` seconds, is
   tried again up to `retries` more times, after waiting `backoff` * 2**n seconds
   (n = 0 for the first retry). A job does not use up the limit while it waits.
5. Result.status is "done" (value set), "failed" (error holds the last exception;
   TimeoutError for a timeout) or "skipped" (something it needs, directly or
   not, failed). Skipped jobs never run. One failure never stops unrelated jobs.
6. If run_jobs is cancelled, every running job is cancelled and has finished its
   cleanup before the CancelledError leaves run_jobs. No task is left behind.
7. Result.attempts counts the attempts that were started.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable


@dataclass
class Job:
    run: Callable[[dict], Awaitable[Any]]
    needs: list = field(default_factory=list)
    retries: int = 0
    backoff: float = 0.0
    timeout: float | None = None


@dataclass
class Result:
    status: str
    value: Any = None
    error: BaseException | None = None
    attempts: int = 0


async def run_jobs(jobs, limit=4):
    results = {}
    remaining = dict(jobs)
    while remaining:
        ready = [n for n, j in remaining.items() if all(d in results for d in j.needs)]
        batch = ready[:limit]
        values = await asyncio.gather(
            *(remaining[n].run({d: results[d].value for d in remaining[n].needs}) for n in batch),
            return_exceptions=True,
        )
        for name, value in zip(batch, values):
            del remaining[name]
            if isinstance(value, Exception):
                results[name] = Result("failed", error=value, attempts=1)
            else:
                results[name] = Result("done", value=value, attempts=1)
    return results
