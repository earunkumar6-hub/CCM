from typing import Optional

from pydantic import BaseModel


class Position(BaseModel):
    x: float = 0.0
    y: float = 0.0


class StaticSection(BaseModel):
    sectionType: str
    pageRange: list[int]
    text: str
    position: Position


class Placeholder(BaseModel):
    placeholderId: str
    placeholderText: str
    extractedFormat: str = ""
    pageNumber: int
    position: Position
    estimatedWidth: float = 0.0
    confidenceScore: float = 0.8
    isConditional: bool = False
    isRepeating: bool = False
    isPagination: bool = False
    isStandaloneLine: bool = False
    fontSize: float = 10.0


class BoundingBox(BaseModel):
    top: float = 0.0
    left: float = 0.0
    width: float = 0.0
    height: float = 0.0


class RepeatingBlockRegion(BaseModel):
    blockId: str
    blockType: str
    pageRange: list[int]
    boundingBox: BoundingBox
    isSpreadAcrossPages: bool = False
    groupingField: Optional[str] = None
    placeholderIds: list[str] = []


class CollapsibleStack(BaseModel):
    stackId: str
    pageNumber: int
    x: float
    topY: float
    rowHeight: float
    placeholderIds: list[str] = []


class ExtractedContent(BaseModel):
    staticSections: list[StaticSection] = []
    placeholders: list[Placeholder] = []
    repeatingBlockRegions: list[RepeatingBlockRegion] = []
    collapsibleStacks: list[CollapsibleStack] = []


class PdfMetadata(BaseModel):
    pageCount: int
    paperSize: str
    orientation: str
    fontSize: int
    fontFamily: str


class TemplateUploadResponse(BaseModel):
    templateId: str
    pdfMetadata: PdfMetadata
    extractedContent: ExtractedContent
