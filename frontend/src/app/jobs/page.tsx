"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ProgressBar, StatusBadge } from "@/components/StatusBadge";
import UploadForm from "@/components/UploadForm";
import { api, ApiError, formatTime, getToken, JobSummary } from "@/lib/api";

const POLL_MS = 3000;

export default function JobsPage() {
  const router = useRouter();
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const result = await api.listJobs();
      setJobs(result.items);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) router.push("/login");
      else setError("تعذر تحميل التسجيلات");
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
      <h1>تسجيلاتي</h1>
      <UploadForm onUploaded={() => load()} />

      <section className="card">
        <h2>كل التسجيلات</h2>
        {error && <div className="alert error">{error}</div>}
        {jobs === null && !error && <p className="muted">جاري التحميل...</p>}
        {jobs?.length === 0 && <p className="muted">ما فيه تسجيلات للحين. ارفع أول تسجيل من فوق.</p>}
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
                {new Date(job.created_at).toLocaleString("ar-SA")}
                {job.duration_seconds ? ` · المدة ${formatTime(job.duration_seconds)}` : ""}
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
