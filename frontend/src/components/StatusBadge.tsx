import { JobStage, JobStatus, STAGE_LABELS, STATUS_LABELS } from "@/lib/api";

export function StatusBadge({ status }: { status: JobStatus }) {
  return <span className={`badge ${status}`}>{STATUS_LABELS[status]}</span>;
}

export function ProgressBar({ progress, stage }: { progress: number; stage: JobStage }) {
  const percent = Math.round(progress * 100);
  return (
    <div>
      <div className="spread muted">
        <span>{STAGE_LABELS[stage]}</span>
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
