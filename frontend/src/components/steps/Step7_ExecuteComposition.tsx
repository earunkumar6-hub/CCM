import { useEffect, useRef, useState } from "react";
import { apiClient } from "../../api/client";
import type { CompositionJobResponse } from "../../types";
import { ErrorAlert, SuccessAlert } from "../shared/Alerts";
import ProgressBar from "../shared/ProgressBar";
import LoadingSpinner from "../shared/LoadingSpinner";

interface Props {
  compositionConfigId: string;
  records: Record<string, unknown>[];
  onComplete: (result: CompositionJobResponse) => void;
  existing: CompositionJobResponse | null;
}

export default function Step7_ExecuteComposition({ compositionConfigId, records, onComplete, existing }: Props) {
  const [executeMode, setExecuteMode] = useState<"single_record" | "batch" | "dry_run">("batch");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<number | null>(null);

  useEffect(() => () => { if (pollRef.current) window.clearInterval(pollRef.current); }, []);

  function pollStatus(jobId: string) {
    pollRef.current = window.setInterval(async () => {
      try {
        const res = await apiClient.get<CompositionJobResponse>(`/composition/job/${jobId}/status`);
        onComplete(res.data);
        if (["completed", "failed", "partial_success"].includes(res.data.status) && pollRef.current) {
          window.clearInterval(pollRef.current);
          pollRef.current = null;
        }
      } catch {
        // keep polling; transient errors are ignored
      }
    }, 2500);
  }

  async function execute() {
    setStarting(true);
    setError(null);
    try {
      const res = await apiClient.post<CompositionJobResponse>("/composition/execute", {
        compositionConfigId,
        dataRecords: records,
        executeMode,
      });
      onComplete(res.data);
      pollStatus(res.data.compositionJobId);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStarting(false);
    }
  }

  const isRunning = existing && ["queued", "processing"].includes(existing.status);
  const percent = existing && records.length > 0 ? (existing.documentsGenerated / records.length) * 100 : 0;

  return (
    <div className="card">
      <h2>Step 7 · Execute Composition</h2>
      <p className="muted">Generate documents for all {records.length} record(s). This runs as a background job with progress polling.</p>

      {error && <ErrorAlert message={error} />}

      <div className="field" style={{ maxWidth: 220 }}>
        <label>Execution Mode</label>
        <select value={executeMode} onChange={(e) => setExecuteMode(e.target.value as typeof executeMode)}>
          <option value="batch">Batch (all records)</option>
          <option value="single_record">Single Record (test)</option>
          <option value="dry_run">Dry Run</option>
        </select>
      </div>

      <button onClick={execute} disabled={starting || Boolean(isRunning) || records.length === 0}>
        {starting ? "Starting..." : isRunning ? <LoadingSpinner label="Composing..." /> : "Start Composition"}
      </button>

      {existing && (
        <div style={{ marginTop: 20 }}>
          <div className="muted">Status: <span className={`badge ${existing.status === "completed" ? "pass" : existing.status === "failed" ? "fail" : "warning"}`}>{existing.status}</span></div>
          <ProgressBar percent={percent} />
          <div className="muted">{existing.documentsGenerated} document(s) generated{existing.executionTimeMs ? ` in ${existing.executionTimeMs}ms` : ""}.</div>

          {existing.status === "completed" && <SuccessAlert message="Composition completed successfully." />}
          {existing.status === "partial_success" && <div className="alert info">Composition finished with some failures.</div>}
          {existing.status === "failed" && <ErrorAlert message="Composition job failed." />}

          {existing.documentUrls.length > 0 && (
            <>
              <h3 style={{ marginTop: 12 }}>Generated Documents</h3>
              <ul>
                {existing.documentUrls.map((url) => (
                  <li key={url}><a href={url} target="_blank" rel="noreferrer">{url.split("/").pop()}</a></li>
                ))}
              </ul>
            </>
          )}

          {existing.reportFileUrl && (
            <div><a href={existing.reportFileUrl} target="_blank" rel="noreferrer">Download CSV Report</a></div>
          )}

          {existing.errors.length > 0 && (
            <>
              <h3 style={{ marginTop: 12 }}>Errors</h3>
              <table>
                <thead><tr><th>Record</th><th>Error</th></tr></thead>
                <tbody>
                  {existing.errors.map((e, i) => <tr key={i}><td>{e.recordIndex ?? "—"}</td><td>{e.error}</td></tr>)}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}
    </div>
  );
}
