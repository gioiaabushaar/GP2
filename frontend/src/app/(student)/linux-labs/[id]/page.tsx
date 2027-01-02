
"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { LinuxTerminal } from "@/components/linux-terminal";
import { MentorChat } from "@/components/mentor-chat";
import { tokenStore } from "@/lib/api";
import {
  Badge,
  Button,
  ButtonLink,
  Card,
  ErrorText,
  Notice,
  PageHeader,
  Spinner,
  difficultyTone,
} from "@/components/ui";

type LinuxChallenge = {
  id: number;
  title: string;
  difficulty: string;
  points_proposed: number;
  stages: string[];
  tasks: Record<string, string>;
  samples: Record<string, string>;
  practice: string[];
  mentor: boolean;
};

type LabStart = {
  session_id: number;
  status: string;
  expires_at: string;
  stages: string[];
  note: string;
};

type ActiveLab = {
  session_id: number;
  challenge_id: number;
  expires_at: string;
};

type LabProgress = {
  session_id: number;
  status: string;
  completed: string[];
  points_proposed: number;
  possible_points: number;
  all_complete: boolean;
  note: string;
};

type CheckResult = {
  stage: string;
  pass: boolean;
  already_passed: boolean;
  points_new: number;
  note: string;
  cleanup_pending: boolean;
};

async function linuxRequest<T>(
  path: string,
  method: "GET" | "POST" | "DELETE" = "GET"
): Promise<T> {
  const token = tokenStore.get();

  if (!token) {
    throw new Error("Please log in again.");
  }

  let response: Response;

  try {
    response = await fetch(`/api/linux-labs${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
      },
      cache: "no-store",
    });
  } catch {
    throw new Error("Unable to connect to the NEXIS backend.");
  }

  if (!response.ok) {
    let message = `Request failed (HTTP ${response.status}).`;

    try {
      const body: { detail?: string } = await response.json();

      if (typeof body.detail === "string") {
        message = body.detail;
      }
    } catch {
      // Keep the HTTP error when no JSON body is available.
    }

    throw new Error(message);
  }

  return (await response.json()) as T;
}

export default function LinuxLabDetailsPage() {
  const params = useParams<{ id: string }>();
  const challengeId = Number(params.id);

  const validId =
    Number.isSafeInteger(challengeId) && challengeId > 0;

  const storageKey = `nexis.linux.session.${challengeId}`;

  const [savedId, setSavedId] = useState<number | null>(null);
  const [sessionLoaded, setSessionLoaded] = useState(false);
  const [lastCheck, setLastCheck] = useState<CheckResult | null>(null);
  const [stopMessage, setStopMessage] = useState("");

  useEffect(() => {
    if (!validId) {
      setSessionLoaded(true);
      return;
    }

    const saved = window.sessionStorage.getItem(storageKey);
    const id = saved ? Number(saved) : null;

    setSavedId(
      id && Number.isSafeInteger(id) && id > 0 ? id : null
    );

    setSessionLoaded(true);
  }, [storageKey, validId]);

  const catalog = useQuery({
    queryKey: ["linux-labs", "catalog"],
    queryFn: () =>
      linuxRequest<LinuxChallenge[]>("/catalog"),
    enabled: validId,
    retry: false,
  });

  const challenge = catalog.data?.find(
    (item) => item.id === challengeId
  );

  // The server knows which lab is running, even if this tab was closed or is a new browser.
  // The saved id only keeps the result of a finished lab on screen.
  const active = useQuery({
    queryKey: ["linux-labs", "active"],
    queryFn: () =>
      linuxRequest<ActiveLab | null>("/active"),
    enabled: validId,
    refetchOnMount: "always",
    retry: false,
  });

  const activeHere =
    active.data?.challenge_id === challengeId
      ? active.data
      : null;
  const sessionId = activeHere?.session_id ?? savedId;
  const expiresAt = activeHere?.expires_at ?? null;

  const progress = useQuery({
    queryKey: ["linux-labs", "progress", sessionId],
    queryFn: () =>
      linuxRequest<LabProgress>(`/${sessionId}/progress`),
    enabled: sessionLoaded && sessionId !== null,
    retry: false,
  });

  async function refreshLab() {
    // Keep showing this lab's result after it stops being the active one.
    if (sessionId) {
      window.sessionStorage.setItem(storageKey, String(sessionId));
      setSavedId(sessionId);
    }
    await Promise.all([active.refetch(), progress.refetch()]);
  }

  const startLab = useMutation({
    mutationFn: () =>
      linuxRequest<LabStart>(
        `/start/${challengeId}`,
        "POST"
      ),
    onSuccess: async (data) => {
      window.sessionStorage.setItem(
        storageKey,
        String(data.session_id)
      );
      setSavedId(data.session_id);
      setLastCheck(null);
      setStopMessage("");
      await active.refetch();
    },
  });

  const checkStage = useMutation({
    mutationFn: (stage: string) =>
      linuxRequest<CheckResult>(
        `/${sessionId}/check/${stage}`,
        "POST"
      ),
    onSuccess: async (result) => {
      setLastCheck(result);
      await refreshLab();
    },
  });

  const stopLab = useMutation({
    mutationFn: () =>
      linuxRequest<{ status: string }>(
        `/${sessionId}`,
        "DELETE"
      ),
    onSuccess: async (data) => {
      setStopMessage(`Lab status: ${data.status}`);
      await refreshLab();
    },
  });

  if (!validId) {
    return <Notice tone="bad">Invalid challenge ID.</Notice>;
  }

  if (catalog.isPending) {
    return <Spinner />;
  }

  if (catalog.isError) {
    return <ErrorText error={catalog.error} />;
  }

  if (!challenge) {
    return (
      <Notice tone="bad">
        Linux challenge not found in the catalog.
      </Notice>
    );
  }

  const completed = progress.data?.completed ?? [];
  const status = progress.data?.status ?? "not started";
  const running = status === "running";
  const finished = status === "completed";
  const canLaunch =
    sessionLoaded &&
    active.isSuccess &&
    (sessionId === null || (progress.isSuccess && !running));

  const currentPoints = progress.data?.points_proposed ?? 0;
  const possiblePoints =
    progress.data?.possible_points ??
    challenge.points_proposed;

  const percentage =
    possiblePoints > 0
      ? Math.min(100, (currentPoints / possiblePoints) * 100)
      : 0;

  const isBusy =
    startLab.isPending ||
    stopLab.isPending ||
    checkStage.isPending;

  return (
    <>
      <PageHeader
        title={challenge.title}
        subtitle="Linux Labs / Interactive Challenge"
        actions={
          <ButtonLink
            href="/linux-labs"
            variant="secondary"
          >
            Back to Linux Labs
          </ButtonLink>
        }
      />

      <div className="mb-6 flex flex-wrap gap-2">
        <Badge tone={difficultyTone(challenge.difficulty)}>
          {challenge.difficulty}
        </Badge>

        <Badge>Linux</Badge>

        <Badge tone="muted">
          {challenge.stages.length} Checkpoints
        </Badge>

        <Badge tone={finished ? "ok" : "muted"}>
          {status}
        </Badge>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card title="Lab Environment">
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm text-muted">
                    Session
                  </p>

                  <p className="mt-1 font-semibold text-white">
                    {sessionId ? `#${sessionId}` : "Not started"}
                  </p>
                </div>

                <div>
                  <p className="text-sm text-muted">
                    Status
                  </p>

                  <Badge
                    tone={
                      running ? "ok" :
                      finished ? "ok" : "muted"
                    }
                  >
                    {status}
                  </Badge>
                </div>
              </div>

              {expiresAt && (
                <p className="text-sm text-muted">
                  Session expiry:{" "}
                  {new Date(expiresAt).toLocaleString()}
                </p>
              )}

              {canLaunch && (
                <Button
                  busy={startLab.isPending}
                  disabled={isBusy}
                  onClick={() => startLab.mutate()}
                >
                  {sessionId ? "Start Again" : "Launch Linux Lab"}
                </Button>
              )}

              {sessionId && running && (
                <Button
                  variant="danger"
                  busy={stopLab.isPending}
                  disabled={isBusy}
                  onClick={() => stopLab.mutate()}
                >
                  Stop Linux Lab
                </Button>
              )}

              <ErrorText error={active.error} />
              <ErrorText error={startLab.error} />
              <ErrorText error={stopLab.error} />
              <ErrorText error={progress.error} />

              {stopMessage && (
                <Notice tone="info">{stopMessage}</Notice>
              )}

              {finished && (
                <Notice tone="ok">
                  All Linux checkpoints completed.
                  The lab session is finished.
                </Notice>
              )}
            </div>
          </Card>

          {sessionId && running && (
            <Card title="Terminal">
              <LinuxTerminal
                key={sessionId}
                sessionId={sessionId}
                onClosed={() => void refreshLab()}
              />
            </Card>
          )}

          {challenge.practice.length > 0 && (
            <Card title="Warm-up (not graded)">
              <ul className="list-disc space-y-2 pl-5 text-sm leading-6 text-muted">
                {challenge.practice.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ul>
            </Card>
          )}

          <Card title="Challenge Checkpoints">
            <p className="mb-4 text-sm leading-6 text-muted">
              Check each step before you start the next one.
              Later steps may move or remove the files that
              earlier checkpoints look for.
            </p>

            <div className="space-y-4">
              {challenge.stages.map((stage, index) => {
                const passed = completed.includes(stage);

                return (
                  <div
                    key={stage}
                    className="rounded-lg border border-line bg-panel p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/5 text-sm font-bold text-white">
                          {index + 1}
                        </span>

                        <div>
                          <h3 className="font-semibold text-white">
                            {stage}
                          </h3>

                          <p className="mt-1 text-sm text-muted">
                            {challenge.tasks[stage] ??
                              "Complete the checkpoint instructions."}
                          </p>
                        </div>
                      </div>

                      <Badge tone={passed ? "ok" : "muted"}>
                        {passed ? "Passed" : "Pending"}
                      </Badge>
                    </div>

                    {challenge.samples[stage] && (
                      <pre className="mt-4 overflow-x-auto rounded-lg border border-line bg-[#05080f] p-3 text-xs leading-5 text-white">
                        {challenge.samples[stage]}
                      </pre>
                    )}

                    <div className="mt-4 flex justify-end">
                      <Button
                        variant="secondary"
                        disabled={
                          !running ||
                          passed ||
                          isBusy
                        }
                        busy={
                          checkStage.isPending &&
                          checkStage.variables === stage
                        }
                        onClick={() =>
                          checkStage.mutate(stage)
                        }
                      >
                        {passed ? "Completed" : `Check ${stage}`}
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-4 space-y-3">
              <ErrorText error={checkStage.error} />

              {lastCheck && (
                <Notice tone={lastCheck.pass ? "ok" : "warn"}>
                  {lastCheck.stage}:{" "}
                  {lastCheck.pass ? "PASS" : "NOT PASSED"}.
                  {" "}
                  {lastCheck.note}
                  {lastCheck.cleanup_pending &&
                    " Container cleanup is pending."}
                </Notice>
              )}
            </div>
          </Card>
        </div>

        <div className="space-y-4">
          <Card title="Learning Progress">
            <div className="space-y-4">
              <div className="flex items-end justify-between">
                <div>
                  <p className="text-sm text-muted">
                    Proposed Points
                  </p>

                  <p className="mt-1 text-3xl font-bold text-accent">
                    {currentPoints}
                    <span className="text-base text-muted">
                      {" "}/ {possiblePoints}
                    </span>
                  </p>
                </div>

                <Badge tone={finished ? "ok" : "muted"}>
                  {Math.round(percentage)}%
                </Badge>
              </div>

              <div className="h-3 overflow-hidden rounded-full bg-panel">
                <div
                  className="h-full rounded-full bg-accent transition-all"
                  style={{ width: `${percentage}%` }}
                />
              </div>

              <p className="text-sm text-muted">
                {completed.length} of{" "}
                {challenge.stages.length} checkpoints completed
              </p>

              <Button
                variant="secondary"
                disabled={!sessionId || progress.isFetching}
                busy={progress.isFetching}
                onClick={() => progress.refetch()}
              >
                Refresh Progress
              </Button>
            </div>
          </Card>

          {challenge.mentor && (
            <MentorChat challengeId={challengeId} onHint={() => undefined} />
          )}

          <Card title="Scoring Information">
            <p className="text-sm leading-6 text-muted">
              Linux checkpoint points are part of
              the pilot grading system.
              They are not yet included in the
              official CTF leaderboard.
            </p>
          </Card>
        </div>
      </div>
    </>
  );
}
