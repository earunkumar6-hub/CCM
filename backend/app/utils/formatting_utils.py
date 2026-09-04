import re
from datetime import date, datetime
from typing import Any

FIELD_TOKEN_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")
FILENAME_TOKEN_RE = re.compile(r"\{([A-Za-z0-9_]+)\}")
INVALID_FILENAME_CHARS_RE = re.compile(r'[\\/:*?"<>|]+')
WHITESPACE_RE = re.compile(r"\s+")
# Recognized *input* shapes for a date value coming from the data file.
DATE_INPUT_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S", "%Y/%m/%d")


def coerce_value(value: Any, data_type: str) -> Any:
    if value is None or value == "":
        return None
    try:
        if data_type == "integer":
            return int(float(str(value).replace(",", "")))
        if data_type == "decimal":
            return float(str(value).replace(",", "").replace("$", ""))
        if data_type == "boolean":
            return str(value).strip().lower() in {"true", "yes", "y", "1"}
        if data_type == "date":
            for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S"):
                try:
                    return datetime.strptime(str(value), fmt).date().isoformat()
                except ValueError:
                    continue
            return str(value)
        return str(value)
    except (ValueError, TypeError):
        raise ValueError(f"Cannot coerce value '{value}' to type '{data_type}'")


def evaluate_formula(formula: str, data: dict[str, Any]) -> Any:
    """Safely evaluate a calculation formula like '${AMOUNT} * ${QUANTITY} / 12'
    by substituting known fields and evaluating with a restricted arithmetic-only eval."""
    def substitute(match: re.Match) -> str:
        field = match.group(1)
        value = data.get(field, 0)
        try:
            return str(float(value))
        except (ValueError, TypeError):
            return "0"

    expr = FIELD_TOKEN_RE.sub(substitute, formula)
    if not re.fullmatch(r"[0-9+\-*/(). ]+", expr):
        raise ValueError(f"Unsafe or invalid formula expression: {formula}")
    return eval(expr, {"__builtins__": {}}, {})


def format_currency(value: Any) -> str:
    try:
        return f"${float(value):,.2f}"
    except (ValueError, TypeError):
        return str(value)


def format_date_value(value: Any, date_format: str | None) -> str | None:
    """Reformat a date-shaped value per the composition config's configured output
    format (a strftime pattern, e.g. "%m/%d/%Y"). Returns None (not the original
    string) when the value doesn't parse as any recognized input date shape, so the
    caller can fall back to just printing it unchanged rather than showing a
    mangled result."""
    if value is None or date_format is None or str(value).strip() == "":
        return None
    text = str(value).strip()
    for fmt in DATE_INPUT_FORMATS:
        try:
            parsed = datetime.strptime(text, fmt)
        except ValueError:
            continue
        try:
            return parsed.strftime(date_format)
        except ValueError:
            return None
    return None


DATE_RANGE_RE = re.compile(r"^(.+?)\s*(-|to|–|—)\s*(.+)$", re.IGNORECASE)


def format_date_range_value(value: Any, date_format: str | None) -> str | None:
    """Reformat a "date - date" style range value (e.g. a statement period) per the
    configured date format, reformatting each side independently. Only applies when
    BOTH halves actually parse as a recognized date - fields like this are typically
    schema-inferred as plain "string" (the combined value isn't a single date shape),
    so they never reach format_date_value's own per-field check at all; this is a
    separate, self-validating path callers try alongside it. Returns None (not the
    original string) if it doesn't look like a two-date range, so the caller can fall
    back to whatever it would otherwise do."""
    if value is None or date_format is None or str(value).strip() == "":
        return None
    match = DATE_RANGE_RE.match(str(value).strip())
    if not match:
        return None
    start_raw, separator, end_raw = match.groups()
    start_formatted = format_date_value(start_raw, date_format)
    end_formatted = format_date_value(end_raw, date_format)
    if start_formatted is None or end_formatted is None:
        return None
    display_separator = "-" if separator in ("-", "–", "—") else separator
    return f"{start_formatted} {display_separator} {end_formatted}"


def format_currency_value(
    value: Any, decimal_places: int = 2, thousands_separator: str = ",", currency_symbol: str = ""
) -> str:
    """Reformat a numeric value with a configurable decimal-place count,
    thousands-grouping character, and currency indicator (e.g. "$"). Non-numeric
    values pass through unchanged. The symbol is placed after any minus sign
    (-$214.50), not before it, to match how currency is normally written."""
    try:
        num = float(str(value).replace(",", "").replace("$", ""))
    except (ValueError, TypeError):
        return str(value)
    decimal_places = max(0, min(int(decimal_places), 6))
    sign = "-" if num < 0 else ""
    formatted = f"{abs(num):,.{decimal_places}f}"
    if thousands_separator != ",":
        formatted = formatted.replace(",", thousands_separator)
    return f"{sign}{currency_symbol}{formatted}"


def build_filename(template_str: str | None, record: dict[str, Any], fallback: str) -> str:
    """Fill a "{customer_name}_{policy_number}"-style pattern from the record's own
    fields and sanitize the result into something safe to use as a filename.
    Falls back to `fallback` if no pattern is configured or the result comes out
    empty (e.g. every referenced field was missing)."""
    if not template_str:
        return fallback

    def substitute(match: re.Match) -> str:
        return str(record.get(match.group(1), "") or "")

    name = FILENAME_TOKEN_RE.sub(substitute, template_str)
    name = INVALID_FILENAME_CHARS_RE.sub("_", name)
    name = WHITESPACE_RE.sub("_", name).strip("._")
    return name[:100] if name else fallback
