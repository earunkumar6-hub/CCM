import json
import logging
import time
from typing import Any

from openai import OpenAI, APIError, APITimeoutError

from app.config import settings
from app.utils.formatting_utils import evaluate_formula
from app.utils.gpt4_prompts import BUSINESS_RULE_SUGGEST_SYSTEM_PROMPT, build_business_rule_suggest_user_prompt
from app.utils.pii_guardrail import mask_records

logger = logging.getLogger("ccm.business_rules")

MAX_RETRIES = 3
MAX_SAMPLE_RECORDS_FOR_AI = 5


def _get_client() -> OpenAI | None:
    if not settings.openai_api_key:
        return None
    return OpenAI(api_key=settings.openai_api_key)


def _is_usable_suggestion(rule: dict) -> bool:
    """Server-side backstop for prompt drift: reject anything a non-expert reviewer
    could mistake for ready-to-use but that would actually render blank or ambiguous
    text (e.g. several value-states collapsed into one OR-rule with no real message)."""
    if not rule.get("ruleName") or not isinstance(rule.get("action"), dict):
        return False
    action = rule["action"]
    if not action.get("targetField"):
        return False

    if action.get("actionType") == "calculate" and not action.get("calculationFormula"):
        return False

    if rule.get("ruleType") == "conditional_text" or action.get("actionType") == "set_text":
        value = action.get("actionValue")
        if not isinstance(value, str) or not value.strip():
            return False
        condition = rule.get("condition") or {}
        clauses = condition.get("clauses") or []
        if condition.get("operator") == "OR" or len(clauses) != 1:
            return False

    return True


def gpt4_suggest_rules(
    schema_fields: list[dict],
    sample_records: list[dict],
    unmapped_conditional_blocks: list[str],
    existing_rule_names: list[str],
    document_type: str,
    industry: str,
    communication_purpose: str | None,
) -> tuple[list[dict], int]:
    """Ask GPT-4o to propose business rules from the dataset schema and a few sample
    records. Returns (usable suggestions, count dropped as incomplete/ambiguous) -
    nothing is saved here. Sample records are masked via pii_guardrail before they
    ever reach the prompt."""
    client = _get_client()
    if client is None:
        raise RuntimeError("OPENAI_API_KEY not configured")

    masked_records = mask_records(sample_records[:MAX_SAMPLE_RECORDS_FOR_AI])

    user_prompt = build_business_rule_suggest_user_prompt(
        document_type, industry, communication_purpose,
        schema_fields, masked_records, unmapped_conditional_blocks, existing_rule_names,
    )

    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                temperature=0.1,
                top_p=0.9,
                max_tokens=2500,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": BUSINESS_RULE_SUGGEST_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
            content = response.choices[0].message.content
            parsed = json.loads(content)
            all_rules = parsed.get("suggested_rules", [])
            usable = [r for r in all_rules if _is_usable_suggestion(r)]
            dropped = len(all_rules) - len(usable)
            if dropped:
                logger.warning("Dropped %s incomplete/ambiguous rule suggestion(s)", dropped)
            return usable, dropped
        except (APIError, APITimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            logger.warning("GPT-4 business-rule suggestion attempt %s failed: %s", attempt + 1, exc)
            time.sleep(2 ** attempt)

    raise RuntimeError(f"GPT-4 business-rule suggestion failed after {MAX_RETRIES} attempts: {last_error}")

OPERATORS = {
    "equals": lambda a, b: a == b,
    "not_equals": lambda a, b: a != b,
    "greater_than": lambda a, b: _to_num(a) > _to_num(b),
    "less_than": lambda a, b: _to_num(a) < _to_num(b),
    "contains": lambda a, b: str(b) in str(a),
    "starts_with": lambda a, b: str(a).startswith(str(b)),
    "in_list": lambda a, b: a in (b if isinstance(b, list) else [b]),
    "is_empty": lambda a, b: a is None or str(a).strip() == "",
}


def _to_num(v: Any) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def evaluate_condition(data: dict[str, Any], condition: dict[str, Any]) -> bool:
    clauses = condition.get("clauses", [])
    if not clauses:
        return True
    operator = condition.get("operator", "AND")
    results = []
    for clause in clauses:
        field_value = data.get(clause["field"])
        op_fn = OPERATORS.get(clause["operator"])
        if op_fn is None:
            results.append(False)
            continue
        try:
            results.append(bool(op_fn(field_value, clause.get("value"))))
        except (TypeError, ValueError):
            results.append(False)
    return all(results) if operator == "AND" else any(results)


def apply_business_rules(data: dict[str, Any], rules: list[dict[str, Any]]) -> dict[str, Any]:
    result = dict(data)
    hidden_fields: set[str] = set()
    active_rules = sorted([r for r in rules if r.get("isActive", True)], key=lambda r: r.get("priority", 0))

    for rule in active_rules:
        condition = rule.get("condition", {})
        if not evaluate_condition(result, condition):
            continue
        action = rule.get("action", {})
        action_type = action.get("actionType")
        target = action.get("targetField")

        if action_type == "hide_field":
            hidden_fields.add(target)
        elif action_type == "show_field":
            hidden_fields.discard(target)
        elif action_type == "calculate" and action.get("calculationFormula"):
            try:
                result[target] = evaluate_formula(action["calculationFormula"], result)
            except ValueError:
                pass
        elif action_type == "set_text":
            result[target] = action.get("actionValue")
        elif action_type in ("apply_format", "apply_style"):
            result.setdefault("_formatting", {})[target] = action.get("actionValue")

    for field in hidden_fields:
        result.pop(field, None)

    return result
