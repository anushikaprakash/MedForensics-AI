"""Run-level timing and repeated-experiment descriptive statistics."""

from statistics import mean, median, pstdev


def duration_statistics(values):
    numbers = [float(value) for value in values if value is not None]
    if not numbers:
        return None
    return {
        "count": len(numbers),
        "mean": mean(numbers),
        "median": median(numbers),
        "minimum": min(numbers),
        "maximum": max(numbers),
        "standard_deviation": pstdev(numbers) if len(numbers) > 1 else None,
        "raw_values": numbers,
    }


def time_reduction(manual_ms, automated_ms):
    if manual_ms is None or automated_ms is None or manual_ms <= 0:
        return None
    return (manual_ms - automated_ms) / manual_ms

