import { useEffect, useState } from 'react';
import { advisoryText, humanEvent } from '../utils/clinicalLanguage';
import { api } from '../services/api';
import type { AuditEvent, Examination, PriorityLevel } from '../types/vigil';

export interface PriorityActions {
  onSetPriority: (exam: Examination, level: PriorityLevel, reason: string) => Promise<void>;
  onAcknowledge: (exam: Examination) => Promise<void>;
}
const labels: Record<PriorityLevel,string> = {
  unassigned: 'Unassigned', routine: 'Routine', urgent: 'Urgent', emergency: 'Emergency',
};
const colors: Record<PriorityLevel,string> = {
  unassigned: 'bg-[#e9eef1] text-[#455966]', routine: 'bg-[#dcefeb] text-[#175c56]',
  urgent: 'bg-[#fff1d9] text-[#855112]', emergency: 'bg-[#fbe0da] text-[#91321f]',
};
export function PriorityBadge({ exam }: { exam: Examination }) {
  const level = exam.priority_level ?? 'unassigned';
  return <span className={`inline-flex rounded-md px-2 py-0.5 text-[12px] font-medium ${colors[level]}`}>
    {labels[level]}{level === 'emergency' && exam.review_status === 'pending' && !exam.emergency_acknowledged_at ? ' · unacknowledged' : ''}
  </span>;
}
const localTime = (value: string) => new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : value+'Z').toLocaleString();

export function ClinicalPriorityPanel({ exam, disabled, onSetPriority, onAcknowledge }: PriorityActions & {
  exam: Examination; disabled: boolean;
}) {
  const [level, setLevel] = useState<PriorityLevel>(exam.priority_level);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [historyOpen, setHistoryOpen] = useState(false);
  const [history, setHistory] = useState<AuditEvent[]>([]);
  const [historyError, setHistoryError] = useState('');
  const [historyLoading, setHistoryLoading] = useState(false);
  useEffect(() => {
    setLevel(exam.priority_level);
    setReason('');
  }, [exam.id, exam.priority_version, exam.priority_level]);
  useEffect(() => {
    if (!historyOpen) return;
    let active = true;
    setHistoryLoading(true); setHistoryError('');
    api.priorityHistory(exam.id).then(rows => { if (active) setHistory(rows); })
      .catch(e => { if (active) setHistoryError(e instanceof Error ? e.message : 'History unavailable'); })
      .finally(() => { if (active) setHistoryLoading(false); });
    return () => { active = false; };
  }, [historyOpen, exam.id, exam.priority_version, exam.review_status]);
  const run = async (action: () => Promise<void>) => {
    setBusy(true); setError('');
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : 'Action failed'); }
    finally { setBusy(false); }
  };
  const locked = disabled || busy || exam.review_status !== 'pending';
  return <section className="space-y-3 rounded-lg border border-[#dce5e9] bg-[#f7fafb] p-4 text-[#172e3d]">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="font-semibold text-[#172e3d]">Clinical priority</h3>
      <PriorityBadge exam={exam} />
    </div>
    <p className="text-[12px]">Set the review priority yourself. AI scores do not determine urgency. The app does not send emergency alerts.</p>
    {exam.priority_reason && <p className="break-words text-sm"><strong>Last reason:</strong> {exam.priority_reason}</p>}
    {exam.priority_updated_at && <p className="text-xs">Assigned {localTime(exam.priority_updated_at)}</p>}
    {exam.priority_level === 'emergency' && <div className="space-y-2 rounded-lg border border-[#edb0a5] bg-[#fff2ef] p-3 text-sm text-[#91321f]">
      <p>{exam.review_status === 'reviewed' ? 'Review completed' : exam.emergency_acknowledged_at ? 'Emergency acknowledged — still prioritized until reviewed or changed.' : 'Emergency awaiting acknowledgement.'}</p>
      {exam.emergency_acknowledged_at && <p className="text-xs">{localTime(exam.emergency_acknowledged_at)}</p>}
      {exam.review_status === 'pending' && !exam.emergency_acknowledged_at && <button type="button" disabled={locked}
        onClick={() => void run(() => onAcknowledge(exam))} className="rounded-lg bg-[#963d16] px-3 py-2 font-medium text-white disabled:opacity-50">Acknowledge emergency</button>}
    </div>}
    {!!exam.review_advisories?.length && <div className="clinic-notice warn">
      <p className="font-medium text-sm">Review checks needing attention</p>
      <ul className="mt-1 list-disc space-y-1 pl-4 text-xs">{exam.review_advisories.map(r => <li key={r}>{advisoryText(r)}</li>)}</ul>
      <p className="mt-2 text-xs">These concerns do not assign or increase clinical priority automatically.</p>
    </div>}
    {exam.review_status === 'pending' && <form className="space-y-2" onSubmit={e => {
      e.preventDefault();
      if (level === exam.priority_level || !reason.trim()) return;
      if ((level === 'emergency' || exam.priority_level === 'emergency') &&
          !window.confirm('Confirm explicit emergency priority change for this research case?')) return;
      void run(() => onSetPriority(exam, level, reason.trim()));
    }}>
      <label className="block text-sm">Assign priority
        <select value={level} disabled={locked} onChange={e => setLevel(e.target.value as PriorityLevel)}
          className="mt-1 clinic-field w-full">
          {Object.entries(labels).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label className="block text-sm">Reason for change
        <textarea required maxLength={500} rows={2} value={reason} disabled={locked} onChange={e => setReason(e.target.value)}
          placeholder="Record rationale without patient identifiers" className="mt-1 clinic-field w-full" />
      </label>
      <button type="submit" disabled={locked || level === exam.priority_level || !reason.trim()}
        className="clinic-btn clinic-btn-primary w-full">Save priority</button>
    </form>}
    {error && <p role="alert" className="text-sm text-[#a23228]">{error}</p>}
    <details onToggle={e => setHistoryOpen(e.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-medium">Priority history (latest 100)</summary>
      {historyLoading && <p className="mt-2 text-xs">Loading history…</p>}
      {historyError && <p role="alert" className="mt-2 text-xs text-[#a23228]">{historyError}</p>}
      {!historyLoading && !historyError && historyOpen && <ul className="mt-2 max-h-60 space-y-2 overflow-auto text-xs">
        {history.length === 0 && <li>No priority actions recorded.</li>}
        {history.map(event => <li key={event.id} className="break-words rounded-lg bg-white border border-[#dce5e9] p-2">
          <p className="font-medium text-[#172e3d]">{humanEvent(event.event_type)} {typeof event.details.level === 'string' ? '· '+event.details.level : ''}</p>
          <p>{localTime(event.created_at)}</p>
          {typeof event.details.reason === 'string' && <p>{event.details.reason}</p>}
          {typeof event.details.decision_reason === 'string' && <p>{event.details.decision_reason}</p>}
        </li>)}
      </ul>}
    </details>
  </section>;
}
