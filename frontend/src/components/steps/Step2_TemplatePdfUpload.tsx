import { useState } from "react";
import { apiClient } from "../../api/client";
import type { SampleDataUploadResponse, TemplateUploadResponse } from "../../types";
import FileUploadZone from "../shared/FileUploadZone";
import { ErrorAlert, SuccessAlert } from "../shared/Alerts";
import LoadingSpinner from "../shared/LoadingSpinner";

interface Props {
  datasetId: string;
  onComplete: (result: TemplateUploadResponse) => void;
  existing: TemplateUploadResponse | null;
  onSampleDataComplete: (result: SampleDataUploadResponse) => void;
  sampleData: SampleDataUploadResponse | null;
}

export default function Step2_TemplatePdfUpload({
  datasetId, onComplete, existing, onSampleDataComplete, sampleData,
}: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [paperSize, setPaperSize] = useState("A4");
  const [orientation, setOrientation] = useState("portrait");
  const [fontSize, setFontSize] = useState(10);
  const [fontFamily, setFontFamily] = useState("Helvetica");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [sampleFile, setSampleFile] = useState<File | null>(null);
  const [sampleFileType, setSampleFileType] = useState<"csv" | "json" | "xml" | "delimited">("csv");
  const [sampleDelimiter, setSampleDelimiter] = useState(",");
  const [sampleHasHeader, setSampleHasHeader] = useState(true);
  const [sampleLoading, setSampleLoading] = useState(false);
  const [sampleError, setSampleError] = useState<string | null>(null);

  async function handleUpload() {
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("datasetId", datasetId);
      formData.append("paperSize", paperSize);
      formData.append("orientation", orientation);
      formData.append("fontSize", String(fontSize));
      formData.append("fontFamily", fontFamily);

      const res = await apiClient.post<TemplateUploadResponse>("/template-pdf/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      onComplete(res.data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSampleDataUpload() {
    if (!sampleFile) return;
    setSampleLoading(true);
    setSampleError(null);
    try {
      const formData = new FormData();
      formData.append("file", sampleFile);
      formData.append("fileType", sampleFileType);
      if (sampleFileType === "delimited") formData.append("delimiter", sampleDelimiter);
      formData.append("hasHeader", String(sampleHasHeader));

      const res = await apiClient.post<SampleDataUploadResponse>(
        `/master-data/${datasetId}/sample-data/upload`, formData,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      onSampleDataComplete(res.data);
    } catch (e) {
      setSampleError((e as Error).message);
    } finally {
      setSampleLoading(false);
    }
  }

  return (
    <div className="card">
      <h2>Step 2 · Template PDF Upload</h2>
      <p className="muted">Upload a sample PDF document. We'll extract placeholders, static text, and layout.</p>

      {error && <ErrorAlert message={error} />}
      {existing && (
        <SuccessAlert
          message={`Extracted ${existing.extractedContent.placeholders.length} placeholder(s) across ${existing.pdfMetadata.pageCount} page(s).`}
        />
      )}

      <FileUploadZone label="Drop a PDF template here, or click to browse" onFileSelected={setFile} selectedFileName={file?.name} accept=".pdf" />

      <div className="row" style={{ marginTop: 16 }}>
        <div className="field">
          <label>Paper Size</label>
          <select value={paperSize} onChange={(e) => setPaperSize(e.target.value)}>
            <option>A4</option><option>A3</option><option>Letter</option><option>Custom</option>
          </select>
        </div>
        <div className="field">
          <label>Orientation</label>
          <select value={orientation} onChange={(e) => setOrientation(e.target.value)}>
            <option value="portrait">Portrait</option><option value="landscape">Landscape</option>
          </select>
        </div>
        <div className="field">
          <label>Font Size</label>
          <input type="number" min={8} max={14} value={fontSize} onChange={(e) => setFontSize(Number(e.target.value))} style={{ width: 60 }} />
        </div>
        <div className="field">
          <label>Font Family</label>
          <select value={fontFamily} onChange={(e) => setFontFamily(e.target.value)}>
            <option>Arial</option><option>Times New Roman</option><option>Courier</option><option>Helvetica</option><option>Segoe UI</option>
          </select>
        </div>
      </div>

      <button onClick={handleUpload} disabled={!file || loading}>
        {loading ? <LoadingSpinner label="Extracting PDF content..." /> : "Upload & Extract Placeholders"}
      </button>

      {existing && (
        <div style={{ marginTop: 20 }}>
          <h3>Placeholders Found</h3>
          <table>
            <thead>
              <tr><th>ID</th><th>Text</th><th>Page</th><th>Position (x, y)</th></tr>
            </thead>
            <tbody>
              {existing.extractedContent.placeholders.map((p) => (
                <tr key={p.placeholderId}>
                  <td>{p.placeholderId}</td>
                  <td>{p.placeholderText}</td>
                  <td>{p.pageNumber}</td>
                  <td>{p.position.x.toFixed(0)}, {p.position.y.toFixed(0)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {existing.extractedContent.repeatingBlockRegions.length > 0 && (
            <>
              <h3 style={{ marginTop: 16 }}>Repeating Blocks</h3>
              {existing.extractedContent.repeatingBlockRegions.map((b) => (
                <div key={b.blockId} className="muted">
                  {b.blockId} — {b.blockType} (page {b.pageRange[0]}
                  {b.groupingField ? `, array field: ${b.groupingField}` : ""})
                </div>
              ))}
            </>
          )}
        </div>
      )}

      {existing && (
        <div style={{ marginTop: 28, paddingTop: 20, borderTop: "1px solid var(--color-border)" }}>
          <h3>Sample Data</h3>
          <p className="muted" style={{ marginTop: -6 }}>
            Upload the actual sample data extract (distinct from the master template used to build the data dictionary above).
            Real records commonly omit optional fields — that's expected here, not an error.
          </p>

          {sampleError && <ErrorAlert message={sampleError} />}
          {sampleData && (
            <SuccessAlert
              message={
                `Loaded ${sampleData.recordCount} sample record(s) from ${sampleData.fileName}.` +
                (sampleData.missingOptionalFields.length > 0
                  ? ` Optional fields left empty in some records: ${sampleData.missingOptionalFields.join(", ")}.`
                  : "")
              }
            />
          )}

          <FileUploadZone
            label="Drop the actual sample data file here, or click to browse"
            onFileSelected={setSampleFile}
            selectedFileName={sampleFile?.name ?? sampleData?.fileName}
            accept=".csv,.json,.xml,.txt"
          />

          <div className="row" style={{ marginTop: 16 }}>
            <div className="field">
              <label>File Type</label>
              <select value={sampleFileType} onChange={(e) => setSampleFileType(e.target.value as typeof sampleFileType)}>
                <option value="csv">CSV</option>
                <option value="json">JSON</option>
                <option value="xml">XML</option>
                <option value="delimited">Delimited</option>
              </select>
            </div>
            {sampleFileType === "delimited" && (
              <div className="field">
                <label>Delimiter</label>
                <input type="text" value={sampleDelimiter} onChange={(e) => setSampleDelimiter(e.target.value)} style={{ width: 60 }} />
              </div>
            )}
            <div className="field">
              <label>Has Header Row</label>
              <select value={sampleHasHeader ? "yes" : "no"} onChange={(e) => setSampleHasHeader(e.target.value === "yes")}>
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </div>
          </div>

          <button onClick={handleSampleDataUpload} disabled={!sampleFile || sampleLoading}>
            {sampleLoading ? <LoadingSpinner label="Uploading sample data..." /> : "Upload Sample Data"}
          </button>
        </div>
      )}
    </div>
  );
}
