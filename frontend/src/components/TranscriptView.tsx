"use client";

import { useEffect, useRef } from "react";
import { formatTime, Segment } from "@/lib/api";

interface Props {
  segments: Segment[];
  currentTime: number;
  onSeek: (seconds: number) => void;
}

// Each sentence is a button: clicking it jumps the player to that moment.
// The sentence being played is highlighted and kept in view.
export default function TranscriptView({ segments, currentTime, onSeek }: Props) {
  const activeRef = useRef<HTMLButtonElement>(null);
  const activeIndex = segments.findIndex((s) => currentTime >= s.start && currentTime < s.end);

  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [activeIndex]);

  if (segments.length === 0) return <p className="muted">ما فيه كلام في هذا التسجيل.</p>;

  return (
    <div className="segments">
      {segments.map((segment, i) => (
        <button
          key={segment.index}
          ref={i === activeIndex ? activeRef : undefined}
          className={`segment ${i === activeIndex ? "active" : ""}`}
          onClick={() => onSeek(segment.start)}
          title="شغّل من هنا"
        >
          <span className="time">{formatTime(segment.start)}</span>
          <span>{segment.text}</span>
        </button>
      ))}
    </div>
  );
}
