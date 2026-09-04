from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.database import BusinessRule, Dataset, FieldMapping, Template
from app.schemas.business_rules import BusinessRuleCreate, BusinessRuleOut, BusinessRuleSuggestRequest
from app.services.business_rules_service import gpt4_suggest_rules

router = APIRouter()


@router.post("/suggest")
def suggest_rules(request: BusinessRuleSuggestRequest, db: Session = Depends(get_db)):
    template = db.get(Template, request.templateId)
    if not template:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Template not found"})
    dataset = db.get(Dataset, template.dataset_id) if template.dataset_id else None
    if not dataset:
        raise HTTPException(status_code=400, detail={"code": "NO_DATASET", "message": "Template has no linked dataset"})

    schema_fields = [
        {"fieldName": f["fieldName"], "dataType": f["dataType"], "nullable": f.get("nullable", False)}
        for f in dataset.schema_json.get("fields", [])
    ]

    existing_rules = db.query(BusinessRule).filter_by(template_id=template.id).all()
    existing_rule_names = [r.rule_name for r in existing_rules]
    covered_targets = {r.action_json.get("targetField") for r in existing_rules if r.action_json}

    cond_mappings = db.query(FieldMapping).filter_by(
        template_id=template.id, mapping_source="auto_conditional_block"
    ).all()
    unmapped_conditional_blocks = sorted({
        m.data_field_name for m in cond_mappings
        if m.data_field_name and m.data_field_name not in covered_targets
    })

    try:
        suggestions, dropped_count = gpt4_suggest_rules(
            schema_fields, dataset.sample_records or [], unmapped_conditional_blocks, existing_rule_names,
            request.documentType, request.industry, request.communicationPurpose,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail={"code": "AI_UNAVAILABLE", "message": str(exc)})

    return {
        "suggestedRules": suggestions,
        "unmappedConditionalBlocks": unmapped_conditional_blocks,
        "droppedCount": dropped_count,
    }


@router.post("/create", response_model=BusinessRuleOut)
def create_rule(request: BusinessRuleCreate, db: Session = Depends(get_db)):
    rule = BusinessRule(
        template_id=request.templateId,
        rule_name=request.ruleName,
        rule_type=request.ruleType,
        condition_json=request.condition.model_dump(),
        action_json=request.action.model_dump(),
        priority=request.priority,
        is_active=request.isActive,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return BusinessRuleOut(
        ruleId=rule.id,
        templateId=rule.template_id,
        ruleName=rule.rule_name,
        ruleType=rule.rule_type,
        condition=rule.condition_json,
        action=rule.action_json,
        priority=rule.priority,
        isActive=rule.is_active,
    )


@router.get("/{template_id}")
def list_rules(template_id: str, db: Session = Depends(get_db)):
    rules = db.query(BusinessRule).filter_by(template_id=template_id).order_by(BusinessRule.priority).all()
    return [
        {
            "ruleId": r.id, "templateId": r.template_id, "ruleName": r.rule_name,
            "ruleType": r.rule_type, "condition": r.condition_json, "action": r.action_json,
            "priority": r.priority, "isActive": r.is_active,
        }
        for r in rules
    ]


@router.delete("/{rule_id}")
def delete_rule(rule_id: str, db: Session = Depends(get_db)):
    rule = db.get(BusinessRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Rule not found"})
    db.delete(rule)
    db.commit()
    return {"success": True}
