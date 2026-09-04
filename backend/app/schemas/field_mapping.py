from typing import Any, Optional

from pydantic import BaseModel


class PlaceholderIn(BaseModel):
    id: str
    text: str
    section: str = "body"
    estimatedDataType: Optional[str] = None


class SchemaFieldIn(BaseModel):
    fieldName: str
    dataType: str
    sampleValues: list[Any] = []
    fieldCategory: str = "custom"


class FieldMappingRequest(BaseModel):
    datasetId: str
    templateId: str
    documentType: str = ""
    industry: str = ""
    communicationPurpose: Optional[str] = None


class AlternativeMatch(BaseModel):
    fieldName: str
    confidence: float


class FieldMappingResult(BaseModel):
    placeholderId: str
    placeholderText: str
    suggestedDataField: Optional[str] = None
    confidence: float
    matchingReason: str = ""
    alternativeMatches: list[AlternativeMatch] = []
    requiresManualReview: bool = False
    reviewReason: str = ""
    isConditional: bool = False
    isRepeating: bool = False
    isPagination: bool = False


class UnmappedPlaceholder(BaseModel):
    placeholderId: str
    placeholderText: str
    suggestion: str = ""


class FieldMappingResponse(BaseModel):
    mappingResults: list[FieldMappingResult]
    unmappedPlaceholders: list[UnmappedPlaceholder] = []
    unmappedDataFields: list[str] = []
    overallConfidence: float = 0.0
    usedFallback: bool = False


class ConfirmedMapping(BaseModel):
    placeholderId: str
    placeholderText: str
    dataFieldName: str
    confidenceScore: float = 1.0
    mappingSource: str = "manual_user"
    userNotes: Optional[str] = None


class FieldMappingConfirmRequest(BaseModel):
    templateId: str
    mappings: list[ConfirmedMapping]
