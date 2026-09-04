from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.database import Template
from app.schemas.template import TemplateUploadResponse
from app.services.pdf_extraction_service import process_template_upload

router = APIRouter()


@router.post("/upload", response_model=TemplateUploadResponse)
async def upload_template_pdf(
    file: UploadFile = File(...),
    datasetId: str | None = Form(None),
    paperSize: str | None = Form(None),
    orientation: str | None = Form(None),
    fontSize: int | None = Form(None),
    fontFamily: str | None = Form(None),
    db: Session = Depends(get_db),
):
    raw_bytes = await file.read()
    try:
        template = process_template_upload(
            db, file.filename, raw_bytes, datasetId, paperSize, orientation, fontSize, fontFamily
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "PDF_EXTRACTION_FAILED", "message": str(exc)})

    return TemplateUploadResponse(
        templateId=template.id,
        pdfMetadata={
            "pageCount": template.page_count,
            "paperSize": template.paper_size,
            "orientation": template.orientation,
            "fontSize": template.font_size,
            "fontFamily": template.font_family,
        },
        extractedContent=template.extracted_content,
    )


@router.get("/{template_id}")
def get_template(template_id: str, db: Session = Depends(get_db)):
    template = db.get(Template, template_id)
    if not template:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Template not found"})
    return {
        "templateId": template.id,
        "pdfMetadata": {
            "pageCount": template.page_count,
            "paperSize": template.paper_size,
            "orientation": template.orientation,
            "fontSize": template.font_size,
            "fontFamily": template.font_family,
        },
        "extractedContent": template.extracted_content,
    }
