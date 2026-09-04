import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, ForeignKey, JSON, Text
)
from sqlalchemy.orm import relationship

from app.database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(String, primary_key=True, default=gen_uuid)
    file_name = Column(String(255))
    file_type = Column(String(50))
    file_size_bytes = Column(Integer)
    row_count = Column(Integer)
    column_count = Column(Integer)
    schema_json = Column(JSON)
    repeating_row_patterns = Column(JSON)
    sample_records = Column(JSON)
    sample_data_file_name = Column(String(255), nullable=True)
    sample_data_row_count = Column(Integer, nullable=True)
    storage_path = Column(String(512))
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    templates = relationship("Template", back_populates="dataset")


class Template(Base):
    __tablename__ = "templates"

    id = Column(String, primary_key=True, default=gen_uuid)
    dataset_id = Column(String, ForeignKey("datasets.id"), nullable=True)
    file_name = Column(String(255))
    file_size_bytes = Column(Integer)
    page_count = Column(Integer)
    paper_size = Column(String(50))
    orientation = Column(String(20))
    font_family = Column(String(100))
    font_size = Column(Integer)
    extracted_content = Column(JSON)
    storage_path = Column(String(512))
    created_at = Column(DateTime, default=utcnow)

    dataset = relationship("Dataset", back_populates="templates")
    field_mappings = relationship("FieldMapping", back_populates="template")
    business_rules = relationship("BusinessRule", back_populates="template")


class FieldMapping(Base):
    __tablename__ = "field_mappings"

    id = Column(String, primary_key=True, default=gen_uuid)
    template_id = Column(String, ForeignKey("templates.id"))
    placeholder_id = Column(String(255))
    placeholder_text = Column(String(1000))
    data_field_name = Column(String(255))
    confidence_score = Column(Float)
    mapping_status = Column(String(50), default="needs_review")
    mapping_source = Column(String(50), default="auto_gpt4")
    gpt4_reasoning = Column(Text)
    alternative_matches = Column(JSON)
    user_notes = Column(Text)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    template = relationship("Template", back_populates="field_mappings")


class BusinessRule(Base):
    __tablename__ = "business_rules"

    id = Column(String, primary_key=True, default=gen_uuid)
    template_id = Column(String, ForeignKey("templates.id"))
    rule_name = Column(String(255))
    rule_type = Column(String(50))
    condition_json = Column(JSON)
    action_json = Column(JSON)
    priority = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    template = relationship("Template", back_populates="business_rules")


class CompositionConfig(Base):
    __tablename__ = "composition_configs"

    id = Column(String, primary_key=True, default=gen_uuid)
    template_id = Column(String, ForeignKey("templates.id"))
    dataset_id = Column(String, ForeignKey("datasets.id"))
    rule_set_id = Column(String, nullable=True)
    paper_config = Column(JSON)
    font_config = Column(JSON)
    composition_settings = Column(JSON)
    output_formats = Column(JSON, default=lambda: ["pdf"])
    include_report_file = Column(Boolean, default=True)
    output_filename_template = Column(String(255), nullable=True)
    date_format = Column(String(50), nullable=True)
    currency_decimal_places = Column(Integer, default=2)
    currency_thousands_separator = Column(String(5), default=",")
    currency_symbol = Column(String(10), nullable=True, default="")
    created_at = Column(DateTime, default=utcnow)


class CompositionJob(Base):
    __tablename__ = "composition_jobs"

    id = Column(String, primary_key=True, default=gen_uuid)
    config_id = Column(String, ForeignKey("composition_configs.id"))
    status = Column(String(50), default="queued", index=True)
    total_records = Column(Integer, default=0)
    processed_records = Column(Integer, default=0)
    successful_documents = Column(Integer, default=0)
    failed_documents = Column(Integer, default=0)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    execution_time_ms = Column(Integer, nullable=True)
    error_summary = Column(JSON, default=list)
    report_file_path = Column(String(512), nullable=True)

    documents = relationship("ComposedDocument", back_populates="job")


class ComposedDocument(Base):
    __tablename__ = "composed_documents"

    id = Column(String, primary_key=True, default=gen_uuid)
    job_id = Column(String, ForeignKey("composition_jobs.id"))
    source_record_id = Column(String(255))
    template_id = Column(String, ForeignKey("templates.id"))
    file_name = Column(String(255))
    file_size_bytes = Column(Integer)
    page_count = Column(Integer)
    generated_at = Column(DateTime, default=utcnow)
    document_metadata = Column(JSON)
    storage_path = Column(String(512))
    qa_status = Column(String(50), default="not_reviewed")

    job = relationship("CompositionJob", back_populates="documents")


class QAReport(Base):
    __tablename__ = "qa_reports"

    id = Column(String, primary_key=True, default=gen_uuid)
    job_id = Column(String, ForeignKey("composition_jobs.id"))
    overall_status = Column(String(50))
    checks_performed = Column(JSON)
    sample_page_screenshots = Column(JSON, default=list)
    generated_at = Column(DateTime, default=utcnow)
