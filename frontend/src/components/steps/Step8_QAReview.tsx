import { useState } from "react";
import { apiClient } from "../../api/client";
import type { QAReport } from "../../types";
import { ErrorAlert } from "../shared/Alerts";
import LoadingSpinner from "../shared/LoadingSpinner";

interface Props {
  compositionJobId: string;
  onComplete: (result: QAReport) => void;
  existing: QAReport | null;
}

const ALL_CHECKS = [
  "content_completeness", "placeholder_substitution", "page_layout",
  "repeating_rows_logic", "header_footer_consistency", "dynamic_breaks", "field_calculations",
];

export default function Step8_QAReview({ compositionJobId, onComplete, existing }: Props) {
  const [approval, setApproval] = useState("Approved");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runQA() {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.post<QAReport>("/qa/validate-output", {
        compositionJobId, checks: ["all"],
      });
      onComplete(res.data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="card">
      <h2>Step 8 · QA & Validation</h2>
      <p className="muted">Run automated checks against the generated documents, then approve for delivery.</p>

      {error && <ErrorAlert message={error} />}

      <button onClick={runQA} disabled={loading}>
        {loading ? <LoadingSpinner label="Running QA checks..." /> : "Run QA Checks"}
      </button>

      {existing && (
        <div style={{ marginTop: 20 }}>
          <div>
            Overall Status:{" "}
            <span className={`badge ${existing.overallStatus === "pass" ? "pass" : existing.overallStatus === "fail" ? "fail" : "review"}`}>
              {existing.overallStatus.replace("_", " ")}
            </span>
          </div>

          <table style={{ marginTop: 12 }}>
            <thead><tr><th>Check</th><th>Status</th><th>Details</th></tr></thead>
            <tbody>
              {existing.checklist.map((c) => (
                <tr key={c.checkName}>
                  <td>{c.checkName.replace(/_/g, " ")}</td>
                  <td><span className={`badge ${c.status}`}>{c.status}</span></td>
                  <td className="muted">{c.details}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h3 style={{ marginTop: 20 }}>Approval Workflow</h3>
          <div className="row">
            <div className="field">
              <label>Decision</label>
              <select value={approval} onChange={(e) => setApproval(e.target.value)}>
                <option>Approved</option>
                <option>Approved with Minor Issues</option>
                <option>Needs Rework</option>
                <option>Rejected</option>
              </select>
            </div>
            <div className="field" style={{ flex: 1, minWidth: 240 }}>
              <label>Notes</label>
              <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
            </div>
          </div>
          <div className="muted">This decision is recorded locally for this session; wire it to a persistence endpoint before production use.</div>
        </div>
      )}
    </div>
  );
}
