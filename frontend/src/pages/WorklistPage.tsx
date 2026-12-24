import { useMemo, useRef, useState } from 'react';
import { ArrowRight, RefreshCw, Upload, FolderUp, Search, ClipboardList, AlertTriangle, ShieldCheck, CheckCircle2, Database, Trash2, SlidersHorizontal, X } from 'lucide-react';
import { ClinicalPriorityPanel, PriorityBadge, type PriorityActions } from '../components/ClinicalPriorityPanel';
import { Badge, Metric, Pager, Radiograph } from '../components/ui/ClinicalUI';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { BODY_PARTS, regionLabel, confirmedChest, findingScore } from '../types/vigil';
import type { BodyPart, DashboardStats, Examination, QueueResponse, ReviewHistoryItem } from '../types/vigil';
import { fmtWait } from '../utils/format';
import { caseAssessment, decisionText, formatScore } from '../utils/clinicalLanguage';

interface WorklistPageProps extends PriorityActions {
  stats: DashboardStats | null; queue: QueueResponse | null; cases: Examination[]; reviews: ReviewHistoryItem[];
  selectedId: number | null; filterStatus: 'all' | 'pending' | 'reviewed'; search: string; currentPage: number;
  loading: boolean; busyAction: string | null; error: string | null;
  onFilterChange: (v: 'all' | 'pending' | 'reviewed') => void; onSearchChange: (q: string) => void; onPageChange: (page: number) => void;
  onSelect: (id: number) => void; onOpenStudio: (id: number) => void; onUploadSingle: (file: File, part: BodyPart) => void;
  onUploadBatch: (files: FileList, part: BodyPart) => void; onImportSamples: () => void; onImportDemonstration?: () => void; onResetDemo?: () => void;
  onReviewSuggested: (id: number) => void; onOverrideReview: (id: number) => void; onRefresh: () => void; onClearAll?: () => void;
}

export function WorklistPage(p: WorklistPageProps) {
  const [bodyPart, setBodyPart] = useState<BodyPart>('chest');
  const [uploadOpen, setUploadOpen] = useState(false);
  const [priorityModalOpen, setPriorityModalOpen] = useState(false);
  const [attentionOnly, setAttentionOnly] = useState(false);
  const single = useRef<HTMLInputElement>(null), batch = useRef<HTMLInputElement>(null);
  const disabled = !!p.busyAction;

  const queueById = useMemo(() => {
    const m = new Map<number, { position: number; reason: string }>();
    for (const q of p.queue?.entries ?? []) {
      m.set(q.examination.id, { position: q.position, reason: q.decision_reason });
    }
    return m;
  }, [p.queue]);

  const ordered = useMemo(
    () => (p.queue ? [...p.queue.entries.map(e => e.examination), ...p.cases.filter(c => c.review_status === 'reviewed')] : p.cases),
    [p.queue, p.cases]
  );

  const rows = useMemo(
    () => ordered.filter(e =>
      (p.filterStatus === 'all' || e.review_status === p.filterStatus) &&
      (!attentionOnly || (e.review_status === 'pending' && (e.needs_manual_review || e.prediction?.status !== 'available' || e.priority_level === 'emergency' || e.priority_level === 'urgent'))) &&
      [e.case_code, e.original_filename, e.dataset_name ?? '', regionLabel(e.body_part)].some(v => v.toLowerCase().includes(p.search.trim().toLowerCase()))
    ),
    [ordered, p.filterStatus, p.search, attentionOnly]
  );

  const pages = Math.max(1, Math.ceil(rows.length / 10)), page = Math.max(1, Math.min(p.currentPage, pages));
  const selected = ordered.find(e => e.id === p.selectedId) ?? ordered[0];
  const next = p.queue?.next_suggested;
  const cap = p.queue?.bypass_cap;
  const stats = p.stats;
  const urgentOrEmergency = (stats?.emergency_pending ?? 0) + (stats?.urgent_pending ?? 0);

  return <div className="space-y-4">
    <div className="page-heading">
      <div><h1>Radiology worklist</h1></div>
      <div className="flex flex-wrap items-center gap-2">
        <input ref={single} type="file" accept="image/png,image/jpeg" hidden onChange={e => { const f = e.target.files?.[0]; if (f) p.onUploadSingle(f, bodyPart); e.target.value = ''; }} />
        <input ref={batch} type="file" accept="image/png,image/jpeg" multiple hidden onChange={e => { if (e.target.files?.length) p.onUploadBatch(e.target.files, bodyPart); e.target.value = ''; }} />
        <button className="clinic-btn clinic-btn-primary" disabled={disabled} onClick={() => setUploadOpen(v => !v)} aria-expanded={uploadOpen}><Upload size={16} />Upload X-ray</button>
        <button className="clinic-btn" disabled={disabled} onClick={() => batch.current?.click()}><FolderUp size={16} />Batch upload</button>
        {p.onImportDemonstration && <button className="clinic-btn" disabled={disabled || p.loading} onClick={p.onImportDemonstration}><Database size={16} />{p.busyAction === 'import_demo' ? 'Loading demo cases…' : 'Load demo cases'}</button>}
        <button className="clinic-btn" disabled={p.loading || disabled} onClick={p.onRefresh}><RefreshCw size={16} className={p.loading ? 'animate-spin' : ''} />Refresh</button>
      </div>
    </div>

    {uploadOpen && <section className="clinic-card card-pad space-y-3" aria-label="Upload examinations">
      <div className="flex justify-between items-center gap-4">
        <h2 className="clinic-section-title">Upload de-identified X-ray</h2>
        <button className="clinic-btn" onClick={() => setUploadOpen(false)}>Close</button>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1">
          <span className="block text-sm font-medium">Body part</span>
          <select className="clinic-field" value={bodyPart} disabled={disabled} onChange={e => setBodyPart(e.target.value as BodyPart)}>
            {BODY_PARTS.map(x => <option key={x} value={x}>{regionLabel(x)}{x === 'chest' ? ' (frontal)' : ''}</option>)}
          </select>
        </label>
        <button className="clinic-btn clinic-btn-primary" disabled={disabled} onClick={() => single.current?.click()}><Upload size={16} />Select PNG / JPEG</button>
        <button className="clinic-btn" disabled={disabled} onClick={() => batch.current?.click()}><FolderUp size={16} />Select batch</button>
      </div>
    </section>}

    {p.busyAction && <div className="clinic-notice" role="status">{p.busyAction === 'import_demo' ? 'Importing 40 real NIH demonstration X-rays and running inference…' : 'Working on your request…'}</div>}
    {p.error && <div className="clinic-notice danger" role="alert"><strong>Request failed.</strong> {p.error}</div>}

    <div className="clinic-metrics">
      <Metric label="Awaiting review" value={stats?.total_pending ?? '—'} icon={<ClipboardList size={16} />} detail={stats ? `${stats.total_reviewed} reviewed` : 'Waiting for data'} />
      <Metric label="Urgent/Emergency" value={stats ? urgentOrEmergency : '—'} icon={<AlertTriangle size={16} />} tone={stats?.emergency_pending ? '#9b3027' : undefined} detail={stats ? `${stats.emergency_unacknowledged} unacknowledged` : 'Waiting for data'} />
      <Metric label="AI flagged" value={stats?.flagged_pending ?? '—'} icon={<CheckCircle2 size={16} />} detail={stats ? 'Eligible for promotion' : 'Waiting for data'} />
      <Metric label="Manual review" value={stats?.manual_review_pending ?? '—'} icon={<ShieldCheck size={16} />} detail={stats ? 'Reliability check attention' : 'Waiting for data'} />
    </div>

    {!!stats?.emergency_unacknowledged && <div role="status" className="clinic-notice danger"><strong>{stats.emergency_unacknowledged} emergency case(s) need acknowledgement.</strong> Select the case and acknowledge it.</div>}

    <div className="clinic-grid">
      <div className="space-y-4">
        <section className="clinic-card border-l-4 border-l-[#176b70] bg-[#f7fbfa] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <Badge tone="teal">Suggested next</Badge>
            <div className="min-w-0">
              <div className="font-semibold text-[#172e3d] truncate">
                {next ? `${next.examination.case_code} · ${regionLabel(next.examination.body_part)}` : p.loading ? 'Checking worklist…' : 'No pending examinations'}
              </div>
              {next && <div className="clinic-muted text-xs truncate">{decisionText(next.decision_reason)}</div>}
            </div>
          </div>
          {next && <button className="clinic-btn clinic-btn-primary !min-h-[36px] !py-1.5" onClick={() => p.onOpenStudio(next.examination.id)}>Open examination <ArrowRight size={15} /></button>}
        </section>

        <section className="clinic-card overflow-hidden">
          <div className="card-pad space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="clinic-section-title">Examinations</h2>
                <span className="clinic-muted text-xs">
                  {stats ? `Average wait: ${fmtWait(stats.avg_wait_seconds)} · ${stats.protected_pending} protected` : 'Research prototype only'}
                </span>
              </div>
              <Badge>{stats ? (stats.model_available ? 'Chest AI ready' : 'Chest AI unavailable') : 'Status unavailable'}</Badge>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <label className="flex items-center gap-2 clinic-field flex-1 min-w-[170px]">
                <Search size={16} className="text-[#647a85]" />
                <input className="min-w-0 w-full outline-none" aria-label="Search examinations" placeholder="Search case ID, file, body part…" value={p.search} onChange={e => p.onSearchChange(e.target.value)} />
              </label>
              <div className="clinic-tabs" aria-label="Filter examination status">
                {(['all', 'pending', 'reviewed'] as const).map(f => <button type="button" key={f} aria-pressed={p.filterStatus === f} onClick={() => { setAttentionOnly(false); p.onFilterChange(f); }}>{f === 'all' ? 'All' : f === 'pending' ? 'Pending' : 'Reviewed'}</button>)}
              </div>
            </div>
            <label className="flex items-center gap-2 text-sm text-[#536975]">
              <input type="checkbox" checked={attentionOnly} onChange={e => { setAttentionOnly(e.target.checked); if (e.target.checked) p.onFilterChange('pending'); p.onPageChange(1); }} />
              Only cases needing attention
            </label>
          </div>

          <div className="clinic-scroll">
            <table className="clinic-table">
              <thead><tr><th>Position</th><th>Case ID</th><th>Priority</th><th>Review status</th><th>Wait</th><th>Protection</th></tr></thead>
              <tbody>
                {rows.slice((page - 1) * 10, page * 10).map(e => {
                  const a = caseAssessment(e);
                  const q = queueById.get(e.id);
                  const statusLabel = e.review_status === 'reviewed' ? 'Reviewed' : e.is_flagged ? 'AI flagged' : e.needs_manual_review ? 'Manual review' : 'Pending';
                  const statusTone = e.review_status === 'reviewed' ? 'neutral' : e.is_flagged ? 'blue' : e.needs_manual_review ? 'amber' : 'neutral';
                  return <tr key={e.id} className={selected?.id === e.id ? 'selected' : ''}>
                    <td className="tabular-nums font-medium">{q ? `#${q.position}` : '—'}</td>
                    <td>
                      <button className="text-left hover:underline font-semibold" aria-pressed={selected?.id === e.id} onClick={() => p.onSelect(e.id)}>{e.case_code}</button>
                      <span className="block text-xs font-normal text-[#59717d]">{regionLabel(e.body_part)}</span>
                    </td>
                    <td><PriorityBadge exam={e} /></td>
                    <td>
                      <div className="flex items-center gap-1.5">
                        <Badge tone={statusTone}>{statusLabel}</Badge>
                        {a.label === 'Needs attention' && statusLabel !== 'Manual review' && <Badge tone="amber">Needs attention</Badge>}
                        {q?.reason && <InfoTooltip text={decisionText(q.reason)} label={`Queue decision for ${e.case_code}`} />}
                      </div>
                    </td>
                    <td className="tabular-nums whitespace-nowrap">{fmtWait(e.wait_seconds)}</td>
                    <td className="whitespace-nowrap">
                      {e.is_protected && e.review_status === 'pending'
                        ? <span className="inline-flex items-center gap-1"><Badge tone="blue">Protected</Badge><InfoTooltip text={`Protected (${e.protection_reason === 'waiting_time' ? '600s wait limit' : `bypass cap ${e.bypass_count}/${cap ?? 2}`})`} label={`Protection details for ${e.case_code}`} /></span>
                        : <span className="tabular-nums clinic-muted text-xs">{e.bypass_count}{cap != null ? `/${cap}` : ''}</span>}
                    </td>
                  </tr>;
                })}
              </tbody>
            </table>
          </div>

          {!rows.length && <div className="clinic-empty">
            <ClipboardList size={30} />
            <h3 className="clinic-section-title">{p.loading ? 'Loading examinations…' : p.cases.length ? 'No matching examinations' : 'No examinations yet'}</h3>
            <p className="clinic-muted mt-1">{p.cases.length ? 'Try changing the search or filters.' : 'Upload a de-identified chest X-ray or load the 40 demonstration cases.'}</p>
            {!p.cases.length && !p.loading && <div className="flex flex-wrap gap-2 justify-center mt-4">
              {p.onImportDemonstration && <button className="clinic-btn clinic-btn-primary" onClick={p.onImportDemonstration} disabled={disabled}><Database size={16} />Load demo cases</button>}
              <button className="clinic-btn" onClick={() => setUploadOpen(true)} disabled={disabled}><Upload size={16} />Upload X-ray</button>
            </div>}
          </div>}
          <Pager page={page} pages={pages} onChange={p.onPageChange}>{rows.length} examination(s)</Pager>
        </section>

        <section className="clinic-card card-pad">
          <details>
            <summary className="clinic-section-title">Review history <span className="clinic-muted">({p.reviews.length})</span></summary>
            <div className="mt-4 space-y-3">{p.reviews.length ? p.reviews.map(r => <div key={r.id} className="border-b border-[#e2e9ed] pb-2"><div className="flex gap-3 justify-between"><strong>{r.case_code}</strong><span className="clinic-muted">{new Date(r.reviewed_at).toLocaleString()}</span></div><p className="text-sm">{decisionText(r.decision_reason)}</p><p className="clinic-muted">{r.action_type === 'manual_override' ? 'Clinician selected case outside the suggestion' : 'Suggested review'} · {r.prior_bypass_count} previous overtakes{r.displaced_case_codes?.length ? ' · Passed: ' + r.displaced_case_codes.join(', ') : ''}</p></div>) : <p className="clinic-muted">No completed reviews recorded.</p>}</div>
          </details>
        </section>

        <section className="clinic-card card-pad">
          <details>
            <summary className="text-sm font-semibold text-[#526975]">Maintenance &amp; demo reset</summary>
            <p className="clinic-muted mt-3">Routine AI promotions are capped at {cap ?? 2} overtakes or {p.queue ? fmtWait(p.queue.wait_protection_seconds) : '10m'} waiting. Clinician priorities take precedence.</p>
            {p.onResetDemo && <button className="clinic-btn clinic-btn-danger mt-3" onClick={p.onResetDemo} disabled={disabled}><Trash2 size={15} />Reset demo cases</button>}
          </details>
        </section>
      </div>

      <aside className="clinic-card card-pad space-y-4 clinic-sticky">
        {selected ? <>
          <div className="flex justify-between items-start gap-2">
            <div>
              <h2 className="text-xl font-semibold">{selected.case_code}</h2>
              <p className="clinic-muted text-xs">{regionLabel(selected.body_part)} · {fmtWait(selected.wait_seconds)} wait</p>
            </div>
            <PriorityBadge exam={selected} />
          </div>

          <Radiograph key={selected.id + ':' + selected.image_url} src={selected.image_url} alt={'Radiograph ' + selected.case_code} />

          {selected.priority_level === 'emergency' && !selected.emergency_acknowledged_at && (
            <div role="status" className="clinic-notice danger space-y-2">
              <p><strong>Emergency priority awaiting acknowledgement.</strong></p>
              <button className="clinic-btn clinic-btn-primary w-full" disabled={disabled} onClick={() => p.onAcknowledge(selected)}>Acknowledge emergency</button>
            </div>
          )}

          {selected.review_advisories?.length > 0 && (
            <div className="clinic-notice warn text-xs space-y-1">
              <strong>Needs attention:</strong>
              {selected.review_advisories.slice(0, 2).map((adv, i) => <div key={i}>{adv}</div>)}
            </div>
          )}

          <dl className="clinic-dl">
            <div>
              <dt>Calibrated score {selected.prediction?.calibration_version ? `(${selected.prediction.calibration_version})` : ''}</dt>
              <dd>{formatScore(selected.prediction?.calibrated_pneumothorax_score ?? null)}</dd>
            </div>
            <div>
              <dt>{confirmedChest(selected) ? 'Raw Pneumothorax score' : 'Regional score'}</dt>
              <dd>{formatScore(selected.prediction?.status === 'available' ? findingScore(selected) : null)}</dd>
            </div>
          </dl>

          <button className="clinic-btn clinic-btn-primary w-full" onClick={() => p.onOpenStudio(selected.id)}>Open examination <ArrowRight size={16} /></button>

          <div className="flex gap-2">
            <button className="clinic-btn flex-1" onClick={() => setPriorityModalOpen(true)}><SlidersHorizontal size={15} />Change priority</button>
          </div>

          <details className="clinic-details">
            <summary>Model &amp; queue details</summary>
            <dl className="clinic-dl mt-2">
              <div><dt>Routine overtakes</dt><dd>{selected.bypass_count}{cap != null ? '/' + cap : ''}{selected.is_protected ? ' · Protected' : ''}</dd></div>
              {selected.eligibility_reason && <div><dt>Eligibility</dt><dd>{selected.eligibility_reason}</dd></div>}
              <div><dt>Source</dt><dd>{selected.source_type === 'sample' ? 'Demonstration / sample' : 'Uploaded'}</dd></div>
            </dl>
            {selected.review_status === 'pending' && (
              <button className="clinic-btn w-full mt-3" disabled={disabled} onClick={() => {
                if (next?.examination.id === selected.id) {
                  if (window.confirm('Confirm that you have reviewed this examination?')) p.onReviewSuggested(selected.id);
                } else if (window.confirm('Complete review outside the suggested order?')) {
                  p.onOverrideReview(selected.id);
                }
              }}>
                <CheckCircle2 size={16} />{next?.examination.id === selected.id ? 'Complete suggested review' : 'Complete by clinician override'}
              </button>
            )}
          </details>

          <p className="clinic-muted text-xs">Research prototype only — all examinations require clinician review.</p>
        </> : <div className="clinic-empty"><ClipboardList size={28} /><h3 className="clinic-section-title">No examination selected</h3><p className="clinic-muted">Select an examination to preview it.</p></div>}
      </aside>
    </div>

    {priorityModalOpen && selected && (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label={`Change priority for ${selected.case_code}`}>
        <div className="clinic-card card-pad w-full max-w-lg max-h-[90vh] overflow-y-auto space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="clinic-section-title">Change priority · {selected.case_code}</h2>
            <button className="clinic-btn" onClick={() => setPriorityModalOpen(false)} aria-label="Close priority modal"><X size={16} /></button>
          </div>
          <ClinicalPriorityPanel key={selected.id} exam={selected} disabled={disabled} onSetPriority={async (ex, lvl, rsn) => { await p.onSetPriority(ex, lvl, rsn); setPriorityModalOpen(false); }} onAcknowledge={p.onAcknowledge} />
        </div>
      </div>
    )}
  </div>;
}
