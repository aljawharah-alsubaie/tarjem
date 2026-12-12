"use client";

import { useEffect, useRef } from "react";
import { formatTime, Segment } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface Props {
  segments: Segment[];
  currentTime: number;
  onSeek: (seconds: number) => void;
}

// Each sentence is a button: clicking it jumps the player to that moment.
// The sentence being played is highlighted and kept in view.
export default function TranscriptView({ segments, currentTime, onSeek }: Props) {
  const { t } = useI18n();
  const activeRef = useRef<HTMLButtonElement>(null);
  const activeIndex = segments.findIndex((s) => currentTime >= s.start && currentTime < s.end);

  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [activeIndex]);

  if (segments.length === 0) return <p className="muted">{t("noSpeech")}</p>;

  return (
    <div className="segments">
      {segments.map((segment, i) => (
        <button
          key={segment.index}
          ref={i === activeIndex ? activeRef : undefined}
          className={`segment ${i === activeIndex ? "active" : ""}`}
          onClick={() => onSeek(segment.start)}
          title={t("playFromHere")}
        >
          <span className="time">{formatTime(segment.start)}</span>
          {/* dir="auto": an English transcript reads left-to-right even in the Arabic UI */}
          <span dir="auto">{segment.text}</span>
        </button>
      ))}
    </div>
  );
}
