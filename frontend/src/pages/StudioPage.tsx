import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  Flame,
  RotateCcw,
  Sliders,
  Trash2,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { ClinicalPriorityPanel, type PriorityActions } from '../components/ClinicalPriorityPanel';
import { confirmedChest } from '../types/vigil';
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
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [heatmapOpacity, setHeatmapOpacity] = useState(0.65);
  const [brightness, setBrightness] = useState(100);
  const [contrast, setContrast] = useState(100);

  const currentIdx = Math.max(
    0,
    cases.findIndex((c) => c.id === selectedId),
  );
  const exam = cases[currentIdx] || null;
  const prevExam = currentIdx > 0 ? cases[currentIdx - 1] : null;
  const nextExam = currentIdx >= 0 && currentIdx < cases.length - 1 ? cases[currentIdx + 1] : null;

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setBrightness(100);
    setContrast(100);
  };

  if (!exam) {
    return (
      <div className="rounded-2xl border border-[#E1E7EB] bg-white p-12 text-center">
        <h2 className="text-[18px] font-semibold text-[#172B34]">No examination selected</h2>
        <p className="mt-1.5 text-[14px] text-[#526572]">
          Upload or import a chest X-ray in the worklist to inspect it here.
        </p>
        <button
          type="button"
          onClick={onBackToWorklist}
          className="mt-4 inline-flex h-10 items-center gap-2 rounded-lg bg-[#73DFCA] px-4 text-[14px] font-medium text-[#102F39]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to worklist
        </button>
      </div>
    );
  }

  const isChest = confirmedChest(exam);
  const pred = exam.region_source === "legacy_unconfirmed" ? null : exam.prediction;
  const heatmapAvailable = isChest && pred?.heatmap_status === 'available' && !!pred.heatmap_url;
  const heatmapActive = showHeatmap && heatmapAvailable;

  return (
    <div className="space-y-5">
      {/* Header & Navigation Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={onBackToWorklist}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-[#E1E7EB] bg-white px-3.5 text-[14px] font-medium text-[#172B34] hover:border-[#73DFCA]"
          >
            <ArrowLeft className="h-4 w-4 text-[#526572]" />
            Back to worklist
          </button>
          <div className="flex items-center gap-1.5">
            <h1 className="text-[28px] font-[650] leading-tight tracking-[-0.02em] text-[#172B34] tabular-nums">
              Examination {exam.case_code}
            </h1>
            <InfoTooltip text={`Source file: ${exam.original_filename}`} label="Source filename" />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={!prevExam}
            onClick={() => {
              if (prevExam) {
                onSelect(prevExam.id);
                resetView();
              }
            }}
            className="inline-flex h-10 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-3 text-[14px] font-medium text-[#172B34] hover:border-[#73DFCA] disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" />
            Previous examination
          </button>

          <select
            aria-label="Select examination"
            value={exam.id}
            onChange={(e) => {
              onSelect(Number(e.target.value));
              resetView();
            }}
            className="h-10 rounded-lg border border-[#E1E7EB] bg-white px-3 text-[14px] font-medium text-[#172B34] tabular-nums"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.case_code}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={!nextExam}
            onClick={() => {
              if (nextExam) {
                onSelect(nextExam.id);
                resetView();
              }
            }}
            className="inline-flex h-10 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-3 text-[14px] font-medium text-[#172B34] hover:border-[#73DFCA] disabled:opacity-40"
          >
            Next examination
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Two-Column Viewer & Findings */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.55fr_1fr] lg:items-start">
        {/* Left: Dark Medical Image Viewer */}
        <div className="rounded-2xl border border-[#16333d] bg-[#050D12] p-5 text-white">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#142f38] pb-3">
            <div className="flex items-center gap-2">
              <div className="inline-flex rounded-lg border border-[#214754] bg-[#0e252e] p-1 text-[13px]">
                <button
                  type="button"
                  onClick={() => setShowHeatmap(false)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 font-medium ${
                    !heatmapActive ? 'bg-[#214754] text-white' : 'text-[#9ebcc5]'
                  }`}
                >
                  <Eye className="h-3.5 w-3.5" />
                  Original
                </button>
                <button
                  type="button"
                  disabled={!heatmapAvailable}
                  onClick={() => setShowHeatmap(true)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 font-medium disabled:opacity-40 ${
                    heatmapActive ? 'bg-[#214754] text-[#73DFCA]' : 'text-[#9ebcc5]'
                  }`}
                >
                  <Flame className="h-3.5 w-3.5" />
                  {heatmapAvailable ? 'Heatmap' : 'Heatmap unavailable'}
                </button>
              </div>
              <InfoTooltip
                dark
                text="Highlights regions that influenced the model prediction. It does not establish lesion boundaries."
                label="Heatmap information"
              />
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(1, +(z - 0.25).toFixed(2)))}
                className="rounded-md border border-[#214754] bg-[#0e252e] p-2 text-[#c5dade] hover:text-white"
                title="Zoom out"
                aria-label="Zoom out"
              >
                <ZoomOut className="h-4 w-4" />
              </button>
              <span className="min-w-[48px] text-center text-[13px] font-medium text-[#c5dade] tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(4, +(z + 0.25).toFixed(2)))}
                className="rounded-md border border-[#214754] bg-[#0e252e] p-2 text-[#c5dade] hover:text-white"
                title="Zoom in"
                aria-label="Zoom in"
              >
                <ZoomIn className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={resetView}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#214754] bg-[#0e252e] px-2.5 py-2 text-[13px] text-[#c5dade] hover:text-white"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>
          </div>

          {!heatmapAvailable && (
            <div className="mt-3 rounded-lg border border-[#244b58] bg-[#0e252e] px-3 py-2 text-[13px] text-[#c5dade]">
              Heatmap is unavailable for this examination. Original radiograph is displayed.
            </div>
          )}

          {/* Interactive Viewport */}
          <div
            className="relative my-3 flex h-[480px] items-center justify-center overflow-hidden rounded-xl border border-[#142f38] bg-[#02070a] select-none"
            style={{ cursor: zoom > 1 ? (dragging ? 'grabbing' : 'grab') : 'default' }}
            onMouseDown={(e) => {
              if (zoom <= 1) return;
              setDragging(true);
              setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
            }}
            onMouseMove={(e) => {
              if (!dragging) return;
              setPan({ x: e.clientX - dragStart.x, y: e.clientY - dragStart.y });
            }}
            onMouseUp={() => setDragging(false)}
            onMouseLeave={() => setDragging(false)}
          >
            <div
              className="relative inline-block transition-transform duration-75"
              style={{
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                filter: `brightness(${brightness}%) contrast(${contrast}%)`,
              }}
            >
              <img
                src={exam.image_url}
                alt={`Radiograph ${exam.case_code}`}
                draggable={false}
                className="max-h-[455px] w-auto object-contain"
              />
              {heatmapActive && pred?.heatmap_url && (
                <img
                  src={pred.heatmap_url + "?v=" + exam.region_version}
                  alt="Model attribution heatmap"
                  draggable={false}
                  style={{ opacity: heatmapOpacity }}
                  className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                />
              )}
            </div>
          </div>

          {/* Windowing & Opacity Controls */}
          <div className="grid grid-cols-1 gap-4 border-t border-[#142f38] pt-3 text-[13px] sm:grid-cols-3">
            {heatmapActive ? (
              <label className="flex flex-col gap-1.5 text-[#c5dade]">
                <span className="flex justify-between">
                  <span>Heatmap opacity</span>
                  <span className="tabular-nums">{Math.round(heatmapOpacity * 100)}%</span>
                </span>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={heatmapOpacity}
                  onChange={(e) => setHeatmapOpacity(Number(e.target.value))}
                  className="accent-[#73DFCA]"
                />
              </label>
            ) : (
              <div className="flex items-center text-[13px] text-[#7f9ca6]">
                Switch to Heatmap to adjust overlay opacity.
              </div>
            )}
            <label className="flex flex-col gap-1.5 text-[#c5dade]">
              <span className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5">
                  <Sliders className="h-3.5 w-3.5" /> Brightness
                </span>
                <span className="tabular-nums">{brightness}%</span>
              </span>
              <input
                type="range"
                min={50}
                max={160}
                value={brightness}
                onChange={(e) => setBrightness(Number(e.target.value))}
                className="accent-[#73DFCA]"
              />
            </label>
            <label className="flex flex-col gap-1.5 text-[#c5dade]">
              <span className="flex justify-between">
                <span>Contrast</span>
                <span className="tabular-nums">{contrast}%</span>
              </span>
              <input
                type="range"
                min={50}
                max={160}
                value={contrast}
                onChange={(e) => setContrast(Number(e.target.value))}
                className="accent-[#73DFCA]"
              />
            </label>
          </div>
        </div>

        {/* Right: Dark AI Findings Panel */}
        <aside className="space-y-4 rounded-2xl border border-[#193c48] bg-[#102C36] p-5 text-white sm:p-6">
          <AnatomyPanel key={exam.id + ":" + exam.region_version} exam={exam} disabled={!!busyAction} onUpdate={onUpdateRegion} />
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-[18px] font-semibold text-white">AI findings</h2>
            <span className="inline-flex items-center gap-1 rounded-md bg-[#173945] px-2.5 py-1 text-[12px] font-medium text-[#d5ecef]">
              Uncalibrated
              <InfoTooltip
                dark
                text="The model score has not been validated as a clinical probability."
              />
            </span>
          </div>

          {pred?.error_message && (
            <div className="rounded-lg border border-[#fecdca] bg-[#fee4e2] p-3 text-[13px] text-[#b42318]">
              {pred.error_message}
            </div>
          )}

          <p className="text-[13px] text-[#c5dade]">Primary model scores · {pred?.model_name ?? "Unavailable"}</p>
          {/* Model Findings */}
          <div className="space-y-2.5 rounded-xl border border-[#244b58] bg-[#153642] p-4">
            {pred?.pathology_scores && Object.keys(pred.pathology_scores).length > 0 ? (
              Object.entries(pred.pathology_scores).map(([name, val]) => (
                <div key={name} className="space-y-1">
                  <div className="flex justify-between text-[14px]">
                    <span className={name === 'Pneumothorax' ? 'font-semibold text-[#73DFCA]' : 'text-[#d7e7ec]'}>
                      {name}
                    </span>
                    <span className="font-medium tabular-nums">{val.toFixed(3)}</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#244b58]">
                    <div
                      className={`h-full ${name === 'Pneumothorax' ? 'bg-[#73DFCA]' : 'bg-[#6ba0b0]'}`}
                      style={{ width: `${Math.min(100, Math.round(val * 100))}%` }}
                    />
                  </div>
                </div>
              ))
            ) : (
              <p className="text-[14px] text-[#c5dade]">Model scores unavailable. Radiologist review is required.</p>
            )}
          </div>

          {isChest && <>
          <div className="rounded-xl border border-[#244b58] bg-[#153642] p-4 space-y-3">
            <h3 className="font-semibold text-white">Cross-model agreement</h3>
            {pred?.model_evidence ? (
              <>
                <div className="space-y-2">
                  {pred.model_evidence.models.map(model => (
                    <div key={model.name} className="text-[12px]">
                      <div className="flex justify-between gap-2">
                        <span className="break-all text-[#d7e7ec]">{model.name}</span>
                        <span className={model.status === 'available' ? 'text-[#73DFCA]' : 'text-[#FFCD90]'}>{model.status}</span>
                      </div>
                      {model.error && <p className="text-[#FFCD90]">{model.error}</p>}
                    </div>
                  ))}
                </div>
                {Object.entries(pred.model_evidence.findings).map(([finding, result]) => (
                  <div key={finding} className="border-t border-[#244b58] pt-2 text-[13px]">
                    <div className="flex justify-between gap-2">
                      <strong>{finding}</strong>
                      <span className={result.status === 'agreement' ? 'text-[#73DFCA]' : 'text-[#FFCD90]'}>
                        {result.status.replaceAll('_', ' ')}
                      </span>
                    </div>
                    {Object.entries(result.scores).map(([name, score]) => (
                      <div key={name} className="flex justify-between gap-2 text-[#c5dade]">
                        <span className="break-all">{name}</span><span>{score.toFixed(3)}</span>
                      </div>
                    ))}
                    <p className="text-[#c5dade]">Score spread: {result.spread?.toFixed(3) ?? 'Unavailable'}</p>
                  </div>
                ))}
                {pred.model_evidence.review_reasons.length > 0 && (
                  <p className="text-[13px] text-[#FFCD90]">Manual review needed; cross-model comparison is unreliable.</p>
                )}
                <p className="text-[12px] text-[#c5dade]">{pred.model_evidence.score_semantics} Agreement does not establish correctness or urgency.</p>
              </>
            ) : <p className="text-[13px] text-[#c5dade]">Not recorded for this examination. Import a new image to compare models.</p>}
          </div>

          {/* Essential Reliability & Queue Status */}
          <div className="divide-y divide-[#1d424e] text-[14px]">
            <div className="flex items-center justify-between py-2.5">
              <span className="inline-flex items-center gap-1.5 text-[#c5dade]">
                Prediction stability
                <InfoTooltip
                  dark
                  text="Measures how consistently the model responds to small image variations."
                />
              </span>
              <span className="font-medium text-white">
                {pred?.stability_label ?? 'Unavailable'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span className="inline-flex items-center gap-1.5 text-[#c5dade]">
                Distribution check
                <InfoTooltip
                  dark
                  text="Compares the image with the reference dataset."
                />
              </span>
              <span
                className={`font-medium ${
                  pred?.shift_status === 'Unfamiliarity warning' ? 'text-[#FFCD90]' : 'text-white'
                }`}
              >
                {pred?.shift_status ?? 'Reference data insufficient'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span className="text-[#c5dade]">Queue protection</span>
              <span className="font-medium text-white tabular-nums">
                {exam.bypass_count} bypasses · {exam.review_status === 'reviewed' ? 'Reviewed' : 'Pending'}
              </span>
            </div>
          </div>

          {/* Unfamiliarity or Quality Warnings */}
          {(pred?.shift_status === 'Unfamiliarity warning' || exam.quality_warnings.length > 0) && (
            <div className="rounded-xl border border-[#6e4b1f] bg-[#2e2314] p-3 text-[13px] text-[#FFCD90]">
              <div className="flex items-center gap-1.5 font-medium">
                <AlertTriangle className="h-4 w-4" />
                Attention required
              </div>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {pred?.shift_status === 'Unfamiliarity warning' && (
                  <li>This radiograph differs from the reference dataset.</li>
                )}
                {exam.quality_warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Collapsed Technical Details */}
          <details className="border-t border-[#1d424e] pt-3 text-[13px] text-[#c5dade]">
            <summary className="cursor-pointer font-medium text-[#9ec0ca]">Technical details</summary>
            <div className="mt-2.5 space-y-1.5 text-[12.5px]">
              <div className="flex justify-between gap-2">
                <span>Model checkpoint</span>
                <span className="text-right text-white">{pred?.model_version ?? '—'}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Device</span>
                <span className="text-white">{pred?.device ?? '—'}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Inference time</span>
                <span className="text-white tabular-nums">
                  {pred?.inference_latency_ms ? `${pred.inference_latency_ms} ms` : '—'}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span>TTA std deviation</span>
                <span className="text-white tabular-nums">
                  {pred?.tta_std_score !== null && pred?.tta_std_score !== undefined
                    ? pred.tta_std_score.toFixed(4)
                    : '—'}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Distribution distance</span>
                <span className="text-white tabular-nums">
                  {pred?.shift_distance !== null && pred?.shift_distance !== undefined
                    ? pred.shift_distance.toFixed(4)
                    : '—'}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Image resolution</span>
                <span className="text-white tabular-nums">
                  {exam.width} × {exam.height} px ({exam.image_format})
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Contrast std dev</span>
                <span className="text-white tabular-nums">{exam.contrast_std ?? '—'}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Original filename</span>
                <span className="truncate text-right text-white" title={exam.original_filename}>
                  {exam.original_filename}
                </span>
              </div>
            </div>
          </details>

          </>}
          <p className="text-[13px] text-[#c5dade]">
            Scores are uncalibrated. Radiologist review is required.
          </p>

          <ClinicalPriorityPanel key={exam.id} exam={exam} disabled={!!busyAction}
            onSetPriority={onSetPriority} onAcknowledge={onAcknowledge} />
          {/* Actions */}
          <div className="flex gap-2.5">
            {exam.review_status === 'pending' ? (
              <button
                type="button"
                disabled={!!busyAction}
                onClick={() => onReview(exam.id)}
                className="h-10 flex-1 rounded-lg bg-[#73DFCA] px-4 text-[14px] font-medium text-[#102F39] hover:bg-[#5ed4bd] disabled:opacity-50"
              >
                Complete review
              </button>
            ) : (
              <div className="flex h-10 flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#173945] text-[13px] font-medium text-[#73DFCA]">
                <CheckCircle2 className="h-4 w-4" /> Reviewed
              </div>
            )}
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() => onDelete(exam.id)}
              title="Delete examination"
              aria-label="Delete examination"
              className="inline-flex h-10 items-center justify-center rounded-lg border border-[#4b2d30] bg-[#2c191c] px-3.5 text-[#f9b4ae] hover:bg-[#3e2226]"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
};
