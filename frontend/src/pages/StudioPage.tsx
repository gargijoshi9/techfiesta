import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  Flame,
  RotateCcw,
  Sliders,
  Trash2,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { Examination } from '../types/vigil';

interface StudioPageProps {
  cases: Examination[];
  selectedId: number | null;
  busyAction: string | null;
  onSelect: (id: number) => void;
  onReview: (id: number) => void;
  onDelete: (id: number) => void;
}

export const StudioPage: React.FC<StudioPageProps> = ({
  cases,
  selectedId,
  busyAction,
  onSelect,
  onReview,
  onDelete,
}) => {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [heatmapOpacity, setHeatmapOpacity] = useState(0.65);
  const [brightness, setBrightness] = useState(100);
  const [contrast, setContrast] = useState(100);

  const exam = cases.find((c) => c.id === selectedId) || cases[0] || null;

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setBrightness(100);
    setContrast(100);
  };

  if (!exam) {
    return (
      <div className="rounded-2xl border border-[#DAE2E6] bg-white p-10 text-center">
        <h2 className="text-lg font-bold text-[#102C36]">No examination selected</h2>
        <p className="mt-1 text-sm text-[#506776]">
          Upload or import a chest radiograph in the Worklist tab to inspect it in the AI Examination Studio.
        </p>
      </div>
    );
  }

  const pred = exam.prediction;
  const heatmapAvailable = pred?.heatmap_status === 'available' && !!pred.heatmap_url;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#506776]">
            AI Examination Studio · Real model inference &amp; Grad-CAM attribution
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#102C36]">{exam.case_code} · {exam.original_filename}</h1>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Select examination"
            value={exam.id}
            onChange={(e) => {
              onSelect(Number(e.target.value));
              resetView();
            }}
            className="rounded-lg border border-[#c9d6da] bg-white px-3 py-1.5 font-mono text-xs font-semibold text-[#102C36]"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.case_code} — {c.original_filename}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.5fr_1fr] lg:items-start">
        {/* Left: Dark Medical Image Viewer */}
        <div className="rounded-2xl border border-[#16333d] bg-[#050D12] p-4 text-white">
          {/* Viewer Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#142f38] pb-3">
            <div className="inline-flex rounded-lg border border-[#214754] bg-[#0e252e] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setShowHeatmap(false)}
                className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-semibold ${
                  !showHeatmap || !heatmapAvailable ? 'bg-[#214754] text-white' : 'text-[#9ebcc5]'
                }`}
              >
                <Eye className="h-3.5 w-3.5" />
                Original
              </button>
              <button
                type="button"
                disabled={!heatmapAvailable}
                onClick={() => setShowHeatmap(true)}
                className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-semibold disabled:opacity-40 ${
                  showHeatmap && heatmapAvailable ? 'bg-[#214754] text-[#78E7CF]' : 'text-[#9ebcc5]'
                }`}
              >
                <Flame className="h-3.5 w-3.5" />
                {heatmapAvailable ? 'Grad-CAM Attribution' : 'Grad-CAM Unavailable'}
              </button>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(1, +(z - 0.25).toFixed(2)))}
                className="rounded-md border border-[#214754] bg-[#0e252e] p-1.5 text-[#c5dade] hover:text-white"
                title="Zoom out"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="min-w-[44px] text-center font-mono text-xs text-[#c5dade] tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(4, +(z + 0.25).toFixed(2)))}
                className="rounded-md border border-[#214754] bg-[#0e252e] p-1.5 text-[#c5dade] hover:text-white"
                title="Zoom in"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={resetView}
                className="inline-flex items-center gap-1 rounded-md border border-[#214754] bg-[#0e252e] px-2 py-1.5 text-xs text-[#c5dade] hover:text-white"
                title="Reset view"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>
          </div>

          {/* Interactive Viewport */}
          <div
            className="relative my-3 flex h-[430px] items-center justify-center overflow-hidden rounded-xl border border-[#142f38] bg-[#02070a] select-none"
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
                className="max-h-[400px] w-auto object-contain"
              />
              {showHeatmap && heatmapAvailable && pred?.heatmap_url && (
                <img
                  src={pred.heatmap_url}
                  alt="Grad-CAM model attribution overlay"
                  draggable={false}
                  style={{ opacity: heatmapOpacity }}
                  className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                />
              )}
            </div>
          </div>

          {/* Windowing & Opacity Controls */}
          <div className="grid grid-cols-1 gap-3 border-t border-[#142f38] pt-3 text-xs sm:grid-cols-3">
            <label className="flex flex-col gap-1 text-[#9ebcc5]">
              <span className="flex justify-between font-mono text-[10px] uppercase">
                <span>Heatmap opacity</span>
                <span>{Math.round(heatmapOpacity * 100)}%</span>
              </span>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                disabled={!heatmapAvailable}
                value={heatmapOpacity}
                onChange={(e) => setHeatmapOpacity(Number(e.target.value))}
                className="accent-[#78E7CF]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[#9ebcc5]">
              <span className="flex items-center justify-between font-mono text-[10px] uppercase">
                <span className="inline-flex items-center gap-1"><Sliders className="h-3 w-3" /> Brightness</span>
                <span>{brightness}%</span>
              </span>
              <input
                type="range"
                min={50}
                max={160}
                value={brightness}
                onChange={(e) => setBrightness(Number(e.target.value))}
                className="accent-[#78E7CF]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[#9ebcc5]">
              <span className="flex justify-between font-mono text-[10px] uppercase">
                <span>Contrast</span>
                <span>{contrast}%</span>
              </span>
              <input
                type="range"
                min={50}
                max={160}
                value={contrast}
                onChange={(e) => setContrast(Number(e.target.value))}
                className="accent-[#78E7CF]"
              />
            </label>
          </div>

          <p className="mt-2.5 font-mono text-[11px] text-[#79dfcf]">
            Attribution notice: Grad-CAM highlights gradient sensitivity for Pneumothorax in the 224×224 center-cropped
            input mapped back to original coordinates. It is model attribution, not verified lesion segmentation.
          </p>
        </div>

        {/* Right: Clinical Information & Provenance Panel */}
        <aside className="space-y-4 rounded-2xl border border-[#193c48] bg-[#102C36] p-5 text-white">
          <div className="flex items-center justify-between">
            <div>
              <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#79dfcf]">
                Model findings (uncalibrated)
              </div>
              <h2 className="mt-0.5 text-lg font-bold text-white">Analysis Readout</h2>
            </div>
            <span
              className={`rounded px-2 py-0.5 font-mono text-[10px] font-bold uppercase ${
                pred?.status === 'available'
                  ? 'bg-[#173945] text-[#78E7CF]'
                  : 'bg-[#fee4e2] text-[#b42318]'
              }`}
            >
              {pred?.status ?? 'unavailable'}
            </span>
          </div>

          {pred?.error_message && (
            <div className="rounded-lg border border-[#fecdca] bg-[#fee4e2] p-3 text-xs text-[#b42318]">
              {pred.error_message}
            </div>
          )}

          {/* Pathology Scores */}
          <div className="space-y-2 rounded-xl border border-[#244b58] bg-[#153642] p-3.5">
            {pred?.pathology_scores && Object.keys(pred.pathology_scores).length > 0 ? (
              Object.entries(pred.pathology_scores).map(([name, val]) => (
                <div key={name} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className={name === 'Pneumothorax' ? 'font-bold text-[#78E7CF]' : 'text-[#c5dade]'}>
                      {name}
                    </span>
                    <span className="font-mono font-semibold tabular-nums">{val.toFixed(4)}</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#244b58]">
                    <div
                      className={`h-full ${name === 'Pneumothorax' ? 'bg-[#78E7CF]' : 'bg-[#6ba0b0]'}`}
                      style={{ width: `${Math.min(100, Math.round(val * 100))}%` }}
                    />
                  </div>
                </div>
              ))
            ) : (
              <p className="text-xs text-[#c5dade]">Model scores unavailable. Manual radiologist review required.</p>
            )}
            <p className="pt-1 text-[11px] text-[#9ab9c4]">
              Raw model outputs only (not calibrated clinical probabilities). Negative scores do not rule out pathology.
            </p>
          </div>

          {/* Provenance & Quality KV */}
          <div className="divide-y divide-[#1d424e] text-xs">
            <div className="flex justify-between py-2">
              <span className="text-[#9ab9c4]">Prediction stability (TTA)</span>
              <span className="font-mono text-white">
                {pred?.stability_label ? `${pred.stability_label} (σ=${pred.tta_std_score?.toFixed(4)})` : 'Unavailable'}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#9ab9c4]">Distribution status</span>
              <span className="font-mono text-white">
                {pred?.shift_status ?? 'Reference data insufficient'}
                {pred?.shift_distance !== null && pred?.shift_distance !== undefined
                  ? ` (${pred.shift_distance.toFixed(3)})`
                  : ''}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#9ab9c4]">Checkpoint / Device</span>
              <span className="font-mono text-white">{pred?.model_name} · {pred?.device}</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#9ab9c4]">Inference latency</span>
              <span className="font-mono text-white tabular-nums">
                {pred?.inference_latency_ms ? `${pred.inference_latency_ms} ms` : '—'}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#9ab9c4]">Image quality</span>
              <span className="font-mono text-white tabular-nums">
                {exam.width}×{exam.height} {exam.image_format} · σ={exam.contrast_std ?? '—'}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#9ab9c4]">Queue protection</span>
              <span className="font-mono text-white">
                {exam.bypass_count} bypasses · {exam.review_status}
              </span>
            </div>
          </div>

          {exam.quality_warnings.length > 0 && (
            <div className="rounded-lg border border-[#6e4b1f] bg-[#2e2314] p-2.5 text-xs text-[#FFCD90]">
              <div className="flex items-center gap-1 font-bold">
                <AlertTriangle className="h-3.5 w-3.5" /> Quality warning
              </div>
              {exam.quality_warnings.join(' ')}
            </div>
          )}

          {/* Review & Delete Actions */}
          <div className="flex gap-2 pt-1">
            {exam.review_status === 'pending' ? (
              <button
                type="button"
                disabled={!!busyAction}
                onClick={() => onReview(exam.id)}
                className="flex-1 rounded-lg bg-[#78E7CF] px-4 py-2.5 text-sm font-bold text-[#102C36] hover:bg-[#62dec4] disabled:opacity-50"
              >
                Complete Radiologist Review
              </button>
            ) : (
              <div className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#173945] py-2 font-mono text-xs text-[#87edda]">
                <CheckCircle2 className="h-4 w-4" /> Reviewed
              </div>
            )}
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() => onDelete(exam.id)}
              title="Delete research examination"
              className="rounded-lg border border-[#4b2d30] bg-[#2c191c] px-3 py-2 text-xs font-semibold text-[#f9b4ae] hover:bg-[#3e2226]"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
};
