import { useState } from "react";
import { apiClient } from "../../api/client";
import type { FieldMappingResponse, MasterDataUploadResponse, TemplateUploadResponse } from "../../types";
import { ErrorAlert, SuccessAlert } from "../shared/Alerts";
import LoadingSpinner from "../shared/LoadingSpinner";

interface Props {
  dataset: MasterDataUploadResponse;
  template: TemplateUploadResponse;
  onComplete: (result: FieldMappingResponse) => void;
  existing: FieldMappingResponse | null;
}

export default function Step4_MappingReview({ dataset, template, onComplete, existing }: Props) {
  const [documentType, setDocumentType] = useState("Monthly Account Statement");
  const [industry, setIndustry] = useState("Banking");
  const [loading, setLoading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [overrides, setOverrides] = useState<Record<string, string>>({});
  const [confirmed, setConfirmed] = useState(false);

  async function runAutoMatch() {
    setLoading(true);
    setError(null);
    setConfirmed(false);
    try {
      const res = await apiClient.post<FieldMappingResponse>("/field-mapping/auto-match", {
        datasetId: dataset.datasetId,
        templateId: template.templateId,
        documentType,
        industry,
      });
      onComplete(res.data);
      const initialOverrides: Record<string, string> = {};
      res.data.mappingResults.forEach((m) => {
        if (m.suggestedDataField) initialOverrides[m.placeholderId] = m.suggestedDataField;
      });
      setOverrides(initialOverrides);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function confirmMappings() {
    if (!existing) return;
    setConfirming(true);
    setError(null);
    try {
      const mappings = existing.mappingResults
        .filter((m) => !m.isConditional && !m.isRepeating && !m.isPagination && overrides[m.placeholderId])
        .map((m) => ({
          placeholderId: m.placeholderId,
          placeholderText: m.placeholderText,
          dataFieldName: overrides[m.placeholderId],
          confidenceScore: m.confidence,
          mappingSource: overrides[m.placeholderId] === m.suggestedDataField ? "auto_gpt4" : "manual_user",
        }));
      await apiClient.post("/field-mapping/confirm", { templateId: template.templateId, mappings });
      setConfirmed(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setConfirming(false);
    }
  }

  const fieldOptions = dataset.schema.fields.map((f) => f.fieldName);

  return (
    <div className="card">
      <h2>Step 4 · Mapping</h2>
      <p className="muted">GPT-4 matches PDF placeholders to your data schema fields. Review and adjust before confirming.</p>

      {error && <ErrorAlert message={error} />}
      {confirmed && <SuccessAlert message="Mappings confirmed and saved." />}

      <div className="row">
        <div className="field">
          <label>Document Type</label>
          <input type="text" value={documentType} onChange={(e) => setDocumentType(e.target.value)} />
        </div>
        <div className="field">
          <label>Industry</label>
          <select value={industry} onChange={(e) => setIndustry(e.target.value)}>
            <option>Banking</option><option>Insurance</option><option>Healthcare</option><option>Telecom</option><option>Utilities</option>
          </select>
        </div>
      </div>

      <button onClick={runAutoMatch} disabled={loading}>
        {loading ? <LoadingSpinner label="Calling GPT-4 for field mapping..." /> : "Run AI Auto-Match"}
      </button>

      {existing && (
        <div style={{ marginTop: 20 }}>
          <div className="muted" style={{ marginBottom: 8 }}>
            Overall confidence: {(existing.overallConfidence * 100).toFixed(0)}%
            {existing.usedFallback && " (fallback similarity matcher used — GPT-4 unavailable)"}
          </div>
          <table>
            <thead>
              <tr><th>Placeholder</th><th>Suggested Field</th><th>Confidence</th><th>Mapped To</th><th>Reason</th></tr>
            </thead>
            <tbody>
              {existing.mappingResults.map((m) => {
                const level = m.confidence >= 0.85 ? "high" : m.confidence >= 0.6 ? "review" : "low";
                return (
                  <tr key={m.placeholderId}>
                    <td>{m.placeholderText}</td>
                    <td>{m.suggestedDataField ?? "—"}</td>
                    <td><span className={`badge ${level}`}>{(m.confidence * 100).toFixed(0)}%</span></td>
                    <td>
                      {m.isConditional ? (
                        <span className="badge review">auto-resolved</span>
                      ) : m.isRepeating ? (
                        <span className="badge review">repeating row</span>
                      ) : m.isPagination ? (
                        <span className="badge review">auto: pagination</span>
                      ) : (
                        <select
                          value={overrides[m.placeholderId] ?? ""}
                          onChange={(e) => setOverrides({ ...overrides, [m.placeholderId]: e.target.value })}
                        >
                          <option value="">— unmapped —</option>
                          {fieldOptions.map((f) => (
                            <option key={f} value={f}>{f}</option>
                          ))}
                        </select>
                      )}
                    </td>
                    <td className="muted">{m.matchingReason}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          {existing.unmappedPlaceholders.length > 0 && (
            <div style={{ marginTop: 12 }}>
              <h3>Unmapped Placeholders</h3>
              {existing.unmappedPlaceholders.map((u) => (
                <div key={u.placeholderId} className="muted">{u.placeholderText} — {u.suggestion}</div>
              ))}
            </div>
          )}

          <button onClick={confirmMappings} disabled={confirming} style={{ marginTop: 16 }}>
            {confirming ? <LoadingSpinner label="Saving..." /> : "Confirm Mappings"}
          </button>
        </div>
      )}
    </div>
  );
}
