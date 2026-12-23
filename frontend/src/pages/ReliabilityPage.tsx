import React, { useMemo, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import type { AuditEvent, ModelMetrics, ModelStatus } from '../types/vigil';

interface ReliabilityPageProps {
  status: ModelStatus | null;
  metrics: ModelMetrics | null;
  audit: AuditEvent[];
}

const AUDIT_PAGE_SIZE = 10;

const EVENT_LABELS: Record<string, string> = {
  examination_reviewed: 'Review completed',
  examination_ingested: 'Examination imported',
  manual_priority_updated: 'Priority updated',
  examination_deleted: 'Examination removed',
  research_data_cleared: 'Worklist cleared',
};

function formatAuditDetails(ev: AuditEvent): string {
  const d = ev.details || {};
  if (ev.event_type === 'examination_reviewed') {
    const action = d.action_type === 'manual_override' ? 'Manual override' : 'Suggested review';
    const displaced = Array.isArray(d.displaced_case_codes) && d.displaced_case_codes.length > 0
      ? ` · Displaced ${d.displaced_case_codes.join(', ')}`
      : '';
    return `${action}${displaced}`;
  }
  if (ev.event_type === 'examination_region_updated') return `${d.previous_body_part} → ${d.body_part} · ${d.reason}`;
  if (ev.event_type === 'examination_ingested') {
    const score = typeof d.pneumothorax_score === 'number' ? d.pneumothorax_score.toFixed(3) : 'Unavailable';
    const shift = typeof d.shift_status === 'string' ? ` · ${d.shift_status}` : '';
    return `Score ${score}${shift}`;
  }
  if (ev.event_type === 'manual_priority_updated') {
    return d.manual_priority ? 'Marked as emergency priority' : 'Emergency priority removed';
  }
  if (ev.event_type === 'research_data_cleared') {
    return `Removed ${d.deleted_count ?? 0} examination(s)`;
  }
  return 'Recorded';
}

export const ReliabilityPage: React.FC<ReliabilityPageProps> = ({ status, metrics, audit }) => {
  const [auditPage, setAuditPage] = useState(1);

  const stabilityCategories = ['Stable', 'Moderate variability', 'Unstable'];
  const totalProcessed = metrics?.available_count || 0;
  const ev = metrics?.evaluation ?? null;

  const totalAuditPages = Math.max(1, Math.ceil(audit.length / AUDIT_PAGE_SIZE));
  const safeAuditPage = Math.min(auditPage, totalAuditPages);
  const pagedAudit = useMemo(() => {
    const start = (safeAuditPage - 1) * AUDIT_PAGE_SIZE;
    return audit.slice(start, start + AUDIT_PAGE_SIZE);
  }, [audit, safeAuditPage]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[28px] font-[650] leading-tight tracking-[-0.02em] text-[#172B34]">
          Model reliability
        </h1>
        <span
          className={`inline-flex items-center gap-2 rounded-full px-3.5 py-1 text-[13px] font-medium ${
            status?.loaded ? 'bg-[#d7f7ef] text-[#0e4f42]' : 'bg-[#fee4e2] text-[#b42318]'
          }`}
        >
          <span className={`h-2 w-2 rounded-full ${status?.loaded ? 'bg-[#12b76a]' : 'bg-[#f04438]'}`} />
          {status?.loaded ? 'Model available' : 'Model unavailable'}
        </span>
      </div>

      <div className="rounded-2xl border border-[#E1E7EB] bg-white p-5">
        <h2 className="text-lg font-semibold">Regional model readiness</h2>
        <p className="my-2 text-sm text-[#526572]">Checkpoint readiness is not clinical validation. Regional results never change AI queue priority. Chest metrics below exclude other regions.</p>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {status?.regional_models?.map(m => <div key={m.region} className="rounded-lg border p-3 text-sm"><strong className="capitalize">{m.region}</strong><div>{m.status}</div></div>)}
        </div>
      </div>
      {/* Top Grid: Model Overview & Model Evaluation */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Model Overview */}
        <div className="rounded-2xl border border-[#E1E7EB] bg-white p-5 sm:p-6">
          <h2 className="text-[18px] font-semibold text-[#172B34]">Model overview</h2>
          <div className="mt-4 divide-y divide-[#E1E7EB] text-[14px]">
            <div className="flex justify-between py-2.5">
              <span className="text-[#526572]">Model</span>
              <span className="font-medium text-[#172B34]">{status?.model_name ?? '—'}</span>
            </div>
            <div className="flex justify-between py-2.5">
              <span className="text-[#526572]">Device</span>
              <span className="font-medium uppercase text-[#172B34]">{status?.device ?? '—'}</span>
            </div>
            <div className="flex justify-between py-2.5">
              <span className="text-[#526572]">Examinations</span>
              <span className="font-semibold text-[#172B34] tabular-nums">
                {metrics?.processed_count ?? 0}
              </span>
            </div>
            <div className="flex justify-between py-2.5">
              <span className="inline-flex items-center gap-1.5 text-[#526572]">
                Average inference time
                <InfoTooltip text="Time taken by the model to process an examination." />
              </span>
              <span className="font-medium text-[#172B34] tabular-nums">
                {metrics?.avg_inference_latency_ms !== null && metrics?.avg_inference_latency_ms !== undefined
                  ? `${metrics.avg_inference_latency_ms} ms`
                  : '—'}
              </span>
            </div>
            <div className="flex justify-between py-2.5">
              <span className="inline-flex items-center gap-1.5 text-[#526572]">
                Active reference version
                <InfoTooltip text="Configured reference embedding set used for new examinations." />
              </span>
              <span className="font-medium text-[#172B34]">
                {metrics?.reference_version ?? status?.reference_version ?? '—'}
              </span>
            </div>
            <div className="flex justify-between py-2.5">
              <span className="inline-flex items-center gap-1.5 text-[#526572]">
                Reference images
                <InfoTooltip text="Compares the image with the reference dataset." />
              </span>
              <span className="font-medium text-[#172B34] tabular-nums">
                {metrics?.reference_size ?? 0}
              </span>
            </div>
            <div className="flex justify-between py-2.5">
              <span className="inline-flex items-center gap-1.5 text-[#526572]">
                Distribution threshold
                <InfoTooltip text="95th-percentile leave-one-out cosine distance threshold of the active reference set." />
              </span>
              <span className="font-medium text-[#172B34] tabular-nums">
                {metrics?.reference_threshold !== null && metrics?.reference_threshold !== undefined
                  ? metrics.reference_threshold.toFixed(4)
                  : status?.reference_threshold !== null && status?.reference_threshold !== undefined
                  ? status.reference_threshold.toFixed(4)
                  : '—'}
              </span>
            </div>
            <div className="flex justify-between py-2.5">
              <span className="text-[#526572]">Distribution alerts</span>
              <span className="font-semibold text-[#963d16] tabular-nums">
                {metrics?.distribution_warning_count ?? 0}
              </span>
            </div>
          </div>

          <div className="mt-4 space-y-2 border-t border-[#E1E7EB] pt-3 text-[13px]">
            <h3 className="font-semibold text-[#172B34]">Additional classifiers</h3>
            {status?.secondary_models?.length ? status.secondary_models.map(model => (
              <div key={model.name}>
                <div className="flex justify-between gap-2"><span className="break-all">{model.name}</span>
                  <span className={model.loaded ? 'text-[#0e4f42]' : 'text-[#963d16]'}>{model.loaded ? 'Loaded' : 'Unavailable'}</span></div>
                {model.error && <p className="text-[#963d16]">{model.error}</p>}
              </div>
            )) : <p className="text-[#526572]">No additional classifier enabled.</p>}
          </div>
          <details className="mt-3 border-t border-[#E1E7EB] pt-3 text-[13px] text-[#526572]">
            <summary className="cursor-pointer font-medium text-[#172B34]">Technical details</summary>
            <div className="mt-2 space-y-1">
              <div className="flex justify-between gap-2">
                <span>Checkpoint identifier</span>
                <span className="text-right text-[#172B34]">{status?.checkpoint ?? '—'}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Available devices</span>
                <span className="text-[#172B34]">
                  {status?.available_devices
                    ? Object.entries(status.available_devices)
                        .filter(([, ok]) => ok)
                        .map(([k]) => k.toUpperCase())
                        .join(', ')
                    : '—'}
                </span>
              </div>
            </div>
          </details>
        </div>

        {/* Model Evaluation & Prediction Stability */}
        <div className="space-y-5">
          <div className="rounded-2xl border border-[#E1E7EB] bg-white p-5 sm:p-6">
            <h2 className="text-[18px] font-semibold text-[#172B34]">Model evaluation</h2>
            {ev ? (
              <div className="mt-3 space-y-2 text-[14px] tabular-nums">
                <div className="rounded-lg bg-[#fff3e0] px-3 py-1.5 text-[13px] text-[#8c450c]">
                  {ev.exploratory ? 'Exploratory evaluation' : 'Held-out evaluation'} · {ev.sample_count} images
                </div>
                <div className="divide-y divide-[#E1E7EB]">
                  <div className="flex justify-between py-2"><span>Sensitivity</span><strong>{ev.sensitivity.toFixed(3)}</strong></div>
                  <div className="flex justify-between py-2"><span>Specificity</span><strong>{ev.specificity.toFixed(3)}</strong></div>
                  <div className="flex justify-between py-2"><span>F1 score</span><strong>{ev.f1.toFixed(3)}</strong></div>
                  <div className="flex justify-between py-2"><span>AUROC</span><strong>{ev.auroc !== null ? ev.auroc.toFixed(3) : 'Single class'}</strong></div>
                </div>
              </div>
            ) : (
              <div className="mt-3 rounded-xl border border-[#E1E7EB] bg-[#F5F7F9] p-4">
                <div className="text-[15px] font-semibold text-[#172B34]">Evaluation pending</div>
                <p className="mt-1 text-[14px] text-[#526572]">
                  A labelled test dataset is required to calculate performance metrics.
                </p>
              </div>
            )}
          </div>

          {/* Compact Prediction Stability Bars */}
          <div className="rounded-2xl border border-[#E1E7EB] bg-white p-5 sm:p-6">
            <div className="flex items-center gap-1.5">
              <h2 className="text-[18px] font-semibold text-[#172B34]">Prediction stability</h2>
              <InfoTooltip text="Measures how consistently the model responds to small image variations." />
            </div>
            <div className="mt-4 space-y-3">
              {stabilityCategories.map((label) => {
                const count = metrics?.stability_counts?.[label] ?? 0;
                const pct = totalProcessed > 0 ? Math.round((count / totalProcessed) * 100) : 0;
                return (
                  <div key={label} className="space-y-1">
                    <div className="flex justify-between text-[14px] tabular-nums">
                      <span className="text-[#172B34]">{label}</span>
                      <span className="font-medium text-[#172B34]">{count}</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[#eef2f5]">
                      <div
                        className="h-full rounded-full bg-[#102F39]"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Activity History */}
      <div className="rounded-2xl border border-[#E1E7EB] bg-white p-5 sm:p-6">
        <h2 className="mb-3 text-[18px] font-semibold text-[#172B34]">Activity history ({audit.length})</h2>
        <div className="overflow-x-auto rounded-xl border border-[#E1E7EB]">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-[#E1E7EB] bg-[#F5F7F9] text-[13px] font-semibold text-[#526572]">
                <th className="px-3.5 py-2.5">Date/time</th>
                <th className="px-3.5 py-2.5">Activity</th>
                <th className="px-3.5 py-2.5">Case ID</th>
                <th className="px-3.5 py-2.5">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E1E7EB] text-[14px]">
              {pagedAudit.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-3.5 py-6 text-center text-[#526572]">
                    No activity recorded yet.
                  </td>
                </tr>
              ) : (
                pagedAudit.map((evItem) => (
                  <tr key={evItem.id}>
                    <td className="px-3.5 py-2.5 text-[#526572] tabular-nums">
                      {new Date(evItem.created_at).toLocaleString()}
                    </td>
                    <td className="px-3.5 py-2.5 font-medium text-[#172B34]">
                      {EVENT_LABELS[evItem.event_type] || 'System event'}
                    </td>
                    <td className="px-3.5 py-2.5 font-medium text-[#172B34] tabular-nums">
                      {evItem.case_code ?? '—'}
                    </td>
                    <td className="px-3.5 py-2.5 text-[#526572]">{formatAuditDetails(evItem)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {audit.length > AUDIT_PAGE_SIZE && (
          <div className="mt-3 flex items-center justify-between text-[13px] text-[#526572]">
            <span className="tabular-nums">
              Page {safeAuditPage} of {totalAuditPages}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={safeAuditPage <= 1}
                onClick={() => setAuditPage(safeAuditPage - 1)}
                className="inline-flex h-8 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-2.5 text-[13px] font-medium text-[#172B34] disabled:opacity-40"
              >
                <ChevronLeft className="h-4 w-4" /> Previous
              </button>
              <button
                type="button"
                disabled={safeAuditPage >= totalAuditPages}
                onClick={() => setAuditPage(safeAuditPage + 1)}
                className="inline-flex h-8 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-2.5 text-[13px] font-medium text-[#172B34] disabled:opacity-40"
              >
                Next <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
