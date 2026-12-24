import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  Flame,
  ImageOff,
  Maximize2,
  Minimize2,
  MoreVertical,
  Pencil,
  RotateCcw,
  Sliders,
  SlidersHorizontal,
  Trash2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { ClinicalPriorityPanel, PriorityBadge, type PriorityActions } from '../components/ClinicalPriorityPanel';
import { Badge } from '../components/ui/ClinicalUI';
import { advisoryText, caseAssessment, formatScore, modelLabel, shiftText, stabilityText } from '../utils/clinicalLanguage';
import { fmtWait } from '../utils/format';
import { confirmedChest, regionLabel } from '../types/vigil';
import { AnatomyPanel } from '../components/AnatomyPanel';
import type { BodyPart, Examination } from '../types/vigil';

interface StudioPageProps extends PriorityActions {
  onUpdateRegion: (id: number, part: BodyPart, version: number, reason: string) => Promise<void>;
  cases: Examination[];
  selectedId: number | null;
  busyAction: string | null;
  onSelect: (id: number) => void;
  onBackToWorklist: () => void;
  onReview: (id: number) => void;
  onDelete: (id: number) => void;
}

export const StudioPage: React.FC<StudioPageProps> = ({
  onUpdateRegion,
  cases,
  selectedId,
  busyAction,
  onSelect,
  onBackToWorklist,
  onReview,
  onDelete,
  onSetPriority,
  onAcknowledge,
}) => {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [showHeatmap, setShowHeatmap] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const [overlayFailed, setOverlayFailed] = useState(false);
  const [heatmapOpacity, setHeatmapOpacity] = useState(0.65);
  const [brightness, setBrightness] = useState(100);
  const [contrast, setContrast] = useState(100);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [priorityOpen, setPriorityOpen] = useState(false);
  const [regionOpen, setRegionOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  const viewerRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const currentIdx = Math.max(0, cases.findIndex((c) => c.id === selectedId));
  const exam = cases[currentIdx] || null;
  const prevExam = currentIdx > 0 ? cases[currentIdx - 1] : null;
  const nextExam = currentIdx >= 0 && currentIdx < cases.length - 1 ? cases[currentIdx + 1] : null;

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setBrightness(100);
    setContrast(100);
  };

  useEffect(() => {
    resetView();
    setShowHeatmap(false);
    setImageFailed(false);
    setOverlayFailed(false);
    setHeatmapOpacity(0.65);
    setDragging(false);
    setMenuOpen(false);
  }, [exam?.id, exam?.region_version]);

  useEffect(() => {
    const onFs = () => setIsFullscreen(Boolean(document.fullscreenElement));
    const onClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener('fullscreenchange', onFs);
    document.addEventListener('mousedown', onClickOutside);
    return () => {
      document.removeEventListener('fullscreenchange', onFs);
      document.removeEventListener('mousedown', onClickOutside);
    };
  }, []);

  const toggleFullscreen = async () => {
    if (!viewerRef.current) return;
    try {
      if (!document.fullscreenElement) await viewerRef.current.requestFullscreen();
      else await document.exitFullscreen();
    } catch {
      setIsFullscreen((v) => !v);
    }
  };

  if (!exam) {
    return (
      <div className="clinic-card clinic-empty">
        <h2 className="text-[18px] font-semibold text-[#172B34]">No examination selected</h2>
        <p className="mt-1.5 text-[14px] text-[#526572]">Select an examination from the worklist to inspect it here.</p>
        <button type="button" onClick={onBackToWorklist} className="clinic-btn clinic-btn-primary mt-4">
          <ArrowLeft className="h-4 w-4" />
          Back to worklist
        </button>
      </div>
    );
  }

  const isChest = confirmedChest(exam);
  const pred = exam.region_source === 'legacy_unconfirmed' ? null : exam.prediction;
  const heatmapAvailable = isChest && pred?.heatmap_status === 'available' && !!pred.heatmap_url && !overlayFailed && !imageFailed;
  const heatmapActive = showHeatmap && heatmapAvailable;
  const evidenceFindings = Object.entries(pred?.model_evidence?.findings ?? {});
  const assessment = caseAssessment(exam);
  const warnings = [...new Set([...(exam.review_advisories ?? []), ...exam.quality_warnings])];

  return (
    <div className="pacs-shell">
      {/* Compact Single-Row Examination Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[10px] border border-[#dce5e9] bg-white px-3 py-2 shrink-0">
        <div className="flex flex-wrap items-center gap-2.5 min-w-0">
          <button type="button" onClick={onBackToWorklist} className="clinic-btn !min-h-[34px] !px-2.5 !py-1 text-[13px]">
            <ArrowLeft className="h-4 w-4 text-[#536975]" />
            Back to worklist
          </button>
          <h1 className="text-[22px] font-[650] leading-none tracking-[-0.02em] text-[#172e3d] tabular-nums">
            {exam.case_code}
          </h1>
          <button
            type="button"
            onClick={() => setRegionOpen(true)}
            className="inline-flex items-center gap-1 rounded-md border border-[#dce5e9] bg-[#f5f8fa] px-2.5 py-1 text-[13px] font-medium text-[#172e3d] hover:border-[#176b70]"
            title="Edit body region"
          >
            {regionLabel(exam.body_part)}
            <Pencil className="h-3.5 w-3.5 text-[#536975]" />
          </button>
          <Badge tone={exam.review_status === 'reviewed' ? 'teal' : 'neutral'}>
            {exam.review_status === 'reviewed' ? 'Reviewed' : 'Pending'}
          </Badge>
          {exam.is_flagged && exam.review_status === 'pending' && <Badge tone="blue">AI flagged</Badge>}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={!prevExam}
            onClick={() => prevExam && onSelect(prevExam.id)}
            className="clinic-btn !min-h-[34px] !px-2.5 !py-1 text-[13px]"
            aria-label="Previous examination"
          >
            <ChevronLeft className="h-4 w-4" />
            Prev
          </button>
          <select
            aria-label="Select examination"
            value={exam.id}
            onChange={(e) => onSelect(Number(e.target.value))}
            className="clinic-field !min-h-[34px] !py-1 text-[13px] font-medium tabular-nums"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>{c.case_code}</option>
            ))}
          </select>
          <button
            type="button"
            disabled={!nextExam}
            onClick={() => nextExam && onSelect(nextExam.id)}
            className="clinic-btn !min-h-[34px] !px-2.5 !py-1 text-[13px]"
            aria-label="Next examination"
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </button>

          <div className="relative" ref={menuRef}>
            <button
              type="button"
              onClick={() => setMenuOpen((v) => !v)}
              aria-label="Examination actions"
              aria-expanded={menuOpen}
              className="clinic-btn !min-h-[34px] !px-2 !py-1"
            >
              <MoreVertical className="h-4 w-4" />
            </button>
            {menuOpen && (
              <div role="menu" className="absolute right-0 top-full z-30 mt-1 w-48 rounded-lg border border-[#dce5e9] bg-white p-1 shadow-md">
                <button
                  type="button"
                  role="menuitem"
                  disabled={!!busyAction}
                  onClick={() => {
                    setMenuOpen(false);
                    onDelete(exam.id);
                  }}
                  className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-[13px] font-medium text-[#a12e2a] hover:bg-[#fff1ef]"
                >
                  <Trash2 className="h-4 w-4" />
                  Delete examination
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* PACS Split Workspace: 70% Viewer | 30% Structured Sidebar */}
      <div className="pacs-grid">
        {/* Left: Near-black PACS Radiograph Viewer */}
        <div
          ref={viewerRef}
          className={`flex flex-col rounded-[12px] border border-[#1a2b36] bg-[#050a0e] p-3 text-white min-h-0 ${
            isFullscreen ? 'fixed inset-0 z-50 rounded-none' : 'h-full'
          }`}
        >
          {/* Compact Icon Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#162833] pb-2.5 shrink-0">
            <div className="flex items-center gap-2">
              <div className="inline-flex rounded-lg border border-[#1f3947] bg-[#0b151c] p-0.5 text-[12px]">
                <button
                  type="button"
                  onClick={() => setShowHeatmap(false)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium ${
                    !heatmapActive ? 'bg-[#1f3947] text-white' : 'text-[#9cb6c2]'
                  }`}
                >
                  <Eye className="h-3.5 w-3.5" />
                  Original
                </button>
                <button
                  type="button"
                  disabled={!heatmapAvailable}
                  onClick={() => setShowHeatmap(true)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium disabled:opacity-40 ${
                    heatmapActive ? 'bg-[#1f3947] text-[#73DFCA]' : 'text-[#9cb6c2]'
                  }`}
                >
                  <Flame className="h-3.5 w-3.5" />
                  {heatmapAvailable ? 'AI overlay' : 'Overlay unavailable'}
                </button>
              </div>
              <InfoTooltip dark text="Grad-CAM highlights regions influencing the model score. It does not define lesion boundaries." label="Heatmap information" />
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => { if (zoom <= 1.25) setPan({ x: 0, y: 0 }); setZoom((z) => Math.max(1, +(z - 0.25).toFixed(2))); }}
                className="rounded-md border border-[#1f3947] bg-[#0b151c] p-1.5 text-[#c5dade] hover:text-white"
                title="Zoom out"
                aria-label="Zoom out"
              >
                <ZoomOut className="h-4 w-4" />
              </button>
              <span className="min-w-[42px] text-center text-[12px] font-medium text-[#c5dade] tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(4, +(z + 0.25).toFixed(2)))}
                className="rounded-md border border-[#1f3947] bg-[#0b151c] p-1.5 text-[#c5dade] hover:text-white"
                title="Zoom in"
                aria-label="Zoom in"
              >
                <ZoomIn className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={resetView}
                className="rounded-md border border-[#1f3947] bg-[#0b151c] p-1.5 text-[#c5dade] hover:text-white"
                title="Reset view"
                aria-label="Reset view"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={toggleFullscreen}
                className="rounded-md border border-[#1f3947] bg-[#0b151c] p-1.5 text-[#c5dade] hover:text-white"
                title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
                aria-label={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
              >
                {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {/* Dominant Radiograph Viewport */}
          <div
            className="relative my-2 flex flex-1 min-h-0 items-center justify-center overflow-hidden rounded-lg bg-[#020508] select-none"
            style={{ cursor: zoom > 1 ? (dragging ? 'grabbing' : 'grab') : 'default' }}
            tabIndex={0}
            aria-label="X-ray viewer. Use arrow keys to pan when zoomed."
            onKeyDown={(e) => {
              if (zoom <= 1) return;
              const moves: Record<string, [number, number]> = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] };
              const m = moves[e.key];
              if (m) { e.preventDefault(); setPan((p) => ({ x: p.x + m[0], y: p.y + m[1] })); }
            }}
            onMouseDown={(e) => { if (zoom <= 1) return; setDragging(true); setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y }); }}
            onMouseMove={(e) => { if (!dragging) return; setPan({ x: e.clientX - dragStart.x, y: e.clientY - dragStart.y }); }}
            onMouseUp={() => setDragging(false)}
            onMouseLeave={() => setDragging(false)}
          >
            <div
              className="relative flex h-full w-full items-center justify-center transition-transform duration-75"
              style={{
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                filter: `brightness(${brightness}%) contrast(${contrast}%)`,
              }}
            >
              {imageFailed ? (
                <div className="p-6 text-center text-[#c5dade]"><ImageOff className="mx-auto mb-2" />Image unavailable.</div>
              ) : (
                <div className="relative inline-flex max-h-full max-w-full items-center justify-center">
                  <img
                    src={exam.image_url}
                    onError={() => setImageFailed(true)}
                    alt={`Radiograph ${exam.case_code}`}
                    draggable={false}
                    className="max-h-full max-w-full object-contain"
                    style={{ maxHeight: isFullscreen ? 'calc(100dvh - 120px)' : 'calc(100dvh - 285px)' }}
                  />
                  {heatmapActive && pred?.heatmap_url && (
                    <img
                      src={pred.heatmap_url + '?v=' + exam.region_version}
                      alt="Model attention overlay"
                      onError={() => { setOverlayFailed(true); setShowHeatmap(false); }}
                      draggable={false}
                      style={{ opacity: heatmapOpacity }}
                      className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                    />
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Compact Windowing Sliders */}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 border-t border-[#162833] pt-2.5 text-[12px] shrink-0">
            <label className="flex items-center gap-2 text-[#c5dade]">
              <Sliders className="h-3.5 w-3.5 shrink-0" />
              <span>Bright</span>
              <input type="range" min={50} max={160} value={brightness} onChange={(e) => setBrightness(Number(e.target.value))} className="w-full accent-[#73DFCA]" />
              <span className="w-9 text-right tabular-nums">{brightness}%</span>
            </label>
            <label className="flex items-center gap-2 text-[#c5dade]">
              <span>Contrast</span>
              <input type="range" min={50} max={160} value={contrast} onChange={(e) => setContrast(Number(e.target.value))} className="w-full accent-[#73DFCA]" />
              <span className="w-9 text-right tabular-nums">{contrast}%</span>
            </label>
            {heatmapActive && (
              <label className="flex items-center gap-2 text-[#c5dade]">
                <span>Opacity</span>
                <input type="range" min={0} max={1} step={0.05} value={heatmapOpacity} onChange={(e) => setHeatmapOpacity(Number(e.target.value))} className="w-full accent-[#73DFCA]" />
                <span className="w-9 text-right tabular-nums">{Math.round(heatmapOpacity * 100)}%</span>
              </label>
            )}
          </div>
        </div>

        {/* Right: Structured 30% Examination Sidebar */}
        <aside className="flex flex-col rounded-[12px] border border-[#dce5e9] bg-white min-h-0 h-full overflow-hidden">
          <div className="flex-1 overflow-y-auto p-4 space-y-5">
            {/* SECTION A — Examination details */}
            <section className="space-y-2">
              <h2 className="text-[16px] font-semibold text-[#172e3d]">Examination details</h2>
              <dl className="clinic-dl text-[13px]">
                <div><dt>Case ID</dt><dd className="tabular-nums">{exam.case_code}</dd></div>
                <div><dt>Body region</dt><dd>{regionLabel(exam.body_part)}</dd></div>
                <div><dt>Upload time</dt><dd>{new Date(exam.upload_timestamp).toLocaleString()}</dd></div>
                <div><dt>Waiting time</dt><dd className="tabular-nums">{fmtWait(exam.wait_seconds)}</dd></div>
                <div><dt>Review status</dt><dd>{exam.review_status === 'reviewed' ? 'Reviewed' : 'Pending'}</dd></div>
                <div><dt>Clinical priority</dt><dd><PriorityBadge exam={exam} /></dd></div>
              </dl>
            </section>

            {/* SECTION B — Review summary */}
            <section className="space-y-2.5 border-t border-[#e4ebee] pt-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[16px] font-semibold text-[#172e3d]">Review summary</h2>
                <Badge tone={assessment.tone}>{assessment.label}</Badge>
              </div>
              {exam.eligibility_reason && (
                <p className="text-[13px] text-[#536975]">{exam.eligibility_reason}</p>
              )}
              {exam.priority_level === 'emergency' && !exam.emergency_acknowledged_at && (
                <div role="status" className="clinic-notice danger space-y-2">
                  <p><strong>Emergency priority awaiting acknowledgement.</strong></p>
                  <button className="clinic-btn clinic-btn-primary w-full" disabled={!!busyAction} onClick={() => onAcknowledge(exam)}>
                    Acknowledge emergency
                  </button>
                </div>
              )}
              {warnings.length > 0 && (
                <div className="clinic-notice warn text-[13px]">
                  <strong>Requires independent review</strong>
                  <ul className="list-disc pl-4 mt-1 space-y-0.5">
                    {warnings.map((r) => <li key={r}>{advisoryText(r)}</li>)}
                  </ul>
                </div>
              )}
            </section>

            {/* SECTION C — Additional findings */}
            <section className="space-y-2.5 border-t border-[#e4ebee] pt-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[16px] font-semibold text-[#172e3d]">Additional findings</h2>
                <Badge>{pred?.calibrated_pneumothorax_score != null ? 'Calibrated research estimate' : 'Uncalibrated scores'}</Badge>
              </div>

              {pred?.status === 'available' ? (
                <>
                  <dl className="clinic-dl text-[13px]">
                    {pred.calibrated_pneumothorax_score != null && (
                      <div>
                        <dt>Pneumothorax ({pred.calibration_version ?? 'calibration_v1'})</dt>
                        <dd className="tabular-nums">{formatScore(pred.calibrated_pneumothorax_score)}</dd>
                      </div>
                    )}
                    <div>
                      <dt>Pneumothorax (raw)</dt>
                      <dd className="tabular-nums">{formatScore(pred.pneumothorax_score)}</dd>
                    </div>
                  </dl>
                  <details className="clinic-details !mt-1 !pt-2 text-[13px]">
                    <summary>All model scores</summary>
                    <dl className="clinic-dl mt-2">
                      {Object.entries(pred.pathology_scores ?? {}).map(([name, val]) => (
                        <div key={name}><dt>{name}</dt><dd className="tabular-nums">{formatScore(val)}</dd></div>
                      ))}
                    </dl>
                  </details>
                </>
              ) : (
                <div className="clinic-notice warn text-[13px]">AI findings unavailable. Review the original radiograph.</div>
              )}

              {/* Single collapsed Technical details */}
              <details className="clinic-details !mt-1 !pt-2 text-[13px]">
                <summary>Technical details</summary>
                <dl className="clinic-dl mt-2">
                  <div><dt>Source file</dt><dd>{exam.original_filename}</dd></div>
                  <div><dt>Dimensions</dt><dd>{exam.width} × {exam.height} ({exam.image_format})</dd></div>
                  {isChest && <>
                    <div><dt>Model agreement</dt><dd>{evidenceFindings.length ? (evidenceFindings.every(([, x]) => x.status === 'agreement') ? 'Agree' : 'Check differences') : 'Not assessed'}</dd></div>
                    <div><dt>Stability</dt><dd>{stabilityText(pred?.stability_label)}</dd></div>
                    <div><dt>Reference similarity</dt><dd>{shiftText(pred?.shift_status)}</dd></div>
                  </>}
                  <div><dt>Model</dt><dd>{pred?.model_name ?? 'Unavailable'}</dd></div>
                  <div><dt>Device / latency</dt><dd>{pred?.device ?? '—'} · {pred?.inference_latency_ms != null ? `${pred.inference_latency_ms} ms` : '—'}</dd></div>
                  <div><dt>TTA std / Shift dist</dt><dd>{formatScore(pred?.tta_std_score)} / {formatScore(pred?.shift_distance)}</dd></div>
                  <div><dt>Reference</dt><dd>{pred?.reference_version ?? '—'} (n={pred?.shift_reference_size ?? '—'}, th={formatScore(pred?.shift_threshold)})</dd></div>
                  <div><dt>Routine overtakes</dt><dd>{exam.bypass_count}{exam.is_protected ? ' · protected' : ''}</dd></div>
                </dl>
                {isChest && pred?.model_evidence && (
                  <div className="mt-2 space-y-1.5 border-t border-[#e4ebee] pt-2">
                    {evidenceFindings.map(([name, r]) => (
                      <div key={name} className="flex justify-between gap-2 text-[12px] text-[#536975]">
                        <span>{name}: {r.status}</span>
                        <span className="tabular-nums">
                          {Object.entries(r.scores).map(([m, v]) => `${modelLabel(m)}: ${formatScore(v)}`).join(' · ')}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </details>
            </section>

            <p className="text-[12px] text-[#536975] border-t border-[#e4ebee] pt-3">
              Research prototype only — AI outputs are not confirmed diagnoses and do not assign clinical urgency.
            </p>
          </div>

          {/* SECTION D — Sticky Review actions */}
          <div className="border-t border-[#dce5e9] bg-[#f8fafb] p-3.5 space-y-2.5 shrink-0">
            <div className="flex items-center justify-between gap-2 text-[13px]">
              <span className="text-[#536975]">Priority: <strong className="text-[#172e3d] capitalize">{exam.priority_level}</strong></span>
              <button type="button" onClick={() => setPriorityOpen(true)} className="clinic-btn !min-h-[32px] !px-2.5 !py-1 text-[12px]">
                <SlidersHorizontal className="h-3.5 w-3.5" />
                Change priority
              </button>
            </div>
            {exam.review_status === 'pending' ? (
              <button
                type="button"
                className="clinic-btn clinic-btn-primary w-full"
                disabled={!!busyAction}
                onClick={() => { if (window.confirm('Confirm that you have reviewed the examination?')) onReview(exam.id); }}
              >
                <CheckCircle2 className="h-4 w-4" />
                Complete review
              </button>
            ) : (
              <div className="flex items-center justify-center gap-1.5 rounded-lg bg-[#dcefeb] py-2 text-[13px] font-semibold text-[#175c56]">
                <CheckCircle2 className="h-4 w-4" />
                Review completed
              </div>
            )}
          </div>
        </aside>
      </div>

      {/* Change Priority Modal */}
      {priorityOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label={`Change priority for ${exam.case_code}`}>
          <div className="clinic-card card-pad w-full max-w-lg max-h-[90vh] overflow-y-auto space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="clinic-section-title">Change priority · {exam.case_code}</h2>
              <button type="button" className="clinic-btn" onClick={() => setPriorityOpen(false)} aria-label="Close priority modal"><X className="h-4 w-4" /></button>
            </div>
            <ClinicalPriorityPanel
              key={exam.id}
              exam={exam}
              disabled={!!busyAction}
              onSetPriority={async (ex, lvl, rsn) => { await onSetPriority(ex, lvl, rsn); setPriorityOpen(false); }}
              onAcknowledge={onAcknowledge}
            />
          </div>
        </div>
      )}

      {/* Edit Body Region Modal */}
      {regionOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label={`Edit body region for ${exam.case_code}`}>
          <div className="clinic-card card-pad w-full max-w-md max-h-[90vh] overflow-y-auto space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="clinic-section-title">Edit body region · {exam.case_code}</h2>
              <button type="button" className="clinic-btn" onClick={() => setRegionOpen(false)} aria-label="Close region modal"><X className="h-4 w-4" /></button>
            </div>
            <AnatomyPanel
              key={exam.id + ':' + exam.region_version}
              exam={exam}
              disabled={!!busyAction}
              onUpdate={async (id, part, ver, rsn) => { await onUpdateRegion(id, part, ver, rsn); setRegionOpen(false); }}
            />
          </div>
        </div>
      )}
    </div>
  );
};
