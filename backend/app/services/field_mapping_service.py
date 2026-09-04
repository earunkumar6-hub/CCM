import difflib
import json
import logging
import time

from openai import OpenAI, APIError, APITimeoutError

from app.config import settings
from app.utils.gpt4_prompts import ABBREVIATION_EXPANSIONS, FIELD_MAPPING_SYSTEM_PROMPT, build_field_mapping_user_prompt

logger = logging.getLogger("ccm.field_mapping")

MAX_RETRIES = 3


def _get_client() -> OpenAI | None:
    if not settings.openai_api_key:
        return None
    return OpenAI(api_key=settings.openai_api_key)


def _expand_abbreviations(text: str) -> str:
    tokens = text.replace("-", "_").split("_")
    expanded = []
    for token in tokens:
        expanded.append(ABBREVIATION_EXPANSIONS.get(token, token))
    return " ".join(expanded).lower()


def _normalize(text: str) -> str:
    import re
    # split camelCase -> words, then lowercase and strip non-alnum
    text = re.sub(r"([a-z])([A-Z])", r"\1_\2", text)
    text = re.sub(r"[^A-Za-z0-9]+", "_", text)
    return _expand_abbreviations(text)


def fallback_match(placeholders: list[dict], schema_fields: list[dict]) -> dict:
    """String-similarity based fallback matcher used when GPT-4 is unavailable or fails."""
    field_mappings = []
    unmapped_placeholders = []
    matched_field_names = set()

    for ph in placeholders:
        ph_text = ph.get("text") or ph.get("placeholderText", "")
        norm_ph = _normalize(ph_text)
        scored = []
        for field in schema_fields:
            norm_field = _normalize(field["fieldName"])
            ratio = difflib.SequenceMatcher(None, norm_ph, norm_field).ratio()
            scored.append((field["fieldName"], ratio))
        scored.sort(key=lambda x: x[1], reverse=True)

        if scored and scored[0][1] >= 0.55:
            best_field, best_score = scored[0]
            alternatives = [
                {"fieldName": name, "confidence": round(score, 2)}
                for name, score in scored[1:4] if score >= 0.35
            ]
            field_mappings.append({
                "placeholder_id": ph.get("id") or ph.get("placeholderId"),
                "placeholder_text": ph_text,
                "matched_data_field": best_field,
                "confidence": round(best_score, 2),
                "confidence_reasoning": "Fallback string-similarity match (GPT-4 unavailable).",
                "alternative_matches": alternatives,
                "requires_manual_review": best_score < 0.75,
            })
            matched_field_names.add(best_field)
        else:
            unmapped_placeholders.append({
                "placeholder_id": ph.get("id") or ph.get("placeholderId"),
                "placeholder_text": ph_text,
                "suggestion": "No confident match found; map manually.",
            })

    unmapped_schema_fields = [f["fieldName"] for f in schema_fields if f["fieldName"] not in matched_field_names]
    overall_confidence = (
        sum(m["confidence"] for m in field_mappings) / len(field_mappings) if field_mappings else 0.0
    )

    return {
        "field_mappings": field_mappings,
        "unmapped_placeholders": unmapped_placeholders,
        "unmapped_schema_fields": unmapped_schema_fields,
        "summary": {
            "total_placeholders": len(placeholders),
            "successful_matches": len(field_mappings),
            "requires_review": sum(1 for m in field_mappings if m["requires_manual_review"]),
            "overall_confidence": round(overall_confidence, 2),
        },
    }


def gpt4_match(
    placeholders: list[dict],
    schema_fields: list[dict],
    document_type: str,
    industry: str,
    communication_purpose: str | None,
    template_file_name: str,
) -> dict:
    client = _get_client()
    if client is None:
        raise RuntimeError("OPENAI_API_KEY not configured")

    user_prompt = build_field_mapping_user_prompt(
        document_type, industry, communication_purpose, template_file_name, placeholders, schema_fields
    )

    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                temperature=0.3,
                top_p=0.9,
                max_tokens=2000,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": FIELD_MAPPING_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
            content = response.choices[0].message.content
            return json.loads(content)
        except (APIError, APITimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            logger.warning("GPT-4 field mapping attempt %s failed: %s", attempt + 1, exc)
            time.sleep(2 ** attempt)

    raise RuntimeError(f"GPT-4 field mapping failed after {MAX_RETRIES} attempts: {last_error}")


def match_fields(
    placeholders: list[dict],
    schema_fields: list[dict],
    document_type: str,
    industry: str,
    communication_purpose: str | None,
    template_file_name: str,
) -> tuple[dict, bool]:
    """Returns (raw_gpt_style_result, used_fallback)."""
    try:
        result = gpt4_match(
            placeholders, schema_fields, document_type, industry, communication_purpose, template_file_name
        )
        return result, False
    except Exception as exc:
        logger.warning("Falling back to similarity matching: %s", exc)
        return fallback_match(placeholders, schema_fields), True
