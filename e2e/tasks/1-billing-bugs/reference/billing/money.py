def split(total, weights):
    """Split total cents in proportion to weights. See README.md."""
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("weights must be non-negative and not all zero")
    sign = -1 if total < 0 else 1
    whole = sum(weights)
    shares = [divmod(abs(total) * w, whole) for w in weights]
    parts = [cents for cents, _ in shares]
    by_remainder = sorted(range(len(parts)), key=lambda i: -shares[i][1])
    for i in by_remainder[: abs(total) - sum(parts)]:
        parts[i] += 1
    return [sign * part for part in parts]
