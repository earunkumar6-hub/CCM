import csv
import io
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.database import ComposedDocument, CompositionJob, Template
from app.services import storage_service
from app.services.business_rules_service import apply_business_rules
from app.services.pdf_generation_service import (
    apply_collapsible_stacks, count_pages, inject_pagination, render, render_repeating_rows,
)
from app.utils.formatting_utils import (
    build_filename, coerce_value, format_currency_value, format_date_range_value, format_date_value,
)
from app.utils.pdf_utils import is_page_count_field, is_page_number_field

DEFAULT_FORMAT_OPTIONS: dict[str, Any] = {
    "dateFormat": None,
    "currencyDecimalPlaces": 2,
    "currencyThousandsSeparator": ",",
    "currencySymbol": "",
    "fieldTypes": {},
}


def _resolve_value(record: dict[str, Any], data_field_name: str) -> Any:
    """"collection.field" (repeating-row placeholders) pulls from the first item of
    record[collection] - the rest of the array is handled separately by
    render_repeating_rows, which inserts one extra row per remaining item."""
    if "." in data_field_name:
        collection, _, subfield = data_field_name.partition(".")
        items = record.get(collection)
        if isinstance(items, list) and items and isinstance(items[0], dict):
            return items[0].get(subfield)
        return None
    return record.get(data_field_name)


def _format_top_level_value(raw_value: Any, data_field_name: str, format_options: dict[str, Any]) -> str:
    if raw_value is None:
        return ""
    # "collection.field" values have no dataset-schema entry of their own (the
    # dataset only knows the array field, e.g. "transactions", as a whole) - the
    # subfield name itself is the only signal available for what kind of value it is.
    field_type = format_options["fieldTypes"].get(data_field_name) if "." not in data_field_name else None
    subfield_name = data_field_name.rsplit(".", 1)[-1].lower()

    is_date = field_type == "date" or (field_type is None and ("date" in subfield_name or subfield_name.endswith(("_dt", "_on"))))
    if is_date and format_options["dateFormat"]:
        formatted = format_date_value(raw_value, format_options["dateFormat"])
        if formatted is not None:
            return formatted

    is_currency = field_type == "decimal" or (
        field_type is None and any(k in subfield_name for k in ("amount", "amt", "price", "total", "balance", "fee"))
    )
    if is_currency:
        return format_currency_value(
            raw_value, format_options["currencyDecimalPlaces"], format_options["currencyThousandsSeparator"],
            format_options.get("currencySymbol", ""),
        )

    # A "date - date" range (e.g. statement_period: "02/01/2024 - 02/29/2024") isn't
    # a single date shape, so it's schema-inferred as a plain string and never hits
    # the is_date branch above - try it as a range on the way out instead of leaving
    # it unformatted regardless of the configured date format.
    if format_options["dateFormat"]:
        range_formatted = format_date_range_value(raw_value, format_options["dateFormat"])
        if range_formatted is not None:
            return range_formatted

    return str(raw_value)


def _build_placeholder_values(
    record: dict[str, Any],
    field_mappings: list[dict[str, Any]],
    placeholders: list[dict[str, Any]],
    format_options: dict[str, Any],
) -> dict[str, str]:
    placeholder_by_id = {p["placeholderId"]: p for p in placeholders}
    values: dict[str, str] = {}
    for mapping in field_mappings:
        placeholder = placeholder_by_id.get(mapping["placeholder_id"])
        if not placeholder or not mapping.get("data_field_name"):
            continue
        raw_value = _resolve_value(record, mapping["data_field_name"])
        values[placeholder["extractedFormat"]] = _format_top_level_value(raw_value, mapping["data_field_name"], format_options)
    return values


def compose_document(
    template_pdf_bytes: bytes,
    template: Template,
    record: dict[str, Any],
    field_mappings: list[dict[str, Any]],
    rules: list[dict[str, Any]],
    format_options: dict[str, Any] | None = None,
) -> bytes:
    format_options = {**DEFAULT_FORMAT_OPTIONS, **(format_options or {})}
    transformed = apply_business_rules(record, rules)
    placeholders = template.extracted_content.get("placeholders", [])
    placeholder_values = _build_placeholder_values(transformed, field_mappings, placeholders, format_options)

    # Collapsible-stack members (e.g. an address block) and pagination fields get
    # their position/value decided by dedicated passes below, not the generic
    # redact-and-insert-at-original-spot pass - skip_keys makes render() blank their
    # original template text without inserting anything there itself.
    stacks = template.extracted_content.get("collapsibleStacks", [])
    trailing_blocks = template.extracted_content.get("trailingBlocks", [])
    placeholder_by_id = {p["placeholderId"]: p for p in placeholders}
    skip_keys = {
        placeholder_by_id[pid]["extractedFormat"]
        for stack in stacks for pid in stack["placeholderIds"]
        if pid in placeholder_by_id
    }
    skip_keys |= {
        p["extractedFormat"] for p in placeholders
        if is_page_number_field(p["extractedFormat"]) or is_page_count_field(p["extractedFormat"])
    }
    # Trailing blocks (e.g. a balance summary below the transaction table) are
    # repositioned by render_repeating_rows immediately after the table's real
    # last row, not left at the template's fixed coordinates - skip their normal
    # static-position insertion here so they aren't drawn twice.
    skip_keys |= {
        item["dataField"] for block in trailing_blocks for item in block["items"]
    }

    pdf_bytes = render(template_pdf_bytes, placeholder_values, skip_keys=skip_keys)
    pdf_bytes = apply_collapsible_stacks(pdf_bytes, placeholders, stacks, placeholder_values)

    row_height = max((template.font_size or 10) * 1.5, 12)
    pdf_bytes = render_repeating_rows(
        pdf_bytes, placeholders, transformed, row_height=row_height,
        date_format=format_options["dateFormat"],
        currency_decimal_places=format_options["currencyDecimalPlaces"],
        currency_thousands_separator=format_options["currencyThousandsSeparator"],
        currency_symbol=format_options.get("currencySymbol", ""),
        trailing_blocks=trailing_blocks,
        placeholder_values=placeholder_values,
    )

    # Pagination is injected last, once page breaks from the overflow above (if any)
    # have settled the document's real, final page count.
    return inject_pagination(pdf_bytes, placeholders)


def run_composition_job(
    db: Session,
    job: CompositionJob,
    template: Template,
    field_mappings: list[dict[str, Any]],
    rules: list[dict[str, Any]],
    records: list[dict[str, Any]],
    include_report_file: bool,
    output_filename_template: str | None = None,
    format_options: dict[str, Any] | None = None,
) -> None:
    job.status = "processing"
    job.started_at = datetime.now(timezone.utc)
    job.total_records = len(records)
    db.commit()

    start_time = time.time()
    template_bytes = storage_service.read_bytes(template.storage_path)
    report_rows = []
    error_summary = []

    for idx, record in enumerate(records):
        record_id = str(record.get("id") or record.get("record_id") or idx)
        try:
            pdf_bytes = compose_document(template_bytes, template, record, field_mappings, rules, format_options)

            base_name = build_filename(output_filename_template, record, fallback=record_id)
            file_name = f"{job.id[:8]}_{base_name}.pdf" if output_filename_template else f"{job.id}_{record_id}.pdf"
            path = storage_service.save_bytes("documents", file_name, pdf_bytes)

            doc = ComposedDocument(
                job_id=job.id,
                source_record_id=record_id,
                template_id=template.id,
                file_name=file_name,
                file_size_bytes=len(pdf_bytes),
                page_count=count_pages(pdf_bytes),
                document_metadata={"recordIndex": idx},
                storage_path=path,
                qa_status="not_reviewed",
            )
            db.add(doc)
            job.successful_documents += 1
            report_rows.append({"record_index": idx, "record_id": record_id, "status": "success", "file_name": file_name})
        except Exception as exc:  # noqa: BLE001 - record-level isolation is intentional
            job.failed_documents += 1
            error_summary.append({"recordIndex": idx, "error": str(exc)})
            report_rows.append({"record_index": idx, "record_id": record_id, "status": "failed", "error": str(exc)})

        job.processed_records = idx + 1
        if (idx + 1) % 10 == 0:
            db.commit()

    job.execution_time_ms = int((time.time() - start_time) * 1000)
    job.error_summary = error_summary
    job.completed_at = datetime.now(timezone.utc)
    job.status = "completed" if job.failed_documents == 0 else (
        "partial_success" if job.successful_documents > 0 else "failed"
    )

    if include_report_file and report_rows:
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=["record_index", "record_id", "status", "file_name", "error"])
        writer.writeheader()
        for row in report_rows:
            writer.writerow({**{k: "" for k in ["record_index", "record_id", "status", "file_name", "error"]}, **row})
        report_path = storage_service.save_bytes("reports", f"{job.id}_report.csv", buffer.getvalue().encode("utf-8"))
        job.report_file_path = report_path

    db.commit()
