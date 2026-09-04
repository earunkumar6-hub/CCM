from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class FieldDefinition(BaseModel):
    fieldName: str
    dataType: Literal["string", "integer", "decimal", "date", "boolean", "array"]
    sampleValue: Any = None
    nullable: bool = True
    frequency: int = 0
    inferredCategory: str = "custom"


class RepeatingRowPattern(BaseModel):
    patternId: str
    groupingField: str
    transactionFields: list[str] = []
    subtotalFields: list[str] = []


class SchemaDefinition(BaseModel):
    fields: list[FieldDefinition]
    repeatingRowPatterns: list[RepeatingRowPattern] = []


class MasterDataUploadResponse(BaseModel):
    datasetId: str
    fileName: str
    fileSize: int
    rowCount: int
    columnCount: int
    schema_: SchemaDefinition = Field(alias="schema", serialization_alias="schema")

    model_config = {"populate_by_name": True}


class DatasetSummary(BaseModel):
    datasetId: str
    fileName: str
    rowCount: int
    columnCount: int


class SampleDataUploadResponse(BaseModel):
    datasetId: str
    fileName: str
    recordCount: int
    missingOptionalFields: list[str] = []
