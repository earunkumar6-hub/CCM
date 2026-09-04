import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?)?$|^\d{2}/\d{2}/\d{4}$")
INT_RE = re.compile(r"^-?\d+$")
DECIMAL_RE = re.compile(r"^-?\d+\.\d+$|^-?\$?\d{1,3}(,\d{3})*(\.\d+)?$")
BOOL_VALUES = {"true", "false", "yes", "no", "y", "n"}


def parse_file(raw_bytes: bytes, file_type: str, delimiter: str | None, has_header: bool) -> list[dict[str, Any]]:
    if file_type == "json":
        data = json.loads(raw_bytes.decode("utf-8-sig"))
        if isinstance(data, dict):
            for key in ("records", "data", "rows", "items"):
                if key in data and isinstance(data[key], list):
                    return data[key]
            return [data]
        return data

    if file_type == "xml":
        root = ET.fromstring(raw_bytes.decode("utf-8-sig"))
        records = []
        children = list(root)
        rows = children if children else [root]
        for row in rows:
            record = {}
            for child in row:
                record[child.tag] = child.text
            if record:
                records.append(record)
        return records

    # csv or delimited
    text = raw_bytes.decode("utf-8-sig")
    sep = delimiter or ("\t" if file_type == "delimited" and "\t" in text.splitlines()[0] else ",")
    reader = csv.reader(io.StringIO(text), delimiter=sep)
    rows = list(reader)
    if not rows:
        return []
    if has_header:
        header = rows[0]
        data_rows = rows[1:]
    else:
        header = [f"column_{i+1}" for i in range(len(rows[0]))]
        data_rows = rows
    records = [dict(zip(header, row)) for row in data_rows]
    return records


def infer_data_type(values: list[Any]) -> str:
    non_null = [v for v in values if v is not None and str(v).strip() != ""]
    if not non_null:
        return "string"
    sample = non_null[:50]

    if all(isinstance(v, bool) for v in sample):
        return "boolean"
    if all(str(v).strip().lower() in BOOL_VALUES for v in sample):
        return "boolean"
    if all(INT_RE.match(str(v).strip()) for v in sample):
        return "integer"
    if all(DECIMAL_RE.match(str(v).strip().replace(",", "")) for v in sample):
        return "decimal"
    if all(DATE_RE.match(str(v).strip()) for v in sample):
        return "date"
    if all(isinstance(v, list) for v in sample):
        return "array"
    return "string"


def infer_category(field_name: str, values: list[Any]) -> str:
    name = field_name.lower()
    if any(k in name for k in ["id", "number", "num", "ref", "code"]):
        return "identifier"
    if any(k in name for k in ["amount", "amt", "balance", "bal", "total", "price", "fee", "cost"]):
        return "amount"
    if any(k in name for k in ["date", "dt", "time"]):
        return "date"
    if any(k in name for k in ["name", "nm"]):
        return "name"
    if any(k in name for k in ["address", "addr", "city", "state", "zip", "postal"]):
        return "address"
    if any(k in name for k in ["ref", "reference"]):
        return "reference"
    return "custom"


def build_schema(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {"fields": [], "repeatingRowPatterns": []}

    all_keys: list[str] = []
    for r in records:
        for k in r.keys():
            if k not in all_keys:
                all_keys.append(k)

    fields = []
    for key in all_keys:
        values = [r.get(key) for r in records]
        non_null_count = sum(1 for v in values if v is not None and str(v).strip() != "")
        data_type = infer_data_type(values)
        sample_value = next((v for v in values if v is not None and str(v).strip() != ""), None)
        fields.append({
            "fieldName": key,
            "dataType": data_type,
            "sampleValue": sample_value,
            "nullable": non_null_count < len(values),
            "frequency": non_null_count,
            "inferredCategory": infer_category(key, values),
        })

    repeating_patterns = detect_repeating_patterns(all_keys)
    return {"fields": fields, "repeatingRowPatterns": repeating_patterns}


def detect_repeating_patterns(field_names: list[str]) -> list[dict[str, Any]]:
    """Heuristic: group fields sharing a common numeric-suffixed or prefixed pattern
    (e.g. txn_1_date, txn_1_amount, txn_2_date...) into a repeating transaction group."""
    groups: dict[str, list[str]] = {}
    for name in field_names:
        m = re.match(r"^(.*?)[_\-]?(\d+)[_\-]?(.*)$", name)
        if m and m.group(1):
            base = m.group(1).rstrip("_-").lower()
            groups.setdefault(base, []).append(name)

    patterns = []
    for base, fields in groups.items():
        if len(fields) >= 2:
            # The subtotal lives OUTSIDE the numbered group (e.g. "txn_subtotal" has no
            # digit, so it never matched into `fields` above) - look for a companion field
            # that shares the group's prefix and is explicitly named total/subtotal, rather
            # than matching "amount"/"amt" which would just re-select the per-row fields
            # already in `fields`.
            subtotal_fields = [
                f for f in field_names
                if f not in fields
                and f.lower().startswith(base)
                and any(k in f.lower() for k in ["total", "subtotal"])
            ]
            patterns.append({
                "patternId": f"pattern_{base}",
                "groupingField": base,
                "transactionFields": fields,
                "subtotalFields": subtotal_fields,
            })
    return patterns
