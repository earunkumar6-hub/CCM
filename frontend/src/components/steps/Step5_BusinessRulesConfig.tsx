import { useEffect, useState } from "react";
import { apiClient } from "../../api/client";
import type { BusinessRule } from "../../types";
import { ErrorAlert, SuccessAlert } from "../shared/Alerts";
import FileUploadZone from "../shared/FileUploadZone";

interface Props {
  templateId: string;
  onRulesChange: (rules: BusinessRule[]) => void;
}

interface SuggestedRule {
  ruleName: string;
  ruleType: string;
  condition: { operator: "AND" | "OR"; clauses: { field: string; operator: string; value: unknown; dataType: string }[] };
  action: { actionType: string; targetField: string; actionValue?: unknown; calculationFormula?: string | null };
  priority: number;
  isActive: boolean;
  explanation?: string;
}

const RULE_TYPES = ["conditional_display", "calculation", "formatting", "validation", "conditional_text"];
const OPERATORS = ["equals", "not_equals", "greater_than", "less_than", "contains", "starts_with", "in_list", "is_empty"];
const ACTION_TYPES = ["show_field", "hide_field", "apply_format", "calculate", "set_text", "apply_style"];

function summarizeRule(r: Pick<SuggestedRule, "condition" | "action">): string {
  const clauses = r.condition.clauses.length
    ? r.condition.clauses.map((c) => `${c.field} ${c.operator} ${c.value ?? ""}`).join(` ${r.condition.operator} `)
    : "always";
  const then = r.action.actionType === "calculate"
    ? `calculate ${r.action.targetField} = ${r.action.calculationFormula}`
    : `${r.action.actionType} ${r.action.targetField}`;
  return `IF ${clauses} -> ${then}`;
}

function emptyRule(templateId: string): BusinessRule {
  return {
    templateId,
    ruleName: "",
    ruleType: "conditional_display",
    condition: { operator: "AND", clauses: [{ field: "", operator: "equals", value: "", dataType: "string" }] },
    action: { actionType: "show_field", targetField: "", actionValue: "", calculationFormula: "" },
    priority: 1,
    isActive: true,
  };
}

export default function Step5_BusinessRulesConfig({ templateId, onRulesChange }: Props) {
  const [rules, setRules] = useState<BusinessRule[]>([]);
  const [draft, setDraft] = useState<BusinessRule>(emptyRule(templateId));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importSummary, setImportSummary] = useState<string | null>(null);

  const [documentType, setDocumentType] = useState("Monthly Account Statement");
  const [industry, setIndustry] = useState("Banking");
  const [suggesting, setSuggesting] = useState(false);
  const [suggestions, setSuggestions] = useState<SuggestedRule[]>([]);
  const [selectedSuggestions, setSelectedSuggestions] = useState<Set<number>>(new Set());
  const [suggestionsJsonText, setSuggestionsJsonText] = useState("");
  const [unmappedConditionalBlocks, setUnmappedConditionalBlocks] = useState<string[]>([]);

  useEffect(() => {
    apiClient.get<BusinessRule[]>(`/business-rules/${templateId}`).then((res) => {
      setRules(res.data);
      onRulesChange(res.data);
    }).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [templateId]);

  async function saveRule() {
    if (!draft.ruleName || !draft.action.targetField) {
      setError("Rule name and target field are required.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const res = await apiClient.post<BusinessRule>("/business-rules/create", draft);
      const updated = [...rules, res.data];
      setRules(updated);
      onRulesChange(updated);
      setDraft(emptyRule(templateId));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function applyRulesFromText(text: string): Promise<{ imported: number; total: number; failures: string[] }> {
    const parsed = JSON.parse(text);
    const items: Partial<BusinessRule>[] = Array.isArray(parsed) ? parsed : [parsed];
    if (items.length === 0) throw new Error("No rules to apply.");

    const imported: BusinessRule[] = [];
    const failures: string[] = [];

    for (const item of items) {
      if (!item.ruleName || !item.ruleType || !item.action?.targetField) {
        failures.push(`${item.ruleName ?? "(unnamed rule)"}: missing ruleName, ruleType, or action.targetField`);
        continue;
      }
      const payload: BusinessRule = {
        templateId,
        ruleName: item.ruleName,
        ruleType: item.ruleType,
        condition: item.condition ?? { operator: "AND", clauses: [] },
        action: item.action,
        priority: item.priority ?? 1,
        isActive: item.isActive ?? true,
      };
      try {
        const res = await apiClient.post<BusinessRule>("/business-rules/create", payload);
        imported.push(res.data);
      } catch (e) {
        failures.push(`${item.ruleName}: ${(e as Error).message}`);
      }
    }

    if (imported.length > 0) {
      const updated = [...rules, ...imported];
      setRules(updated);
      onRulesChange(updated);
    }
    return { imported: imported.length, total: items.length, failures };
  }

  async function importRulesFile(file: File) {
    setImporting(true);
    setError(null);
    setImportSummary(null);
    try {
      const text = await file.text();
      const { imported, total, failures } = await applyRulesFromText(text);
      setImportSummary(
        `Imported ${imported} of ${total} rule(s).` +
        (failures.length > 0 ? ` Skipped: ${failures.join("; ")}` : "")
      );
    } catch (e) {
      setError(`Could not read rules file: ${(e as Error).message}`);
    } finally {
      setImporting(false);
    }
  }

  async function suggestRules() {
    setSuggesting(true);
    setError(null);
    setImportSummary(null);
    try {
      const res = await apiClient.post<{ suggestedRules: SuggestedRule[]; unmappedConditionalBlocks: string[]; droppedCount: number }>(
        "/business-rules/suggest",
        { templateId, documentType, industry }
      );
      setSuggestions(res.data.suggestedRules);
      setUnmappedConditionalBlocks(res.data.unmappedConditionalBlocks);
      setSelectedSuggestions(new Set());
      setSuggestionsJsonText("[]");
      if (res.data.suggestedRules.length === 0) {
        setImportSummary("AI found no clearly-justified rules to suggest from this data.");
      } else if (res.data.droppedCount > 0) {
        setImportSummary(`${res.data.droppedCount} suggestion(s) were dropped automatically for being incomplete or ambiguous (e.g. no concrete message text).`);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSuggesting(false);
    }
  }

  function toggleSuggestion(idx: number) {
    const next = new Set(selectedSuggestions);
    if (next.has(idx)) next.delete(idx);
    else next.add(idx);
    setSelectedSuggestions(next);
    const chosen = suggestions.filter((_, i) => next.has(i));
    setSuggestionsJsonText(JSON.stringify(chosen, null, 2));
  }

  async function applySuggestions() {
    setImporting(true);
    setError(null);
    setImportSummary(null);
    try {
      const { imported, total, failures } = await applyRulesFromText(suggestionsJsonText);
      setImportSummary(
        `Applied ${imported} of ${total} selected rule(s).` +
        (failures.length > 0 ? ` Skipped: ${failures.join("; ")}` : "")
      );
      setSuggestions([]);
      setSelectedSuggestions(new Set());
      setSuggestionsJsonText("");
    } catch (e) {
      setError(`Could not apply selected rules: ${(e as Error).message}`);
    } finally {
      setImporting(false);
    }
  }

  async function removeRule(ruleId?: string) {
    if (!ruleId) return;
    await apiClient.delete(`/business-rules/${ruleId}`);
    const updated = rules.filter((r) => r.ruleId !== ruleId);
    setRules(updated);
    onRulesChange(updated);
  }

  return (
    <div className="card">
      <h2>Step 5 · Business Rules Configuration</h2>
      <p className="muted">Define conditional display, calculation, and formatting rules (all optional — skip if not needed).</p>

      {error && <ErrorAlert message={error} />}
      {importSummary && <SuccessAlert message={importSummary} />}

      <h3>Suggest Rules from Data (AI)</h3>
      <p className="muted" style={{ marginTop: -6 }}>
        AI reads your data schema and a few sample records (customer identity fields are masked before anything is sent) and proposes candidate rules. Nothing is applied automatically — check the ones you want below, then Apply.
      </p>
      <div className="row">
        <div className="field">
          <label>Document Type</label>
          <input type="text" value={documentType} onChange={(e) => setDocumentType(e.target.value)} />
        </div>
        <div className="field">
          <label>Industry</label>
          <input type="text" value={industry} onChange={(e) => setIndustry(e.target.value)} />
        </div>
      </div>
      <button onClick={suggestRules} disabled={suggesting}>{suggesting ? "Analyzing data..." : "Suggest Rules from Data"}</button>

      {suggestions.length > 0 && (
        <div style={{ marginTop: 16 }}>
          {unmappedConditionalBlocks.length > 0 && (
            <p className="muted">
              Template blocks with no rule yet: {unmappedConditionalBlocks.join(", ")}
            </p>
          )}
          {suggestions.map((s, idx) => (
            <label key={idx} className="row" style={{ alignItems: "flex-start", gap: 8, padding: "6px 0", borderBottom: "1px solid var(--color-border)", cursor: "pointer" }}>
              <input type="checkbox" checked={selectedSuggestions.has(idx)} onChange={() => toggleSuggestion(idx)} style={{ marginTop: 4 }} />
              <div>
                <strong>{s.ruleName}</strong> <span className="muted">({s.ruleType}, priority {s.priority})</span>
                <div className="muted">{summarizeRule(s)}</div>
                {s.explanation && <div className="muted" style={{ fontStyle: "italic" }}>{s.explanation}</div>}
              </div>
            </label>
          ))}

          <h4 style={{ marginTop: 12 }}>Selected Rules JSON ({selectedSuggestions.size})</h4>
          <p className="muted" style={{ marginTop: -6 }}>Reflects your checkbox selection — edit values here directly if needed before applying.</p>
          <textarea
            value={suggestionsJsonText}
            onChange={(e) => setSuggestionsJsonText(e.target.value)}
            rows={10}
            style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }}
          />
          <button onClick={applySuggestions} disabled={importing || selectedSuggestions.size === 0}>
            {importing ? "Applying..." : `Apply Selected Rules (${selectedSuggestions.size})`}
          </button>
        </div>
      )}

      <h3 style={{ marginTop: 24 }}>Import from JSON</h3>
      <p className="muted" style={{ marginTop: -6 }}>
        Upload a JSON file — an array of rule objects (<code>ruleName</code>, <code>ruleType</code>, <code>condition</code>, <code>action</code>, <code>priority</code>, <code>isActive</code>). Rules are added to this template; a <code>templateId</code> in the file is ignored.
      </p>
      <FileUploadZone
        label={importing ? "Importing rules..." : "Drop a business rules JSON file here, or click to browse"}
        accept=".json,application/json"
        onFileSelected={importRulesFile}
      />

      <h3 style={{ marginTop: 24 }}>Existing Rules</h3>
      {rules.length === 0 && <div className="muted">No rules configured yet.</div>}
      {rules.map((r) => (
        <div key={r.ruleId} className="row" style={{ alignItems: "center", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid var(--color-border)" }}>
          <div>
            <strong>{r.ruleName}</strong> <span className="muted">({r.ruleType}, priority {r.priority})</span>
            <div className="muted">
              IF {r.condition.clauses.map((c) => `${c.field} ${c.operator} ${c.value}`).join(` ${r.condition.operator} `)}
              {" -> "}{r.action.actionType} {r.action.targetField}
            </div>
          </div>
          <button className="secondary" onClick={() => removeRule(r.ruleId)}>Remove</button>
        </div>
      ))}

      <h3 style={{ marginTop: 20 }}>Add a Rule</h3>
      <div className="row">
        <div className="field">
          <label>Rule Name</label>
          <input type="text" value={draft.ruleName} onChange={(e) => setDraft({ ...draft, ruleName: e.target.value })} />
        </div>
        <div className="field">
          <label>Rule Type</label>
          <select value={draft.ruleType} onChange={(e) => setDraft({ ...draft, ruleType: e.target.value })}>
            {RULE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </div>
        <div className="field">
          <label>Priority</label>
          <input type="number" value={draft.priority} onChange={(e) => setDraft({ ...draft, priority: Number(e.target.value) })} style={{ width: 60 }} />
        </div>
      </div>

      <h3>Condition</h3>
      <div className="row">
        <div className="field">
          <label>Field</label>
          <input type="text" value={draft.condition.clauses[0].field}
            onChange={(e) => setDraft({ ...draft, condition: { ...draft.condition, clauses: [{ ...draft.condition.clauses[0], field: e.target.value }] } })} />
        </div>
        <div className="field">
          <label>Operator</label>
          <select value={draft.condition.clauses[0].operator}
            onChange={(e) => setDraft({ ...draft, condition: { ...draft.condition, clauses: [{ ...draft.condition.clauses[0], operator: e.target.value }] } })}>
            {OPERATORS.map((o) => <option key={o} value={o}>{o}</option>)}
          </select>
        </div>
        <div className="field">
          <label>Value</label>
          <input type="text" value={String(draft.condition.clauses[0].value ?? "")}
            onChange={(e) => setDraft({ ...draft, condition: { ...draft.condition, clauses: [{ ...draft.condition.clauses[0], value: e.target.value }] } })} />
        </div>
      </div>

      <h3>Action</h3>
      <div className="row">
        <div className="field">
          <label>Action Type</label>
          <select value={draft.action.actionType} onChange={(e) => setDraft({ ...draft, action: { ...draft.action, actionType: e.target.value } })}>
            {ACTION_TYPES.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
        </div>
        <div className="field">
          <label>Target Field</label>
          <input type="text" value={draft.action.targetField} onChange={(e) => setDraft({ ...draft, action: { ...draft.action, targetField: e.target.value } })} />
        </div>
        {draft.action.actionType === "calculate" ? (
          <div className="field">
            <label>Formula (e.g. {"${AMOUNT} * ${RATE}"})</label>
            <input type="text" value={draft.action.calculationFormula ?? ""} onChange={(e) => setDraft({ ...draft, action: { ...draft.action, calculationFormula: e.target.value } })} style={{ width: 220 }} />
          </div>
        ) : (
          <div className="field">
            <label>Value</label>
            <input type="text" value={String(draft.action.actionValue ?? "")} onChange={(e) => setDraft({ ...draft, action: { ...draft.action, actionValue: e.target.value } })} />
          </div>
        )}
      </div>

      <button onClick={saveRule} disabled={saving}>{saving ? "Saving..." : "Add Rule"}</button>
    </div>
  );
}
