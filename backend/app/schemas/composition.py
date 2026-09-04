from typing import Any, Literal, Optional

from pydantic import BaseModel


class Margins(BaseModel):
    top: float = 20.0
    bottom: float = 20.0
    left: float = 20.0
    right: float = 20.0


class PaperConfig(BaseModel):
    paperSize: Literal["A4", "A3", "Letter", "Custom"] = "A4"
    orientation: Literal["portrait", "landscape"] = "portrait"
    margins: Margins = Margins()


class FontConfig(BaseModel):
    defaultFontFamily: str = "Helvetica"
    defaultFontSize: int = 10
    defaultFontColor: str = "#000000"


class CompositionSettings(BaseModel):
    pageBreakHandler: Literal["orphan_widow_control", "dynamic_reflow", "hard_break"] = "orphan_widow_control"
    repeatingRowBehavior: Literal["keep_together", "allow_split", "smart_split"] = "smart_split"
    headerRepeatPolicy: Literal["first_page_only", "all_pages"] = "all_pages"
    footerRepeatPolicy: Literal["first_page_only", "all_pages", "last_page_only"] = "all_pages"
    numberPagesAs: Literal["none", "sequential", "relative_to_section"] = "sequential"
    balanceColumns: bool = False
    generateTableOfContents: bool = False


class CompositionConfigRequest(BaseModel):
    templateId: str
    datasetId: str
    ruleSetId: Optional[str] = None
    paperConfig: PaperConfig = PaperConfig()
    fontConfig: FontConfig = FontConfig()
    compositionSettings: CompositionSettings = CompositionSettings()
    outputFormats: list[str] = ["pdf"]
    includeReportFile: bool = True
    outputFilenameTemplate: Optional[str] = None
    dateFormat: Optional[str] = None
    currencyDecimalPlaces: int = 2
    currencyThousandsSeparator: str = ","
    currencySymbol: str = ""


class CompositionConfigResponse(BaseModel):
    compositionConfigId: str
    configurationValid: bool
    readyForGeneration: bool


class CompositionExecuteRequest(BaseModel):
    compositionConfigId: str
    dataRecords: list[dict[str, Any]]
    executeMode: Literal["single_record", "batch", "dry_run"] = "batch"


class CompositionJobResponse(BaseModel):
    compositionJobId: str
    status: Literal["queued", "processing", "completed", "failed", "partial_success"]
    documentsGenerated: int = 0
    documentUrls: list[str] = []
    reportFileUrl: Optional[str] = None
    executionTimeMs: Optional[int] = None
    errors: list[dict] = []
    warnings: list[dict] = []


class ValidationErrorItem(BaseModel):
    recordIndex: int
    field: str
    error: str
    value: Any = None


class ValidationWarningItem(BaseModel):
    recordIndex: int
    field: str
    warning: str


class BusinessRuleViolation(BaseModel):
    recordIndex: int
    ruleId: str
    ruleName: str
    violationType: str


class DataValidationRequest(BaseModel):
    datasetId: str
    templateId: str
    sampleDataRecords: list[dict[str, Any]]


class DataValidationResponse(BaseModel):
    validationResult: Literal["success", "warnings", "errors"]
    recordsValidated: int
    errors: list[ValidationErrorItem] = []
    warnings: list[ValidationWarningItem] = []
    businessRuleViolations: list[BusinessRuleViolation] = []
    readyForComposition: bool
    skippedRecordIndices: list[int] = []
    cleanRecordCount: int = 0
    failedRecordsReportUrl: Optional[str] = None


class QACheckItem(BaseModel):
    checkName: str
    status: Literal["pass", "fail", "warning"]
    details: str = ""


class QAValidateRequest(BaseModel):
    compositionJobId: str
    checks: list[str] = ["all"]


class QAReportOut(BaseModel):
    overallStatus: Literal["pass", "fail", "review_required"]
    checklist: list[QACheckItem]
    samplePageScreenshots: list[str] = []
