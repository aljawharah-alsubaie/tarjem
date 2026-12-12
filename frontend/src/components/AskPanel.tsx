"use client";

import { FormEvent, useEffect, useState } from "react";
import { Answer, api, ApiError, formatTime } from "@/lib/api";

interface Props {
  jobId: string;
  onSeek: (seconds: number) => void;
}

export default function AskPanel({ jobId, onSeek }: Props) {
  const [question, setQuestion] = useState("");
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listQuestions(jobId)
      .then((history) => setAnswers([...history].reverse()))
      .catch(() => undefined);
  }, [jobId]);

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
      setError(err instanceof ApiError ? err.message : "تعذر إرسال السؤال");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <form onSubmit={ask}>
        <div className="field">
          <label htmlFor="question">سؤالك عن التسجيل</label>
          <textarea
            id="question"
            rows={2}
            placeholder="مثلاً: وش اتفقوا عليه بخصوص موعد التسليم؟"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </div>
        <button className="button" type="submit" disabled={busy || question.trim().length < 2}>
          {busy ? "يدوّر على الإجابة..." : "اسأل"}
        </button>
      </form>

      {error && (
        <div className="alert error" style={{ marginTop: 12 }}>
          {error}
        </div>
      )}

      {answers.map((answer) => (
        <div className="answer" key={answer.id}>
          <div className="question">{answer.question}</div>
          <p>{answer.answer}</p>
          {answer.sources.length > 0 && <div className="muted">المصادر في التسجيل:</div>}
          {answer.sources.map((source, i) => (
            <button
              key={i}
              className="source"
              onClick={() => onSeek(source.start)}
              title="اسمع هذا الجزء"
            >
              <span className="time">
                [{i + 1}] {formatTime(source.start)} – {formatTime(source.end)}
              </span>
              <div>{source.text}</div>
            </button>
          ))}
          <div className="muted" style={{ marginTop: 6 }}>
            المجيب: {answer.answered_by}
          </div>
        </div>
      ))}
    </div>
  );
}
