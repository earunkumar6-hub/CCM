from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models.database import BusinessRule, CompositionConfig, CompositionJob, Dataset, FieldMapping, Template
from app.schemas.composition import CompositionExecuteRequest, CompositionJobResponse
from app.services import storage_service
from app.services.composition_service import run_composition_job

router = APIRouter()


def _load_mapping_dicts(db: Session, template_id: str) -> list[dict]:
    mappings = db.query(FieldMapping).filter_by(template_id=template_id).all()
    return [{"placeholder_id": m.placeholder_id, "data_field_name": m.data_field_name} for m in mappings]


def _load_rule_dicts(db: Session, template_id: str) -> list[dict]:
    rules = db.query(BusinessRule).filter_by(template_id=template_id, is_active=True).order_by(BusinessRule.priority).all()
    return [
        {"ruleId": r.id, "ruleName": r.rule_name, "condition": r.condition_json, "action": r.action_json,
         "priority": r.priority, "isActive": r.is_active}
        for r in rules
    ]


def _execute_job_background(job_id: str, records: list[dict], include_report_file: bool) -> None:
    db = SessionLocal()
    try:
        job = db.get(CompositionJob, job_id)
        config = db.get(CompositionConfig, job.config_id)
        template = db.get(Template, config.template_id)
        dataset = db.get(Dataset, config.dataset_id)
        field_mappings = _load_mapping_dicts(db, template.id)
        rules = _load_rule_dicts(db, template.id)
        field_types = {
            f["fieldName"]: f["dataType"] for f in (dataset.schema_json.get("fields", []) if dataset else [])
        }
        format_options = {
            "dateFormat": config.date_format,
            "currencyDecimalPlaces": config.currency_decimal_places,
            "currencyThousandsSeparator": config.currency_thousands_separator,
            "currencySymbol": config.currency_symbol or "",
            "fieldTypes": field_types,
        }
        run_composition_job(
            db, job, template, field_mappings, rules, records, include_report_file,
            output_filename_template=config.output_filename_template,
            format_options=format_options,
        )
    finally:
        db.close()


@router.post("/execute", response_model=CompositionJobResponse)
def execute_composition(
    request: CompositionExecuteRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
):
    config = db.get(CompositionConfig, request.compositionConfigId)
    if not config:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Composition config not found"})
    if not request.dataRecords:
        raise HTTPException(status_code=422, detail={"code": "INSUFFICIENT_DATA", "message": "Not enough records for composition"})

    records = request.dataRecords
    if request.executeMode == "single_record":
        records = records[:1]
    elif request.executeMode == "dry_run":
        records = records[:1]

    job = CompositionJob(config_id=config.id, status="queued", total_records=len(records))
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(_execute_job_background, job.id, records, config.include_report_file)

    return CompositionJobResponse(
        compositionJobId=job.id,
        status="queued",
        documentsGenerated=0,
        documentUrls=[],
        reportFileUrl=None,
        executionTimeMs=None,
    )


@router.get("/job/{job_id}/status", response_model=CompositionJobResponse)
def job_status(job_id: str, db: Session = Depends(get_db)):
    job = db.get(CompositionJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Job not found"})

    document_urls = [storage_service.to_url(d.storage_path) for d in job.documents]
    report_url = storage_service.to_url(job.report_file_path) if job.report_file_path else None

    return CompositionJobResponse(
        compositionJobId=job.id,
        status=job.status,
        documentsGenerated=job.successful_documents,
        documentUrls=document_urls,
        reportFileUrl=report_url,
        executionTimeMs=job.execution_time_ms,
        errors=job.error_summary or [],
    )
