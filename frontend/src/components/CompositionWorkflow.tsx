import { useState } from "react";
import StepIndicator from "./shared/StepIndicator";
import Step1_MasterDataUpload from "./steps/Step1_MasterDataUpload";
import Step2_TemplatePdfUpload from "./steps/Step2_TemplatePdfUpload";
import Step3_DataValidation from "./steps/Step3_DataValidation";
import Step4_MappingReview from "./steps/Step4_MappingReview";
import Step5_BusinessRulesConfig from "./steps/Step5_BusinessRulesConfig";
import Step6_CompositionConfig from "./steps/Step6_CompositionConfig";
import Step7_ExecuteComposition from "./steps/Step7_ExecuteComposition";
import Step8_QAReview from "./steps/Step8_QAReview";
import type {
  BusinessRule, CompositionConfigResponse, CompositionJobResponse, DataValidationResponse,
  FieldMappingResponse, MasterDataUploadResponse, QAReport, SampleDataUploadResponse, TemplateUploadResponse,
} from "../types";

export default function CompositionWorkflow() {
  const [currentStep, setCurrentStep] = useState(1);
  const [dataset, setDataset] = useState<MasterDataUploadResponse | null>(null);
  const [template, setTemplate] = useState<TemplateUploadResponse | null>(null);
  const [sampleData, setSampleData] = useState<SampleDataUploadResponse | null>(null);
  const [validation, setValidation] = useState<DataValidationResponse | null>(null);
  const [sampleRecords, setSampleRecords] = useState<Record<string, unknown>[]>([]);
  const [fieldMapping, setFieldMapping] = useState<FieldMappingResponse | null>(null);
  const [businessRules, setBusinessRules] = useState<BusinessRule[]>([]);
  const [compositionConfig, setCompositionConfig] = useState<CompositionConfigResponse | null>(null);
  const [compositionJob, setCompositionJob] = useState<CompositionJobResponse | null>(null);
  const [qaReport, setQaReport] = useState<QAReport | null>(null);

  let maxUnlockedStep = 1;
  if (dataset) maxUnlockedStep = 2;
  if (dataset && template && sampleData) maxUnlockedStep = 3;
  // Validation must run before mapping/rules are reachable - both of those only need
  // dataset+template as artifacts, but the workflow requires validation to come first.
  if (validation) maxUnlockedStep = 5;
  if (fieldMapping) maxUnlockedStep = 6;
  if (compositionConfig) maxUnlockedStep = 7;
  if (compositionJob) maxUnlockedStep = 8;

  function goNext() {
    setCurrentStep((s) => Math.min(8, s + 1));
  }

  return (
    <div>
      <StepIndicator currentStep={currentStep} maxUnlockedStep={maxUnlockedStep} onSelect={setCurrentStep} />

      {currentStep === 1 && (
        <Step1_MasterDataUpload
          existing={dataset}
          onComplete={(res) => { setDataset(res); goNext(); }}
        />
      )}

      {currentStep === 2 && dataset && (
        <Step2_TemplatePdfUpload
          datasetId={dataset.datasetId}
          existing={template}
          onComplete={setTemplate}
          sampleData={sampleData}
          onSampleDataComplete={(res) => { setSampleData(res); goNext(); }}
        />
      )}

      {currentStep === 3 && dataset && template && (
        <Step3_DataValidation
          datasetId={dataset.datasetId}
          templateId={template.templateId}
          existing={validation}
          onComplete={(res, records) => { setValidation(res); setSampleRecords(records); }}
        />
      )}

      {currentStep === 4 && dataset && template && (
        <Step4_MappingReview
          dataset={dataset}
          template={template}
          existing={fieldMapping}
          onComplete={setFieldMapping}
        />
      )}

      {currentStep === 5 && template && (
        <Step5_BusinessRulesConfig templateId={template.templateId} onRulesChange={setBusinessRules} />
      )}

      {currentStep === 6 && dataset && template && (
        <Step6_CompositionConfig
          templateId={template.templateId}
          datasetId={dataset.datasetId}
          existing={compositionConfig}
          onComplete={setCompositionConfig}
        />
      )}

      {currentStep === 7 && compositionConfig && (
        <Step7_ExecuteComposition
          compositionConfigId={compositionConfig.compositionConfigId}
          records={sampleRecords}
          existing={compositionJob}
          onComplete={setCompositionJob}
        />
      )}

      {currentStep === 8 && compositionJob && (
        <Step8_QAReview
          compositionJobId={compositionJob.compositionJobId}
          existing={qaReport}
          onComplete={setQaReport}
        />
      )}

      <div className="actions-row">
        <button className="secondary" disabled={currentStep === 1} onClick={() => setCurrentStep((s) => Math.max(1, s - 1))}>
          Back
        </button>
        <button disabled={currentStep === 8 || currentStep >= maxUnlockedStep} onClick={goNext}>
          Next Step
        </button>
      </div>
    </div>
  );
}
