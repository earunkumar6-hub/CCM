import { useEffect, useState } from "react";
import { apiClient } from "../../api/client";
import type { DataValidationResponse } from "../../types";
import { ErrorAlert, SuccessAlert } from "../shared/Alerts";
import LoadingSpinner from "../shared/LoadingSpinner";

interface Props {
  datasetId: string;
  templateId: string;
  onComplete: (result: DataValidationResponse, records: Record<string, unknown>[]) => void;
  existing: DataValidationResponse | null;
}

export default function Step3_DataValidation({ datasetId, templateId, onComplete, existing }: Props) {
  const [records, setRecords] = useState<Record<string, unknown>[]>([]);
  const [loadingRecords, setLoadingRecords] = useState(true);
  const [validating, setValidating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient.get<{ records: Record<string, unknown>[] }>(`/master-data/${datasetId}/records`)
      .then((res) => setRecords(res.data.records))
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoadingRecords(false));
  }, [datasetId]);

  async function runValidation() {
    setValidating(true);
    setError(null);
    try {
      const res = await apiClient.post<DataValidationResponse>("/data-validation/validate-sample", {
        datasetId, templateId, sampleDataRecords: records,
      });
      const skipped = new Set(res.data.skippedRecordIndices);
      const cleanRecords = records.filter((_, idx) => !skipped.has(idx));
      onComplete(res.data, cleanRecords);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setValidating(false);
    }
  }

  return (
    <div className="card">
      <h2>Step 3 · Data Validation</h2>
      <p className="muted">Validate the uploaded sample data against the schema and any active business rules.</p>

      {error && <ErrorAlert message={error} />}
      {loadingRecords && <LoadingSpinner label="Loading sample records..." />}

      {!loadingRecords && (
        <div className="muted" style={{ marginBottom: 12 }}>{records.length} sample record(s) loaded from the uploaded dataset.</div>
      )}

      <button onClick={runValidation} disabled={validating || records.length === 0}>
        {validating ? <LoadingSpinner label="Validating..." /> : "Run Validation"}
      </button>

      {existing && (
        <div style={{ marginTop: 20 }}>
          {existing.validationResult === "success" && <SuccessAlert message="All records passed validation." />}
          {existing.validationResult === "warnings" && <div className="alert info">Validation completed with warnings.</div>}
          {existing.validationResult === "errors" && <ErrorAlert message="Validation failed — see errors below." />}

          <div className="muted">Records validated: {existing.recordsValidated}</div>

          {existing.skippedRecordIndices.length > 0 && (
            <div className="alert warning" style={{ marginTop: 12 }}>
              {existing.skippedRecordIndices.length} record(s) skipped from composition — missing a mandatory field
              (record index{existing.skippedRecordIndices.length > 1 ? "es" : ""}: {existing.skippedRecordIndices.join(", ")}).
              {" "}{existing.cleanRecordCount} record(s) will proceed.
              {existing.failedRecordsReportUrl && (
                <>
                  {" "}
                  <a href={existing.failedRecordsReportUrl} target="_blank" rel="noreferrer">Download skipped-records CSV</a>
                </>
              )}
            </div>
          )}

          {existing.errors.length > 0 && (
            <>
              <h3 style={{ marginTop: 12 }}>Errors</h3>
              <table>
                <thead><tr><th>Record</th><th>Field</th><th>Error</th><th>Value</th></tr></thead>
                <tbody>
                  {existing.errors.map((e, i) => (
                    <tr key={i}><td>{e.recordIndex}</td><td>{e.field}</td><td>{e.error}</td><td>{String(e.value)}</td></tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {existing.warnings.length > 0 && (
            <>
              <h3 style={{ marginTop: 12 }}>Warnings</h3>
              <table>
                <thead><tr><th>Record</th><th>Field</th><th>Warning</th></tr></thead>
                <tbody>
                  {existing.warnings.map((w, i) => (
                    <tr key={i}><td>{w.recordIndex}</td><td>{w.field}</td><td>{w.warning}</td></tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {existing.businessRuleViolations.length > 0 && (
            <>
              <h3 style={{ marginTop: 12 }}>Business Rule Violations</h3>
              <table>
                <thead><tr><th>Record</th><th>Rule</th><th>Type</th></tr></thead>
                <tbody>
                  {existing.businessRuleViolations.map((v, i) => (
                    <tr key={i}><td>{v.recordIndex}</td><td>{v.ruleName}</td><td>{v.violationType}</td></tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}
    </div>
  );
}
