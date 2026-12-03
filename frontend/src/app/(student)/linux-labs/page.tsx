
"use client";

import { useQuery } from "@tanstack/react-query";
import { tokenStore } from "@/lib/api";

import {
  Badge,
  Button,
  ButtonLink,
  Card,
  EmptyState,
  ErrorText,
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
};

async function fetchLinuxCatalog(): Promise<LinuxChallenge[]> {
  const token = tokenStore.get();

  if (!token) {
    throw new Error("Please log in to access Linux Labs.");
  }

  let response: Response;

  try {
    response = await fetch("/api/linux-labs/catalog", {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      cache: "no-store",
    });
  } catch {
    throw new Error(
      "Cannot connect to the NEXIS backend. Please check that the server is running."
    );
  }

  if (response.status === 401) {
    throw new Error(
      "Your session has expired. Please log in again."
    );
  }

  if (response.status === 403) {
    throw new Error(
      "You do not have permission to access Linux Labs."
    );
  }

  if (!response.ok) {
    throw new Error(
      `Unable to load Linux Labs (HTTP ${response.status}).`
    );
  }

  const data: unknown = await response.json();

  if (!Array.isArray(data)) {
    throw new Error(
      "Invalid Linux Labs response from the server."
    );
  }

  return data as LinuxChallenge[];
}

export default function LinuxLabsPage() {
  const catalog = useQuery({
    queryKey: ["linux-labs", "catalog"],
    queryFn: fetchLinuxCatalog,
    retry: false,
    staleTime: 30_000,
  });

  const challenges = catalog.data ?? [];

  return (
    <>
      {/* Page Header */}
      <PageHeader
        title="Linux Labs"
        subtitle="Practice Linux fundamentals in isolated lab environments."
        actions={
          <Button
            variant="secondary"
            busy={catalog.isFetching}
            onClick={() => catalog.refetch()}
          >
            Refresh
          </Button>
        }
      />

      {/* Introduction */}
      <div className="mb-6">
        <Card title="Linux Learning Environment">
          <p className="text-sm leading-6 text-muted">
            Learn essential Linux commands through practical,
            hands-on challenges. Complete checkpoints and
            monitor your learning progress.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <Badge>Docker Sandbox</Badge>
            <Badge>Automatic Grading</Badge>
            <Badge>Checkpoint Progress</Badge>
          </div>

          <p className="mt-4 text-xs text-muted">
            Checkpoint points are currently part of the
            Linux Labs pilot and are not yet integrated
            with the official CTF leaderboard.
          </p>
        </Card>
      </div>

      {/* Available Challenges Heading */}
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-white">
          Available Challenges
        </h2>

        {!catalog.isPending && !catalog.isError && (
          <Badge tone="muted">
            {challenges.length}{" "}
            {challenges.length === 1 ? "Challenge" : "Challenges"}
          </Badge>
        )}
      </div>

      {/* API Error */}
      <ErrorText error={catalog.error} />

      {/* Loading / Error / Empty States */}
      {catalog.isPending ? (
        <div className="flex justify-center py-10">
          <Spinner />
        </div>
      ) : catalog.isError ? null : challenges.length === 0 ? (
        <EmptyState>
          No Linux challenges are currently available.
          Please check the Linux Labs catalog configuration.
        </EmptyState>
      ) : (
        /* Challenge Cards */
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {challenges.map((challenge) => (
            <Card key={challenge.id}>
              <div className="flex h-full flex-col">
                {/* Challenge Title and Difficulty */}
                <div className="flex items-start justify-between gap-3">
                  <h3 className="text-lg font-semibold text-white">
                    {challenge.title}
                  </h3>

                  <Badge
                    tone={difficultyTone(challenge.difficulty)}
                  >
                    {challenge.difficulty}
                  </Badge>
                </div>

                {/* Challenge Description */}
                <p className="mt-3 text-sm leading-6 text-muted">
                  Practice Linux file and directory operations,
                  then verify your work through automatic
                  checkpoints.
                </p>

                {/* Checkpoint List */}
                <div className="mt-5">
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
                    Checkpoints
                  </p>

                  <div className="flex flex-wrap gap-2">
                    {challenge.stages.map((stage) => (
                      <Badge key={stage} tone="muted">
                        {stage}
                      </Badge>
                    ))}
                  </div>
                </div>

                {/* Challenge Information */}
                <div className="mt-5 space-y-3 border-t border-line pt-4">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted">
                      Proposed Points
                    </span>

                    <span className="font-semibold text-accent">
                      {challenge.points_proposed}
                    </span>
                  </div>

                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted">
                      Total Checkpoints
                    </span>

                    <span className="font-semibold text-white">
                      {challenge.stages.length}
                    </span>
                  </div>
                </div>

                {/* Open Lab Button */}
                <div className="mt-auto pt-5">
                  <ButtonLink
                    href={`/linux-labs/${challenge.id}`}
                    className="w-full"
                  >
                    Open Lab
                  </ButtonLink>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
