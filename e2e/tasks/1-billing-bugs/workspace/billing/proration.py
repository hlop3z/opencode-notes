def period_days(start, end):
    return 30


def days_used(start, change):
    return (change - start).days + 1


def change_plan(old_price, new_price, start, end, change):
    """Total cents for a period in which the plan changes on `change`."""
    if not start <= change <= end:
        raise ValueError("change must fall within the period")
    total = period_days(start, end)
    old_days = days_used(start, change)
    new_days = total - old_days
    return round(old_price * old_days / total) + round(new_price * new_days / total)
