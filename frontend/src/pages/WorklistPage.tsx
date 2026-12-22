import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Database,
  FileUp,
  FolderUp,
  RefreshCw,
  Search,
  Shield,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { ClinicalPriorityPanel, PriorityBadge, type PriorityActions } from '../components/ClinicalPriorityPanel';
import { BODY_PARTS, confirmedChest, findingScore, regionLabel } from '../types/vigil';
import type { BodyPart, DashboardStats, Examination, QueueResponse, ReviewHistoryItem } from '../types/vigil';
import { fmtWait } from '../utils/format';

interface WorklistPageProps extends PriorityActions {
  stats: DashboardStats | null;
  queue: QueueResponse | null;
  cases: Examination[];
  reviews: ReviewHistoryItem[];
  selectedId: number | null;
  filterStatus: 'all' | 'pending' | 'reviewed';
  search: string;
  currentPage: number;
  loading: boolean;
  busyAction: string | null;
  error: string | null;
  onFilterChange: (status: 'all' | 'pending' | 'reviewed') => void;
  onSearchChange: (q: string) => void;
  onPageChange: (page: number) => void;
  onSelect: (id: number) => void;
  onOpenStudio: (id: number) => void;
  onUploadSingle: (file: File, part: BodyPart) => void;
  onUploadBatch: (files: FileList, part: BodyPart) => void;
  onImportSamples: () => void;
  onReviewSuggested: (id: number) => void;
  onOverrideReview: (id: number) => void;
  onRefresh: () => void;
  onClearAll: () => void;
}

const PAGE_SIZE = 10;

export const WorklistPage: React.FC<WorklistPageProps> = ({
  stats,
  queue,
  cases,
  reviews,
  selectedId,
  filterStatus,
  search,
  currentPage,
  loading,
  busyAction,
  error,
  onFilterChange,
  onSearchChange,
  onPageChange,
  onSelect,
  onOpenStudio,
  onUploadSingle,
  onUploadBatch,
  onImportSamples,
  onReviewSuggested,
  onOverrideReview,
  onSetPriority,
  onAcknowledge,
  onRefresh,
  onClearAll,
}) => {
  const [bodyPart, setBodyPart] = useState<BodyPart>("unknown");
  const [uploadMenuOpen, setUploadMenuOpen] = useState(false);
  const uploadMenuRef = useRef<HTMLDivElement>(null);
  const singleInputRef = useRef<HTMLInputElement>(null);
  const batchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!uploadMenuOpen) return;
    const onDoc = (e: MouseEvent) => {
      if (uploadMenuRef.current && !uploadMenuRef.current.contains(e.target as Node)) {
        setUploadMenuOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setUploadMenuOpen(false);
    };
    document.addEventListener('mousedown', onDoc);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDoc);
      document.removeEventListener('keydown', onKey);
    };
  }, [uploadMenuOpen]);

  const filteredCases = useMemo(() => {
    const q = search.trim().toLowerCase();
    const orderedCases = queue
      ? [...queue.entries.map((entry) => entry.examination),
          ...cases.filter((c) => c.review_status === 'reviewed')]
      : cases;
    return orderedCases.filter((c) => {
      if (filterStatus !== 'all' && c.review_status !== filterStatus) return false;
      if (!q) return true;
      return (
        c.case_code.toLowerCase().includes(q) ||
        c.original_filename.toLowerCase().includes(q) ||
        (c.dataset_name || '').toLowerCase().includes(q)
      );
    });
  }, [cases, filterStatus, queue, search]);

  const totalPages = Math.max(1, Math.ceil(filteredCases.length / PAGE_SIZE));
  const safePage = Math.min(currentPage, totalPages);
  const pagedCases = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return filteredCases.slice(start, start + PAGE_SIZE);
  }, [filteredCases, safePage]);

  const selected = useMemo(() => {
    return (
      queue?.entries.find((e) => e.examination.id === selectedId)?.examination ||
      cases.find((c) => c.id === selectedId) ||
      queue?.next_suggested?.examination ||
      filteredCases[0] ||
      cases[0] ||
      null
    );
  }, [cases, filteredCases, queue, selectedId]);

  const nextEntry = queue?.next_suggested ?? null;
  const cap = queue?.bypass_cap ?? 2;

  return (
    <div className="space-y-6">
      {/* Header & Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-[28px] font-[650] leading-tight tracking-[-0.02em] text-[#172B34]">
          Radiologist worklist
        </h1>
        <p className="text-[13px] text-[#526572]">Routine protection: {cap} bypasses or {fmtWait(queue?.wait_protection_seconds ?? 600)} waiting. Refreshes every 15s; not a clinical deadline.</p>

        <div className="flex flex-wrap items-center gap-3">
          <input
            ref={singleInputRef}
            type="file"
            accept="image/png,image/jpeg"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onUploadSingle(f, bodyPart);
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
              if (e.target.files?.length) onUploadBatch(e.target.files, bodyPart);
              e.target.value = '';
            }}
          />

          <label className="text-sm text-[#526572]">
            Body part (all files in batch)
            <select className="ml-2 rounded-lg border border-[#E1E7EB] bg-white p-2" value={bodyPart} disabled={!!busyAction}
              onChange={e => setBodyPart(e.target.value as BodyPart)}>
              {BODY_PARTS.map(part => <option key={part} value={part}>{regionLabel(part)}{part === 'chest' ? ' (frontal)' : ''}</option>)}
            </select>
          </label>
          {/* Upload X-ray Dropdown */}
          <div ref={uploadMenuRef} className="relative">
            <button
              type="button"
              disabled={!!busyAction}
              aria-haspopup="menu"
              aria-expanded={uploadMenuOpen}
              onClick={() => setUploadMenuOpen((v) => !v)}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#73DFCA] px-4 text-[14px] font-medium text-[#102F39] transition hover:bg-[#5ed4bd] disabled:opacity-50"
            >
              <FileUp className="h-4 w-4" />
              {busyAction === 'upload' || busyAction === 'batch' ? 'Analyzing…' : 'Upload X-ray'}
              <ChevronDown className="h-4 w-4" />
            </button>
            {uploadMenuOpen && (
              <div
                role="menu"
                className="absolute right-0 z-20 mt-1.5 w-52 rounded-xl border border-[#E1E7EB] bg-white p-1.5 shadow-md"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setUploadMenuOpen(false);
                    singleInputRef.current?.click();
                  }}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-[14px] text-[#172B34] hover:bg-[#F5F7F9]"
                >
                  <FileUp className="h-4 w-4 text-[#526572]" />
                  Single radiograph
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setUploadMenuOpen(false);
                    batchInputRef.current?.click();
                  }}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-[14px] text-[#172B34] hover:bg-[#F5F7F9]"
                >
                  <FolderUp className="h-4 w-4 text-[#526572]" />
                  Batch upload
                </button>
              </div>
            )}
          </div>

          <button
            type="button"
            disabled={!!busyAction}
            onClick={onImportSamples}
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-[#E1E7EB] bg-white px-4 text-[14px] font-medium text-[#172B34] transition hover:border-[#73DFCA] disabled:opacity-50"
          >
            <Database className="h-4 w-4 text-[#526572]" />
            {busyAction === 'import' ? 'Importing…' : 'Import samples'}
          </button>

          <button
            type="button"
            disabled={loading}
            onClick={onRefresh}
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-[#E1E7EB] bg-white px-3.5 text-[14px] font-medium text-[#172B34] transition hover:border-[#73DFCA]"
          >
            <RefreshCw className={`h-4 w-4 text-[#526572] ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          {cases.length > 0 && (
            <button
              type="button"
              disabled={!!busyAction}
              onClick={onClearAll}
              title="Remove all research examinations"
              aria-label="Remove all research examinations"
              className="inline-flex h-10 items-center justify-center rounded-lg border border-[#f2d0ce] bg-white px-3 text-[#b42318] transition hover:bg-[#fee4e2]"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-[#fecdca] bg-[#fee4e2] px-4 py-3 text-[14px] font-medium text-[#b42318]">
          {error}
        </div>
      )}

      {/* Six KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="Clinician priority counts">
        {[
          ['Emergency pending', stats?.emergency_pending ?? 0, 'text-[#963d16]'],
          ['Unacknowledged emergencies', stats?.emergency_unacknowledged ?? 0, 'text-[#963d16]'],
          ['Urgent pending', stats?.urgent_pending ?? 0, 'text-[#8c450c]'],
          ['Priority unassigned', stats?.priority_unassigned ?? 0, 'text-[#526572]'],
        ].map(([name,count,color]) => <div key={name} className="rounded-xl border border-[#E1E7EB] bg-white p-4">
          <div className="text-[13px] font-medium text-[#526572]">{name}</div>
          <div className={`mt-1.5 text-[28px] font-semibold tabular-nums ${color}`}>{count}</div>
        </div>)}
      </div>
      {(stats?.emergency_unacknowledged ?? 0) > 0 && <div role="status" className="rounded-xl border border-[#edb0a5] bg-[#fff2ef] p-3 text-sm text-[#963d16]">
        {stats?.emergency_unacknowledged} clinician-marked emergency case(s) await acknowledgement. Select the case to acknowledge; acknowledgement does not complete the review.
      </div>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-[#E1E7EB] bg-white p-4">
          <div className="text-[13px] font-medium text-[#526572]">Pending</div>
          <div className="mt-1.5 text-[28px] font-semibold leading-tight text-[#172B34] tabular-nums">
            {stats?.total_pending ?? 0}
          </div>
        </div>

        <div className="rounded-xl border border-[#E1E7EB] bg-white p-4">
          <div className="flex items-center gap-1 text-[13px] font-medium text-[#526572]">
            <span>Flagged</span>
            <InfoTooltip text="The model score reached the configured review threshold." />
          </div>
          <div className="mt-1.5 text-[28px] font-semibold leading-tight text-[#963d16] tabular-nums">
            {stats?.flagged_pending ?? 0}
          </div>
        </div>

        <div className="rounded-xl border border-[#E1E7EB] bg-white p-4">
          <div className="flex items-center gap-1 text-[13px] font-medium text-[#526572]">
            <span>Protected</span>
            <InfoTooltip text="Routine AI promotions cannot overtake a case after its bypass or wait threshold. Emergency overrides remain possible." />
          </div>
          <div className="mt-1.5 text-[28px] font-semibold leading-tight text-[#274894] tabular-nums">
            {stats?.protected_pending ?? 0}
          </div>
        </div>

        <div className="rounded-xl border border-[#E1E7EB] bg-white p-4">
          <div className="flex items-center gap-1 text-[13px] font-medium text-[#526572]">
            <span>Manual review pending</span>
            <InfoTooltip text="Image quality, unfamiliarity or unavailable analysis requires human attention." />
          </div>
          <div className="mt-1.5 text-[28px] font-semibold leading-tight text-[#8c450c] tabular-nums">
            {stats?.manual_review_pending ?? 0}
          </div>
        </div>

        <div className="rounded-xl border border-[#E1E7EB] bg-white p-4">
          <div className="text-[13px] font-medium text-[#526572]">Average wait</div>
          <div className="mt-1.5 text-[28px] font-semibold leading-tight text-[#172B34] tabular-nums">
            {fmtWait(stats?.avg_wait_seconds ?? 0)}
          </div>
        </div>

        <div className="rounded-xl border border-[#E1E7EB] bg-white p-4">
          <div className="text-[13px] font-medium text-[#526572]">AI model</div>
          <div className="mt-2.5 flex items-center gap-2 text-[16px] font-semibold text-[#172B34]">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                stats?.model_available ? 'bg-[#12b76a]' : 'bg-[#f04438]'
              }`}
            />
            {stats?.model_available ? 'Available' : 'Unavailable'}
          </div>
        </div>
      </div>

      {/* Empty State or Main Grid */}
      {cases.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#c8d4da] bg-white p-12 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[#eaf7f4] text-[#102F39]">
            <FileUp className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-[18px] font-semibold text-[#172B34]">No examinations yet</h2>
          <p className="mx-auto mt-1.5 max-w-md text-[14px] text-[#526572]">
            Upload a de-identified chest X-ray or import sample images to begin.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() => singleInputRef.current?.click()}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#73DFCA] px-4 text-[14px] font-medium text-[#102F39] hover:bg-[#5ed4bd]"
            >
              <FileUp className="h-4 w-4" />
              Upload X-ray
            </button>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={onImportSamples}
              className="inline-flex h-10 items-center gap-2 rounded-lg border border-[#E1E7EB] bg-white px-4 text-[14px] font-medium text-[#172B34] hover:border-[#73DFCA]"
            >
              <Database className="h-4 w-4 text-[#526572]" />
              Import samples
            </button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.65fr_1fr] lg:items-start">
          {/* Left Panel: Next Suggested + Table + History */}
          <div className="space-y-4 rounded-2xl border border-[#E1E7EB] bg-white p-5 sm:p-6">
            {nextEntry ? (
              <div className="rounded-xl border border-[#E1E7EB] border-l-4 border-l-[#73DFCA] bg-[#F5F7F9] p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-[13px] font-medium text-[#526572]">Next suggested examination</div>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <span className="text-[18px] font-semibold text-[#172B34] tabular-nums">
                        {nextEntry.examination.case_code}
                      </span>
                      <PriorityBadge exam={nextEntry.examination} />
                      {nextEntry.examination.is_protected && (
                        <span className="rounded-md bg-[#dbe5ff] px-2 py-0.5 text-[12px] font-medium text-[#274894]">
                          {nextEntry.examination.protection_reason === "waiting_time" ? "Wait protected" : `Protected (${nextEntry.examination.bypass_count}/${cap})`}
                        </span>
                      )}
                      {nextEntry.examination.is_flagged && (
                        <span className="rounded-md bg-[#ffe9dc] px-2 py-0.5 text-[12px] font-medium text-[#963d16] tabular-nums">
                          Flagged ({nextEntry.examination.prediction?.pneumothorax_score?.toFixed(3)})
                        </span>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={!!busyAction || loading}
                    onClick={() => onReviewSuggested(nextEntry.examination.id)}
                    className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#73DFCA] px-4 text-[14px] font-medium text-[#102F39] hover:bg-[#5ed4bd] disabled:opacity-50"
                  >
                    Review next
                    <ArrowRight className="h-4 w-4" />
                  </button>
                </div>
                <p className="mt-2 text-[13px] text-[#526572]">
                  <span className="font-medium text-[#172B34]">Reason:</span> {nextEntry.decision_reason}
                </p>
              </div>
            ) : (
              <div className="rounded-xl border border-[#E1E7EB] bg-[#F5F7F9] p-4 text-[14px] text-[#526572]">
                All examinations have been reviewed.
              </div>
            )}

            {/* Search & Filter */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="relative min-w-[200px] flex-1">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#526572]" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => onSearchChange(e.target.value)}
                  placeholder="Search by case ID or filename…"
                  className="h-10 w-full rounded-lg border border-[#E1E7EB] bg-[#F5F7F9] pl-9 pr-3 text-[14px] text-[#172B34] focus:border-[#73DFCA] focus:bg-white focus:outline-none"
                />
              </div>
              <div className="inline-flex rounded-lg border border-[#E1E7EB] bg-[#F5F7F9] p-1 text-[13px]">
                {(['all', 'pending', 'reviewed'] as const).map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => onFilterChange(st)}
                    className={`rounded-md px-3 py-1.5 font-medium capitalize transition ${
                      filterStatus === st ? 'bg-white text-[#172B34] shadow-xs' : 'text-[#526572]'
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>

            {/* Examination Table */}
            <div className="overflow-x-auto rounded-xl border border-[#E1E7EB]">
              <table className="w-full border-collapse text-left">
                <thead>
                  <tr className="border-b border-[#E1E7EB] bg-[#F5F7F9] text-[13px] font-semibold text-[#526572]">
                    <th className="px-3.5 py-2.5">Case ID</th>
                    <th className="px-3.5 py-2.5">Research finding score</th>
                    <th className="px-3.5 py-2.5">
                      <span className="inline-flex items-center gap-1">
                        Bypasses
                        <InfoTooltip text="Another examination was moved ahead by the AI scheduler." />
                      </span>
                    </th>
                    <th className="px-3.5 py-2.5">Waiting time</th>
                    <th className="px-3.5 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E1E7EB] text-[14px] tabular-nums">
                  {pagedCases.map((ex) => {
                    const isSel = selected?.id === ex.id;
                    const isNext = nextEntry?.examination.id === ex.id;
                    const score = findingScore(ex);
                    return (
                      <tr
                        key={ex.id}
                        onClick={() => onSelect(ex.id)}
                        className={`cursor-pointer transition ${
                          isSel ? 'bg-[#e3f7f3]' : 'hover:bg-[#f8fafb]'
                        }`}
                      >
                        <td className="px-3.5 py-3 font-medium text-[#172B34]">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span>{ex.case_code}</span><span className="text-xs text-[#526572]">{regionLabel(ex.body_part)}{ex.region_source === "legacy_unconfirmed" ? " (unconfirmed)" : ""}</span>
                            {isNext && (
                              <span className="rounded bg-[#d7f7ef] px-1.5 py-0.5 text-[11px] font-medium text-[#0e4f42]">
                                Next
                              </span>
                            )}
                            {<PriorityBadge exam={ex} />}
                          </div>
                        </td>
                        <td className="px-3.5 py-3">
                          {score !== null && score !== undefined ? (
                            <div className="flex items-center gap-2.5">
                              <div className="h-1.5 w-14 overflow-hidden rounded-full bg-[#e4ecef]">
                                <div
                                  className={`h-full ${ex.is_flagged ? 'bg-[#d46b27]' : 'bg-[#607d8b]'}`}
                                  style={{ width: `${Math.min(100, Math.round(score * 100))}%` }}
                                />
                              </div>
                              <span className="font-medium text-[#172B34]">{score.toFixed(3)}</span>
                            </div>
                          ) : (
                            <span className="text-[#b42318]">Unavailable</span>
                          )}
                        </td>
                        <td className="px-3.5 py-3 text-[#172B34]">
                          <span className="mr-2 inline-flex gap-1 align-middle">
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
                        <td className="px-3.5 py-3 text-[#526572]">{fmtWait(ex.wait_seconds)}</td>
                        <td className="px-3.5 py-3">
                          {ex.review_status === 'reviewed' ? (
                            <span className="inline-flex items-center gap-1 rounded-md bg-[#eef2f5] px-2.5 py-0.5 text-[12px] font-medium text-[#314d58]">
                              <CheckCircle2 className="h-3.5 w-3.5" /> Reviewed
                            </span>
                          ) : ex.is_protected ? (
                            <span className="inline-flex items-center gap-1 rounded-md bg-[#dbe5ff] px-2.5 py-0.5 text-[12px] font-medium text-[#274894]">
                              <Shield className="h-3.5 w-3.5" /> {ex.protection_reason === "waiting_time" ? "Wait protected" : "Bypass protected"}
                            </span>
                          ) : ex.is_flagged ? (
                            <span className="rounded-md bg-[#ffe9dc] px-2.5 py-0.5 text-[12px] font-medium text-[#963d16]">
                              Flagged
                            </span>
                          ) : ex.needs_manual_review ? (
                            <span className="rounded-md bg-[#fff3e0] px-2.5 py-0.5 text-[12px] font-medium text-[#8c450c]">
                              Manual review
                            </span>
                          ) : (
                            <span className="rounded-md bg-[#eef2f5] px-2.5 py-0.5 text-[12px] font-medium text-[#526572]">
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

            {/* Pagination */}
            {filteredCases.length > PAGE_SIZE && (
              <div className="flex items-center justify-between text-[13px] text-[#526572]">
                <span className="tabular-nums">
                  Page {safePage} of {totalPages} ({filteredCases.length} examinations)
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={safePage <= 1}
                    onClick={() => onPageChange(safePage - 1)}
                    className="inline-flex h-8 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-2.5 text-[13px] font-medium text-[#172B34] disabled:opacity-40"
                  >
                    <ChevronLeft className="h-4 w-4" /> Previous
                  </button>
                  <button
                    type="button"
                    disabled={safePage >= totalPages}
                    onClick={() => onPageChange(safePage + 1)}
                    className="inline-flex h-8 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-2.5 text-[13px] font-medium text-[#172B34] disabled:opacity-40"
                  >
                    Next <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
            )}

            {/* Review History (Collapsed by default) */}
            <details className="border-t border-[#E1E7EB] pt-3">
              <summary className="cursor-pointer text-[14px] font-semibold text-[#172B34]">
                Review history ({reviews.length})
              </summary>
              <div className="mt-3 max-h-52 space-y-2 overflow-y-auto">
                {reviews.length === 0 ? (
                  <p className="text-[13px] text-[#526572]">No reviews completed yet.</p>
                ) : (
                  reviews.map((r) => (
                    <div
                      key={r.id}
                      className="rounded-lg border border-[#E1E7EB] bg-[#F5F7F9] px-3 py-2 text-[13px]"
                    >
                      <div className="flex items-center justify-between font-medium text-[#172B34]">
                        <span>
                          {r.case_code} · {r.action_type === 'manual_override' ? 'Manual override' : 'Suggested review'}
                        </span>
                        <span className="text-[#526572] tabular-nums">{r.prior_bypass_count} prior bypasses</span>
                      </div>
                      <div className="mt-0.5 text-[#526572]">
                        {r.decision_reason}
                        {r.displaced_case_codes.length > 0 && ` · Displaced: ${r.displaced_case_codes.join(', ')}`}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </details>
          </div>

          {/* Right Panel: Sticky Dark Examination Inspector */}
          <aside className="rounded-2xl border border-[#193c48] bg-[#102C36] p-5 text-white sm:p-6 lg:sticky lg:top-20">
            {selected ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <div className="text-[13px] font-medium text-[#9ec0ca]">Selected examination</div>
                    <h2 className="mt-0.5 text-[20px] font-semibold text-white tabular-nums">
                      {selected.case_code}
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenStudio(selected.id)}
                    className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#2e5968] bg-[#1b3e4a] px-3 text-[13px] font-medium text-white hover:border-[#73DFCA]"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-[#73DFCA]" />
                    Open examination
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

                {/* Pneumothorax Raw Score */}
                <div className="rounded-xl border border-[#244b58] bg-[#153642] p-3.5">
                  <div className="flex items-center justify-between text-[13px]">
                    <span className="font-medium text-[#9ec0ca]">{regionLabel(selected.body_part)} · {confirmedChest(selected) ? "Pneumothorax" : "Abnormality"} score</span>
                    <span className="inline-flex items-center gap-1 text-[12px] text-[#c5dade]">
                      Uncalibrated
                      <InfoTooltip
                        dark
                        text="The model score has not been validated as a clinical probability."
                      />
                    </span>
                  </div>
                  <div className="mt-1 text-[24px] font-semibold text-white tabular-nums">
                    {findingScore(selected)?.toFixed(3) ?? "Unavailable"}
                  </div>
                  {selected.prediction?.stability_label && (
                    <div className="mt-1 text-[13px] text-[#c5dade]">
                      Prediction stability: <span className="font-medium text-white">{selected.prediction.stability_label}</span>
                    </div>
                  )}
                </div>

                {/* Warnings & Shift */}
                {(selected.quality_warnings.length > 0 ||
                  selected.prediction?.shift_status === 'Unfamiliarity warning') && (
                  <div className="rounded-xl border border-[#6e4b1f] bg-[#2e2314] p-3 text-[13px] text-[#FFCD90]">
                    <div className="flex items-center gap-1.5 font-medium">
                      <AlertTriangle className="h-4 w-4" />
                      Manual review recommended
                    </div>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4">
                      {selected.quality_warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                      {selected.prediction?.shift_status === 'Unfamiliarity warning' && (
                        <li>Unfamiliar image compared with reference dataset</li>
                      )}
                    </ul>
                  </div>
                )}

                {/* Queue Summary */}
                <div className="space-y-2 border-t border-[#234957] pt-3 text-[13px] text-[#c5dade]">
                  <div className="flex justify-between">
                    <span>AI bypasses used</span>
                    <span className="font-medium text-white tabular-nums">
                      {selected.bypass_count} / {cap}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Distribution check</span>
                    <span className="font-medium text-white">{selected.prediction?.shift_status ?? '—'}</span>
                  </div>
                </div>

                {/* Expandable Examination Details (filename, resolution, etc.) */}
                <details className="border-t border-[#234957] pt-2.5 text-[13px] text-[#c5dade]">
                  <summary className="cursor-pointer font-medium text-[#9ec0ca]">Examination details</summary>
                  <div className="mt-2 space-y-1 text-[12.5px]">
                    <div className="flex justify-between gap-2">
                      <span>Source file</span>
                      <span className="truncate text-right text-white" title={selected.original_filename}>
                        {selected.original_filename}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span>Dimensions</span>
                      <span className="text-white tabular-nums">
                        {selected.width} × {selected.height} px ({selected.image_format})
                      </span>
                    </div>
                  </div>
                </details>

                <ClinicalPriorityPanel key={selected.id} exam={selected} disabled={!!busyAction || loading}
                  onSetPriority={onSetPriority} onAcknowledge={onAcknowledge} />
                {selected.review_status === 'pending' ? (
                  <div className="space-y-2.5 pt-1">
                    <button
                      type="button"
                      disabled={!!busyAction}
                      onClick={() => onOverrideReview(selected.id)}
                      className="h-10 w-full rounded-lg bg-[#73DFCA] px-4 text-[14px] font-medium text-[#102F39] hover:bg-[#5ed4bd] disabled:opacity-50"
                    >
                      Review now
                    </button>
                  </div>
                ) : (
                  <div className="rounded-lg bg-[#173945] px-3 py-2 text-center text-[13px] font-medium text-[#73DFCA]">
                    Examination reviewed
                  </div>
                )}
              </div>
            ) : (
              <p className="text-[14px] text-[#c5dade]">Select an examination from the worklist.</p>
            )}
          </aside>
        </div>
      )}
    </div>
  );
};
