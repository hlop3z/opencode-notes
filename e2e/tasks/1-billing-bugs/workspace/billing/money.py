def split(total, weights):
    """Split total cents in proportion to weights. See README.md."""
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("weights must be non-negative and not all zero")
    whole = sum(weights)
    return [round(total * w / whole) for w in weights]
