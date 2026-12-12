"use client";

import { DragEvent, FormEvent, useRef, useState } from "react";
import { api, Job, RecordingLanguage } from "@/lib/api";
import { errorText, useI18n } from "@/lib/i18n";

const ACCEPTED = ".mp3,.wav,.m4a,.ogg,.flac,.webm,.mp4";
const MAX_MB = 200;

export default function UploadForm({ onUploaded }: { onUploaded: (job: Job) => void }) {
  const { t } = useI18n();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [language, setLanguage] = useState<RecordingLanguage>("auto");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  // "too-large" or the API error itself; translated when shown.
  const [error, setError] = useState<unknown>(null);

  function choose(selected: File | undefined) {
    setError(null);
    if (!selected) return;
    if (selected.size > MAX_MB * 1024 * 1024) {
      setError("too-large");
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
      const job = await api.uploadJob(file, title, language);
      setFile(null);
      setTitle("");
      if (inputRef.current) inputRef.current.value = "";
      onUploaded(job);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>{t("uploadTitle")}</h2>
      {error !== null && (
        <div className="alert error" role="alert">
          {error === "too-large" ? t("fileTooLarge", { mb: MAX_MB }) : errorText(error, t)}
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
            <strong>{t("dropHere")}</strong>
            <p className="muted">{t("dropHint", { mb: MAX_MB })}</p>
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
      <div className="grid-2" style={{ marginTop: 14 }}>
        <div className="field">
          <label htmlFor="title">{t("titleLabel")}</label>
          <input id="title" type="text" value={title} onChange={(e) => setTitle(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="language">{t("languageLabel")}</label>
          <select
            id="language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as RecordingLanguage)}
          >
            <option value="auto">{t("languageAuto")}</option>
            <option value="ar">{t("languageAr")}</option>
            <option value="en">{t("languageEn")}</option>
          </select>
        </div>
      </div>
      <button className="button" type="submit" disabled={!file || busy}>
        {busy ? t("uploading") : t("startTranscription")}
      </button>
    </form>
  );
}
