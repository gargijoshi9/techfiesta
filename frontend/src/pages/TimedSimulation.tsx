import { useState } from 'react';
import { api } from '../services/api';
import type { QueueSimulation, SimulationPolicy } from '../types/vigil';

const labels = { fifo: 'FIFO', flags: 'AI priority', vigil: 'VIGIL' };
const minutes = (value: number | null) => value === null ? 'N/A' : (value / 60).toFixed(1) + ' min';
const controls = [
  ['seed', 'Seed', 0, 1000000], ['count', 'Cases per run', 5, 300],
  ['arrival_mean', 'Mean arrival gap (s)', 1, 3600], ['service_mean', 'Mean review time (s)', 1, 3600],
  ['max_wait', 'Wait protection (s)', 1, 86400], ['repeats', 'Repeated workloads', 1, 20],
] as const;

export function TimedSimulation({ cap }: { cap: number }) {
  const [params, setParams] = useState<Record<string, number>>({
    seed: 42, count: 60, arrival_mean: 90, service_mean: 180, max_wait: 600, repeats: 5,
  });
  const [result, setResult] = useState<QueueSimulation | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const run = async () => {
    setBusy(true); setError(''); setResult(null);
    try { setResult(await api.simulateQueue({ ...params, cap })); }
    catch (e) { setError(e instanceof Error ? e.message : 'Simulation failed'); }
    finally { setBusy(false); }
  };
  return <section className="space-y-4 rounded-2xl border border-[#E1E7EB] bg-white p-5">
    <h2 className="text-lg font-semibold text-[#172B34]">Timed hospital queue simulation</h2>
    <p className="text-sm text-[#526572]">Synthetic research workloads, identical arrivals and service durations across policies. Single reviewer; non-preemptive. Labels are generated for evaluation only. “Missed positive” means a positive fixture without an eligible model flag (including manual-review gating), not a clinical false-negative measurement. No real hospital outcomes or clinical wait guarantees.</p>
    <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" onSubmit={e => { e.preventDefault(); void run(); }}>
      {controls.map(([key,label,min,max]) => <label key={key} className="text-sm text-[#526572]">
        {label}
        <input required type="number" min={min} max={max} step={1} value={Number.isNaN(params[key]) ? '' : params[key]}
          disabled={busy} onChange={e => { setParams(old => ({...old, [key]: e.target.valueAsNumber})); setResult(null); }}
          className="mt-1 block w-full rounded-lg border border-[#E1E7EB] bg-[#F5F7F9] px-3 py-2 text-[#172B34]" />
      </label>)}
      <button disabled={busy} type="submit" className="rounded-lg bg-[#73DFCA] px-4 py-2 font-medium text-[#102F39] disabled:opacity-50">
        {busy ? 'Running…' : 'Run paired simulation'}
      </button>
    </form>
    {error && <p role="alert" className="text-sm text-[#963d16]">{error}</p>}
    {result && result.bypass_cap !== cap && <p className="text-sm text-[#963d16]">Bypass limit changed. Run again to compare with the new limit.</p>}
    {result && result.bypass_cap === cap && <>
      <p className="text-sm text-[#526572]">{result.cases_per_run} cases × {result.repeats} paired workloads · seed {result.seed} · cap {result.bypass_cap} · wait protection {result.wait_protection_seconds}s. Results pooled over all runs.</p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm tabular-nums text-left">
          <thead className="bg-[#F5F7F9]"><tr><th className="p-2">Metric</th>{result.policies.map(p => <th className="p-2" key={p.policy}>{labels[p.policy]}</th>)}</tr></thead>
          <tbody className="divide-y divide-[#E1E7EB]">
            {([
              ['Completed cases', (p: SimulationPolicy) => p.completed],
              ['Mean wait', p => minutes(p.mean_wait_seconds)],
              ['P95 wait', p => minutes(p.p95_wait_seconds)],
              ['Maximum wait', p => minutes(p.max_wait_seconds)],
              ['Positive mean wait', p => minutes(p.positive_mean_wait_seconds)],
              ['Missed-positive count', p => p.missed_positive_count],
              ['Missed-positive mean wait', p => minutes(p.missed_positive_mean_wait_seconds)],
              ['Missed-positive max wait', p => minutes(p.missed_positive_max_wait_seconds)],
              ['Manual-review mean wait', p => minutes(p.manual_review_mean_wait_seconds)],
              ['Maximum routine bypasses', p => p.max_bypasses],
              ['VIGIL protection violations', p => p.policy === 'vigil' ? p.protection_violations : 'Not applicable'],
            ] as [string, (p: SimulationPolicy) => string | number][]).map(([label, format]) => <tr key={String(label)}><th className="p-2 font-medium">{String(label)}</th>{result.policies.map(p => <td key={p.policy} className="p-2">{(format as (p: SimulationPolicy) => string | number)(p)}</td>)}</tr>)}
          </tbody>
        </table>
      </div>
      <details>
        <summary className="cursor-pointer font-medium text-[#172B34]">First workload: per-case wait and bypasses</summary>
        <div className="mt-3 max-h-96 overflow-auto">
          <table className="w-full text-left text-sm tabular-nums">
            <thead className="sticky top-0 bg-[#F5F7F9]"><tr>{['Synthetic case','Arrival (s)','Fixture label','FIFO wait','AI wait','VIGIL wait','VIGIL bypasses','VIGIL decision'].map(t => <th className="p-2" key={t}>{t}</th>)}</tr></thead>
            <tbody className="divide-y divide-[#E1E7EB]">{[...result.policies[0].first_run].sort((a,b)=>a.arrival_seconds-b.arrival_seconds).map(row => {
              const ai = result.policies[1].first_run.find(r=>r.case_code===row.case_code)!;
              const vigil = result.policies[2].first_run.find(r=>r.case_code===row.case_code)!;
              return <tr key={row.case_code} className={row.positive && !row.flagged ? 'bg-[#fff3e0]' : ''}>
                <td className="p-2">{row.case_code}</td><td className="p-2">{row.arrival_seconds}</td>
                <td className="p-2">{row.positive ? row.flagged ? 'Flagged positive' : 'Missed positive' : row.flagged ? 'False flag' : 'Negative'}{row.emergency ? ' · emergency' : ''}{row.manual_review ? ' · manual review' : ''}</td>
                <td className="p-2">{minutes(row.wait_seconds)}</td><td className="p-2">{minutes(ai.wait_seconds)}</td>
                <td className="p-2">{minutes(vigil.wait_seconds)}</td><td className="p-2">{vigil.bypasses}</td><td className="p-2">{vigil.reason.replaceAll('_',' ')}</td>
              </tr>;
            })}</tbody>
          </table>
        </div>
      </details>
    </>}
  </section>;
}
