from typing import Any

from app.utils.pdf_utils import (
    append_repeating_rows, apply_collapsible_stacks as _apply_collapsible_stacks,
    count_pages as _count_pages, inject_pagination as _inject_pagination, render_document,
)


def render(
    template_pdf_bytes: bytes,
    placeholder_values: dict[str, str],
    skip_keys: set[str] | None = None,
) -> bytes:
    return render_document(template_pdf_bytes, placeholder_values, skip_keys=skip_keys)


def render_repeating_rows(
    pdf_bytes: bytes,
    placeholders: list[dict[str, Any]],
    record: dict[str, Any],
    row_height: float = 14.0,
    date_format: str | None = None,
    currency_decimal_places: int = 2,
    currency_thousands_separator: str = ",",
    currency_symbol: str = "",
    trailing_blocks: list[dict[str, Any]] | None = None,
    placeholder_values: dict[str, str] | None = None,
) -> bytes:
    return append_repeating_rows(
        pdf_bytes, placeholders, record, row_height=row_height,
        date_format=date_format,
        currency_decimal_places=currency_decimal_places,
        currency_thousands_separator=currency_thousands_separator,
        currency_symbol=currency_symbol,
        trailing_blocks=trailing_blocks,
        placeholder_values=placeholder_values,
    )


def apply_collapsible_stacks(
    pdf_bytes: bytes,
    placeholders: list[dict[str, Any]],
    stacks: list[dict[str, Any]],
    placeholder_values: dict[str, str],
) -> bytes:
    return _apply_collapsible_stacks(pdf_bytes, placeholders, stacks, placeholder_values)


def inject_pagination(pdf_bytes: bytes, placeholders: list[dict[str, Any]]) -> bytes:
    return _inject_pagination(pdf_bytes, placeholders)


def count_pages(pdf_bytes: bytes) -> int:
    return _count_pages(pdf_bytes)
