"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ProgressBar, StatusBadge } from "@/components/StatusBadge";
import UploadForm from "@/components/UploadForm";
import { api, ApiError, formatTime, getToken, JobSummary } from "@/lib/api";
import { errorText, useI18n } from "@/lib/i18n";

const POLL_MS = 3000;

export default function JobsPage() {
  const router = useRouter();
  const { t, formatDate } = useI18n();
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(async () => {
    try {
      const result = await api.listJobs();
      setJobs(result.items);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) router.push("/login");
      else setError(err);
    }
  }, [router]);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    load();
  }, [load, router]);

  // Poll while any job is still running, so progress updates on its own.
  const running = jobs?.some((j) => j.status === "queued" || j.status === "processing");
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [running, load]);

  return (
    <>
      <h1>{t("myRecordings")}</h1>
      <UploadForm onUploaded={() => load()} />

      <section className="card">
        <h2>{t("allRecordings")}</h2>
        {error !== null && <div className="alert error">{errorText(error, t)}</div>}
        {jobs === null && error === null && <p className="muted">{t("loading")}</p>}
        {jobs?.length === 0 && <p className="muted">{t("emptyList")}</p>}
        <ul className="job-list">
          {jobs?.map((job) => (
            <li key={job.id}>
              <div className="spread">
                <Link href={`/jobs/${job.id}`}>
                  <strong>{job.title}</strong>
                </Link>
                <StatusBadge status={job.status} />
              </div>
              <div className="muted">
                {formatDate(job.created_at)}
                {job.duration_seconds
                  ? ` · ${t("duration", { time: formatTime(job.duration_seconds) })}`
                  : ""}
              </div>
              {(job.status === "queued" || job.status === "processing") && (
                <ProgressBar progress={job.progress} stage={job.stage} />
              )}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
