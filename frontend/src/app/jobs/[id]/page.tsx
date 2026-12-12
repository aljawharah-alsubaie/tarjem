"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import AskPanel from "@/components/AskPanel";
import { ProgressBar, StatusBadge } from "@/components/StatusBadge";
import TranscriptView from "@/components/TranscriptView";
import { api, ApiError, formatTime, Job, Transcript } from "@/lib/api";
import { errorText, useI18n } from "@/lib/i18n";

const POLL_MS = 2000;
type Tab = "transcript" | "summary" | "ask";
type Range = { start: number; end: number };

export default function JobPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { t } = useI18n();
  const audioRef = useRef<HTMLAudioElement>(null);
  // When set, playback pauses automatically once it reaches range.end.
  const stopAtRef = useRef<number | null>(null);

  const [job, setJob] = useState<Job | null>(null);
  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [audioSrc, setAudioSrc] = useState<string | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [playingRange, setPlayingRange] = useState<Range | null>(null);
  const [tab, setTab] = useState<Tab>("transcript");
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(async () => {
    try {
      const loaded = await api.getJob(id);
      setJob(loaded);
      if (loaded.status === "completed") setTranscript(await api.getTranscript(id));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) router.push("/login");
      else setError(err);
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

  // Load the audio once, when the job is completed.
  const completed = job?.status === "completed";
  useEffect(() => {
    if (!completed) return;
    let cancelled = false;
    api
      .audioUrl(id)
      .then((url) => {
        if (cancelled) URL.revokeObjectURL(url);
        else setAudioSrc(url);
      })
      .catch((err) => setError(err));
    return () => {
      cancelled = true;
    };
  }, [completed, id]);

  // Release the in-memory audio only when it is replaced or the page closes.
  // (Bug fixed here: the old code released it right after creating it,
  // so the player had nothing left to play.)
  useEffect(() => {
    return () => {
      if (audioSrc) URL.revokeObjectURL(audioSrc);
    };
  }, [audioSrc]);

  function play(start: number, stopAt: number | null) {
    const audio = audioRef.current;
    if (!audio) return;
    stopAtRef.current = stopAt;
    setPlayingRange(stopAt === null ? null : { start, end: stopAt });
    audio.currentTime = start;
    audio.play().catch(() => undefined);
  }

  const seek = (seconds: number) => play(seconds, null);
  const playRange = (start: number, end: number) => play(start, end);

  function onTimeUpdate(audio: HTMLAudioElement) {
    setCurrentTime(audio.currentTime);
    if (stopAtRef.current !== null && audio.currentTime >= stopAtRef.current) {
      audio.pause();
      stopAtRef.current = null;
      setPlayingRange(null);
    }
  }

  async function remove() {
    if (!job || !window.confirm(t("confirmDelete"))) return;
    await api.deleteJob(job.id);
    router.push("/jobs");
  }

  async function retry() {
    if (!job) return;
    setJob(await api.retryJob(job.id));
  }

  if (error !== null) return <div className="alert error">{errorText(error, t)}</div>;
  if (!job) return <p className="muted">{t("loading")}</p>;

  const languageName = job.language === "en" ? t("languageEn") : t("languageAr");

  return (
    <>
      <div className="card">
        <div className="spread">
          <h1 dir="auto">{job.title}</h1>
          <StatusBadge status={job.status} />
        </div>
        <p className="muted">
          {job.original_filename}
          {job.duration_seconds
            ? ` · ${t("duration", { time: formatTime(job.duration_seconds) })}`
            : ""}
          {job.status === "completed" ? ` · ${t("recordingLanguage", { language: languageName })}` : ""}
          {job.model_name ? ` · ${t("modelName", { name: job.model_name })}` : ""}
        </p>

        {running && <ProgressBar progress={job.progress} stage={job.stage} />}

        {job.status === "failed" && (
          <div className="alert error">
            {t("failedPrefix")} {job.error}
            <div style={{ marginTop: 8 }}>
              <button className="button secondary" onClick={retry}>
                {t("retry")}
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
            onTimeUpdate={(e) => onTimeUpdate(e.currentTarget)}
            onPause={() => setPlayingRange(null)}
          />
        )}

        <div className="row" style={{ marginTop: 12 }}>
          {job.status === "completed" && (
            <>
              <button className="button secondary" onClick={() => api.download(job.id, "txt")}>
                {t("downloadText")}
              </button>
              <button className="button secondary" onClick={() => api.download(job.id, "srt")}>
                {t("downloadSrt")}
              </button>
            </>
          )}
          {!running && (
            <button className="button danger" onClick={remove}>
              {t("delete")}
            </button>
          )}
        </div>
      </div>

      {job.status === "completed" && (
        <div className="card">
          <div className="tabs" role="tablist">
            {(
              [
                ["transcript", t("tabTranscript")],
                ["summary", t("tabSummary")],
                ["ask", t("tabAsk")],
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
            <div dir="auto">
              <p>{job.summary || t("noSummary")}</p>
              {job.summary_points && job.summary_points.length > 0 && (
                <>
                  <h3>{t("keyPoints")}</h3>
                  <ul>
                    {job.summary_points.map((point, i) => (
                      <li key={i}>{point}</li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}

          {tab === "ask" && (
            <AskPanel
              jobId={job.id}
              onPlayRange={playRange}
              onSeek={seek}
              playingRange={playingRange}
            />
          )}
        </div>
      )}
    </>
  );
}
