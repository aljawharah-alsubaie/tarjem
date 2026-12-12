"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import AskPanel from "@/components/AskPanel";
import { ProgressBar, StatusBadge } from "@/components/StatusBadge";
import TranscriptView from "@/components/TranscriptView";
import { api, ApiError, formatTime, Job, Transcript } from "@/lib/api";

const POLL_MS = 2000;
type Tab = "transcript" | "summary" | "ask";

export default function JobPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const audioRef = useRef<HTMLAudioElement>(null);

  const [job, setJob] = useState<Job | null>(null);
  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [audioSrc, setAudioSrc] = useState<string | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [tab, setTab] = useState<Tab>("transcript");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const loaded = await api.getJob(id);
      setJob(loaded);
      if (loaded.status === "completed") {
        setTranscript(await api.getTranscript(id));
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) router.push("/login");
      else if (err instanceof ApiError && err.status === 404) setError("التسجيل غير موجود");
      else setError("تعذر تحميل التسجيل");
    }
  }, [id, router]);

  useEffect(() => {
    load();
  }, [load]);

  const running = job?.status === "queued" || job?.status === "processing";
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [running, load]);

  // Load the audio once the job is completed; release the blob URL when leaving.
  useEffect(() => {
    if (job?.status !== "completed" || audioSrc) return;
    let url: string | null = null;
    api
      .audioUrl(id)
      .then((u) => {
        url = u;
        setAudioSrc(u);
      })
      .catch(() => setError("تعذر تحميل الصوت"));
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [job?.status, id, audioSrc]);

  function seek(seconds: number) {
    const audio = audioRef.current;
    if (!audio) return;
    audio.currentTime = seconds;
    audio.play().catch(() => undefined);
  }

  async function remove() {
    if (!job || !window.confirm("حذف التسجيل وكل ما يتعلق به؟")) return;
    await api.deleteJob(job.id);
    router.push("/jobs");
  }

  async function retry() {
    if (!job) return;
    setJob(await api.retryJob(job.id));
  }

  if (error) return <div className="alert error">{error}</div>;
  if (!job) return <p className="muted">جاري التحميل...</p>;

  return (
    <>
      <div className="card">
        <div className="spread">
          <h1>{job.title}</h1>
          <StatusBadge status={job.status} />
        </div>
        <p className="muted">
          {job.original_filename}
          {job.duration_seconds ? ` · المدة ${formatTime(job.duration_seconds)}` : ""}
          {job.model_name ? ` · النموذج ${job.model_name}` : ""}
        </p>

        {running && <ProgressBar progress={job.progress} stage={job.stage} />}

        {job.status === "failed" && (
          <div className="alert error">
            فشلت المعالجة: {job.error}
            <div style={{ marginTop: 8 }}>
              <button className="button secondary" onClick={retry}>
                إعادة المحاولة
              </button>
            </div>
          </div>
        )}

        {audioSrc && (
          <audio
            ref={audioRef}
            className="player"
            controls
            src={audioSrc}
            onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
          />
        )}

        <div className="row" style={{ marginTop: 12 }}>
          {job.status === "completed" && (
            <>
              <button className="button secondary" onClick={() => api.download(job.id, "txt")}>
                تنزيل النص
              </button>
              <button className="button secondary" onClick={() => api.download(job.id, "srt")}>
                تنزيل ملف الترجمة
              </button>
            </>
          )}
          {!running && (
            <button className="button danger" onClick={remove}>
              حذف
            </button>
          )}
        </div>
      </div>

      {job.status === "completed" && (
        <div className="card">
          <div className="tabs" role="tablist">
            {(
              [
                ["transcript", "النص"],
                ["summary", "الملخص"],
                ["ask", "اسأل التسجيل"],
              ] as [Tab, string][]
            ).map(([key, label]) => (
              <button
                key={key}
                role="tab"
                aria-selected={tab === key}
                className={`tab ${tab === key ? "active" : ""}`}
                onClick={() => setTab(key)}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "transcript" && transcript && (
            <TranscriptView segments={transcript.segments} currentTime={currentTime} onSeek={seek} />
          )}

          {tab === "summary" && (
            <div>
              <p>{job.summary || "ما فيه ملخص."}</p>
              {job.summary_points && job.summary_points.length > 0 && (
                <>
                  <h3>أهم النقاط</h3>
                  <ul>
                    {job.summary_points.map((point, i) => (
                      <li key={i}>{point}</li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}

          {tab === "ask" && <AskPanel jobId={job.id} onSeek={seek} />}
        </div>
      )}
    </>
  );
}
