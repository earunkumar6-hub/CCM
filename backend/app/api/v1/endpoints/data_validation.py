import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.database import BusinessRule, Dataset
from app.schemas.composition import DataValidationRequest, DataValidationResponse
from app.services import storage_service
from app.services.validation_service import build_failed_records_csv, validate_records

router = APIRouter()


@router.post("/validate-sample", response_model=DataValidationResponse)
def validate_sample(request: DataValidationRequest, db: Session = Depends(get_db)):
    dataset = db.get(Dataset, request.datasetId)
    if not dataset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Dataset not found"})

    rules = db.query(BusinessRule).filter_by(template_id=request.templateId, is_active=True).all()
    rule_dicts = [
        {
            "ruleId": r.id, "ruleName": r.rule_name, "ruleType": r.rule_type,
            "condition": r.condition_json, "action": r.action_json,
            "priority": r.priority, "isActive": r.is_active,
        }
        for r in rules
    ]

    result = validate_records(request.sampleDataRecords, dataset.schema_json.get("fields", []), rule_dicts)
    missing_fields_by_index = result.pop("missingFieldsByIndex")
    skipped = result["skippedRecordIndices"]
    result["cleanRecordCount"] = len(request.sampleDataRecords) - len(skipped)

    if skipped:
        csv_bytes = build_failed_records_csv(request.sampleDataRecords, missing_fields_by_index)
        path = storage_service.save_bytes("validation_reports", f"{uuid.uuid4()}_validation_failures.csv", csv_bytes)
        result["failedRecordsReportUrl"] = storage_service.to_url(path)

    return DataValidationResponse(**result)
