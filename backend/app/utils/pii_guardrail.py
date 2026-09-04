"""Masks primary customer identity fields before any record data is sent to an AI model.

Classification is keyword/token driven rather than a fixed per-domain field list, so it
transfers across domains without a config entry per domain - e.g. it catches
`customer_name` (banking), `named_insured` (insurance), `subscriber_name` (telecom), and
`citizen_name` (government) with the same rule.
"""

import re
from typing import Any

MASK_TAGS = {
    "name": "[REDACTED_NAME]",
    "identifier": "[REDACTED_ID]",
    "address": "[REDACTED_ADDRESS]",
    "phone": "[REDACTED_PHONE]",
    "email": "[REDACTED_EMAIL]",
    "dob": "[REDACTED_DOB]",
}

_IDENTIFIER_CONTEXT = (
    "policy", "account", "customer", "cust", "subscriber",
    "national", "member", "client", "citizen", "insured", "card",
)


def _normalize(field_name: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", field_name)
    text = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_").lower()
    return text


def classify_field(field_name: str) -> str | None:
    """Return the identity category for a field name, or None if it isn't one.

    Categories: "name", "identifier" (policy/account/customer/subscriber/card
    IDs), "address", "phone", "email", "dob".
    """
    normalized = _normalize(field_name)
    if not normalized:
        return None
    tokens = set(normalized.split("_"))

    if "address" in normalized or "addr" in tokens:
        return "address"
    if tokens & {"city", "state", "zip", "postal", "pincode"}:
        return "address"
    if any(k in normalized for k in ("mobile", "phone", "cell", "telephone")):
        return "phone"
    if "contact" in normalized and (tokens & {"no", "num", "number"}):
        return "phone"
    if "email" in normalized:
        return "email"
    if "dob" in tokens or "birth" in normalized:
        return "dob"
    if "name" in normalized:
        return "name"
    if "id" in tokens:
        return "identifier"
    if (tokens & {"no", "number", "num"}) and any(c in normalized for c in _IDENTIFIER_CONTEXT):
        return "identifier"
    if any(k in normalized for k in ("ssn", "aadhaar", "aadhar", "passport", "cvv", "cvc")):
        return "identifier"
    return None


def mask_sample_value(field_name: str, value: Any) -> Any:
    """Mask a single field's value if the field is a primary identity field.

    Empty/None values pass through unchanged (nothing to leak, and callers may
    still want to know the field is typically blank).
    """
    if value is None or value == "":
        return value
    category = classify_field(field_name)
    return MASK_TAGS[category] if category else value


def mask_record(record: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a data record with identity fields masked.

    Recurses into nested dicts/lists (e.g. a `transactions` repeating group) so
    identity fields buried in a sub-record are masked too.
    """
    masked: dict[str, Any] = {}
    for key, value in record.items():
        if isinstance(value, dict):
            masked[key] = mask_record(value)
        elif isinstance(value, list):
            masked[key] = [mask_record(v) if isinstance(v, dict) else v for v in value]
        else:
            masked[key] = mask_sample_value(key, value)
    return masked


def mask_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [mask_record(r) for r in records]
