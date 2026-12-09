"use client";

import { useState } from "react";
import { Button, Card, Notice } from "./ui";

export function ForensicIntegrity() {
  const [file, setFile] = useState<File | null>(null);
  const [digest, setDigest] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function calculate() {
    if (!file) return;
    setBusy(true);
    setError("");
    setDigest("");
    try {
      if (!globalThis.crypto?.subtle) throw new Error("Use localhost or HTTPS for the hash calculator.");
      if (file.size > 20 * 1024 * 1024) throw new Error("Select a file smaller than 20 MB.");
      const bytes = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
      setDigest(Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join(""));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to calculate hash.");
    } finally { setBusy(false); }
  }
  return <Card title="DF-001 | Evidence Workbench">
    <p className="mb-3 text-sm text-muted">Download both files. Preserve the evidence and compare its SHA-256 with the original reference.</p>
    <div className="mb-4 flex flex-wrap gap-3">
      <a className="text-accent underline" href="/forensics/df-001/evidence.txt" download>Download evidence.txt</a>
      <a className="text-accent underline" href="/forensics/df-001/original_hash.txt" download>Download original_hash.txt</a>
    </div>
    <label className="block text-sm text-white" htmlFor="df-evidence">Select a local file for SHA-256 analysis</label>
    <input id="df-evidence" type="file" disabled={busy} className="my-3 block w-full text-sm text-muted" onChange={e => { setFile(e.target.files?.[0] ?? null); setDigest(""); setError(""); }} />
    <Button onClick={calculate} busy={busy} disabled={!file}>Calculate SHA-256</Button>
    {error && <div className="mt-3"><Notice tone="bad">{error}</Notice></div>}
    {digest && <div className="mt-3 rounded-lg border border-line p-3"><p className="text-xs text-muted">Calculated SHA-256</p><output className="break-all font-mono text-sm text-white">{digest}</output></div>}
    <p className="mt-3 text-sm text-muted">Compare the two hashes yourself, then submit using the format NEXIS&#123;status_digest&#125;. Files are analyzed locally in your browser.</p>
  </Card>;
}
