import random
import unittest
from datetime import date
from fractions import Fraction

from billing.invoice import Invoice, nightly_run
from billing.money import split
from billing.proration import change_plan


class Split(unittest.TestCase):
    def test_adds_up(self):
        rng = random.Random(1)
        for _ in range(2000):
            total = rng.randint(-10**6, 10**6)
            weights = [rng.randint(0, 50) for _ in range(rng.randint(1, 9))] + [1]
            parts = split(total, weights)
            self.assertEqual(sum(parts), total)
            for part, w in zip(parts, weights):
                self.assertLess(abs(part - Fraction(total * w, sum(weights))), 1)

    def test_ties_go_first(self):
        self.assertEqual(split(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(split(5, [1, 1]), [3, 2])

    def test_largest_remainder(self):
        self.assertEqual(split(10, [1, 5, 1]), [2, 7, 1])
        self.assertEqual(split(100, [1, 2, 4]), [14, 29, 57])

    def test_refund_mirrors(self):
        self.assertEqual(split(-100, [1, 1, 1]), [-34, -33, -33])
        self.assertEqual(split(-100, [1, 2, 4]), [-14, -29, -57])

    def test_huge_amounts_are_exact(self):
        self.assertEqual(split(10**18 + 1, [1, 1]), [5 * 10**17 + 1, 5 * 10**17])


class Invoices(unittest.TestCase):
    def test_default_lines(self):
        Invoice("a").add("x", 1)
        self.assertEqual(list(Invoice("b").lines), [])

    def test_nightly(self):
        got = nightly_run([("a", "x", 1), ("b", "y", 2), ("a", "z", 3)], [("fee", 5)])
        self.assertEqual(got["a"].lines, [("fee", 5), ("x", 1), ("z", 3)])
        self.assertEqual(got["b"].lines, [("fee", 5), ("y", 2)])


class Proration(unittest.TestCase):
    feb = (date(2025, 2, 1), date(2025, 3, 1))

    def test_february(self):
        self.assertEqual(change_plan(2800, 5600, *self.feb, date(2025, 2, 15)), 4200)

    def test_leap_year(self):
        got = change_plan(2900, 5800, date(2024, 2, 1), date(2024, 3, 1), date(2024, 2, 11))
        self.assertEqual(got, 4800)

    def test_edges(self):
        self.assertEqual(change_plan(1000, 2000, *self.feb, date(2025, 2, 1)), 2000)
        self.assertEqual(change_plan(1000, 2000, *self.feb, date(2025, 3, 1)), 1000)

    def test_same_price_costs_that_price(self):
        for price in range(990, 1020):
            for day in range(1, 29):
                self.assertEqual(change_plan(price, price, *self.feb, date(2025, 2, day)), price)

    def test_half_up(self):
        start, mid, end = date(2025, 1, 1), date(2025, 1, 2), date(2025, 1, 3)
        self.assertEqual(change_plan(0, 1, start, end, mid), 1)
        self.assertEqual(change_plan(0, 5, start, end, mid), 3)
