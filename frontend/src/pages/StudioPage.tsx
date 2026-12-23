import React, { useEffect, useState } from 'react';
import {
  ImageOff,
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
import { Badge } from '../components/ui/ClinicalUI';
import { findingDescriptions, formatScore, caseAssessment, advisoryText, shiftText, stabilityText, modelLabel } from '../utils/clinicalLanguage';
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
  const [imageFailed,setImageFailed]=useState(false);
  const [overlayFailed,setOverlayFailed]=useState(false);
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

  useEffect(()=>{ resetView(); setShowHeatmap(false);setImageFailed(false);setOverlayFailed(false);setHeatmapOpacity(.65);setDragging(false); },[exam?.id,exam?.region_version]);

  if (!exam) {
    return (
      <div className="clinic-card clinic-empty">
        <h2 className="text-[18px] font-semibold text-[#172B34]">No examination selected</h2>
        <p className="mt-1.5 text-[14px] text-[#526572]">
          Upload or import an X-ray in the worklist to inspect it here.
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
  const heatmapAvailable = isChest && pred?.heatmap_status === 'available' && !!pred.heatmap_url && !overlayFailed && !imageFailed;
  const heatmapActive = showHeatmap && heatmapAvailable;
  const evidenceFindings=Object.entries(pred?.model_evidence?.findings??{});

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
              {exam.case_code} · {regionLabel(exam.body_part)}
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
            Previous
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
            Next
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Two-Column Viewer & Findings */}
      <div className="clinic-grid">
        {/* Left: Dark Medical Image Viewer */}
        <div className="rounded-xl border border-[#293e4d] bg-[#111c25] p-4 text-white">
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
                  {heatmapAvailable ? 'AI overlay' : 'Overlay unavailable'}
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
                onClick={() => { if(zoom<=1.25)setPan({x:0,y:0});setZoom((z) => Math.max(1, +(z - 0.25).toFixed(2))); }}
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
              AI attention overlay unavailable for this examination.
            </div>
          )}

          {/* Interactive Viewport */}
          <div
            className="relative my-3 flex h-[min(480px,65vh)] items-center justify-center overflow-hidden rounded-xl border border-[#142f38] bg-[#02070a] select-none"
            style={{ cursor: zoom > 1 ? (dragging ? 'grabbing' : 'grab') : 'default' }}
            tabIndex={0}
            aria-label="X-ray viewer. Use arrow keys to pan when zoomed."
            onKeyDown={e=>{if(zoom<=1)return; const moves:Record<string,[number,number]>={ArrowLeft:[-20,0],ArrowRight:[20,0],ArrowUp:[0,-20],ArrowDown:[0,20]};const m=moves[e.key];if(m){e.preventDefault();setPan(p=>({x:p.x+m[0],y:p.y+m[1]}))}}}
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
              className="relative inline-block max-w-full transition-transform duration-75"
              style={{
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                filter: `brightness(${brightness}%) contrast(${contrast}%)`,
              }}
            >
              {imageFailed?<div className="p-6 text-center text-[#c5dade]"><ImageOff className="mx-auto mb-2"/>Image unavailable on this device.</div>:<img
                src={exam.image_url}
                onError={()=>setImageFailed(true)}
                alt={`Radiograph ${exam.case_code}`}
                draggable={false}
                className="max-h-[min(455px,60vh)] max-w-full w-auto object-contain"
              />}
              {heatmapActive && pred?.heatmap_url && (
                <img
                  src={pred.heatmap_url + "?v=" + exam.region_version}
                  alt="Model attention overlay"
                  onError={()=>{setOverlayFailed(true);setShowHeatmap(false)}}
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
                  <span>Overlay opacity</span>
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
                Select AI overlay to change its visibility.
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

        <aside className="space-y-4 min-w-0">
          <section className="clinic-card card-pad space-y-4">
            <div className="flex flex-wrap justify-between gap-2 items-center">
              <h2 className="clinic-section-title">AI findings report</h2>
              <Badge tone={caseAssessment(exam).tone}>{caseAssessment(exam).label}</Badge>
            </div>
            <div className="clinic-notice">AI findings are research signals, not diagnoses. A lower score does not rule out disease. Review the original scan and clinical context.</div>
            <div className="flex justify-between gap-2 items-center"><p className="text-sm font-semibold">Reported findings</p><Badge>{pred?.calibrated?'Calibrated research scores':'Uncalibrated scores'}</Badge></div>
            <p className="clinic-muted">Scores range from 0 to 1. Higher values indicate a stronger model signal, not a validated probability or severity level.</p>
            {pred?.status==='available'&&Object.keys(pred.pathology_scores??{}).length>0?<div className="space-y-3">
              {Object.entries(pred.pathology_scores).map(([name,val])=><div key={name} className="border-b border-[#e4ebee] pb-3">
                <div className="flex items-center justify-between gap-2"><strong>{name}</strong><span className="font-semibold tabular-nums">{formatScore(val)}</span></div>
                <p className="clinic-muted mb-2">{findingDescriptions[name]??'Research finding score.'}</p>
                <div className="clinic-progress" aria-hidden="true"><span style={{width:Math.max(0,Math.min(100,val*100))+'%'}}/></div>
              </div>)}
            </div>:<div className="clinic-notice warn">AI findings unavailable. Review the original image.{pred?.error_message&&<details className="mt-2"><summary>System detail</summary><p className="break-words">{pred.error_message}</p></details>}</div>}
            <h3 className="font-semibold">AI reliability checks</h3>
            <dl className="clinic-dl">
              {isChest&&<><div><dt>Models agree on findings</dt><dd>{evidenceFindings.length ? (evidenceFindings.every(([,x])=>x.status==='agreement')?'Agreement recorded':'Check model differences'):'Not assessed'}</dd></div><div><dt>Consistency with small image changes</dt><dd>{stabilityText(pred?.stability_label)}</dd></div><div><dt>Similarity to reference images</dt><dd>{shiftText(pred?.shift_status)}</dd></div></>}
              <div><dt>Routine AI overtakes</dt><dd>{exam.bypass_count}{exam.is_protected?' · protected':''}</dd></div>
            </dl>
            {(exam.needs_manual_review||exam.quality_warnings.length>0||exam.review_advisories?.length>0)&&<div className="clinic-notice warn"><strong>Clinician attention needed</strong><ul className="list-disc pl-4 mt-1">{[...new Set([...(exam.review_advisories??[]),...exam.quality_warnings])].map(r=><li key={r}>{advisoryText(r)}</li>)}</ul><p className="mt-2">These checks do not assign clinical urgency.</p></div>}
            {isChest&&<details className="clinic-details"><summary>Compare AI models</summary><p className="clinic-muted mt-2">The models use different scales. Agreement is only a research check and does not establish correctness.</p>{pred?.model_evidence?<div className="space-y-3 mt-3">{(pred.model_evidence.models??[]).map(m=><div key={m.name} className="clinic-muted">{modelLabel(m.name)}: {m.status}{m.error?' · '+m.error:''}</div>)}{evidenceFindings.map(([name,r])=><div key={name} className="border-t border-[#e2e9ed] pt-2"><div className="flex justify-between gap-2"><strong>{name}</strong><Badge tone={r.status==='agreement'?'teal':'amber'}>{r.status==='agreement'?'Agree':r.status==='disagreement'?'Differ':'Not enough results'}</Badge></div>{Object.entries(r.scores).map(([m,v])=><div className="flex justify-between gap-2 clinic-muted" key={m}>{modelLabel(m)}<span>{formatScore(v)}</span></div>)}<p className="clinic-muted">Score difference: {formatScore(r.spread)}</p></div>)}</div>:<p className="clinic-muted mt-2">No comparison recorded.</p>}</details>}
            <details className="clinic-details"><summary>Scan and technical details</summary><dl className="clinic-dl mt-2">
              <div><dt>Source file</dt><dd>{exam.original_filename}</dd></div><div><dt>Image size</dt><dd>{exam.width} × {exam.height} ({exam.image_format})</dd></div><div><dt>Model</dt><dd>{pred?.model_name??'Unavailable'}</dd></div><div><dt>Model version</dt><dd>{pred?.model_version??'Unavailable'}</dd></div><div><dt>Processing device</dt><dd>{pred?.device??'—'}</dd></div><div><dt>Processing time</dt><dd>{pred?.inference_latency_ms!=null?pred.inference_latency_ms+' ms':'—'}</dd></div><div><dt>Prediction variation (TTA standard deviation)</dt><dd>{formatScore(pred?.tta_std_score)}</dd></div><div><dt>Reference distance</dt><dd>{formatScore(pred?.shift_distance)}</dd></div><div><dt>Reference threshold</dt><dd>{formatScore(pred?.shift_threshold)}</dd></div><div><dt>Reference version</dt><dd>{pred?.reference_version??'—'}</dd></div><div><dt>Reference image count</dt><dd>{pred?.shift_reference_size??'—'}</dd></div><div><dt>Image contrast measure</dt><dd>{exam.contrast_std??'—'}</dd></div></dl></details>
          </section>
          <section className="clinic-card card-pad space-y-4"><h2 className="clinic-section-title">Review actions</h2><ClinicalPriorityPanel key={exam.id} exam={exam} disabled={!!busyAction} onSetPriority={onSetPriority} onAcknowledge={onAcknowledge}/><AnatomyPanel key={exam.id+':'+exam.region_version} exam={exam} disabled={!!busyAction} onUpdate={onUpdateRegion}/>
            <div className="flex gap-2">{exam.review_status==='pending'?<button className="clinic-btn clinic-btn-primary flex-1" disabled={!!busyAction} onClick={()=>{if(window.confirm('Confirm that you have reviewed the examination?'))onReview(exam.id)}}><CheckCircle2 size={17}/>Complete review</button>:<Badge tone="teal"><CheckCircle2 size={15}/>Review completed</Badge>}<button className="clinic-btn clinic-btn-danger" disabled={!!busyAction} onClick={()=>onDelete(exam.id)} aria-label="Delete examination" title="Delete examination"><Trash2 size={17}/></button></div>
          </section>
        </aside>
      </div>
    </div>
  );
};
