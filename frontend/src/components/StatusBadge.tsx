"use client";

import { JobStage, JobStatus } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function StatusBadge({ status }: { status: JobStatus }) {
  const { t } = useI18n();
  return <span className={`badge ${status}`}>{t(`status_${status}`)}</span>;
}

export function ProgressBar({ progress, stage }: { progress: number; stage: JobStage }) {
  const { t } = useI18n();
  const percent = Math.round(progress * 100);
  return (
    <div>
      <div className="spread muted">
        <span>{t(`stage_${stage}`)}</span>
        <span>{percent}%</span>
      </div>
      <div
        className="progress"
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
}
