from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.database import Dataset, FieldMapping, Template
from app.schemas.field_mapping import (
    FieldMappingConfirmRequest, FieldMappingRequest, FieldMappingResponse,
)
from app.services.field_mapping_service import match_fields
from app.utils.pii_guardrail import mask_sample_value

router = APIRouter()


@router.post("/auto-match", response_model=FieldMappingResponse)
def auto_match(request: FieldMappingRequest, db: Session = Depends(get_db)):
    dataset = db.get(Dataset, request.datasetId)
    template = db.get(Template, request.templateId)
    if not dataset or not template:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Dataset or template not found"})

    placeholders = template.extracted_content.get("placeholders", [])

    def _is_auto_resolved(p: dict) -> bool:
        return bool(p.get("isConditional") or p.get("isRepeating") or p.get("isPagination"))

    auto_resolved_placeholders = [p for p in placeholders if _is_auto_resolved(p)]
    regular_placeholders = [p for p in placeholders if not _is_auto_resolved(p)]

    ph_input = [
        {"id": p["placeholderId"], "text": p["placeholderText"], "section": p.get("section", "body")}
        for p in regular_placeholders
    ]
    schema_fields = [
        {
            "fieldName": f["fieldName"],
            "dataType": f["dataType"],
            "sampleValues": [mask_sample_value(f["fieldName"], f["sampleValue"])] if f.get("sampleValue") is not None else [],
            "fieldCategory": f.get("inferredCategory", "custom"),
        }
        for f in dataset.schema_json.get("fields", [])
    ]

    raw_result, used_fallback = match_fields(
        ph_input, schema_fields, request.documentType, request.industry,
        request.communicationPurpose, template.file_name,
    )

    mapping_results = []
    matched_field_names = set()
    for m in raw_result.get("field_mappings", []):
        matched_field = m.get("matched_data_field")
        confidence = float(m.get("confidence", 0.0))
        requires_review = bool(m.get("requires_manual_review", confidence < 0.7))
        mapping_results.append({
            "placeholderId": m.get("placeholder_id"),
            "placeholderText": m.get("placeholder_text", ""),
            "suggestedDataField": matched_field,
            "confidence": confidence,
            "matchingReason": m.get("confidence_reasoning", ""),
            "alternativeMatches": m.get("alternative_matches", []),
            "requiresManualReview": requires_review,
            "reviewReason": "Low confidence match" if requires_review else "",
        })
        if matched_field:
            matched_field_names.add(matched_field)

    for p in auto_resolved_placeholders:
        existing = db.query(FieldMapping).filter_by(
            template_id=template.id, placeholder_id=p["placeholderId"]
        ).first()
        if p.get("isConditional"):
            reason = (
                "Conditional block - resolved by exact-name match against a business "
                "rule's target field, not a dataset mapping."
            )
        elif p.get("isRepeating"):
            reason = (
                "Repeating row placeholder - one value per item in the record's array "
                "field, resolved during composition rather than a single dataset mapping."
            )
        else:
            reason = (
                "Pagination placeholder - computed from the composed document's actual "
                "page count at render time, not sourced from the dataset."
            )
        mapping_results.append({
            "placeholderId": p["placeholderId"],
            "placeholderText": p["placeholderText"],
            "suggestedDataField": existing.data_field_name if existing else p["extractedFormat"],
            "confidence": 1.0,
            "matchingReason": reason,
            "alternativeMatches": [],
            "requiresManualReview": False,
            "reviewReason": "",
            "isConditional": p.get("isConditional", False),
            "isRepeating": p.get("isRepeating", False),
            "isPagination": p.get("isPagination", False),
        })

    unmapped_placeholders = [
        {"placeholderId": u.get("placeholder_id"), "placeholderText": u.get("placeholder_text", ""), "suggestion": u.get("suggestion", "")}
        for u in raw_result.get("unmapped_placeholders", [])
    ]
    unmapped_data_fields = raw_result.get("unmapped_schema_fields") or [
        f["fieldName"] for f in schema_fields if f["fieldName"] not in matched_field_names
    ]
    overall_confidence = raw_result.get("summary", {}).get("overall_confidence", 0.0)

    # persist as needs_review pending user confirmation
    for m in mapping_results:
        if not m["suggestedDataField"]:
            continue
        existing = db.query(FieldMapping).filter_by(
            template_id=template.id, placeholder_id=m["placeholderId"]
        ).first()
        if existing:
            continue
        db.add(FieldMapping(
            template_id=template.id,
            placeholder_id=m["placeholderId"],
            placeholder_text=m["placeholderText"],
            data_field_name=m["suggestedDataField"],
            confidence_score=m["confidence"],
            mapping_status="needs_review" if m["requiresManualReview"] else "auto_confirmed",
            mapping_source="auto_gpt4" if not used_fallback else "auto_gpt4",
            gpt4_reasoning=m["matchingReason"],
            alternative_matches=m["alternativeMatches"],
        ))
    db.commit()

    return FieldMappingResponse(
        mappingResults=mapping_results,
        unmappedPlaceholders=unmapped_placeholders,
        unmappedDataFields=unmapped_data_fields,
        overallConfidence=overall_confidence,
        usedFallback=used_fallback,
    )


@router.post("/confirm")
def confirm_mappings(request: FieldMappingConfirmRequest, db: Session = Depends(get_db)):
    template = db.get(Template, request.templateId)
    if not template:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Template not found"})

    for m in request.mappings:
        existing = db.query(FieldMapping).filter_by(
            template_id=request.templateId, placeholder_id=m.placeholderId
        ).first()
        if existing:
            existing.data_field_name = m.dataFieldName
            existing.confidence_score = m.confidenceScore
            existing.mapping_status = "manual_confirmed"
            existing.mapping_source = m.mappingSource
            existing.user_notes = m.userNotes
        else:
            db.add(FieldMapping(
                template_id=request.templateId,
                placeholder_id=m.placeholderId,
                placeholder_text=m.placeholderText,
                data_field_name=m.dataFieldName,
                confidence_score=m.confidenceScore,
                mapping_status="manual_confirmed",
                mapping_source=m.mappingSource,
                user_notes=m.userNotes,
            ))
    db.commit()
    return {"success": True, "confirmedCount": len(request.mappings)}


@router.get("/{template_id}")
def get_mappings(template_id: str, db: Session = Depends(get_db)):
    mappings = db.query(FieldMapping).filter_by(template_id=template_id).all()
    return [
        {
            "placeholderId": m.placeholder_id,
            "placeholderText": m.placeholder_text,
            "dataFieldName": m.data_field_name,
            "confidence": m.confidence_score,
            "status": m.mapping_status,
            "source": m.mapping_source,
            "reasoning": m.gpt4_reasoning,
        }
        for m in mappings
    ]
