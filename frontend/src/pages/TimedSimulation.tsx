import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Badge } from '../components/ui/ClinicalUI';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { fmtWait } from '../utils/format';
import { humanEvent } from '../utils/clinicalLanguage';
import { api } from '../services/api';
import type { QueueSimulation, SimulationPolicy } from '../types/vigil';

interface TimedSimulationProps {
  cap: number;
  onChangeCap?: (cap: number) => void;
}

const DEFAULT_PARAMS = {
  seed: 42,
  count: 60,
  arrival_mean: 90,
  service_mean: 180,
  max_wait: 600,
  repeats: 5,
};

const POLICY_META: Record<SimulationPolicy['policy'], { label: string; color: string }> = {
  fifo: { label: 'Arrival order', color: '#94A3B8' },
  flags: { label: 'AI priority', color: '#F59E0B' },
  vigil: { label: 'VIGIL', color: '#0F766E' },
};

export function TimedSimulation({ cap, onChangeCap }: TimedSimulationProps) {
  const [params, setParams] = useState<Record<string, number>>(DEFAULT_PARAMS);
  const [result, setResult] = useState<QueueSimulation | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async () => {
    setBusy(true);
    setError('');
    setResult(null);
    try {
      setResult(await api.simulateQueue({ ...params, cap }));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Simulation failed');
    } finally {
      setBusy(false);
    }
  };

  const reset = () => {
    setParams(DEFAULT_PARAMS);
    setResult(null);
    setError('');
  };

  const chartData = result
    ? [
        {
          metric: 'Avg. wait (min)',
          fifo: +((result.policies[0].mean_wait_seconds ?? 0) / 60).toFixed(2),
          flags: +((result.policies[1].mean_wait_seconds ?? 0) / 60).toFixed(2),
          vigil: +((result.policies[2].mean_wait_seconds ?? 0) / 60).toFixed(2),
        },
        {
          metric: '95th-pct wait (min)',
          fifo: +((result.policies[0].p95_wait_seconds ?? 0) / 60).toFixed(2),
          flags: +((result.policies[1].p95_wait_seconds ?? 0) / 60).toFixed(2),
          vigil: +((result.policies[2].p95_wait_seconds ?? 0) / 60).toFixed(2),
        },
        {
          metric: 'Positive avg. wait (min)',
          fifo: +((result.policies[0].positive_mean_wait_seconds ?? 0) / 60).toFixed(2),
          flags: +((result.policies[1].positive_mean_wait_seconds ?? 0) / 60).toFixed(2),
          vigil: +((result.policies[2].positive_mean_wait_seconds ?? 0) / 60).toFixed(2),
        },
      ]
    : [];

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h1 className="text-[26px] font-[650] leading-tight tracking-[-0.02em] text-[#172e3d]">Queue simulation</h1>
          <InfoTooltip
            text="Generates synthetic arrivals and review durations for paired policy comparison. Results do not represent real patients or clinical wait guarantees."
            label="Simulation assumptions and limitations"
          />
        </div>
        <Badge tone="amber">Synthetic data</Badge>
      </div>

      {/* Compact Configuration Panel */}
      <section className="clinic-card card-pad space-y-4">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            void run();
          }}
        >
          <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-5">
            {(
              [
                ['count', 'Examinations', 5, 300],
                ['arrival_mean', 'Arrival interval (s)', 1, 3600],
                ['service_mean', 'Review duration (s)', 1, 3600],
                ['max_wait', 'Wait limit (s)', 1, 86400],
              ] as const
            ).map(([key, label, min, max]) => (
              <label key={key} className="text-[13px] font-medium text-[#536975]">
                {label}
                <input
                  required
                  type="number"
                  min={min}
                  max={max}
                  step={1}
                  value={Number.isNaN(params[key]) ? '' : params[key]}
                  disabled={busy}
                  onChange={(e) => {
                    setParams((old) => ({ ...old, [key]: e.target.valueAsNumber }));
                    setResult(null);
                  }}
                  className="mt-1 block w-full clinic-field tabular-nums"
                />
              </label>
            ))}

            <label className="text-[13px] font-medium text-[#536975]">
              Bypass limit
              {onChangeCap ? (
                <select
                  value={cap}
                  disabled={busy}
                  onChange={(e) => {
                    onChangeCap(Number(e.target.value));
                    setResult(null);
                  }}
                  className="mt-1 block w-full clinic-field tabular-nums"
                >
                  {[0, 1, 2, 3, 4, 5, 6].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              ) : (
                <input readOnly value={cap} className="mt-1 block w-full clinic-field tabular-nums" />
              )}
            </label>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <details className="text-[13px] text-[#536975]">
              <summary className="font-medium text-[#315c65]">Advanced settings</summary>
              <div className="mt-2 flex flex-wrap gap-3">
                <label className="w-36">
                  Seed
                  <input
                    required
                    type="number"
                    min={0}
                    max={1000000}
                    step={1}
                    value={Number.isNaN(params.seed) ? '' : params.seed}
                    disabled={busy}
                    onChange={(e) => {
                      setParams((old) => ({ ...old, seed: e.target.valueAsNumber }));
                      setResult(null);
                    }}
                    className="mt-1 block w-full clinic-field tabular-nums"
                  />
                </label>
                <label className="w-36">
                  Runs
                  <input
                    required
                    type="number"
                    min={1}
                    max={20}
                    step={1}
                    value={Number.isNaN(params.repeats) ? '' : params.repeats}
                    disabled={busy}
                    onChange={(e) => {
                      setParams((old) => ({ ...old, repeats: e.target.valueAsNumber }));
                      setResult(null);
                    }}
                    className="mt-1 block w-full clinic-field tabular-nums"
                  />
                </label>
              </div>
            </details>

            <div className="flex items-center gap-2">
              <button type="button" onClick={reset} disabled={busy} className="clinic-btn">
                Reset
              </button>
              <button type="submit" disabled={busy} className="clinic-btn clinic-btn-primary">
                {busy ? 'Running…' : 'Run simulation'}
              </button>
            </div>
          </div>
        </form>

        {error && <p role="alert" className="text-[13px] text-[#963d16]">{error}</p>}
        {result && result.bypass_cap !== cap && (
          <p className="text-[13px] text-[#963d16]">Bypass limit changed. Run simulation again to update results.</p>
        )}
      </section>

      {/* Simulation Results */}
      {result && result.bypass_cap === cap && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="clinic-card p-3.5">
              <div className="text-[12px] text-[#536975]">Cases / run</div>
              <div className="mt-1 text-[22px] font-semibold tabular-nums text-[#172e3d]">{result.cases_per_run}</div>
            </div>
            <div className="clinic-card p-3.5">
              <div className="text-[12px] text-[#536975]">Paired runs</div>
              <div className="mt-1 text-[22px] font-semibold tabular-nums text-[#172e3d]">{result.repeats}</div>
            </div>
            <div className="clinic-card p-3.5">
              <div className="text-[12px] text-[#536975]">VIGIL positive avg. wait</div>
              <div className="mt-1 text-[22px] font-semibold tabular-nums text-[#0F766E]">
                {result.policies[2].positive_mean_wait_seconds != null ? fmtWait(result.policies[2].positive_mean_wait_seconds) : '—'}
              </div>
            </div>
            <div className="clinic-card p-3.5">
              <div className="text-[12px] text-[#536975]">VIGIL violations</div>
              <div className="mt-1 text-[22px] font-semibold tabular-nums text-[#172e3d]">{result.policies[2].protection_violations}</div>
            </div>
          </div>

          <section className="clinic-card card-pad space-y-2">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-[17px] font-semibold text-[#172e3d]">Simulated wait comparison (minutes)</h2>
              <span className="text-[12px] text-[#536975]">Synthetic workload · lower wait = earlier review</span>
            </div>
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e9ed" />
                  <XAxis dataKey="metric" tick={{ fontSize: 12, fill: '#536975' }} tickLine={false} axisLine={{ stroke: '#dce5e9' }} />
                  <YAxis tick={{ fontSize: 12, fill: '#536975' }} tickLine={false} axisLine={false} width={38} />
                  <Tooltip contentStyle={{ borderRadius: 8, border: '1px solid #dce5e9', fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="fifo" name="Arrival order" fill="#94A3B8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="flags" name="AI priority" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="vigil" name="VIGIL" fill="#0F766E" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="clinic-card overflow-hidden">
            <div className="clinic-scroll">
              <table className="clinic-table text-[14px] tabular-nums">
                <thead>
                  <tr>
                    <th>Metric</th>
                    {result.policies.map((p) => (
                      <th key={p.policy} className={p.policy === 'vigil' ? 'bg-[#eaf5f3] text-[#134e4a]' : ''}>
                        {POLICY_META[p.policy].label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {([
                    ['Completed cases', (p: SimulationPolicy) => p.completed],
                    ['Average wait', (p) => (p.mean_wait_seconds != null ? fmtWait(p.mean_wait_seconds) : '—')],
                    ['95th-percentile wait', (p) => (p.p95_wait_seconds != null ? fmtWait(p.p95_wait_seconds) : '—')],
                    ['Maximum wait', (p) => fmtWait(p.max_wait_seconds)],
                    ['Positive avg. wait', (p) => (p.positive_mean_wait_seconds != null ? fmtWait(p.positive_mean_wait_seconds) : '—')],
                    ['Unflagged positives', (p) => p.missed_positive_count],
                    ['Attention-needed avg. wait', (p) => (p.manual_review_mean_wait_seconds != null ? fmtWait(p.manual_review_mean_wait_seconds) : '—')],
                    ['Most routine overtakes', (p) => p.max_bypasses],
                    ['Protection violations', (p) => (p.policy === 'vigil' ? p.protection_violations : '—')],
                  ] as [string, (p: SimulationPolicy) => string | number][]).map(([label, format]) => (
                    <tr key={label}>
                      <td className="font-medium">{label}</td>
                      {result.policies.map((p) => (
                        <td key={p.policy} className={p.policy === 'vigil' ? 'bg-[#f4faf8] font-semibold text-[#134e4a]' : ''}>
                          {format(p)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details className="border-t border-[#e2e9ed] p-4">
              <summary className="text-[13px] font-semibold text-[#315c65]">First simulated run trace</summary>
              <div className="mt-3 max-h-80 overflow-auto">
                <table className="clinic-table text-[13px] tabular-nums">
                  <thead>
                    <tr>
                      <th>Case</th>
                      <th>Arrival (s)</th>
                      <th>Label</th>
                      <th>Arrival wait</th>
                      <th>AI wait</th>
                      <th>VIGIL wait</th>
                      <th>Overtakes</th>
                      <th>Decision</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...result.policies[0].first_run].sort((a, b) => a.arrival_seconds - b.arrival_seconds).map((row) => {
                      const ai = result.policies[1].first_run.find((r) => r.case_code === row.case_code)!;
                      const vigil = result.policies[2].first_run.find((r) => r.case_code === row.case_code)!;
                      return (
                        <tr key={row.case_code}>
                          <td>{row.case_code}</td>
                          <td>{row.arrival_seconds}</td>
                          <td>{row.positive ? (row.flagged ? 'Flagged +' : 'Unflagged +') : (row.flagged ? 'False flag' : 'Negative')}</td>
                          <td>{fmtWait(row.wait_seconds)}</td>
                          <td>{fmtWait(ai.wait_seconds)}</td>
                          <td>{fmtWait(vigil.wait_seconds)}</td>
                          <td>{vigil.bypasses}</td>
                          <td>{humanEvent(vigil.reason)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </details>
          </section>
        </>
      )}
    </div>
  );
}
