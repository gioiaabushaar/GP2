"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/insights";
import type { Evidence } from "@/lib/types";
import { EvidenceImage, EvidenceStatus } from "@/components/evidence";
import { Button, Card, EmptyState, ErrorText, Input, PageHeader, Select, Spinner } from "@/components/ui";

export default function ScreenshotReviews() {
  const [status, setStatus] = useState("pending");
  const queue = useQuery({ queryKey: ["evidence-queue", status], queryFn: () => api.evidenceQueue(status || undefined), refetchInterval: 15_000 });

  return (
    <>
      <PageHeader
        title="Screenshot Reviews"
        subtitle="Screenshots students submitted for steps that do not end in a flag. Accepting one marks the challenge solved and awards its points."
        actions={
          <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status" className="w-48">
            <option value="pending">Waiting for review</option>
            <option value="accepted">Accepted</option>
            <option value="rejected">Rejected</option>
            <option value="">All</option>
          </Select>
        }
      />
      <ErrorText error={queue.error} />
      {queue.isPending ? (
        <Spinner />
      ) : !queue.data?.length ? (
        <EmptyState>{status === "pending" ? "Nothing to review right now." : "No screenshots here."}</EmptyState>
      ) : (
        <div className="grid gap-4 xl:grid-cols-2">
          {queue.data.map((e) => (
            <ReviewCard key={e.id} e={e} />
          ))}
        </div>
      )}
    </>
  );
}

function ReviewCard({ e }: { e: Evidence }) {
  const qc = useQueryClient();
  const [feedback, setFeedback] = useState(e.feedback);
  const review = useMutation({
    mutationFn: (decision: "accepted" | "rejected") => api.reviewEvidence(e.id, decision, feedback),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["evidence-queue"] }),
  });

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-white">{e.student?.full_name}</p>
          <p className="text-xs text-muted">
            {e.challenge_title} · {formatDate(e.created_at)}
          </p>
        </div>
        <EvidenceStatus status={e.status} />
      </div>
      {e.note && <p className="mt-2 text-sm">“{e.note}”</p>}
      <div className="mt-3">
        <EvidenceImage id={e.id} className="max-h-72 w-full object-contain" />
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Input value={feedback} onChange={(ev) => setFeedback(ev.target.value)} maxLength={1000} placeholder="Feedback for the student (optional)" aria-label="Feedback" className="min-w-0 flex-1" />
        <Button busy={review.isPending && review.variables === "accepted"} onClick={() => review.mutate("accepted")} disabled={review.isPending}>
          Accept
        </Button>
        <Button variant="dangerGhost" busy={review.isPending && review.variables === "rejected"} onClick={() => review.mutate("rejected")} disabled={review.isPending}>
          Reject
        </Button>
      </div>
      <ErrorText error={review.error} />
    </Card>
  );
}
