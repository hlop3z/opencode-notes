def period_days(start, end):
    return (end - start).days


def days_used(start, change):
    return (change - start).days


def share(price, days, total):
    """price * days / total, rounded half up."""
    return (2 * price * days + total) // (2 * total)


def change_plan(old_price, new_price, start, end, change):
    """Total cents for a period in which the plan changes on `change`."""
    if not start <= change <= end:
        raise ValueError("change must fall within the period")
    total = period_days(start, end)
    new_days = total - days_used(start, change)
    return old_price - share(old_price, new_days, total) + share(new_price, new_days, total)
