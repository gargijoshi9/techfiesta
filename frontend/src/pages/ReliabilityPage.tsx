import { Fragment, useRef, useState } from 'react';
import { ChevronDown, ChevronRight, Clock, FileCheck2, Maximize2, Minimize2, ScanLine, ShieldAlert, ShieldCheck } from 'lucide-react';
import { Badge, Metric, Pager } from '../components/ui/ClinicalUI';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { decisionText, formatScore, humanEvent, modelLabel } from '../utils/clinicalLanguage';
import type { AuditEvent, ModelMetrics, ModelStatus } from '../types/vigil';

interface ReliabilityPageProps {
  status: ModelStatus | null;
  metrics: ModelMetrics | null;
  audit: AuditEvent[];
}

const pct = (v: number | null | undefined) => (typeof v === 'number' && Number.isFinite(v) ? `${(v * 100).toFixed(1)}%` : '—');

const CHART_LABELS: Record<string, string> = {
  'roc_curve.png': 'ROC curve',
  'precision_recall_curve.png': 'Precision-recall curve',
  'confusion_matrix.png': 'Confusion matrix',
  'calibration_curve.png': 'Calibration curve',
  'score_distribution.png': 'Score distribution',
  'threshold_tradeoff.png': 'Threshold tradeoff',
  'model_comparison.png': 'Model comparison',
};

const STABILITY_ROWS = [
  ['Stable', 'Consistent', '#0F766E'],
  ['Moderate variability', 'Some variation', '#F59E0B'],
  ['Unstable', 'Inconsistent', '#B91C1C'],
] as const;

function activityLabel(e: AuditEvent): string {
  if (e.event_type === 'examination_ingested') {
    const src = (e.details ?? {}).source_type;
    return src === 'sample' ? 'Scan imported' : 'Scan uploaded';
  }
  return humanEvent(e.event_type);
}

function conciseDetails(e: AuditEvent): string {
  const d = e.details ?? {};
  if (e.event_type === 'examination_reviewed') {
    return decisionText(String(d.decision_reason ?? (d.action_type === 'manual_override' ? 'Clinician override' : 'Suggested review')));
  }
  if (e.event_type === 'examination_region_updated') {
    return `${String(d.previous_body_part ?? '')} → ${String(d.body_part ?? '')}`;
  }
  if (e.event_type === 'examination_ingested') {
    return d.body_part ? `Region: ${String(d.body_part)}` : 'Inference completed';
  }
  return typeof d.reason === 'string' ? d.reason : 'Recorded';
}

export function ReliabilityPage({ status, metrics, audit }: ReliabilityPageProps) {
  const ev = metrics?.evaluation ?? null;
  const availableCharts = ev?.charts ?? [];
  const defaultChart = availableCharts.includes('roc_curve.png') ? 'roc_curve.png' : (availableCharts[0] ?? 'roc_curve.png');

  const [selectedChart, setSelectedChart] = useState<string>(defaultChart);
  const [chartFullscreen, setChartFullscreen] = useState(false);
  const [viewAllActivity, setViewAllActivity] = useState(false);
  const [page, setPage] = useState(1);
  const [expandedAuditId, setExpandedAuditId] = useState<number | null>(null);
  const chartBoxRef = useRef<HTMLDivElement>(null);

  const activeChart = availableCharts.includes(selectedChart) ? selectedChart : defaultChart;
  const refSize = metrics?.reference_size ?? status?.reference_size;
  const availCount = metrics?.available_count ?? 0;

  const pages = Math.max(1, Math.ceil(audit.length / 10));
  const safePage = Math.min(page, pages);
  const visibleAudit = viewAllActivity ? audit.slice((safePage - 1) * 10, safePage * 10) : audit.slice(0, 5);

  const toggleChartFullscreen = async () => {
    if (!chartBoxRef.current) return;
    try {
      if (!document.fullscreenElement) {
        await chartBoxRef.current.requestFullscreen();
        setChartFullscreen(true);
      } else {
        await document.exitFullscreen();
        setChartFullscreen(false);
      }
    } catch {
      setChartFullscreen((v) => !v);
    }
  };

  return (
    <div className="space-y-4">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[26px] font-[650] leading-tight tracking-[-0.02em] text-[#172e3d]">Model performance</h1>
        <Badge tone={status?.loaded ? 'teal' : status ? 'amber' : 'neutral'}>
          <ShieldCheck size={14} />
          {status ? (status.loaded ? 'Chest AI ready' : 'Chest AI unavailable') : 'Status unavailable'}
        </Badge>
      </div>

      {/* Four Compact Overview Cards (icon, label, value only) */}
      <div className="clinic-metrics">
        <Metric label="Scans processed" value={metrics?.processed_count ?? '—'} icon={<ScanLine size={16} />} />
        <Metric label="Reference images" value={refSize ?? '—'} icon={<FileCheck2 size={16} />} />
        <Metric label="Image warnings" value={metrics?.distribution_warning_count ?? '—'} icon={<ShieldAlert size={16} />} />
        <Metric
          label="Avg. processing time"
          value={metrics?.avg_inference_latency_ms != null ? `${metrics.avg_inference_latency_ms.toFixed(0)} ms` : '—'}
          icon={<Clock size={16} />}
        />
      </div>

      {/* Model Evaluation Row */}
      <section className="clinic-card card-pad space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-[17px] font-semibold text-[#172e3d]">Model evaluation</h2>
            {ev && (
              <span className="text-[13px] text-[#536975]">
                {ev.model_name ?? 'densenet121-res224-chex'} · Pneumothorax · {ev.dataset_name ?? 'NIH ChestX-ray14'} (n={ev.sample_count})
              </span>
            )}
          </div>
          <Badge tone={ev ? 'blue' : 'amber'}>
            {ev ? (ev.exploratory ? 'Exploratory results' : 'Held-out evaluation') : 'Pending evaluation'}
          </Badge>
        </div>

        {ev ? (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                ['Sensitivity', pct(ev.sensitivity), 'Share of labelled positive scans detected at the evaluated threshold.'],
                ['Specificity', pct(ev.specificity), 'Share of labelled negative scans not flagged at the evaluated threshold.'],
                ['AUROC', formatScore(ev.auroc), 'Area under the ROC curve across all operating thresholds.'],
                ['F1 score', formatScore(ev.f1), 'Harmonic mean of precision and sensitivity.'],
              ].map(([label, val, tip]) => (
                <div key={label} className="rounded-lg border border-[#dce5e9] p-3.5">
                  <div className="flex items-center gap-1.5 text-[13px] font-medium text-[#536975]">
                    <span>{label}</span>
                    <InfoTooltip text={tip} label={label} />
                  </div>
                  <div className="mt-1.5 text-[24px] font-semibold text-[#172e3d] tabular-nums">{val}</div>
                </div>
              ))}
            </div>

            <details className="clinic-details !mt-2 !pt-2 text-[13px]">
              <summary>Advanced metrics</summary>
              <dl className="clinic-dl mt-2 grid sm:grid-cols-2 gap-x-6">
                <div><dt>AUPRC</dt><dd className="tabular-nums">{formatScore(ev.auprc)}</dd></div>
                <div><dt>Expected Calibration Error (ECE)</dt><dd className="tabular-nums">{formatScore(ev.ece)}</dd></div>
                <div><dt>Brier score</dt><dd className="tabular-nums">{formatScore(ev.brier_score)}</dd></div>
                <div><dt>Precision</dt><dd className="tabular-nums">{pct(ev.precision)}</dd></div>
                <div><dt>Accuracy / Balanced acc.</dt><dd className="tabular-nums">{pct(ev.accuracy)} / {pct(ev.balanced_accuracy)}</dd></div>
                <div><dt>Evaluated threshold</dt><dd className="tabular-nums">{formatScore(ev.threshold)}</dd></div>
                <div><dt>Median / p95 latency</dt><dd className="tabular-nums">{ev.median_latency_ms != null ? `${ev.median_latency_ms} ms` : '—'} / {ev.p95_latency_ms != null ? `${ev.p95_latency_ms} ms` : '—'}</dd></div>
              </dl>
            </details>
          </>
        ) : (
          <div className="rounded-lg border border-dashed border-[#c7d9df] p-6 text-center">
            <FileCheck2 className="mx-auto mb-2 text-[#53747f]" size={28} />
            <h3 className="font-semibold">Evaluation results are not available yet</h3>
          </div>
        )}

        <p className="text-[12px] text-[#536975]">
          Research evaluation only — model-level classification metrics do not establish clinical utility or queue performance.
        </p>
      </section>

      {/* 60 / 40 Visual Analytics */}
      <div className="grid grid-cols-1 lg:grid-cols-[3fr_2fr] gap-4 items-start">
        {/* Left Panel (60%): Evaluation Charts */}
        <section
          ref={chartBoxRef}
          className={`clinic-card card-pad space-y-3 ${chartFullscreen ? 'fixed inset-0 z-50 rounded-none overflow-auto bg-white' : ''}`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-[17px] font-semibold text-[#172e3d]">Evaluation charts</h2>
            <div className="flex items-center gap-2">
              {availableCharts.length > 0 && (
                <select
                  aria-label="Select evaluation chart"
                  value={activeChart}
                  onChange={(e) => setSelectedChart(e.target.value)}
                  className="clinic-field !min-h-[34px] !py-1 text-[13px]"
                >
                  {availableCharts.map((c) => (
                    <option key={c} value={c}>{CHART_LABELS[c] ?? c.replace(/\.png$/, '').replace(/_/g, ' ')}</option>
                  ))}
                </select>
              )}
              <button
                type="button"
                onClick={toggleChartFullscreen}
                className="clinic-btn !min-h-[34px] !px-2.5 !py-1"
                aria-label={chartFullscreen ? 'Exit chart fullscreen' : 'View chart fullscreen'}
                title={chartFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
              >
                {chartFullscreen ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
              </button>
            </div>
          </div>

          {availableCharts.length > 0 ? (
            <div className="rounded-lg border border-[#dce5e9] bg-white p-2 flex items-center justify-center">
              <img
                src={`/api/model/evaluation-chart/${activeChart}`}
                alt={CHART_LABELS[activeChart] ?? activeChart}
                className={`w-full h-auto object-contain rounded ${chartFullscreen ? 'max-h-[calc(100dvh-100px)]' : 'max-h-[360px]'}`}
              />
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-[#c7d9df] p-8 text-center text-[13px] text-[#536975]">
              No evaluation charts available.
            </div>
          )}
        </section>

        {/* Right Panel (40%): Prediction Stability + Model Availability */}
        <div className="space-y-4">
          <section className="clinic-card card-pad space-y-3">
            <h2 className="text-[17px] font-semibold text-[#172e3d]">Prediction stability</h2>
            {metrics ? (
              <div className="space-y-3">
                {STABILITY_ROWS.map(([key, label, color]) => {
                  const n = metrics.stability_counts?.[key] ?? 0;
                  const share = availCount > 0 ? Math.round((100 * n) / availCount) : 0;
                  return (
                    <div key={key} className="space-y-1">
                      <div className="flex justify-between text-[13px]">
                        <span className="font-medium text-[#172e3d]">{label}</span>
                        <span className="tabular-nums text-[#536975]">{n} ({share}%)</span>
                      </div>
                      <div className="h-2.5 w-full rounded-full bg-[#eef3f5] overflow-hidden">
                        <div className="h-full rounded-full" style={{ width: `${share}%`, backgroundColor: color }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="text-[13px] text-[#536975]">No stability data available.</p>
            )}
          </section>

          <section className="clinic-card card-pad space-y-2.5">
            <h2 className="text-[17px] font-semibold text-[#172e3d]">Model availability</h2>
            <div className="flex justify-between items-center text-[13px]">
              <span>Primary chest model</span>
              <Badge tone={status?.loaded ? 'teal' : 'neutral'}>{status ? (status.loaded ? 'Ready' : 'Unavailable') : '—'}</Badge>
            </div>
            {status?.secondary_models?.map((m) => (
              <div key={m.name} className="flex justify-between items-center text-[13px]">
                <span>{modelLabel(m.name)}</span>
                <Badge tone={m.loaded ? 'teal' : 'amber'}>{m.loaded ? 'Ready' : 'Unavailable'}</Badge>
              </div>
            ))}
            {status?.regional_models && status.regional_models.length > 0 && (
              <details className="clinic-details !mt-1 !pt-2 text-[13px]">
                <summary>Other body parts</summary>
                <div className="grid grid-cols-2 gap-2 mt-2">
                  {status.regional_models.map((m) => (
                    <div key={m.region} className="rounded border border-[#dce5e9] p-2">
                      <strong className="capitalize">{m.region}</strong>
                      <div className="text-[12px] text-[#536975]">{m.status}</div>
                    </div>
                  ))}
                </div>
              </details>
            )}
          </section>
        </div>
      </div>

      {/* Colour-Coded 2x2 Confusion Matrix + Single Technical Details */}
      {ev?.confusion_matrix && (
        <section className="clinic-card card-pad space-y-3">
          <h2 className="text-[17px] font-semibold text-[#172e3d]">Confusion matrix (n={ev.sample_count})</h2>
          <div className="overflow-x-auto">
            <table className="w-full max-w-2xl border-collapse text-[14px] tabular-nums">
              <thead>
                <tr className="text-[13px] text-[#536975]">
                  <th className="p-2 text-left font-medium">Ground truth \ Predicted</th>
                  <th className="p-2 text-center font-semibold">Flagged (+)</th>
                  <th className="p-2 text-center font-semibold">Not flagged (−)</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th className="p-2 text-left text-[13px] font-semibold text-[#172e3d]">Positive</th>
                  <td className="p-3 text-center rounded-tl-lg border border-[#dce5e9] bg-[#dcefeb] text-[#134e4a]">
                    <div className="text-[20px] font-bold">{ev.confusion_matrix.tp}</div>
                    <div className="text-[12px]">True positives</div>
                  </td>
                  <td className="p-3 text-center rounded-tr-lg border border-[#dce5e9] bg-[#fff1d9] text-[#855112]">
                    <div className="text-[20px] font-bold">{ev.confusion_matrix.fn}</div>
                    <div className="text-[12px]">False negatives</div>
                  </td>
                </tr>
                <tr>
                  <th className="p-2 text-left text-[13px] font-semibold text-[#172e3d]">Negative</th>
                  <td className="p-3 text-center rounded-bl-lg border border-[#dce5e9] bg-[#fff1d9] text-[#855112]">
                    <div className="text-[20px] font-bold">{ev.confusion_matrix.fp}</div>
                    <div className="text-[12px]">False positives</div>
                  </td>
                  <td className="p-3 text-center rounded-br-lg border border-[#dce5e9] bg-[#eef3f5] text-[#172e3d]">
                    <div className="text-[20px] font-bold">{ev.confusion_matrix.tn}</div>
                    <div className="text-[12px]">True negatives</div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <details className="clinic-details !mt-2 !pt-2 text-[13px]">
            <summary>Technical &amp; calibration details</summary>
            <dl className="clinic-dl mt-2">
              <div><dt>Evaluated configuration</dt><dd>{ev.evaluated_configuration ?? ev.model_name ?? '—'}</dd></div>
              <div><dt>Active live rule</dt><dd>{ev.active_live_configuration ?? '—'}</dd></div>
              <div><dt>Calibration</dt><dd>{ev.calibrated ? `${ev.calibration_method ?? 'platt_scaling'} (research estimate)` : 'Uncalibrated'}</dd></div>
              {ev.baseline_op_norm_0_50 && (
                <div><dt>Live baseline (0.50)</dt><dd>Sens {pct(ev.baseline_op_norm_0_50.sensitivity)} · Spec {pct(ev.baseline_op_norm_0_50.specificity)} · ECE {formatScore(ev.baseline_op_norm_0_50.ece)}</dd></div>
              )}
              <div><dt>Reference version / threshold</dt><dd>{metrics?.reference_version ?? status?.reference_version ?? '—'} · {formatScore(metrics?.reference_threshold ?? status?.reference_threshold)}</dd></div>
              <div><dt>Runtime device</dt><dd>{status?.device ?? '—'}</dd></div>
            </dl>
            {ev.limitation_notice && <p className="mt-2 text-[12px] text-[#536975]">{ev.limitation_notice}</p>}
          </details>
        </section>
      )}

      {/* Recent Activity */}
      <section className="clinic-card overflow-hidden">
        <div className="px-4 py-3 flex items-center justify-between gap-2 border-b border-[#e2e9ed]">
          <h2 className="text-[17px] font-semibold text-[#172e3d]">Recent activity</h2>
          {audit.length > 5 && (
            <button
              type="button"
              onClick={() => { setViewAllActivity((v) => !v); setPage(1); }}
              className="clinic-btn !min-h-[32px] !px-2.5 !py-1 text-[12px]"
            >
              {viewAllActivity ? 'Show recent (5)' : `View all (${audit.length})`}
            </button>
          )}
        </div>
        <div className="clinic-scroll">
          <table className="clinic-table text-[14px]">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Activity</th>
                <th>Case ID</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {visibleAudit.map((e) => {
                const isExp = expandedAuditId === e.id;
                return (
                  <Fragment key={e.id}>
                    <tr>
                      <td className="whitespace-nowrap text-[13px] text-[#536975]">{new Date(e.created_at).toLocaleString()}</td>
                      <td>
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => setExpandedAuditId(isExp ? null : e.id)}
                            aria-label={`Expand activity ${e.id}`}
                            className="text-[#536975] hover:text-[#172e3d]"
                          >
                            {isExp ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                          </button>
                          <span>{activityLabel(e)}</span>
                        </div>
                      </td>
                      <td className="tabular-nums">{e.case_code ?? '—'}</td>
                      <td className="text-[13px] text-[#536975]">{conciseDetails(e)}</td>
                    </tr>
                    {isExp && (
                      <tr className="bg-[#f8fafb]">
                        <td colSpan={4} className="text-[12px] text-[#536975] !py-2 !px-6">
                          {JSON.stringify(e.details ?? {})}
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
        {!audit.length && <p className="clinic-muted text-center p-5">No recorded activity loaded.</p>}
        {viewAllActivity && <Pager page={safePage} pages={pages} onChange={setPage} />}
      </section>
    </div>
  );
}
