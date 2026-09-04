import uuid

from sqlalchemy.orm import Session

from app.models.database import FieldMapping, Template
from app.services import storage_service
from app.utils.pdf_utils import extract_pdf_content


def process_template_upload(
    db: Session,
    file_name: str,
    raw_bytes: bytes,
    dataset_id: str | None,
    paper_size_override: str | None,
    orientation_override: str | None,
    font_size_override: int | None,
    font_family_override: str | None,
) -> Template:
    extracted = extract_pdf_content(raw_bytes)
    metadata = extracted["pdfMetadata"]

    if paper_size_override:
        metadata["paperSize"] = paper_size_override
    if orientation_override:
        metadata["orientation"] = orientation_override
    if font_size_override:
        metadata["fontSize"] = font_size_override
    if font_family_override:
        metadata["fontFamily"] = font_family_override

    unique_name = f"{uuid.uuid4()}_{file_name}"
    storage_path = storage_service.save_bytes("templates", unique_name, raw_bytes)

    template = Template(
        dataset_id=dataset_id,
        file_name=file_name,
        file_size_bytes=len(raw_bytes),
        page_count=metadata["pageCount"],
        paper_size=metadata["paperSize"],
        orientation=metadata["orientation"],
        font_family=metadata["fontFamily"],
        font_size=metadata["fontSize"],
        extracted_content=extracted["extractedContent"],
        storage_path=storage_path,
    )
    db.add(template)
    db.commit()
    db.refresh(template)

    # Conditional-block placeholders ({{cond:VARIABLE_NAME}}) don't map to a dataset
    # column - their value comes from whichever business rule's condition matches,
    # targeting VARIABLE_NAME exactly. Repeating-row placeholders ({collection.field})
    # don't map to a flat column either - they pull from record[collection][i][field]
    # during composition. Both are deterministic from the placeholder itself, so
    # confirm the mapping immediately rather than sending it through GPT-4/similarity
    # matching against the dataset schema.
    for placeholder in extracted["extractedContent"]["placeholders"]:
        if placeholder.get("isConditional"):
            source = "auto_conditional_block"
            reasoning = (
                "Conditional block placeholder - resolved by exact-name match against "
                "a business rule's target field, not a dataset mapping."
            )
        elif placeholder.get("isRepeating"):
            source = "auto_repeating_field"
            reasoning = (
                "Repeating row placeholder - one value per item in the record's array "
                "field, resolved during composition rather than a single dataset mapping."
            )
        elif placeholder.get("isPagination"):
            source = "auto_pagination"
            reasoning = (
                "Pagination placeholder - computed from the composed document's actual "
                "page count at render time, not sourced from the dataset."
            )
        else:
            continue
        db.add(FieldMapping(
            template_id=template.id,
            placeholder_id=placeholder["placeholderId"],
            placeholder_text=placeholder["placeholderText"],
            data_field_name=placeholder["extractedFormat"],
            confidence_score=1.0,
            mapping_status="auto_confirmed",
            mapping_source=source,
            gpt4_reasoning=reasoning,
        ))
    db.commit()

    return template
