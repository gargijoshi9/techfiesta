import React from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { AuditEvent, ModelMetrics, ModelStatus } from '../types/vigil';

interface ReliabilityPageProps {
  status: ModelStatus | null;
  metrics: ModelMetrics | null;
  audit: AuditEvent[];
}

export const ReliabilityPage: React.FC<ReliabilityPageProps> = ({ status, metrics, audit }) => {
  const stabilityData = metrics
    ? Object.entries(metrics.stability_counts).map(([label, count]) => ({ label, count }))
    : [];

  const ev = metrics?.evaluation ?? null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#506776]">
            Governance, telemetry &amp; shift monitoring
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#102C36] sm:text-3xl">
            Model Reliability Centre
          </h1>
        </div>
        <span
          className={`rounded-full px-3 py-1 font-mono text-xs font-bold ${
            status?.loaded ? 'bg-[#d7f7ef] text-[#0e4f42]' : 'bg-[#fee4e2] text-[#b42318]'
          }`}
        >
          {status?.loaded ? `Checkpoint Loaded · ${status.device.toUpperCase()}` : 'Model Unavailable'}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Runtime & Model Provenance */}
        <div className="rounded-2xl border border-[#DAE2E6] bg-white p-5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">
            Runtime provenance
          </div>
          <h2 className="mt-0.5 text-lg font-bold text-[#102C36]">Pretrained Model &amp; Telemetry</h2>
          <div className="mt-3 divide-y divide-[#e6edef] text-xs">
            <div className="flex justify-between py-2">
              <span className="text-[#506776]">Model name</span>
              <span className="font-mono font-semibold text-[#102C36]">{status?.model_name ?? '—'}</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#506776]">Checkpoint</span>
              <span className="font-mono text-[#102C36]">{status?.checkpoint ?? '—'}</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#506776]">Compute device</span>
              <span className="font-mono text-[#102C36]">{status?.device ?? '—'}</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#506776]">Processed examinations</span>
              <span className="font-mono font-bold text-[#102C36] tabular-nums">
                {metrics?.processed_count ?? 0}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#506776]">Average inference latency</span>
              <span className="font-mono text-[#102C36] tabular-nums">
                {metrics?.avg_inference_latency_ms !== null && metrics?.avg_inference_latency_ms !== undefined
                  ? `${metrics.avg_inference_latency_ms} ms`
                  : '—'}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#506776]">Reference embedding size</span>
              <span className="font-mono text-[#102C36] tabular-nums">
                {metrics?.reference_size ?? 0} images
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#506776]">Distribution unfamiliarity warnings</span>
              <span className="font-mono font-bold text-[#963d16] tabular-nums">
                {metrics?.distribution_warning_count ?? 0}
              </span>
            </div>
          </div>
        </div>

        {/* Labelled Evaluation Status */}
        <div className="rounded-2xl border border-[#DAE2E6] bg-white p-5">
          <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#506776]">
            Held-out validation
          </div>
          <h2 className="mt-0.5 text-lg font-bold text-[#102C36]">Labelled Evaluation Metrics</h2>
          {ev ? (
            <div className="mt-3 space-y-2 text-xs">
              <div className="rounded-lg bg-[#fff3e0] px-3 py-1.5 text-[#8c450c]">
                {ev.exploratory ? 'Exploratory technical evaluation' : 'Held-out evaluation'} · n = {ev.sample_count}
              </div>
              <div className="divide-y divide-[#e6edef] tabular-nums">
                <div className="flex justify-between py-2"><span>Sensitivity</span><strong className="font-mono">{ev.sensitivity}</strong></div>
                <div className="flex justify-between py-2"><span>Specificity</span><strong className="font-mono">{ev.specificity}</strong></div>
                <div className="flex justify-between py-2"><span>F1 Score</span><strong className="font-mono">{ev.f1}</strong></div>
                <div className="flex justify-between py-2"><span>AUROC</span><strong className="font-mono">{ev.auroc ?? 'N/A (single class)'}</strong></div>
              </div>
            </div>
          ) : (
            <div className="mt-4 rounded-xl border border-dashed border-[#c9d6da] bg-[#f7f9fa] p-6 text-center">
              <p className="font-mono text-xs font-bold uppercase text-[#102C36]">Evaluation pending</p>
              <p className="mt-1 text-xs text-[#506776]">
                No separate labelled evaluation dataset has been evaluated yet. Unlabelled clinical uploads are never
                used to report accuracy, AUROC, sensitivity, or specificity.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Prediction Stability Chart */}
      <div className="rounded-2xl border border-[#DAE2E6] bg-white p-5">
        <h2 className="text-base font-bold text-[#102C36]">TTA Prediction Stability Distribution</h2>
        <p className="mt-0.5 text-xs text-[#506776]">
          Counts of processed examinations by test-time augmentation intensity-perturbation stability.
        </p>
        <div className="mt-4 h-52 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={stabilityData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e6edef" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#506776' }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#506776' }} />
              <Tooltip />
              <Bar dataKey="count" name="Examinations" fill="#102C36" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Audit Log */}
      <div className="rounded-2xl border border-[#DAE2E6] bg-white p-5">
        <h2 className="mb-3 text-base font-bold text-[#102C36]">Persistent Audit Trail ({audit.length})</h2>
        <div className="max-h-64 overflow-y-auto rounded-xl border border-[#e6edef]">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#e6edef] bg-[#f7f9fa] font-mono text-[10px] uppercase tracking-wider text-[#506776]">
                <th className="px-3 py-2">Timestamp</th>
                <th className="px-3 py-2">Event</th>
                <th className="px-3 py-2">Case</th>
                <th className="px-3 py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#e6edef]">
              {audit.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-3 py-4 text-center text-[#506776]">
                    No audit events recorded yet.
                  </td>
                </tr>
              ) : (
                audit.map((evItem) => (
                  <tr key={evItem.id}>
                    <td className="px-3 py-2 font-mono text-[#506776]">
                      {new Date(evItem.created_at).toLocaleTimeString()}
                    </td>
                    <td className="px-3 py-2 font-mono font-semibold text-[#102C36]">{evItem.event_type}</td>
                    <td className="px-3 py-2 font-mono">{evItem.case_code ?? '—'}</td>
                    <td className="max-w-md truncate px-3 py-2 font-mono text-[11px] text-[#506776]">
                      {JSON.stringify(evItem.details)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
