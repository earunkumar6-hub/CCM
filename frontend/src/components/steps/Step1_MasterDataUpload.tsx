import { useState } from "react";
import { apiClient } from "../../api/client";
import type { MasterDataUploadResponse } from "../../types";
import FileUploadZone from "../shared/FileUploadZone";
import { ErrorAlert, SuccessAlert } from "../shared/Alerts";
import LoadingSpinner from "../shared/LoadingSpinner";

interface Props {
  onComplete: (result: MasterDataUploadResponse) => void;
  existing: MasterDataUploadResponse | null;
}

export default function Step1_MasterDataUpload({ onComplete, existing }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [fileType, setFileType] = useState<"csv" | "json" | "xml" | "delimited">("csv");
  const [delimiter, setDelimiter] = useState(",");
  const [hasHeader, setHasHeader] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleUpload() {
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("fileType", fileType);
      if (fileType === "delimited") formData.append("delimiter", delimiter);
      formData.append("hasHeader", String(hasHeader));

      const res = await apiClient.post<MasterDataUploadResponse>("/master-data/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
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
      <h2>Step 1 · Master Data Upload</h2>
      <p className="muted">Upload your master data file (CSV, JSON, XML, or delimited text) to extract its schema.</p>

      {error && <ErrorAlert message={error} />}
      {existing && <SuccessAlert message={`Loaded: ${existing.fileName} (${existing.rowCount} rows, ${existing.columnCount} columns)`} />}

      <FileUploadZone
        label="Drop a data file here, or click to browse"
        onFileSelected={setFile}
        selectedFileName={file?.name ?? existing?.fileName}
        accept=".csv,.json,.xml,.txt"
      />

      <div className="row" style={{ marginTop: 16 }}>
        <div className="field">
          <label>File Type</label>
          <select value={fileType} onChange={(e) => setFileType(e.target.value as typeof fileType)}>
            <option value="csv">CSV</option>
            <option value="json">JSON</option>
            <option value="xml">XML</option>
            <option value="delimited">Delimited</option>
          </select>
        </div>
        {fileType === "delimited" && (
          <div className="field">
            <label>Delimiter</label>
            <input type="text" value={delimiter} onChange={(e) => setDelimiter(e.target.value)} style={{ width: 60 }} />
          </div>
        )}
        <div className="field">
          <label>Has Header Row</label>
          <select value={hasHeader ? "yes" : "no"} onChange={(e) => setHasHeader(e.target.value === "yes")}>
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </select>
        </div>
      </div>

      <button onClick={handleUpload} disabled={!file || loading}>
        {loading ? <LoadingSpinner label="Uploading & parsing..." /> : "Upload & Extract Schema"}
      </button>

      {existing && (
        <div style={{ marginTop: 20 }}>
          <h3>Data Dictionary</h3>
          <table>
            <thead>
              <tr>
                <th>Field</th><th>Type</th><th>Category</th><th>Sample</th><th>Nullable</th>
              </tr>
            </thead>
            <tbody>
              {existing.schema.fields.map((f) => (
                <tr key={f.fieldName}>
                  <td>{f.fieldName}</td>
                  <td>{f.dataType}</td>
                  <td>{f.inferredCategory}</td>
                  <td>{String(f.sampleValue ?? "")}</td>
                  <td>{f.nullable ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {existing.schema.repeatingRowPatterns.length > 0 && (
            <>
              <h3 style={{ marginTop: 16 }}>Detected Repeating Row Patterns</h3>
              {existing.schema.repeatingRowPatterns.map((p) => (
                <div key={p.patternId} className="muted">
                  {p.groupingField}: {p.transactionFields.join(", ")}
                </div>
              ))}
            </>
          )}
        </div>
      )}
    </div>
  );
}
