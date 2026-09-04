import { useState } from "react";
import { apiClient } from "../../api/client";
import type { CompositionConfigResponse } from "../../types";
import { ErrorAlert, SuccessAlert } from "../shared/Alerts";
import LoadingSpinner from "../shared/LoadingSpinner";

interface Props {
  templateId: string;
  datasetId: string;
  onComplete: (result: CompositionConfigResponse) => void;
  existing: CompositionConfigResponse | null;
}

export default function Step6_CompositionConfig({ templateId, datasetId, onComplete, existing }: Props) {
  const [paperSize, setPaperSize] = useState("A4");
  const [orientation, setOrientation] = useState("portrait");
  const [fontFamily, setFontFamily] = useState("Helvetica");
  const [fontSize, setFontSize] = useState(10);
  const [pageBreakHandler, setPageBreakHandler] = useState("orphan_widow_control");
  const [repeatingRowBehavior, setRepeatingRowBehavior] = useState("smart_split");
  const [headerRepeatPolicy, setHeaderRepeatPolicy] = useState("all_pages");
  const [footerRepeatPolicy, setFooterRepeatPolicy] = useState("all_pages");
  const [includeReportFile, setIncludeReportFile] = useState(true);
  const [outputFilenameTemplate, setOutputFilenameTemplate] = useState("");
  const [dateFormat, setDateFormat] = useState("");
  const [currencyDecimalPlaces, setCurrencyDecimalPlaces] = useState(2);
  const [currencyThousandsSeparator, setCurrencyThousandsSeparator] = useState(",");
  const [currencySymbol, setCurrencySymbol] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.post<CompositionConfigResponse>("/composition/configure", {
        templateId, datasetId,
        paperConfig: { paperSize, orientation, margins: { top: 20, bottom: 20, left: 20, right: 20 } },
        fontConfig: { defaultFontFamily: fontFamily, defaultFontSize: fontSize, defaultFontColor: "#000000" },
        compositionSettings: {
          pageBreakHandler, repeatingRowBehavior, headerRepeatPolicy, footerRepeatPolicy,
          numberPagesAs: "sequential", balanceColumns: false, generateTableOfContents: false,
        },
        outputFormats: ["pdf"],
        includeReportFile,
        outputFilenameTemplate: outputFilenameTemplate.trim() || null,
        dateFormat: dateFormat || null,
        currencyDecimalPlaces,
        currencyThousandsSeparator,
        currencySymbol,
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
      <h2>Step 6 · Composition Configuration</h2>
      <p className="muted">Configure paper size, fonts, page breaks, and output settings for document generation.</p>

      {error && <ErrorAlert message={error} />}
      {existing && <SuccessAlert message="Composition configuration saved and ready for generation." />}

      <h3>Paper</h3>
      <div className="row">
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
      </div>

      <h3>Font</h3>
      <div className="row">
        <div className="field">
          <label>Font Family</label>
          <select value={fontFamily} onChange={(e) => setFontFamily(e.target.value)}>
            <option>Arial</option><option>Times New Roman</option><option>Courier</option><option>Helvetica</option><option>Segoe UI</option>
          </select>
        </div>
        <div className="field">
          <label>Font Size</label>
          <input type="number" value={fontSize} onChange={(e) => setFontSize(Number(e.target.value))} style={{ width: 60 }} />
        </div>
      </div>

      <h3>Composition Behavior</h3>
      <div className="row">
        <div className="field">
          <label>Page Break Handler</label>
          <select value={pageBreakHandler} onChange={(e) => setPageBreakHandler(e.target.value)}>
            <option value="orphan_widow_control">Orphan/Widow Control</option>
            <option value="dynamic_reflow">Dynamic Reflow</option>
            <option value="hard_break">Hard Break</option>
          </select>
        </div>
        <div className="field">
          <label>Repeating Row Behavior</label>
          <select value={repeatingRowBehavior} onChange={(e) => setRepeatingRowBehavior(e.target.value)}>
            <option value="keep_together">Keep Together</option>
            <option value="allow_split">Allow Split</option>
            <option value="smart_split">Smart Split</option>
          </select>
        </div>
        <div className="field">
          <label>Header Repeat Policy</label>
          <select value={headerRepeatPolicy} onChange={(e) => setHeaderRepeatPolicy(e.target.value)}>
            <option value="first_page_only">First Page Only</option>
            <option value="all_pages">All Pages</option>
          </select>
        </div>
        <div className="field">
          <label>Footer Repeat Policy</label>
          <select value={footerRepeatPolicy} onChange={(e) => setFooterRepeatPolicy(e.target.value)}>
            <option value="first_page_only">First Page Only</option>
            <option value="all_pages">All Pages</option>
            <option value="last_page_only">Last Page Only</option>
          </select>
        </div>
      </div>

      <h3>Date &amp; Currency Formatting</h3>
      <div className="row">
        <div className="field">
          <label>Date Format</label>
          <select value={dateFormat} onChange={(e) => setDateFormat(e.target.value)}>
            <option value="">Keep as in source data</option>
            <option value="%Y-%m-%d">2024-02-01 (ISO)</option>
            <option value="%m/%d/%Y">02/01/2024 (MM/DD/YYYY)</option>
            <option value="%d/%m/%Y">01/02/2024 (DD/MM/YYYY)</option>
            <option value="%d-%m-%Y">01-02-2024</option>
            <option value="%d %b">03 Feb (DD MMM)</option>
            <option value="%d %b %Y">03 Feb 2024 (DD MMM YYYY)</option>
            <option value="%b %d, %Y">Feb 01, 2024</option>
            <option value="%B %d, %Y">February 01, 2024</option>
          </select>
        </div>
        <div className="field">
          <label>Currency Symbol</label>
          <input
            type="text" placeholder="$" value={currencySymbol}
            onChange={(e) => setCurrencySymbol(e.target.value)}
            style={{ width: 60 }}
          />
        </div>
        <div className="field">
          <label>Currency Decimal Places</label>
          <input
            type="number" min={0} max={6} value={currencyDecimalPlaces}
            onChange={(e) => setCurrencyDecimalPlaces(Number(e.target.value))}
            style={{ width: 60 }}
          />
        </div>
        <div className="field">
          <label>Currency Thousands Separator</label>
          <select value={currencyThousandsSeparator} onChange={(e) => setCurrencyThousandsSeparator(e.target.value)}>
            <option value=",">Comma (1,234.56)</option>
            <option value=".">Period (1.234.56)</option>
            <option value=" ">Space (1 234.56)</option>
            <option value="">None (1234.56)</option>
          </select>
        </div>
      </div>
      <p className="muted" style={{ marginTop: -6 }}>
        Applies to fields your dataset's schema marks as <code>date</code>/<code>decimal</code>, and to repeating-row
        columns whose name looks like a date or an amount (e.g. <code>transactions.date</code>, <code>transactions.amount</code>).
      </p>

      <h3>Output</h3>
      <div className="field" style={{ maxWidth: 420 }}>
        <label>Output Filename Pattern (optional)</label>
        <input
          type="text"
          placeholder="{customer_name}_{policy_number}"
          value={outputFilenameTemplate}
          onChange={(e) => setOutputFilenameTemplate(e.target.value)}
        />
        <span className="muted">
          Use <code>{"{field}"}</code> tokens from your sample data (e.g. <code>{"{customer_name}"}</code>). Leave blank to use an auto-generated name.
        </span>
      </div>

      <div className="field">
        <label>
          <input type="checkbox" checked={includeReportFile} onChange={(e) => setIncludeReportFile(e.target.checked)} style={{ marginRight: 6 }} />
          Include CSV report file with the output
        </label>
      </div>

      <button onClick={submit} disabled={loading}>{loading ? "Saving..." : "Save Configuration"}</button>
    </div>
  );
}
