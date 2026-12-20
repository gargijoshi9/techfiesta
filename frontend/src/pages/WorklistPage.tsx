import React, { useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Database,
  FileUp,
  FolderUp,
  RefreshCw,
  Search,
  Shield,
  Sparkles,
  Trash2,
} from 'lucide-react';
import type { DashboardStats, Examination, QueueResponse, ReviewHistoryItem } from '../types/vigil';

interface WorklistPageProps {
  stats: DashboardStats | null;
  queue: QueueResponse | null;
  cases: Examination[];
  reviews: ReviewHistoryItem[];
  selectedId: number | null;
  loading: boolean;
  busyAction: string | null;
  error: string | null;
  onSelect: (id: number) => void;
  onOpenStudio: (id: number) => void;
  onUploadSingle: (file: File) => void;
  onUploadBatch: (files: FileList) => void;
  onImportSamples: () => void;
  onReviewSuggested: (id: number) => void;
  onOverrideReview: (id: number) => void;
  onTogglePriority: (id: number, current: boolean) => void;
  onRefresh: () => void;
  onClearAll: () => void;
}

function fmtWait(sec: number): string {
  if (sec < 60) return `${Math.round(sec)}s`;
  const m = Math.floor(sec / 60);
  const s = Math.round(sec % 60);
  return `${m}m ${s}s`;
}

export const WorklistPage: React.FC<WorklistPageProps> = ({
  stats,
  queue,
  cases,
  reviews,
  selectedId,
  loading,
  busyAction,
  error,
  onSelect,
  onOpenStudio,
  onUploadSingle,
  onUploadBatch,
  onImportSamples,
  onReviewSuggested,
  onOverrideReview,
  onTogglePriority,
  onRefresh,
  onClearAll,
}) => {
  const [filterStatus, setFilterStatus] = useState<'all' | 'pending' | 'reviewed'>('all');
  const [search, setSearch] = useState('');
  const singleInputRef = useRef<HTMLInputElement>(null);
  const batchInputRef = useRef<HTMLInputElement>(null);

  const filteredCases = useMemo(() => {
    const q = search.trim().toLowerCase();
    return cases.filter((c) => {
      if (filterStatus !== 'all' && c.review_status !== filterStatus) return false;
      if (!q) return true;
      return (
        c.case_code.toLowerCase().includes(q) ||
        c.original_filename.toLowerCase().includes(q) ||
        (c.dataset_name || '').toLowerCase().includes(q)
      );
    });
  }, [cases, filterStatus, search]);

  const selected = useMemo(() => {
    return (
      cases.find((c) => c.id === selectedId) ||
      queue?.next_suggested?.examination ||
      filteredCases[0] ||
      cases[0] ||
      null
    );
  }, [cases, filteredCases, queue, selectedId]);

  const nextEntry = queue?.next_suggested ?? null;
  const cap = queue?.bypass_cap ?? 2;
  const threshold = queue?.flag_threshold ?? 0.5;

  return (
    <div className="space-y-5">
      {/* Header & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#506776]">
            Reading room / Chest radiography
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#102C36] sm:text-3xl">
            Radiologist Worklist
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={singleInputRef}
            type="file"
            accept="image/png,image/jpeg"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onUploadSingle(f);
              e.target.value = '';
            }}
          />
          <input
            ref={batchInputRef}
            type="file"
            accept="image/png,image/jpeg"
            multiple
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.length) onUploadBatch(e.target.files);
              e.target.value = '';
            }}
          />
          <button
            type="button"
            disabled={!!busyAction}
            onClick={() => singleInputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-lg bg-[#78E7CF] px-3.5 py-2 text-xs font-bold text-[#102C36] transition hover:bg-[#62dec4] disabled:opacity-50"
          >
            <FileUp className="h-4 w-4" />
            {busyAction === 'upload' ? 'Analyzing…' : 'Upload X-ray'}
          </button>
          <button
            type="button"
            disabled={!!busyAction}
            onClick={() => batchInputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-lg border border-[#c9d6da] bg-white px-3 py-2 text-xs font-semibold text-[#152E39] transition hover:border-[#2ec3ab] disabled:opacity-50"
          >
            <FolderUp className="h-4 w-4" />
            {busyAction === 'batch' ? 'Uploading…' : 'Batch upload'}
          </button>
          <button
            type="button"
            disabled={!!busyAction}
            onClick={onImportSamples}
            className="inline-flex items-center gap-2 rounded-lg border border-[#c9d6da] bg-white px-3 py-2 text-xs font-semibold text-[#152E39] transition hover:border-[#2ec3ab] disabled:opacity-50"
          >
            <Database className="h-4 w-4" />
            {busyAction === 'import' ? 'Importing…' : 'Import real samples'}
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onRefresh}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#c9d6da] bg-white px-3 py-2 text-xs font-semibold text-[#152E39] transition hover:border-[#2ec3ab]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          {cases.length > 0 && (
            <button
              type="button"
              disabled={!!busyAction}
              onClick={onClearAll}
              title="Remove uploaded research data"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#e3c8c6] bg-white px-2.5 py-2 text-xs font-semibold text-[#9e2a22] transition hover:bg-[#fee4e2]"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-[#fecdca] bg-[#fee4e2] px-4 py-3 text-sm font-medium text-[#b42318]">
          {error}
        </div>
      )}

      {/* Backend-driven KPI Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-[#DAE2E6] bg-white p-3.5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">Pending</div>
          <div className="mt-1 text-2xl font-bold text-[#102C36] tabular-nums">
            {stats?.total_pending ?? 0}
          </div>
          <div className="text-[11px] text-[#506776] tabular-nums">of {stats?.total_examinations ?? 0} total</div>
        </div>
        <div className="rounded-xl border border-[#DAE2E6] bg-white p-3.5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">Flagged</div>
          <div className="mt-1 text-2xl font-bold text-[#963d16] tabular-nums">
            {stats?.flagged_pending ?? 0}
          </div>
          <div className="text-[11px] text-[#506776] tabular-nums">score &ge; {threshold.toFixed(2)}</div>
        </div>
        <div className="rounded-xl border border-[#DAE2E6] bg-white p-3.5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">Protected</div>
          <div className="mt-1 text-2xl font-bold text-[#274894] tabular-nums">
            {stats?.protected_pending ?? 0}
          </div>
          <div className="text-[11px] text-[#506776] tabular-nums">cap {cap}/{cap} reached</div>
        </div>
        <div className="rounded-xl border border-[#DAE2E6] bg-white p-3.5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">Manual Review</div>
          <div className="mt-1 text-2xl font-bold text-[#8c450c] tabular-nums">
            {stats?.manual_review_pending ?? 0}
          </div>
          <div className="text-[11px] text-[#506776]">quality / shift / unavail</div>
        </div>
        <div className="rounded-xl border border-[#DAE2E6] bg-white p-3.5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">Avg Wait</div>
          <div className="mt-1 text-2xl font-bold text-[#102C36] tabular-nums">
            {fmtWait(stats?.avg_wait_seconds ?? 0)}
          </div>
          <div className="text-[11px] text-[#506776]">from upload timestamp</div>
        </div>
        <div className="rounded-xl border border-[#DAE2E6] bg-white p-3.5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">Model Status</div>
          <div className="mt-1 flex items-center gap-1.5 text-sm font-bold text-[#102C36]">
            <span
              className={`h-2 w-2 rounded-full ${
                stats?.model_available ? 'bg-[#12b76a]' : 'bg-[#f04438]'
              }`}
            />
            {stats?.model_available ? 'Available' : 'Unavailable'}
          </div>
          <div className="truncate font-mono text-[11px] text-[#506776]">
            {stats?.device?.toUpperCase() ?? 'CPU'} · {stats?.avg_inference_latency_ms ? `${stats.avg_inference_latency_ms}ms` : '—'}
          </div>
        </div>
      </div>

      {/* Empty State */}
      {cases.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#b9c8cd] bg-white p-10 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[#e8f5f2] text-[#102C36]">
            <FileUp className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-lg font-bold text-[#102C36]">No radiographs in the worklist</h2>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-[#506776]">
            The database starts empty with no synthetic patients. Upload a de-identified frontal chest PNG/JPEG or
            import the downloaded public research radiographs to run real TorchXRayVision inference.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() => singleInputRef.current?.click()}
              className="inline-flex items-center gap-2 rounded-lg bg-[#78E7CF] px-4 py-2.5 text-sm font-bold text-[#102C36] hover:bg-[#62dec4]"
            >
              <FileUp className="h-4 w-4" />
              Upload Chest X-ray
            </button>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={onImportSamples}
              className="inline-flex items-center gap-2 rounded-lg border border-[#c9d6da] bg-white px-4 py-2.5 text-sm font-semibold text-[#102C36] hover:border-[#2ec3ab]"
            >
              <Database className="h-4 w-4" />
              Import Real Samples
            </button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.7fr_1fr] lg:items-start">
          {/* Left: Next Suggested + Worklist Table + Review History */}
          <div className="space-y-4 rounded-2xl border border-[#DAE2E6] bg-white p-5">
            {nextEntry ? (
              <div className="rounded-xl border border-[#DAE2E6] border-l-4 border-l-[#2ec3ab] bg-[#f7f9fa] p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">
                      Next suggested examination
                    </div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-2">
                      <span className="font-mono text-lg font-bold text-[#102C36]">
                        {nextEntry.examination.case_code}
                      </span>
                      {nextEntry.examination.is_protected && (
                        <span className="rounded bg-[#DBE5FF] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#274894]">
                          Protected {nextEntry.examination.bypass_count}/{cap}
                        </span>
                      )}
                      {nextEntry.examination.is_flagged && (
                        <span className="rounded bg-[#ffe9dc] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#963d16]">
                          Flagged {nextEntry.examination.prediction?.pneumothorax_score?.toFixed(3)}
                        </span>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={!!busyAction}
                    onClick={() => onReviewSuggested(nextEntry.examination.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#78E7CF] px-3.5 py-2 text-xs font-bold text-[#102C36] hover:bg-[#62dec4] disabled:opacity-50"
                  >
                    Review suggested
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
                <p className="mt-2 text-xs text-[#506776]">
                  <strong className="text-[#102C36]">Priority reason:</strong> {nextEntry.decision_reason}
                </p>
              </div>
            ) : (
              <div className="rounded-xl border border-[#DAE2E6] bg-[#f7f9fa] p-4 text-sm text-[#506776]">
                All uploaded examinations have been reviewed. Upload more radiographs or inspect review history below.
              </div>
            )}

            {/* Search & Filter */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="relative flex-1 min-w-[180px]">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#506776]" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search case ID, filename, dataset…"
                  className="w-full rounded-lg border border-[#DAE2E6] bg-[#f7f9fa] py-1.5 pl-8 pr-3 text-xs text-[#152E39] focus:border-[#2ec3ab] focus:bg-white focus:outline-none"
                />
              </div>
              <div className="inline-flex rounded-lg border border-[#DAE2E6] bg-[#f7f9fa] p-0.5 text-xs">
                {(['all', 'pending', 'reviewed'] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setFilterStatus(st)}
                    className={`rounded-md px-2.5 py-1 font-medium capitalize ${
                      filterStatus === st ? 'bg-white text-[#102C36] shadow-xs' : 'text-[#506776]'
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>

            {/* Table */}
            <div className="overflow-x-auto rounded-xl border border-[#e6edef]">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[#e6edef] bg-[#f7f9fa] font-mono text-[10px] uppercase tracking-wider text-[#506776]">
                    <th className="px-3 py-2.5">Case</th>
                    <th className="px-3 py-2.5">Pneumothorax</th>
                    <th className="px-3 py-2.5">Bypasses</th>
                    <th className="px-3 py-2.5">Wait</th>
                    <th className="px-3 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e6edef] tabular-nums">
                  {filteredCases.map((ex) => {
                    const isSel = selected?.id === ex.id;
                    const isNext = nextEntry?.examination.id === ex.id;
                    const score = ex.prediction?.pneumothorax_score;
                    return (
                      <tr
                        key={ex.id}
                        onClick={() => onSelect(ex.id)}
                        className={`cursor-pointer transition ${
                          isSel ? 'bg-[#def6f2]' : 'hover:bg-[#f7fbfc]'
                        }`}
                      >
                        <td className="px-3 py-2.5">
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono font-bold text-[#102C36]">{ex.case_code}</span>
                            {isNext && (
                              <span className="rounded bg-[#d7f7ef] px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase text-[#0e4f42]">
                                Next
                              </span>
                            )}
                            {ex.manual_priority && (
                              <span className="rounded bg-[#fee4e2] px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase text-[#b42318]">
                                Stat
                              </span>
                            )}
                          </div>
                          <div className="max-w-[160px] truncate text-[11px] text-[#506776]">
                            {ex.original_filename}
                          </div>
                        </td>
                        <td className="px-3 py-2.5">
                          {score !== null && score !== undefined ? (
                            <div className="flex items-center gap-2">
                              <div className="h-1.5 w-12 overflow-hidden rounded-full bg-[#e4ecef]">
                                <div
                                  className={`h-full ${ex.is_flagged ? 'bg-[#d46b27]' : 'bg-[#5f7f8c]'}`}
                                  style={{ width: `${Math.min(100, Math.round(score * 100))}%` }}
                                />
                              </div>
                              <span className="font-mono font-semibold text-[#102C36]">
                                {score.toFixed(3)}
                              </span>
                            </div>
                          ) : (
                            <span className="font-mono text-[#b42318]">Unavailable</span>
                          )}
                        </td>
                        <td className="px-3 py-2.5 font-mono">
                          <span className="mr-1.5 inline-flex gap-0.5 align-middle">
                            {Array.from({ length: cap }).map((_, idx) => (
                              <span
                                key={idx}
                                className={`inline-block h-2 w-2 rounded-[2px] ${
                                  ex.bypass_count > idx ? 'bg-[#3b66c4]' : 'bg-[#dbe4e8]'
                                }`}
                              />
                            ))}
                          </span>
                          {ex.bypass_count}/{cap}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[#506776]">
                          {fmtWait(ex.wait_seconds)}
                        </td>
                        <td className="px-3 py-2.5">
                          {ex.review_status === 'reviewed' ? (
                            <span className="inline-flex items-center gap-1 rounded bg-[#edf1f4] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#314d58]">
                              <CheckCircle2 className="h-3 w-3" /> Reviewed
                            </span>
                          ) : ex.is_protected ? (
                            <span className="inline-flex items-center gap-1 rounded bg-[#DBE5FF] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#274894]">
                              <Shield className="h-3 w-3" /> Protected
                            </span>
                          ) : ex.is_flagged ? (
                            <span className="rounded bg-[#ffe9dc] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#963d16]">
                              Flagged
                            </span>
                          ) : ex.needs_manual_review ? (
                            <span className="rounded bg-[#fff3e0] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#8c450c]">
                              Manual
                            </span>
                          ) : (
                            <span className="rounded bg-[#edf1f4] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#506776]">
                              Pending
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Review History */}
            <details open className="border-t border-[#e6edef] pt-3">
              <summary className="cursor-pointer text-xs font-bold uppercase tracking-wider text-[#102C36]">
                Review history ({reviews.length})
              </summary>
              <div className="mt-2.5 max-h-48 space-y-2 overflow-y-auto">
                {reviews.length === 0 ? (
                  <p className="text-xs text-[#506776]">No reviews completed yet.</p>
                ) : (
                  reviews.map((r) => (
                    <div
                      key={r.id}
                      className="rounded-lg border border-[#e6edef] bg-[#f7f9fa] px-3 py-2 text-xs"
                    >
                      <div className="flex items-center justify-between font-mono font-bold text-[#102C36]">
                        <span>
                          {r.case_code} · {r.action_type === 'manual_override' ? 'Manual override' : 'Suggested review'}
                        </span>
                        <span className="text-[#506776]">{r.prior_bypass_count} prior bypasses</span>
                      </div>
                      <div className="mt-0.5 text-[#506776]">
                        {r.decision_reason}
                        {r.displaced_case_codes.length > 0 && ` · Displaced: ${r.displaced_case_codes.join(', ')}`}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </details>
          </div>

          {/* Right: Dark Examination Inspector */}
          <aside className="rounded-2xl border border-[#193c48] bg-[#102C36] p-5 text-white">
            {selected ? (
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#79dfcf]">
                      Selected examination
                    </div>
                    <h2 className="mt-0.5 font-mono text-2xl font-bold text-white">
                      {selected.case_code}
                    </h2>
                    <div className="text-xs text-[#b6cbcf]">{selected.original_filename}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenStudio(selected.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#2e5968] bg-[#1b3e4a] px-2.5 py-1.5 text-xs font-semibold text-[#e7f4f6] hover:border-[#2ec3ab]"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-[#78E7CF]" />
                    Open Studio
                  </button>
                </div>

                {/* Dark Image Preview */}
                <div className="flex min-h-[210px] items-center justify-center overflow-hidden rounded-xl border border-[#1e424f] bg-[#081E27] p-2">
                  <img
                    src={selected.image_url}
                    alt={`Radiograph ${selected.case_code}`}
                    className="max-h-[230px] w-auto object-contain"
                  />
                </div>

                {/* Score & Uncalibrated Notice */}
                <div className="rounded-xl border border-[#244b58] bg-[#153642] p-3.5">
                  <div className="flex items-baseline justify-between">
                    <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#79dfcf]">
                      Pneumothorax (raw score)
                    </span>
                    <span className="font-mono text-[11px] text-[#b6cbcf]">
                      {selected.prediction?.inference_latency_ms
                        ? `${selected.prediction.inference_latency_ms} ms`
                        : '—'}
                    </span>
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="font-mono text-2xl font-bold tabular-nums">
                      {selected.prediction?.pneumothorax_score !== null &&
                      selected.prediction?.pneumothorax_score !== undefined
                        ? selected.prediction.pneumothorax_score.toFixed(4)
                        : 'Unavailable'}
                    </span>
                    <span className="text-[11px] text-[#b6cbcf]">Uncalibrated</span>
                  </div>
                  {selected.prediction?.tta_std_score !== null &&
                    selected.prediction?.tta_std_score !== undefined && (
                      <div className="mt-1.5 text-[11px] text-[#c5dade]">
                        TTA stability: <strong>{selected.prediction.stability_label}</strong> (std{' '}
                        {selected.prediction.tta_std_score.toFixed(4)})
                      </div>
                    )}
                </div>

                {/* Warnings & Shift */}
                {(selected.quality_warnings.length > 0 ||
                  selected.prediction?.shift_status === 'Unfamiliarity warning') && (
                  <div className="rounded-xl border border-[#6e4b1f] bg-[#2e2314] p-3 text-xs text-[#FFCD90]">
                    <div className="flex items-center gap-1.5 font-bold">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      Manual attention flagged
                    </div>
                    <ul className="mt-1 list-disc pl-4 space-y-0.5">
                      {selected.quality_warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                      {selected.prediction?.shift_status === 'Unfamiliarity warning' && (
                        <li>Distribution shift unfamiliarity warning (k-NN dist {selected.prediction.shift_distance})</li>
                      )}
                    </ul>
                  </div>
                )}

                {/* Queue Protection & Actions */}
                <div className="space-y-2 border-t border-[#234957] pt-3 text-xs text-[#c5dade]">
                  <div className="flex justify-between">
                    <span>AI bypasses used</span>
                    <span className="font-mono font-bold text-white">
                      {selected.bypass_count} / {cap}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Distribution check</span>
                    <span className="font-mono text-white">{selected.prediction?.shift_status ?? '—'}</span>
                  </div>
                </div>

                {selected.review_status === 'pending' ? (
                  <div className="space-y-2 pt-1">
                    <button
                      type="button"
                      disabled={!!busyAction}
                      onClick={() => onOverrideReview(selected.id)}
                      className="w-full rounded-lg bg-[#78E7CF] px-4 py-2.5 text-sm font-bold text-[#102C36] hover:bg-[#62dec4] disabled:opacity-50"
                    >
                      Manual Override · Review Now
                    </button>
                    <button
                      type="button"
                      disabled={!!busyAction}
                      onClick={() => onTogglePriority(selected.id, selected.manual_priority)}
                      className="w-full rounded-lg border border-[#2e5968] bg-[#1b3e4a] px-4 py-2 text-xs font-semibold text-[#e7f4f6] hover:border-[#2ec3ab]"
                    >
                      {selected.manual_priority ? 'Clear Emergency Priority' : 'Mark Clinician Emergency Priority'}
                    </button>
                  </div>
                ) : (
                  <div className="rounded-lg bg-[#173945] px-3 py-2 text-center font-mono text-xs text-[#87edda]">
                    Examination reviewed
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-[#c5dade]">Select an examination from the worklist to inspect.</p>
            )}
          </aside>
        </div>
      )}
    </div>
  );
};
