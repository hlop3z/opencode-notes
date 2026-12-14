import asyncio
import time
import unittest

from jobs import Job, run_jobs


def returns(value, delay=0.0, log=None, name=None):
    async def run(inputs):
        if log is not None:
            log.append(name)
        await asyncio.sleep(delay)
        return value

    return run


def fails(times, value="ok"):
    calls = []

    async def run(inputs):
        calls.append(time.monotonic())
        if len(calls) <= times:
            raise RuntimeError(f"attempt {len(calls)}")
        return value

    run.calls = calls
    return run


class Jobs(unittest.IsolatedAsyncioTestCase):
    def run_jobs(self, *args, **kwargs):
        # A broken scheduler should fail the test, not hang it.
        return asyncio.wait_for(run_jobs(*args, **kwargs), 5)

    async def test_values_flow_and_order(self):
        async def add(inputs):
            return inputs["a"] + inputs["b"]

        got = await self.run_jobs({"c": Job(add, ["a", "b"]), "a": Job(returns(1)), "b": Job(returns(2))})
        self.assertEqual(list(got), ["c", "a", "b"])
        self.assertEqual((got["c"].status, got["c"].value, got["c"].attempts), ("done", 3, 1))
        self.assertEqual(await self.run_jobs({}), {})

    async def test_rejects_unknown_job_and_bad_limit(self):
        ran = []
        ok = returns(1, log=ran, name="x")
        with self.assertRaises(ValueError):
            await self.run_jobs({"x": Job(ok), "a": Job(ok, ["nope"])})
        with self.assertRaises(ValueError):
            await self.run_jobs({"x": Job(ok)}, limit=0)
        self.assertEqual(ran, [])

    async def test_names_only_the_cycle(self):
        ran = []
        ok = returns(1, log=ran, name="x")
        with self.assertRaises(ValueError) as caught:
            await self.run_jobs({
                "outside1": Job(ok),
                "alpha": Job(ok, ["outside1", "gamma"]),
                "beta": Job(ok, ["alpha"]),
                "gamma": Job(ok, ["beta"]),
                "outside2": Job(ok, ["gamma"]),
            })
        for name in ("alpha", "beta", "gamma"):
            self.assertIn(name, str(caught.exception))
        self.assertNotIn("outside", str(caught.exception))
        with self.assertRaises(ValueError):
            await self.run_jobs({"a": Job(ok, ["a"])})
        self.assertEqual(ran, [])

    async def test_never_waits_for_unrelated_jobs(self):
        start = time.monotonic()
        got = await self.run_jobs({
            "slow": Job(returns(0, 0.6)),
            "a": Job(returns(0, 0.15)),
            "b": Job(returns(0, 0.15), ["a"]),
            "c": Job(returns(0, 0.15), ["b"]),
        }, limit=2)
        self.assertLess(time.monotonic() - start, 0.75)
        self.assertEqual({r.status for r in got.values()}, {"done"})

    async def test_limit(self):
        running = peak = 0

        async def run(inputs):
            nonlocal running, peak
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.02)
            running -= 1

        await self.run_jobs({str(i): Job(run) for i in range(12)}, limit=3)
        self.assertEqual(peak, 3)

    async def test_start_order(self):
        log = []
        needs = {"late": ["first"], "first": [], "x": [], "y": []}
        jobs = {name: Job(returns(0, 0.01, log, name), needs[name]) for name in needs}
        await self.run_jobs(jobs, limit=1)
        self.assertEqual(log, ["first", "late", "x", "y"])

    async def test_retries_and_backoff(self):
        flaky, hopeless = fails(2), fails(99)
        got = await self.run_jobs({
            "flaky": Job(flaky, retries=3, backoff=0.2),
            "hopeless": Job(hopeless, retries=1),
        })
        self.assertEqual((got["flaky"].status, got["flaky"].attempts), ("done", 3))
        first, second = (b - a for a, b in zip(flaky.calls, flaky.calls[1:]))
        self.assertTrue(0.17 < first < 0.35 and 0.37 < second < 0.6, (first, second))
        self.assertEqual((got["hopeless"].status, got["hopeless"].attempts), ("failed", 2))
        self.assertEqual(str(got["hopeless"].error), "attempt 2")

    async def test_backoff_frees_the_slot(self):
        start = time.monotonic()
        await self.run_jobs({
            "flaky": Job(fails(1), retries=1, backoff=0.5),
            "other": Job(returns(0, 0.45)),
        }, limit=1)
        self.assertLess(time.monotonic() - start, 0.8)

    async def test_timeout(self):
        cleaned = []

        async def hang(inputs):
            try:
                await asyncio.sleep(10)
            finally:
                cleaned.append(1)

        got = await self.run_jobs({"hang": Job(hang, retries=1, timeout=0.05)})
        self.assertEqual((got["hang"].status, got["hang"].attempts), ("failed", 2))
        self.assertIsInstance(got["hang"].error, TimeoutError)
        self.assertEqual(len(cleaned), 2)

    async def test_skips_only_descendants(self):
        ran = []
        got = await self.run_jobs({
            "bad": Job(fails(9)),
            "child": Job(returns(1, log=ran, name="child"), ["bad", "good"]),
            "grandchild": Job(returns(1, log=ran, name="grandchild"), ["child"]),
            "good": Job(returns(1, 0.02, ran, "good")),
            "fine": Job(returns(1, log=ran, name="fine"), ["good"]),
        })
        self.assertEqual({name: r.status for name, r in got.items()}, {
            "bad": "failed", "child": "skipped", "grandchild": "skipped", "good": "done", "fine": "done",
        })
        self.assertEqual(ran, ["good", "fine"])
        self.assertEqual(got["child"].attempts, 0)

    async def test_cancellation_waits_for_cleanup(self):
        cleaned = []

        async def slow(inputs):
            try:
                await asyncio.sleep(10)
            finally:
                await asyncio.sleep(0.05)
                cleaned.append(1)

        task = asyncio.create_task(run_jobs({n: Job(slow) for n in "abc"}, limit=2))
        await asyncio.sleep(0.05)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(len(cleaned), 2)
        self.assertEqual(len(asyncio.all_tasks()), 1, "tasks left behind")
