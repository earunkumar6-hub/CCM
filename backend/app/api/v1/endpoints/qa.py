from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.database import CompositionJob, QAReport
from app.schemas.composition import QAReportOut, QAValidateRequest
from app.services.qa_service import run_qa_checks

router = APIRouter()


@router.post("/validate-output", response_model=QAReportOut)
def validate_output(request: QAValidateRequest, db: Session = Depends(get_db)):
    job = db.get(CompositionJob, request.compositionJobId)
    if not job:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Composition job not found"})
    if job.status not in ("completed", "partial_success", "failed"):
        raise HTTPException(status_code=422, detail={"code": "VALIDATION_FAILED", "message": "Job has not finished processing yet"})

    result = run_qa_checks(job, job.documents, request.checks)

    report = QAReport(
        job_id=job.id,
        overall_status=result["overallStatus"],
        checks_performed=result["checklist"],
        sample_page_screenshots=result["samplePageScreenshots"],
    )
    db.add(report)
    db.commit()

    return QAReportOut(**result)


@router.get("/{job_id}/latest", response_model=QAReportOut)
def latest_report(job_id: str, db: Session = Depends(get_db)):
    report = db.query(QAReport).filter_by(job_id=job_id).order_by(QAReport.generated_at.desc()).first()
    if not report:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "No QA report found"})
    return QAReportOut(
        overallStatus=report.overall_status,
        checklist=report.checks_performed,
        samplePageScreenshots=report.sample_page_screenshots or [],
    )
