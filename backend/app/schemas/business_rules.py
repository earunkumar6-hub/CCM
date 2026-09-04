from typing import Any, Literal, Optional

from pydantic import BaseModel


class ConditionClause(BaseModel):
    field: str
    operator: Literal[
        "equals", "not_equals", "greater_than", "less_than",
        "contains", "starts_with", "in_list", "is_empty"
    ]
    value: Any = None
    dataType: str = "string"


class RuleCondition(BaseModel):
    operator: Literal["AND", "OR"] = "AND"
    clauses: list[ConditionClause] = []


class RuleAction(BaseModel):
    actionType: Literal[
        "show_field", "hide_field", "apply_format", "calculate", "set_text", "apply_style"
    ]
    targetField: str
    actionValue: Any = None
    calculationFormula: Optional[str] = None


class BusinessRuleCreate(BaseModel):
    templateId: str
    ruleName: str
    ruleType: Literal[
        "conditional_display", "calculation", "formatting", "validation", "conditional_text"
    ]
    condition: RuleCondition
    action: RuleAction
    priority: int = 1
    isActive: bool = True


class BusinessRuleSuggestRequest(BaseModel):
    templateId: str
    documentType: str = ""
    industry: str = ""
    communicationPurpose: Optional[str] = None


class BusinessRuleOut(BaseModel):
    ruleId: str
    templateId: str
    ruleName: str
    ruleType: str
    condition: RuleCondition
    action: RuleAction
    priority: int
    isActive: bool
