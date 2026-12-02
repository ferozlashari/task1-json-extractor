"use client";
import { useEffect, useState } from "react";
import { API } from "../lib/api";

export default function Home() {
  const [docType, setDocType] = useState("invoice");
  const [provider, setProvider] = useState("gemini");
  const [text, setText] = useState("");
  const [samples, setSamples] = useState({});
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(`${API}/api/samples`)
      .then((r) => r.json())
      .then(setSamples)
      .catch(() => setError("Cannot reach the backend. Is it running on port 8000?"));
  }, []);

  async function run() {
    setLoading(true); setError(""); setResult(null);
    try {
      const res = await fetch(`${API}/api/extract`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ doc_type: docType, provider, text }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Invalid request");
      setResult(body);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const json = result ? JSON.stringify(result.data, null, 2) : "";
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([json], { type: "application/json" }));
    a.download = `${docType}.json`;
    a.click();
  };

  return (
    <div className="wrap">
      <h1>Structured JSON Extractor</h1>
      <p className="sub">Paste messy invoice or resume text. The AI returns JSON that is checked against a strict schema.</p>

      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <label>Document <select value={docType} onChange={(e) => setDocType(e.target.value)}>
            <option value="invoice">Invoice</option><option value="resume">Resume</option></select></label>
          <label>AI provider <select value={provider} onChange={(e) => setProvider(e.target.value)}>
            <option value="gemini">Gemini</option><option value="openai">OpenAI</option></select></label>
          <button onClick={() => setText(samples[docType] || "")}>Load sample</button>
        </div>
        <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste unstructured text here..." />
        <div className="row" style={{ marginTop: 12 }}>
          <button className="primary" onClick={run} disabled={loading || text.trim().length < 10}>
            {loading ? "Extracting..." : "Extract JSON"}
          </button>
          {error && <span className="err">{error}</span>}
        </div>
      </div>

      {result && (
        <div className="card">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
            <h2 style={{ margin: 0 }}>Validated result <span className="ok">✓ passed after {result.attempts} attempt(s)</span></h2>
            <div className="row">
              <button onClick={() => navigator.clipboard.writeText(json)}>Copy</button>
              <button onClick={download}>Download .json</button>
            </div>
          </div>
          {docType === "invoice" && result.data.line_items && (
            <table style={{ marginBottom: 12 }}>
              <thead><tr><th>Item</th><th>Qty</th><th>Unit price</th><th>Total</th></tr></thead>
              <tbody>{result.data.line_items.map((it, i) => (
                <tr key={i}><td>{it.description}</td><td>{it.quantity}</td><td>{it.unit_price}</td><td>{it.total}</td></tr>
              ))}</tbody>
            </table>
          )}
          <pre>{json}</pre>
        </div>
      )}
    </div>
  );
}
