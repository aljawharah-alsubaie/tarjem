"use client";

import { FormEvent, useEffect, useState } from "react";
import { Answer, api, formatTime, Source } from "@/lib/api";
import { errorText, useI18n } from "@/lib/i18n";
import { canSpeak, speak, stopSpeaking } from "@/lib/player";

interface Props {
  jobId: string;
  /** Play only [start, end] and stop. */
  onPlayRange: (start: number, end: number) => void;
  /** Jump to start and keep playing. */
  onSeek: (seconds: number) => void;
  /** The clip currently playing, to highlight it. */
  playingRange: { start: number; end: number } | null;
}

export default function AskPanel({ jobId, onPlayRange, onSeek, playingRange }: Props) {
  const { t } = useI18n();
  const [question, setQuestion] = useState("");
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [speakingId, setSpeakingId] = useState<string | null>(null);

  useEffect(() => {
    api
      .listQuestions(jobId)
      .then((history) => setAnswers([...history].reverse()))
      .catch(() => undefined);
  }, [jobId]);

  // Stop reading aloud when leaving the page.
  useEffect(() => stopSpeaking, []);

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (question.trim().length < 2) return;
    setBusy(true);
    setError(null);
    try {
      const answer = await api.ask(jobId, question.trim());
      setAnswers((previous) => [answer, ...previous]);
      setQuestion("");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  function toggleReading(answer: Answer) {
    if (speakingId === answer.id) {
      stopSpeaking();
      setSpeakingId(null);
      return;
    }
    if (speak(answer.answer, () => setSpeakingId(null))) setSpeakingId(answer.id);
  }

  const isPlaying = (source: Source) =>
    playingRange?.start === source.start && playingRange?.end === source.end;

  return (
    <div>
      <form onSubmit={ask}>
        <div className="field">
          <label htmlFor="question">{t("questionLabel")}</label>
          <textarea
            id="question"
            rows={2}
            dir="auto"
            placeholder={t("questionPlaceholder")}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </div>
        <button className="button" type="submit" disabled={busy || question.trim().length < 2}>
          {busy ? t("asking") : t("ask")}
        </button>
      </form>

      {error !== null && (
        <div className="alert error" style={{ marginTop: 12 }}>
          {errorText(error, t)}
        </div>
      )}

      {answers.map((answer) => (
        <div className="answer" key={answer.id}>
          <div className="question" dir="auto">
            {answer.question}
          </div>
          <p dir="auto">{answer.answer}</p>

          {canSpeak() && (
            <button className="button secondary small" onClick={() => toggleReading(answer)}>
              {speakingId === answer.id ? `■ ${t("stopReading")}` : `🔊 ${t("readAloud")}`}
            </button>
          )}

          {answer.sources.length > 0 && (
            <div className="muted" style={{ marginTop: 10 }}>
              {t("sourcesLabel")}
            </div>
          )}
          {answer.sources.map((source, i) => (
            <div key={i} className={`source ${isPlaying(source) ? "playing" : ""}`}>
              <span className="time">
                [{i + 1}] {formatTime(source.start)} – {formatTime(source.end)}
              </span>
              <div className="quote" dir="auto">
                {source.text}
              </div>
              <div className="source-actions">
                <button
                  className="button small"
                  onClick={() => onPlayRange(source.start, source.end)}
                >
                  ▶ {t("playClip")}
                </button>
                <button className="button secondary small" onClick={() => onSeek(source.start)}>
                  {t("continueFromHere")}
                </button>
              </div>
            </div>
          ))}
          <div className="muted" style={{ marginTop: 6 }}>
            {t("answeredBy", { name: answer.answered_by })}
          </div>
        </div>
      ))}
    </div>
  );
}
