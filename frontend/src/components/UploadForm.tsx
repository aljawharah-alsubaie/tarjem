"use client";

import { DragEvent, FormEvent, useRef, useState } from "react";
import { api, ApiError, Job } from "@/lib/api";

const ACCEPTED = ".mp3,.wav,.m4a,.ogg,.flac,.webm,.mp4";
const MAX_MB = 200;

export default function UploadForm({ onUploaded }: { onUploaded: (job: Job) => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function choose(selected: File | undefined) {
    setError(null);
    if (!selected) return;
    if (selected.size > MAX_MB * 1024 * 1024) {
      setError(`الملف أكبر من ${MAX_MB} ميجا`);
      return;
    }
    setFile(selected);
    if (!title) setTitle(selected.name.replace(/\.[^.]+$/, ""));
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    choose(event.dataTransfer.files[0]);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const job = await api.uploadJob(file, title);
      setFile(null);
      setTitle("");
      if (inputRef.current) inputRef.current.value = "";
      onUploaded(job);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "تعذر رفع الملف");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>رفع تسجيل جديد</h2>
      {error && (
        <div className="alert error" role="alert">
          {error}
        </div>
      )}
      <div
        className={`dropzone ${dragging ? "active" : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
      >
        {file ? (
          <strong>{file.name}</strong>
        ) : (
          <>
            <strong>اسحب الملف هنا أو اضغط للاختيار</strong>
            <p className="muted">صوت أو فيديو، حتى {MAX_MB} ميجا</p>
          </>
        )}
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED}
          hidden
          onChange={(e) => choose(e.target.files?.[0])}
        />
      </div>
      <div className="field" style={{ marginTop: 14 }}>
        <label htmlFor="title">العنوان</label>
        <input id="title" type="text" value={title} onChange={(e) => setTitle(e.target.value)} />
      </div>
      <button className="button" type="submit" disabled={!file || busy}>
        {busy ? "جاري الرفع..." : "ابدأ التفريغ"}
      </button>
    </form>
  );
}
