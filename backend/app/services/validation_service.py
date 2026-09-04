import csv
import io
import json
import re
from typing import Any

from app.services.business_rules_service import evaluate_condition
from app.utils.formatting_utils import coerce_value

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
REQUIRED_FIELD_MISSING_ERROR = "Required field is missing"


def validate_records(
    records: list[dict[str, Any]],
    schema_fields: list[dict[str, Any]],
    rules: list[dict[str, Any]],
) -> dict[str, Any]:
    errors = []
    warnings = []
    violations = []

    field_by_name = {f["fieldName"]: f for f in schema_fields}

    for idx, record in enumerate(records):
        for field_name, field_def in field_by_name.items():
            value = record.get(field_name)
            required = not field_def.get("nullable", True)

            if (value is None or str(value).strip() == ""):
                if required:
                    errors.append({"recordIndex": idx, "field": field_name, "error": REQUIRED_FIELD_MISSING_ERROR, "value": value})
                continue

            data_type = field_def.get("dataType", "string")
            try:
                coerce_value(value, data_type)
            except ValueError:
                errors.append({
                    "recordIndex": idx, "field": field_name,
                    "error": f"Value does not match expected type '{data_type}'", "value": value,
                })

            if field_def.get("inferredCategory") == "amount":
                try:
                    if float(str(value).replace(",", "").replace("$", "")) < 0:
                        warnings.append({"recordIndex": idx, "field": field_name, "warning": "Negative amount value"})
                except (TypeError, ValueError):
                    pass

        for rule in rules:
            if rule.get("ruleType") != "validation" or not rule.get("isActive", True):
                continue
            condition = rule.get("condition", {})
            if evaluate_condition(record, condition):
                violations.append({
                    "recordIndex": idx,
                    "ruleId": rule.get("ruleId", ""),
                    "ruleName": rule.get("ruleName", ""),
                    "violationType": "validation_rule_triggered",
                })

    if errors:
        result = "errors"
    elif warnings or violations:
        result = "warnings"
    else:
        result = "success"

    # Records missing a mandatory field can't be composed - they're skipped rather
    # than blocking the whole batch. Other error types (type mismatches, etc.) are
    # still reported but don't exclude the record.
    missing_fields_by_index: dict[int, list[str]] = {}
    for e in errors:
        if e["error"] == REQUIRED_FIELD_MISSING_ERROR:
            missing_fields_by_index.setdefault(e["recordIndex"], []).append(e["field"])
    skipped_record_indices = sorted(missing_fields_by_index.keys())

    return {
        "validationResult": result,
        "recordsValidated": len(records),
        "errors": errors,
        "warnings": warnings,
        "businessRuleViolations": violations,
        "readyForComposition": len(errors) == 0,
        "skippedRecordIndices": skipped_record_indices,
        "missingFieldsByIndex": missing_fields_by_index,
    }


def build_failed_records_csv(records: list[dict[str, Any]], missing_fields_by_index: dict[int, list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=["record_index", "missing_fields", "record_data"])
    writer.writeheader()
    for idx in sorted(missing_fields_by_index.keys()):
        writer.writerow({
            "record_index": idx,
            "missing_fields": "; ".join(missing_fields_by_index[idx]),
            "record_data": json.dumps(records[idx], default=str),
        })
    return buffer.getvalue().encode("utf-8")
