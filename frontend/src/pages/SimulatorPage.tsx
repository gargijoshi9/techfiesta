import React, { useMemo, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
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
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { TimedSimulation } from './TimedSimulation';
import type { QueueComparison } from '../types/vigil';

interface SimulatorPageProps {
  comparison: QueueComparison | null;
  cap: number;
  loading: boolean;
  onChangeCap: (newCap: number) => void;
}

const TABLE_PAGE_SIZE = 10;

export const SimulatorPage: React.FC<SimulatorPageProps> = ({
  comparison,
  cap,
  loading,
  onChangeCap,
}) => {
  const [tablePage, setTablePage] = useState(1);
  const rows = comparison?.rows ?? [];
  const policies = comparison?.policies ?? [];

  const totalPages = Math.max(1, Math.ceil(rows.length / TABLE_PAGE_SIZE));
  const safePage = Math.min(tablePage, totalPages);
  const pagedRows = useMemo(() => {
    const start = (safePage - 1) * TABLE_PAGE_SIZE;
    return rows.slice(start, start + TABLE_PAGE_SIZE);
  }, [rows, safePage]);

  const cardTitles = ['Arrival order', 'AI priority', 'VIGIL'];

  return (
    <div className="space-y-6">
      {/* Header & Bypass Limit Control */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-[28px] font-[650] leading-tight tracking-[-0.02em] text-[#172B34]">
          Queue comparison
        </h1>

        <div className="flex items-center gap-3 rounded-xl border border-[#E1E7EB] bg-white px-4 py-2">
          <label htmlFor="sim-cap" className="inline-flex items-center gap-1.5 text-[14px] font-medium text-[#172B34]">
            <span>Bypass limit</span>
            <InfoTooltip text="Maximum number of times routine AI prioritization may move another case ahead of this examination." />
          </label>
          <select
            id="sim-cap"
            value={cap}
            disabled={loading}
            onChange={(e) => {
              setTablePage(1);
              onChangeCap(Number(e.target.value));
            }}
            className="h-9 rounded-lg border border-[#E1E7EB] bg-[#F5F7F9] px-3 text-[14px] font-medium text-[#172B34] tabular-nums"
          >
            {[0, 1, 2, 3, 4, 5, 6].map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
      </div>

      <TimedSimulation cap={cap} />
      <h2 className="text-lg font-semibold text-[#172B34]">Recorded-case rank replay</h2>
      <p className="text-sm text-[#526572]">All recorded cases treated as simultaneously available; no timing or accuracy claims. Clinician emergency and urgent priority apply to every recorded-case policy.</p>
      {rows.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#c8d4da] bg-white p-12 text-center">
          <h2 className="text-[18px] font-semibold text-[#172B34]">No examinations to compare</h2>
          <p className="mt-1.5 text-[14px] text-[#526572]">
            Upload chest X-rays or import sample images in the worklist to compare scheduling policies.
          </p>
        </div>
      ) : (
        <>
          {/* Shared Colour Legend */}
          <div className="flex flex-wrap items-center gap-5 text-[13px] text-[#526572]">
            <span className="inline-flex items-center gap-2">
              <span className="h-3 w-3 rounded bg-[#73DFCA]" /> Flagged
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="h-3 w-3 rounded bg-[#FFCD90]" /> Protected
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="h-3 w-3 rounded border border-[#d0dae0] bg-[#eef2f5]" /> Standard
            </span>
          </div>

          {/* Three-Card Comparison */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            {policies.map((pol, idx) => {
              const isVigil = idx === 2;
              const title = cardTitles[idx] || pol.policy_name;
              return (
                <div
                  key={pol.policy_name}
                  className={`flex flex-col justify-between rounded-2xl border p-5 sm:p-6 ${
                    isVigil
                      ? 'border-[#193c48] bg-[#102C36] text-white'
                      : 'border-[#E1E7EB] bg-white text-[#172B34]'
                  }`}
                >
                  <div>
                    <div className={`text-[18px] font-semibold ${isVigil ? 'text-white' : 'text-[#172B34]'}`}>
                      {title}
                    </div>

                    {/* Primary Metric: Maximum Bypasses */}
                    <div className="mt-3 flex items-baseline gap-2">
                      <span className="text-[28px] font-semibold leading-tight tabular-nums">
                        {pol.max_bypasses}
                      </span>
                      <span className={`inline-flex items-center gap-1 text-[13px] ${isVigil ? 'text-[#c5dade]' : 'text-[#526572]'}`}>
                        Maximum bypasses
                        <InfoTooltip
                          dark={isVigil}
                          text="Another examination was moved ahead by the AI scheduler."
                        />
                      </span>
                    </div>

                    {/* Secondary Metrics */}
                    <div className={`mt-3 space-y-1.5 text-[13px] tabular-nums ${isVigil ? 'text-[#c5dade]' : 'text-[#526572]'}`}>
                      <div className="flex justify-between">
                        <span>Average flagged position</span>
                        <span className={`font-medium ${isVigil ? 'text-white' : 'text-[#172B34]'}`}>
                          {pol.flagged_mean_rank !== null ? `#${pol.flagged_mean_rank}` : 'None flagged'}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span>Protected examinations</span>
                        <span className={`font-medium ${isVigil ? 'text-white' : 'text-[#172B34]'}`}>
                          {pol.protected_count}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="inline-flex items-center gap-1">
                          Maximum rank displacement
                          <InfoTooltip
                            dark={isVigil}
                            text="Largest change between arrival order and scheduled review position."
                          />
                        </span>
                        <span className={`font-medium ${isVigil ? 'text-white' : 'text-[#172B34]'}`}>
                          {pol.max_displacement}
                        </span>
                      </div>
                    </div>

                    {/* Examination ID Grid */}
                    <div className="mt-4 grid grid-cols-3 gap-1.5 sm:grid-cols-4">
                      {pol.order.map((code) => {
                        const row = rows.find((r) => r.case_code === code);
                        const flagged = row?.is_flagged;
                        const prot = isVigil && row?.is_protected;
                        return (
                          <span
                            key={code}
                            title={`${code} · score ${row?.pneumothorax_score !== null && row?.pneumothorax_score !== undefined ? row.pneumothorax_score.toFixed(3) : 'Unavailable'}`}
                            className={`rounded-md px-2 py-1.5 text-center text-[12px] font-medium tabular-nums ${
                              prot
                                ? 'bg-[#FFCD90] text-[#392309] font-semibold'
                                : flagged
                                ? isVigil
                                  ? 'bg-[#2a6e65] text-[#e3fbf6]'
                                  : 'bg-[#73DFCA]/45 text-[#102F39]'
                                : isVigil
                                ? 'bg-[#1b3e4a] text-[#d2e4ea]'
                                : 'bg-[#eef2f5] text-[#314d58]'
                            }`}
                          >
                            {code}
                          </span>
                        );
                      })}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Chart: Review Position by Policy */}
          <div className="rounded-2xl border border-[#E1E7EB] bg-white p-5 sm:p-6">
            <div className="flex items-center gap-2">
              <h2 className="text-[18px] font-semibold text-[#172B34]">Review position by policy</h2>
              <InfoTooltip text="Lower position means earlier review." />
            </div>
            <div className="mt-4 h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={rows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E1E7EB" />
                  <XAxis dataKey="case_code" tick={{ fontSize: 12, fill: '#526572', fontFamily: 'Inter Variable, Inter, sans-serif' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#526572', fontFamily: 'Inter Variable, Inter, sans-serif' }} />
                  <Tooltip contentStyle={{ fontFamily: 'Inter Variable, Inter, sans-serif', fontSize: 13 }} />
                  <Legend wrapperStyle={{ fontSize: 13, fontFamily: 'Inter Variable, Inter, sans-serif' }} />
                  <Bar dataKey="fifo_rank" name="Arrival order" fill="#9eb2ba" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="flags_first_rank" name="AI priority" fill="#f3a661" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="vigil_rank" name={`VIGIL (limit ${cap})`} fill="#102F39" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Collapsible & Paginated Comparison Table */}
          <details className="rounded-2xl border border-[#E1E7EB] bg-white p-5 sm:p-6">
            <summary className="cursor-pointer text-[18px] font-semibold text-[#172B34]">
              Detailed position table ({rows.length})
            </summary>
            <div className="mt-4 overflow-x-auto rounded-xl border border-[#E1E7EB]">
              <table className="w-full border-collapse text-left tabular-nums">
                <thead>
                  <tr className="border-b border-[#E1E7EB] bg-[#F5F7F9] text-[13px] font-semibold text-[#526572]">
                    <th className="px-3.5 py-2.5">Case ID</th>
                    <th className="px-3.5 py-2.5">Pneumothorax score</th>
                    <th className="px-3.5 py-2.5">Arrival</th>
                    <th className="px-3.5 py-2.5">Arrival order</th>
                    <th className="px-3.5 py-2.5">AI priority</th>
                    <th className="px-3.5 py-2.5">VIGIL</th>
                    <th className="px-3.5 py-2.5">VIGIL bypasses</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E1E7EB] text-[14px]">
                  {pagedRows.map((r) => (
                    <tr key={r.case_code}>
                      <td className="px-3.5 py-2.5 font-medium text-[#172B34]">{r.case_code}</td>
                      <td className="px-3.5 py-2.5">
                        {r.pneumothorax_score !== null ? r.pneumothorax_score.toFixed(3) : 'Unavailable'}
                      </td>
                      <td className="px-3.5 py-2.5">#{r.arrival_rank}</td>
                      <td className="px-3.5 py-2.5">#{r.fifo_rank}</td>
                      <td className="px-3.5 py-2.5">#{r.flags_first_rank}</td>
                      <td className="px-3.5 py-2.5 font-semibold text-[#172B34]">#{r.vigil_rank}</td>
                      <td className="px-3.5 py-2.5">{r.vigil_bypasses}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {rows.length > TABLE_PAGE_SIZE && (
              <div className="mt-3 flex items-center justify-between text-[13px] text-[#526572]">
                <span className="tabular-nums">
                  Page {safePage} of {totalPages}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={safePage <= 1}
                    onClick={() => setTablePage(safePage - 1)}
                    className="inline-flex h-8 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-2.5 text-[13px] font-medium text-[#172B34] disabled:opacity-40"
                  >
                    <ChevronLeft className="h-4 w-4" /> Previous
                  </button>
                  <button
                    type="button"
                    disabled={safePage >= totalPages}
                    onClick={() => setTablePage(safePage + 1)}
                    className="inline-flex h-8 items-center gap-1 rounded-lg border border-[#E1E7EB] bg-white px-2.5 text-[13px] font-medium text-[#172B34] disabled:opacity-40"
                  >
                    Next <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
            )}
          </details>
        </>
      )}
    </div>
  );
};
