import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { QueueComparison } from '../types/vigil';

interface SimulatorPageProps {
  comparison: QueueComparison | null;
  cap: number;
  loading: boolean;
  onChangeCap: (newCap: number) => void;
}

export const SimulatorPage: React.FC<SimulatorPageProps> = ({
  comparison,
  cap,
  loading,
  onChangeCap,
}) => {
  const rows = comparison?.rows ?? [];
  const policies = comparison?.policies ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#506776]">
            Retrospective policy comparison · Recorded database examinations
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#102C36] sm:text-3xl">
            Queue Policy Comparison
          </h1>
        </div>
        <div className="flex items-center gap-3 rounded-xl border border-[#DAE2E6] bg-white px-4 py-2">
          <label htmlFor="sim-cap" className="text-xs font-bold text-[#102C36]">
            Maximum AI bypasses
          </label>
          <select
            id="sim-cap"
            value={cap}
            disabled={loading}
            onChange={(e) => onChangeCap(Number(e.target.value))}
            className="rounded-lg border border-[#c9d6da] bg-[#f7f9fa] px-2.5 py-1 font-mono text-xs font-bold text-[#102C36]"
          >
            {[0, 1, 2, 3, 4, 5, 6].map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
      </div>

      <p className="text-sm text-[#506776]">
        Replays the {comparison?.total_cases ?? 0} real examinations currently recorded in SQLite across FIFO,
        unbounded AI flags-first, and VIGIL bounded displacement using actual arrival timestamps and model scores.
        Positions and bypass counts are compared without inventing reading durations.
      </p>

      {rows.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#b9c8cd] bg-white p-10 text-center">
          <h2 className="text-lg font-bold text-[#102C36]">No recorded examinations to compare</h2>
          <p className="mt-1 text-sm text-[#506776]">
            Upload radiographs or import real samples in the Worklist tab to run a retrospective policy comparison.
          </p>
        </div>
      ) : (
        <>
          {/* Three Policy Cards */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            {policies.map((pol, idx) => {
              const isVigil = idx === 2;
              return (
                <div
                  key={pol.policy_name}
                  className={`flex flex-col justify-between rounded-2xl border p-5 ${
                    isVigil
                      ? 'border-[#193c48] bg-[#102C36] text-white'
                      : 'border-[#DAE2E6] bg-white text-[#152E39]'
                  }`}
                >
                  <div>
                    <div
                      className={`font-mono text-[10px] font-bold uppercase tracking-wider ${
                        isVigil ? 'text-[#79dfcf]' : 'text-[#506776]'
                      }`}
                    >
                      {pol.policy_name}
                    </div>
                    <div className="mt-2 flex items-baseline gap-2">
                      <span className="font-mono text-3xl font-bold tabular-nums">
                        {pol.max_displacement}
                      </span>
                      <span className={`text-xs ${isVigil ? 'text-[#c5dade]' : 'text-[#506776]'}`}>
                        max rank displacement
                      </span>
                    </div>
                    <div className="mt-1 text-xs tabular-nums">
                      Flagged mean rank:{' '}
                      <strong className="font-mono">
                        {pol.flagged_mean_rank !== null ? `#${pol.flagged_mean_rank}` : 'No flagged cases'}
                      </strong>
                    </div>

                    {/* Order Track */}
                    <div className="mt-4 grid grid-cols-4 gap-1.5 sm:grid-cols-5">
                      {pol.order.map((code) => {
                        const row = rows.find((r) => r.case_code === code);
                        const flagged = row?.is_flagged;
                        const prot = isVigil && row?.is_protected;
                        return (
                          <span
                            key={code}
                            title={`${code} · score ${row?.pneumothorax_score?.toFixed(3) ?? 'N/A'}`}
                            className={`rounded px-1.5 py-1 text-center font-mono text-[10px] font-semibold ${
                              prot
                                ? 'bg-[#FFCD90] text-[#392309] font-bold'
                                : flagged
                                ? isVigil
                                  ? 'bg-[#2a6e65] text-[#e3fbf6]'
                                  : 'bg-[#99e6d8] text-[#102C36]'
                                : isVigil
                                ? 'bg-[#1b3e4a] text-[#c7dde2]'
                                : 'bg-[#edf2f4] text-[#314d58]'
                            }`}
                          >
                            {code}
                          </span>
                        );
                      })}
                    </div>
                  </div>

                  <div
                    className={`mt-4 flex justify-between border-t pt-3 font-mono text-[11px] tabular-nums ${
                      isVigil ? 'border-[#234957] text-[#a9c5cf]' : 'border-[#e6edef] text-[#506776]'
                    }`}
                  >
                    <span>Max bypasses: {pol.max_bypasses}</span>
                    <span>Protected: {pol.protected_count}</span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Rank Comparison Chart */}
          <div className="rounded-2xl border border-[#DAE2E6] bg-white p-5">
            <h2 className="text-base font-bold text-[#102C36]">Examination Rank by Policy (Lower = Earlier Review)</h2>
            <p className="mt-0.5 text-xs text-[#506776]">
              Comparing queue positions across all {rows.length} recorded cases.
            </p>
            <div className="mt-4 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={rows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e6edef" />
                  <XAxis dataKey="case_code" tick={{ fontSize: 11, fill: '#506776' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#506776' }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="fifo_rank" name="FIFO Rank" fill="#9eb2ba" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="flags_first_rank" name="Flags-First Rank" fill="#f3a661" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="vigil_rank" name={`VIGIL (cap ${cap}) Rank`} fill="#102C36" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Per-case table */}
          <div className="overflow-x-auto rounded-2xl border border-[#DAE2E6] bg-white p-5">
            <h2 className="mb-3 text-base font-bold text-[#102C36]">Per-Case Position &amp; Bypass Summary</h2>
            <table className="w-full border-collapse text-left text-xs tabular-nums">
              <thead>
                <tr className="border-b border-[#e6edef] font-mono text-[10px] uppercase tracking-wider text-[#506776]">
                  <th className="py-2 pr-4">Case</th>
                  <th className="py-2 pr-4">Pneumothorax</th>
                  <th className="py-2 pr-4">Arrival #</th>
                  <th className="py-2 pr-4">FIFO #</th>
                  <th className="py-2 pr-4">Flags-First #</th>
                  <th className="py-2 pr-4">VIGIL #</th>
                  <th className="py-2">VIGIL Bypasses</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#e6edef]">
                {rows.map((r) => (
                  <tr key={r.case_code}>
                    <td className="py-2 pr-4 font-mono font-bold text-[#102C36]">{r.case_code}</td>
                    <td className="py-2 pr-4 font-mono">
                      {r.pneumothorax_score !== null ? r.pneumothorax_score.toFixed(4) : 'Unavailable'}
                    </td>
                    <td className="py-2 pr-4 font-mono">#{r.arrival_rank}</td>
                    <td className="py-2 pr-4 font-mono">#{r.fifo_rank}</td>
                    <td className="py-2 pr-4 font-mono">#{r.flags_first_rank}</td>
                    <td className="py-2 pr-4 font-mono font-bold text-[#102C36]">#{r.vigil_rank}</td>
                    <td className="py-2 font-mono">{r.vigil_bypasses}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};
