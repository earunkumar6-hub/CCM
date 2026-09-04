import uuid

from sqlalchemy.orm import Session

from app.models.database import Dataset
from app.services import storage_service
from app.utils.file_utils import build_schema, parse_file


def process_upload(
    db: Session,
    file_name: str,
    raw_bytes: bytes,
    file_type: str,
    delimiter: str | None,
    has_header: bool,
) -> Dataset:
    records = parse_file(raw_bytes, file_type, delimiter, has_header)
    schema = build_schema(records)

    unique_name = f"{uuid.uuid4()}_{file_name}"
    storage_path = storage_service.save_bytes("datasets", unique_name, raw_bytes)

    dataset = Dataset(
        file_name=file_name,
        file_type=file_type,
        file_size_bytes=len(raw_bytes),
        row_count=len(records),
        column_count=len(schema["fields"]),
        schema_json=schema,
        repeating_row_patterns=schema["repeatingRowPatterns"],
        sample_records=records[:500],
        storage_path=storage_path,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


def process_sample_data_upload(
    db: Session,
    dataset: Dataset,
    file_name: str,
    raw_bytes: bytes,
    file_type: str,
    delimiter: str | None,
    has_header: bool,
) -> tuple[Dataset, list[str]]:
    """Replace the dataset's sample records with an actual sample-data extract
    (uploaded alongside the PDF template), distinct from the master template used
    to build the data dictionary. Real extracts commonly omit optional fields, so
    this reports which nullable schema fields show up empty here rather than
    treating that as an error."""
    records = parse_file(raw_bytes, file_type, delimiter, has_header)

    nullable_fields = [f["fieldName"] for f in dataset.schema_json.get("fields", []) if f.get("nullable")]
    missing_optional_fields = [
        field for field in nullable_fields
        if any(str(r.get(field, "")).strip() == "" for r in records)
    ]

    dataset.sample_records = records[:1000]
    dataset.sample_data_file_name = file_name
    dataset.sample_data_row_count = len(records)
    db.commit()
    db.refresh(dataset)
    return dataset, missing_optional_fields
