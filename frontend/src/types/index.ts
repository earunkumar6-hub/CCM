export interface FieldDefinition {
  fieldName: string;
  dataType: string;
  sampleValue: unknown;
  nullable: boolean;
  frequency: number;
  inferredCategory: string;
}

export interface RepeatingRowPattern {
  patternId: string;
  groupingField: string;
  transactionFields: string[];
  subtotalFields: string[];
}

export interface SchemaDefinition {
  fields: FieldDefinition[];
  repeatingRowPatterns: RepeatingRowPattern[];
}

export interface MasterDataUploadResponse {
  datasetId: string;
  fileName: string;
  fileSize: number;
  rowCount: number;
  columnCount: number;
  schema: SchemaDefinition;
}

export interface SampleDataUploadResponse {
  datasetId: string;
  fileName: string;
  recordCount: number;
  missingOptionalFields: string[];
}

export interface Placeholder {
  placeholderId: string;
  placeholderText: string;
  extractedFormat: string;
  pageNumber: number;
  position: { x: number; y: number };
  estimatedWidth: number;
  confidenceScore: number;
  section?: string;
}

export interface StaticSection {
  sectionType: string;
  pageRange: number[];
  text: string;
  position: { x: number; y: number };
}

export interface RepeatingBlockRegion {
  blockId: string;
  blockType: string;
  pageRange: number[];
  boundingBox: { top: number; left: number; width: number; height: number };
  isSpreadAcrossPages: boolean;
  groupingField: string | null;
  placeholderIds: string[];
}

export interface TemplateUploadResponse {
  templateId: string;
  pdfMetadata: {
    pageCount: number;
    paperSize: string;
    orientation: string;
    fontSize: number;
    fontFamily: string;
  };
  extractedContent: {
    staticSections: StaticSection[];
    placeholders: Placeholder[];
    repeatingBlockRegions: RepeatingBlockRegion[];
  };
}

export interface AlternativeMatch {
  fieldName: string;
  confidence: number;
}

export interface FieldMappingResult {
  placeholderId: string;
  placeholderText: string;
  suggestedDataField: string | null;
  confidence: number;
  matchingReason: string;
  alternativeMatches: AlternativeMatch[];
  requiresManualReview: boolean;
  reviewReason: string;
  isConditional: boolean;
  isRepeating: boolean;
  isPagination: boolean;
}

export interface FieldMappingResponse {
  mappingResults: FieldMappingResult[];
  unmappedPlaceholders: { placeholderId: string; placeholderText: string; suggestion: string }[];
  unmappedDataFields: string[];
  overallConfidence: number;
  usedFallback: boolean;
}

export interface ConditionClause {
  field: string;
  operator: string;
  value: unknown;
  dataType: string;
}

export interface BusinessRule {
  ruleId?: string;
  templateId: string;
  ruleName: string;
  ruleType: string;
  condition: { operator: "AND" | "OR"; clauses: ConditionClause[] };
  action: { actionType: string; targetField: string; actionValue?: unknown; calculationFormula?: string };
  priority: number;
  isActive: boolean;
}

export interface DataValidationResponse {
  validationResult: "success" | "warnings" | "errors";
  recordsValidated: number;
  errors: { recordIndex: number; field: string; error: string; value: unknown }[];
  warnings: { recordIndex: number; field: string; warning: string }[];
  businessRuleViolations: { recordIndex: number; ruleId: string; ruleName: string; violationType: string }[];
  readyForComposition: boolean;
  skippedRecordIndices: number[];
  cleanRecordCount: number;
  failedRecordsReportUrl: string | null;
}

export interface CompositionConfigResponse {
  compositionConfigId: string;
  configurationValid: boolean;
  readyForGeneration: boolean;
}

export interface CompositionJobResponse {
  compositionJobId: string;
  status: "queued" | "processing" | "completed" | "failed" | "partial_success";
  documentsGenerated: number;
  documentUrls: string[];
  reportFileUrl: string | null;
  executionTimeMs: number | null;
  errors: { recordIndex?: number; error: string }[];
  warnings?: { recordIndex?: number; warning: string }[];
}

export interface QACheckItem {
  checkName: string;
  status: "pass" | "fail" | "warning";
  details: string;
}

export interface QAReport {
  overallStatus: "pass" | "fail" | "review_required";
  checklist: QACheckItem[];
  samplePageScreenshots: string[];
}
