from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.database import Dataset
from app.schemas.master_data import MasterDataUploadResponse, SampleDataUploadResponse
from app.services.master_data_service import process_sample_data_upload, process_upload

router = APIRouter()


@router.post("/upload", response_model=MasterDataUploadResponse)
async def upload_master_data(
    file: UploadFile = File(...),
    fileType: str = Form(...),
    delimiter: str | None = Form(None),
    hasHeader: bool = Form(True),
    db: Session = Depends(get_db),
):
    if fileType not in ("csv", "json", "xml", "delimited"):
        raise HTTPException(status_code=400, detail={"code": "INVALID_FILE_FORMAT", "message": "File format not supported"})

    raw_bytes = await file.read()
    try:
        dataset = process_upload(db, file.filename, raw_bytes, fileType, delimiter, hasHeader)
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "SCHEMA_INFERENCE_FAILED", "message": str(exc)})

    return MasterDataUploadResponse(
        datasetId=dataset.id,
        fileName=dataset.file_name,
        fileSize=dataset.file_size_bytes,
        rowCount=dataset.row_count,
        columnCount=dataset.column_count,
        schema=dataset.schema_json,
    )


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Dataset not found"})
    return {
        "datasetId": dataset.id,
        "fileName": dataset.file_name,
        "rowCount": dataset.row_count,
        "columnCount": dataset.column_count,
        "schema": dataset.schema_json,
    }


@router.post("/{dataset_id}/sample-data/upload", response_model=SampleDataUploadResponse)
async def upload_sample_data(
    dataset_id: str,
    file: UploadFile = File(...),
    fileType: str = Form(...),
    delimiter: str | None = Form(None),
    hasHeader: bool = Form(True),
    db: Session = Depends(get_db),
):
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Dataset not found"})
    if fileType not in ("csv", "json", "xml", "delimited"):
        raise HTTPException(status_code=400, detail={"code": "INVALID_FILE_FORMAT", "message": "File format not supported"})

    raw_bytes = await file.read()
    try:
        dataset, missing_optional_fields = process_sample_data_upload(
            db, dataset, file.filename, raw_bytes, fileType, delimiter, hasHeader
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail={"code": "SCHEMA_INFERENCE_FAILED", "message": str(exc)})

    return SampleDataUploadResponse(
        datasetId=dataset.id,
        fileName=dataset.sample_data_file_name,
        recordCount=dataset.sample_data_row_count,
        missingOptionalFields=missing_optional_fields,
    )


@router.get("/{dataset_id}/records")
def get_dataset_records(dataset_id: str, db: Session = Depends(get_db)):
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Dataset not found"})
    return {"datasetId": dataset.id, "records": dataset.sample_records or []}
