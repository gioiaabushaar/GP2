"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/insights";
import type { Evidence } from "@/lib/types";
import { Badge, Button, Card, ErrorText, Input, Spinner } from "./ui";

const MAX_BYTES = 5 * 1024 * 1024;

export function EvidenceStatus({ status }: { status: Evidence["status"] }) {
  if (status === "accepted") return <Badge tone="ok">Accepted</Badge>;
  if (status === "rejected") return <Badge tone="bad">Rejected</Badge>;
  return <Badge tone="warn">Waiting for review</Badge>;
}

/** Loads a screenshot with the login header and shows it; click to open it full size. */
export function EvidenceImage({ id, className = "" }: { id: number; className?: string }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    api
      .evidenceImage(id)
      .then((u) => {
        objectUrl = u;
        if (cancelled) URL.revokeObjectURL(u);
        else setUrl(u);
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id]);
  if (failed) return <span className="text-xs text-bad">Image unavailable</span>;
  if (!url) return <Spinner />;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" title="Open full size">
      {/* eslint-disable-next-line @next/next/no-img-element -- a private blob URL, not a static asset */}
      <img src={url} alt="Submitted screenshot" className={`rounded-md border border-line object-cover ${className}`} />
    </a>
  );
}

/** Student card on the lab page: upload a screenshot of a result and follow its review. */
export function EvidenceUpload({ challengeId }: { challengeId: number }) {
  const qc = useQueryClient();
  const key = ["evidence", challengeId];
  const mine = useQuery({ queryKey: key, queryFn: () => api.myEvidence(challengeId) });
  const [file, setFile] = useState<File | null>(null);
  const [note, setNote] = useState("");
  const [tooBig, setTooBig] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const upload = useMutation({
    mutationFn: () => api.uploadEvidence(challengeId, file!, note),
    onSuccess: () => {
      setFile(null);
      setNote("");
      if (input.current) input.current.value = "";
      qc.invalidateQueries({ queryKey: key });
    },
  });

  return (
    <Card title="Submit Screenshot">
      <p className="-mt-1 mb-3 text-sm text-muted">
        Some steps end in a result, not a flag. Upload a screenshot that shows the command and its output; your instructor reviews it.
      </p>
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (file) upload.mutate();
        }}
      >
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          aria-label="Screenshot file"
          onChange={(e) => {
            const f = e.target.files?.[0] ?? null;
            setTooBig(Boolean(f && f.size > MAX_BYTES));
            setFile(f && f.size <= MAX_BYTES ? f : null);
          }}
          className="block w-full text-sm text-muted file:mr-3 file:rounded-lg file:border-0 file:bg-white/10 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-white hover:file:bg-white/15"
        />
        {tooBig && <p className="text-xs text-bad">That file is larger than 5 MB.</p>}
        <Input value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} placeholder="What does it show? e.g. Task 5: open ports on the lab target" aria-label="Note" />
        <div className="flex items-center gap-3">
          <Button type="submit" variant="secondary" busy={upload.isPending} disabled={!file}>
            Upload Screenshot
          </Button>
          <span className="text-xs text-muted">PNG, JPEG or WebP, up to 5 MB.</span>
        </div>
        <ErrorText error={upload.error} />
      </form>

      {mine.isPending ? (
        <div className="mt-4">
          <Spinner />
        </div>
      ) : (mine.data ?? []).length > 0 ? (
        <ul className="mt-4 space-y-3 border-t border-line pt-4">
          {(mine.data ?? []).map((e) => (
            <li key={e.id} className="flex gap-3">
              <EvidenceImage id={e.id} className="h-16 w-24 shrink-0" />
              <div className="min-w-0 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <EvidenceStatus status={e.status} />
                  <span className="text-xs text-muted">{formatDate(e.created_at)}</span>
                </div>
                {e.note && <p className="mt-1 truncate text-white">{e.note}</p>}
                {e.feedback && <p className="mt-1 text-xs text-muted">Instructor: {e.feedback}</p>}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
      <ErrorText error={mine.error} />
    </Card>
  );
}
