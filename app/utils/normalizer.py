def normalize_lookup(value: str | None) -> str:
    if value is None:
        return ""
    return " ".join(value.strip().lower().split())


def clean_display_name(value: str | None) -> str:
    if value is None:
        return ""
    return " ".join(value.strip().split())


def empty_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None

