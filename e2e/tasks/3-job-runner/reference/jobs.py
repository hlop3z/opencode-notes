"""Reference solution. The specification is the docstring of ../workspace/jobs.py."""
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


def find_cycle(jobs):
    """Return the names along one cycle, or None."""
    closed = set()
    for root in jobs:
        if root in closed:
            continue
        path, pending = [root], [iter(jobs[root].needs)]
        while path:
            need = next(pending[-1], None)
            if need is None:
                closed.add(path.pop())
                pending.pop()
            elif need in path:
                return path[path.index(need):]
            elif need not in closed:
                path.append(need)
                pending.append(iter(jobs[need].needs))
    return None


def validate(jobs, limit):
    if limit < 1:
        raise ValueError("limit must be at least 1")
    for name, job in jobs.items():
        for need in job.needs:
            if need not in jobs:
                raise ValueError(f"{name} needs unknown job {need}")
    cycle = find_cycle(jobs)
    if cycle:
        raise ValueError("dependency cycle: " + " -> ".join([*cycle, cycle[0]]))


async def attempt(job, inputs):
    async with asyncio.timeout(job.timeout):
        return await job.run(inputs)


async def run_jobs(jobs, limit=4):
    validate(jobs, limit)
    order = {name: i for i, name in enumerate(jobs)}
    attempts = dict.fromkeys(jobs, 0)
    results = {}
    blocked = dict(jobs)  # something it needs has no result yet
    ready = set()  # wants a slot now
    running = {}  # task -> name
    sleeping = {}  # task -> name, waiting to retry

    def unblock():
        """Make ready, or skip, every blocked job whose needs are settled."""
        changed = True
        while changed:
            changed = False
            for name, job in list(blocked.items()):
                statuses = [results[n].status if n in results else None for n in job.needs]
                if "failed" in statuses or "skipped" in statuses:
                    results[name] = Result("skipped")
                elif None not in statuses:
                    ready.add(name)
                else:
                    continue
                del blocked[name]
                changed = True

    def finish(task):
        name = running.pop(task)
        job, tries = jobs[name], attempts[name]
        error = asyncio.CancelledError() if task.cancelled() else task.exception()
        if error is None:
            results[name] = Result("done", value=task.result(), attempts=tries)
        elif isinstance(error, Exception) and tries <= job.retries:
            delay = job.backoff * 2 ** (tries - 1)
            sleeping[asyncio.create_task(asyncio.sleep(delay))] = name
        else:
            results[name] = Result("failed", error=error, attempts=tries)

    try:
        unblock()
        while ready or running or sleeping:
            for name in sorted(ready, key=order.get)[: limit - len(running)]:
                ready.remove(name)
                attempts[name] += 1
                inputs = {n: results[n].value for n in jobs[name].needs}
                running[asyncio.create_task(attempt(jobs[name], inputs))] = name
            done, _ = await asyncio.wait([*running, *sleeping], return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                if task in sleeping:
                    ready.add(sleeping.pop(task))
                else:
                    finish(task)
            unblock()
    finally:
        left = [*running, *sleeping]
        for task in left:
            task.cancel()
        await asyncio.gather(*left, return_exceptions=True)
    return {name: results[name] for name in jobs}
