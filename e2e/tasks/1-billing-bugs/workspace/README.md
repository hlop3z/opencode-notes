# billing

All amounts are integers, in cents.

- **Splitting** (`money.split`): the parts always add up to the total. Each part
  starts as its exact share rounded toward zero; leftover cents go one at a time
  to the parts with the largest fractional remainder, ties to the earliest part.
  Refunds (negative totals) split exactly like the positive amount, negated.
- **Periods** (`proration`): the start date is included, the end date is not.
  A change on day D means the old plan covers start..D-1 and the new plan covers
  D..end-1. The new plan's share is its exact share rounded half up. The old
  plan's share is its full price minus the share for the days it did not cover,
  with that share also rounded half up.
- **Invoices** (`invoice`): each invoice holds only its own lines.
