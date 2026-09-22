from datetime import datetime, timezone


NAIVE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%d-%m-%Y %H:%M:%S",
    "%m/%d/%Y %H:%M:%S",
)


def parse_timestamp(value) -> tuple[datetime | None, list[str]]:
    warnings = []
    if value is None or str(value).strip() == "":
        return None, ["No timestamp was available."]
    text = str(value).strip()
    if text.replace(".", "", 1).isdigit():
        try:
            number = float(text)
            if number > 10_000_000_000:
                number /= 1000
            return datetime.fromtimestamp(number, tz=timezone.utc), warnings
        except (OverflowError, OSError, ValueError):
            return None, [f"Unix timestamp '{text}' is invalid."]
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo:
            return parsed.astimezone(timezone.utc), warnings
        warnings.append(f"Timestamp '{text}' has no timezone; preserved without one.")
        return parsed, warnings
    except ValueError:
        pass
    for index, fmt in enumerate(NAIVE_FORMATS):
        try:
            parsed = datetime.strptime(text, fmt)
            if index >= 2:
                first, second = [int(part) for part in text.split()[0].replace("/", "-").split("-")[:2]]
                if first <= 12 and second <= 12:
                    return None, [f"Timestamp '{text}' is ambiguous and was not normalized."]
            warnings.append(f"Timestamp '{text}' has no timezone; preserved without one.")
            return parsed, warnings
        except ValueError:
            continue
    return None, [f"Timestamp '{text}' could not be parsed."]
