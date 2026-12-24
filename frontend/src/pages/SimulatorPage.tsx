import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronLeft, ChevronRight, Search } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Badge, Pager } from '../components/ui/ClinicalUI';
import { InfoTooltip } from '../components/ui/InfoTooltip';
import { api } from '../services/api';
import type { PolicyComparisonRow, QueueComparison } from '../types/vigil';
import { formatScore } from '../utils/clinicalLanguage';

interface SimulatorPageProps {
  comparison: QueueComparison | null;
  cap: number;
  loading: boolean;
  onChangeCap: (cap: number) => void;
}

const TITLES = ['Arrival order', 'AI priority', 'VIGIL'] as const;

function comparisonSentence(row: PolicyComparisonRow): string {
  const diff = row.flags_first_rank - row.vigil_rank;
  if (diff > 0) {
    return `VIGIL moved this case ${diff} position${diff === 1 ? '' : 's'} earlier than AI priority.`;
  }
  if (diff < 0) {
    const later = Math.abs(diff);
    return `VIGIL placed this case ${later} position${later === 1 ? '' : 's'} later than AI priority.`;
  }
  return `VIGIL and AI priority place this case at the same position (#${row.vigil_rank}).`;
}

export function SimulatorPage({ comparison, cap, loading, onChangeCap }: SimulatorPageProps) {
  const [page, setPage] = useState(1);
  const [mode, setMode] = useState<'recorded' | 'replay'>('recorded');
  const [highlight, setHighlight] = useState('');
  const [caseSearch, setCaseSearch] = useState('');
  const [expandedCode, setExpandedCode] = useState<string | null>(null);
  const [chartOffset, setChartOffset] = useState(0);
  const [visiblePolicies, setVisiblePolicies] = useState({ fifo: true, flags: true, vigil: true });
  const [replaySplit, setReplaySplit] = useState<'demonstration' | 'evaluation'>('demonstration');
  const [replayMode, setReplayMode] = useState<'research_calibrated_pneumo' | 'live_global'>('research_calibrated_pneumo');
  const [replayData, setReplayData] = useState<QueueComparison | null>(null);
  const [replayLoading, setReplayLoading] = useState(false);
  const [replayError, setReplayError] = useState<string | null>(null);

  const itemRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  useEffect(() => {
    if (mode !== 'replay') return;
    let cancelled = false;
    setReplayLoading(true);
    setReplayError(null);
    api.getDatasetReplay(replaySplit, cap, replayMode)
      .then((d) => {
        if (!cancelled) {
          setReplayData(d);
          setPage(1);
        }
      })
      .catch((e) => {
        if (!cancelled) setReplayError(e instanceof Error ? e.message : 'Failed to load dataset comparison');
      })
      .finally(() => {
        if (!cancelled) setReplayLoading(false);
      });
    return () => { cancelled = true; };
  }, [mode, replaySplit, replayMode, cap]);

  const activeData = mode === 'replay' ? replayData : comparison;
  const activeLoading = mode === 'replay' ? replayLoading : loading;
  const rows = activeData?.rows ?? [];
  const policies = activeData?.policies ?? [];
  const stale = activeData != null && activeData.bypass_cap !== cap;
  const same = policies.length === 3 && policies.every((p) => p.order.join('|') === policies[0].order.join('|'));

  const filteredRows = useMemo(() => {
    const q = caseSearch.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((r) => r.case_code.toLowerCase().includes(q));
  }, [rows, caseSearch]);

  const pages = Math.max(1, Math.ceil(filteredRows.length / 10));
  const safePage = Math.min(page, pages);
  const selectedRow = useMemo(() => rows.find((r) => r.case_code === highlight) ?? null, [rows, highlight]);

  const CHART_WINDOW = 12;
  const maxChartOffset = Math.max(0, rows.length - CHART_WINDOW);
  const safeChartOffset = Math.min(chartOffset, maxChartOffset);
  const chartRows = useMemo(
    () => rows.slice(safeChartOffset, safeChartOffset + CHART_WINDOW),
    [rows, safeChartOffset]
  );

  useEffect(() => {
    if (!highlight) return;
    const idx = rows.findIndex((r) => r.case_code === highlight);
    if (idx >= 0 && (idx < safeChartOffset || idx >= safeChartOffset + CHART_WINDOW)) {
      setChartOffset(Math.min(maxChartOffset, Math.max(0, idx - Math.floor(CHART_WINDOW / 2))));
    }
  }, [highlight, rows, maxChartOffset, safeChartOffset]);

  useEffect(() => {
    if (!highlight) return;
    for (let i = 0; i < 3; i += 1) {
      const el = itemRefs.current[`${i}:${highlight}`];
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      }
    }
  }, [highlight, mode, policies]);

  const metricRows = useMemo(() => {
    if (policies.length < 3) return [];
    return [
      {
        label: 'Maximum bypasses',
        tip: 'Highest number of routine overtakes experienced by any single examination.',
        vals: policies.map((p) => String(p.max_bypasses)),
      },
      {
        label: 'Avg. flagged position',
        tip: 'Mean review rank among AI-eligible flagged examinations (lower is earlier).',
        vals: policies.map((p) => (p.flagged_mean_rank != null ? String(p.flagged_mean_rank) : '—')),
      },
      {
        label: 'Largest position change',
        tip: 'Greatest absolute shift from arrival position.',
        vals: policies.map((p) => String(p.max_displacement)),
      },
      {
        label: 'Protected cases',
        tip: 'Cases reaching the bypass limit under VIGIL bounded displacement.',
        vals: policies.map((p, i) => (i === 2 ? String(p.protected_count) : '—')),
      },
    ];
  }, [policies]);

  return (
    <div className="space-y-4">
      {/* 1. Compact Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h1 className="text-[26px] font-[650] leading-tight tracking-[-0.02em] text-[#172e3d]">Review order</h1>
          <InfoTooltip
            text="Compares FIFO, unbounded AI priority, and VIGIL bounded displacement on current cases or cached NIH cohorts. Clinician urgent/emergency priorities apply to all three."
            label="Review order information"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="neutral">Comparison only</Badge>
          <label className="clinic-card px-3 py-1.5 flex items-center gap-2 text-[13px] font-medium">
            <span>Bypass limit</span>
            <select
              className="clinic-field !min-h-[32px] !py-1 text-[13px] tabular-nums"
              value={cap}
              disabled={activeLoading}
              onChange={(e) => { setPage(1); onChangeCap(Number(e.target.value)); }}
            >
              {[0, 1, 2, 3, 4, 5, 6].map((v) => <option key={v}>{v}</option>)}
            </select>
          </label>
        </div>
      </div>

      {/* 2. Simplified Navigation Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="clinic-tabs" aria-label="Comparison data source">
          <button type="button" aria-pressed={mode === 'recorded'} onClick={() => { setMode('recorded'); setPage(1); setHighlight(''); }}>
            Current cases
          </button>
          <button type="button" aria-pressed={mode === 'replay'} onClick={() => { setMode('replay'); setPage(1); setHighlight(''); }}>
            Dataset comparison
          </button>
        </div>

        {mode === 'replay' && (
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Dataset split"
              className="clinic-field !min-h-[36px] !py-1 text-[13px]"
              value={replaySplit}
              onChange={(e) => setReplaySplit(e.target.value as 'demonstration' | 'evaluation')}
            >
              <option value="demonstration">Demonstration (40 CXRs)</option>
              <option value="evaluation">Evaluation (500 CXRs)</option>
            </select>
            <select
              aria-label="Eligibility gate"
              className="clinic-field !min-h-[36px] !py-1 text-[13px]"
              value={replayMode}
              onChange={(e) => setReplayMode(e.target.value as 'research_calibrated_pneumo' | 'live_global')}
            >
              <option value="research_calibrated_pneumo">Calibrated Pneumothorax gate</option>
              <option value="live_global">Global 3-finding gate</option>
            </select>
            <InfoTooltip
              text="Retrospective rank replay on cached NIH ChestX-ray14 predictions. Ground-truth labels are excluded from scheduling."
              label="Dataset comparison limitations"
            />
          </div>
        )}
      </div>

      {replayError && mode === 'replay' && <div className="clinic-notice warn">{replayError}</div>}
      {stale && <div className="clinic-notice warn">Updating results for the selected limit… Previously calculated results are hidden.</div>}

      {!stale && rows.length > 0 && (
        <>
          {/* 3. Compact Comparison Matrix */}
          <section className="clinic-card overflow-hidden">
            <div className="clinic-scroll">
              <table className="clinic-table text-[14px]">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>{TITLES[0]}</th>
                    <th>{TITLES[1]}</th>
                    <th className="bg-[#eaf5f3] text-[#134e4a]">{TITLES[2]}</th>
                  </tr>
                </thead>
                <tbody>
                  {metricRows.map((m) => (
                    <tr key={m.label}>
                      <td className="font-medium">
                        <span className="inline-flex items-center gap-1.5">
                          {m.label}
                          <InfoTooltip text={m.tip} label={m.label} />
                        </span>
                      </td>
                      <td className="tabular-nums">{m.vals[0]}</td>
                      <td className="tabular-nums">{m.vals[1]}</td>
                      <td className="tabular-nums bg-[#f4faf8] font-semibold text-[#134e4a]">{m.vals[2]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {same && (
            <div className="clinic-notice warn text-[13px]">
              <strong>All three policies currently give the same review order.</strong>{' '}
              {rows.filter((r) => r.is_flagged).length === 0
                ? 'No case qualifies for AI promotion under the active reliability checks.'
                : 'Current priorities and arrival order do not differ under these settings.'}
            </div>
          )}

          {/* Review Position Comparison Chart */}
          <section className="clinic-card p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-[17px] font-semibold text-[#172e3d]">Review position comparison</h2>
                <span className="text-[12px] text-[#536975]">Lower position = earlier review</span>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <div className="flex flex-wrap items-center gap-2 text-[12px]" role="group" aria-label="Toggle policies">
                  {([
                    ['fifo', 'Arrival order', '#94A3B8'],
                    ['flags', 'AI priority', '#F59E0B'],
                    ['vigil', 'VIGIL', '#0F766E'],
                  ] as const).map(([key, label, color]) => {
                    const active = visiblePolicies[key];
                    return (
                      <button
                        key={key}
                        type="button"
                        aria-pressed={active}
                        onClick={() => setVisiblePolicies((p) => ({ ...p, [key]: !p[key] }))}
                        className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 font-medium transition-opacity ${
                          active ? 'border-[#dce5e9] bg-white text-[#172e3d]' : 'border-transparent bg-[#f3f6f8] text-[#7b8f9a] opacity-60'
                        }`}
                      >
                        <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: color }} />
                        {label}
                      </button>
                    );
                  })}
                </div>

                {rows.length > CHART_WINDOW && (
                  <div className="flex items-center gap-1 text-[12px] text-[#536975]">
                    <button
                      type="button"
                      disabled={safeChartOffset === 0}
                      onClick={() => setChartOffset((o) => Math.max(0, o - CHART_WINDOW))}
                      className="clinic-btn !min-h-[28px] !px-2 !py-0.5"
                      aria-label="Previous cases in chart"
                    >
                      <ChevronLeft size={14} />
                    </button>
                    <span className="tabular-nums px-1">
                      {safeChartOffset + 1}–{Math.min(rows.length, safeChartOffset + CHART_WINDOW)} of {rows.length}
                    </span>
                    <button
                      type="button"
                      disabled={safeChartOffset >= maxChartOffset}
                      onClick={() => setChartOffset((o) => Math.min(maxChartOffset, o + CHART_WINDOW))}
                      className="clinic-btn !min-h-[28px] !px-2 !py-0.5"
                      aria-label="Next cases in chart"
                    >
                      <ChevronRight size={14} />
                    </button>
                  </div>
                )}
              </div>
            </div>

            <div className="h-[290px] w-full bg-white">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartRows} margin={{ top: 8, right: 12, left: 0, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e9ed" />
                  <XAxis
                    dataKey="case_code"
                    tick={{ fontSize: 11, fill: '#536975' }}
                    tickLine={false}
                    axisLine={{ stroke: '#dce5e9' }}
                    interval={0}
                    angle={-20}
                    textAnchor="end"
                    height={44}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 12, fill: '#536975' }}
                    tickLine={false}
                    axisLine={false}
                    width={36}
                    label={{ value: 'Review position', angle: -90, position: 'insideLeft', style: { fontSize: 11, fill: '#536975' } }}
                  />
                  <Tooltip
                    cursor={{ fill: '#f3f6f8' }}
                    contentStyle={{ borderRadius: 8, border: '1px solid #dce5e9', fontSize: 12 }}
                    formatter={(val, name) => [`#${val}`, name]}
                    labelFormatter={(label) => `Case: ${label}`}
                  />
                  {visiblePolicies.fifo && (
                    <Bar
                      dataKey="fifo_rank"
                      name="Arrival order"
                      fill="#94A3B8"
                      radius={[4, 4, 0, 0]}
                      onClick={(d) => d?.case_code && setHighlight(String(d.case_code))}
                    >
                      {chartRows.map((r) => (
                        <Cell
                          key={r.case_code}
                          cursor="pointer"
                          fill="#94A3B8"
                          fillOpacity={!highlight || highlight === r.case_code ? 1 : 0.45}
                          stroke={highlight === r.case_code ? '#172e3d' : undefined}
                          strokeWidth={highlight === r.case_code ? 1.5 : 0}
                        />
                      ))}
                    </Bar>
                  )}
                  {visiblePolicies.flags && (
                    <Bar
                      dataKey="flags_first_rank"
                      name="AI priority"
                      fill="#F59E0B"
                      radius={[4, 4, 0, 0]}
                      onClick={(d) => d?.case_code && setHighlight(String(d.case_code))}
                    >
                      {chartRows.map((r) => (
                        <Cell
                          key={r.case_code}
                          cursor="pointer"
                          fill="#F59E0B"
                          fillOpacity={!highlight || highlight === r.case_code ? 1 : 0.45}
                          stroke={highlight === r.case_code ? '#172e3d' : undefined}
                          strokeWidth={highlight === r.case_code ? 1.5 : 0}
                        />
                      ))}
                    </Bar>
                  )}
                  {visiblePolicies.vigil && (
                    <Bar
                      dataKey="vigil_rank"
                      name="VIGIL"
                      fill="#0F766E"
                      radius={[4, 4, 0, 0]}
                      onClick={(d) => d?.case_code && setHighlight(String(d.case_code))}
                    >
                      {chartRows.map((r) => (
                        <Cell
                          key={r.case_code}
                          cursor="pointer"
                          fill="#0F766E"
                          fillOpacity={!highlight || highlight === r.case_code ? 1 : 0.45}
                          stroke={highlight === r.case_code ? '#172e3d' : undefined}
                          strokeWidth={highlight === r.case_code ? 1.5 : 0}
                        />
                      ))}
                    </Bar>
                  )}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* 4. Track Case & Three Side-by-Side Queues */}
          <section className="clinic-card p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-[17px] font-semibold text-[#172e3d]">Track case</h2>
              <div className="flex flex-wrap items-center gap-2">
                <label className="flex items-center gap-1.5 clinic-field !min-h-[36px] !py-1 w-[170px]">
                  <Search size={14} className="text-[#536975]" />
                  <input
                    className="min-w-0 w-full text-[13px] outline-none"
                    aria-label="Filter cases"
                    placeholder="Filter case ID…"
                    value={caseSearch}
                    onChange={(e) => { setCaseSearch(e.target.value); setPage(1); }}
                  />
                </label>
                <select
                  className="clinic-field !min-h-[36px] !py-1 text-[13px] tabular-nums"
                  aria-label="Highlight comparison case"
                  value={highlight}
                  onChange={(e) => setHighlight(e.target.value)}
                >
                  <option value="">Select case…</option>
                  {filteredRows.map((r) => <option key={r.case_code} value={r.case_code}>{r.case_code}</option>)}
                </select>
              </div>
            </div>

            {/* 5. Selected Case Summary */}
            {selectedRow && (
              <div className="rounded-lg border border-[#b8ded6] bg-[#f4faf8] px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3 text-[13px]">
                <div className="flex flex-wrap items-center gap-4 tabular-nums">
                  <span><strong>{selectedRow.case_code}</strong></span>
                  <span>Arrival: <strong>#{selectedRow.fifo_rank}</strong></span>
                  <span>AI priority: <strong>#{selectedRow.flags_first_rank}</strong></span>
                  <span className="text-[#134e4a]">VIGIL: <strong>#{selectedRow.vigil_rank}</strong></span>
                </div>
                <span className="text-[#172e3d] font-medium">{comparisonSentence(selectedRow)}</span>
              </div>
            )}

            {/* Three Equally Sized Sticky-Header Queues */}
            <div className="grid gap-3 md:grid-cols-3">
              {policies.map((p, colIdx) => (
                <div key={p.policy_name} className="flex flex-col rounded-lg border border-[#dce5e9] bg-white overflow-hidden">
                  <div className={`sticky top-0 z-10 border-b border-[#dce5e9] px-3 py-2 text-[13px] font-semibold ${colIdx === 2 ? 'bg-[#eaf5f3] text-[#134e4a]' : 'bg-[#f5f8fa] text-[#172e3d]'}`}>
                    {TITLES[colIdx] ?? p.policy_name}
                  </div>
                  <ol className="max-h-[280px] overflow-y-auto divide-y divide-[#eef3f5]">
                    {p.order.map((code, idx) => {
                      const r = rows.find((x) => x.case_code === code);
                      const isSel = highlight === code;
                      return (
                        <li key={code}>
                          <button
                            type="button"
                            ref={(el) => { itemRefs.current[`${colIdx}:${code}`] = el; }}
                            onClick={() => setHighlight(code)}
                            className={`flex min-h-[40px] w-full items-center justify-between gap-2 px-3 py-1.5 text-left text-[13px] transition-colors ${
                              isSel
                                ? 'bg-[#dcefeb] ring-1 ring-inset ring-[#176b70] font-semibold text-[#134e4a]'
                                : 'hover:bg-[#f5f8fa] text-[#172e3d]'
                            }`}
                          >
                            <span className="tabular-nums text-[#536975] w-7 shrink-0">{idx + 1}.</span>
                            <span className="mr-auto truncate tabular-nums">{code}</span>
                            {isSel && <Badge tone="teal">Selected</Badge>}
                            {r?.is_flagged && <Badge tone="blue">AI flagged</Badge>}
                            {colIdx === 2 && r?.is_protected && <Badge tone="amber">Protected</Badge>}
                          </button>
                        </li>
                      );
                    })}
                  </ol>
                </div>
              ))}
            </div>
          </section>

          {/* 6. Collapsible Detailed Table (Closed by Default) */}
          <section className="clinic-card overflow-hidden">
            <details>
              <summary className="px-4 py-3 text-[15px] font-semibold text-[#172e3d]">
                All examinations ({filteredRows.length})
              </summary>
              <div className="border-t border-[#e2e9ed]">
                <div className="clinic-scroll">
                  <table className="clinic-table text-[14px]">
                    <thead>
                      <tr>
                        <th>Case ID</th>
                        <th>Arrival</th>
                        <th>AI priority</th>
                        <th>VIGIL</th>
                        <th>Change</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredRows.slice((safePage - 1) * 10, safePage * 10).map((r) => {
                        const delta = r.positions_gained ?? (r.fifo_rank - r.vigil_rank);
                        const isExp = expandedCode === r.case_code;
                        const statusLabel = r.is_protected ? 'Protected' : r.is_flagged ? 'AI flagged' : 'Standard';
                        const statusTone = r.is_protected ? 'amber' : r.is_flagged ? 'blue' : 'neutral';
                        return (
                          <Fragment key={r.case_code}>
                            <tr className={highlight === r.case_code ? 'selected' : ''}>
                              <td>
                                <div className="flex items-center gap-1.5">
                                  <button
                                    type="button"
                                    onClick={() => setExpandedCode(isExp ? null : r.case_code)}
                                    aria-label={`Details for ${r.case_code}`}
                                    className="text-[#536975] hover:text-[#172e3d]"
                                  >
                                    {isExp ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
                                  </button>
                                  <button type="button" className="hover:underline tabular-nums" onClick={() => setHighlight(r.case_code)}>
                                    {r.case_code}
                                  </button>
                                </div>
                              </td>
                              <td className="tabular-nums">{r.fifo_rank}</td>
                              <td className="tabular-nums">{r.flags_first_rank}</td>
                              <td className="tabular-nums font-semibold">{r.vigil_rank}</td>
                              <td className="tabular-nums">{delta > 0 ? `+${delta}` : delta}</td>
                              <td><Badge tone={statusTone}>{statusLabel}</Badge></td>
                            </tr>
                            {isExp && (
                              <tr className="bg-[#f8fafb]">
                                <td colSpan={6} className="text-[13px] text-[#536975] !py-2.5 !px-6">
                                  <div className="flex flex-wrap gap-x-6 gap-y-1">
                                    <span>Score: <strong className="text-[#172e3d] tabular-nums">{formatScore(r.calibrated_score ?? r.pneumothorax_score)}</strong></span>
                                    <span>Bypasses: <strong className="text-[#172e3d] tabular-nums">{r.vigil_bypasses}</strong></span>
                                    <span>Eligibility: <strong className="text-[#172e3d]">{r.is_flagged ? 'Eligible' : (r.blocked_reason ?? 'Not eligible')}</strong></span>
                                    {r.protection_reason && <span>Protection: <strong className="text-[#172e3d]">{r.protection_reason}</strong></span>}
                                  </div>
                                </td>
                              </tr>
                            )}
                          </Fragment>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <Pager page={safePage} pages={pages} onChange={setPage}>{filteredRows.length} examination(s)</Pager>
              </div>
            </details>
          </section>
        </>
      )}

      {!stale && !rows.length && (
        <section className="clinic-card clinic-empty">
          <h2 className="clinic-section-title">{activeLoading ? 'Loading review comparison…' : 'No examinations to compare'}</h2>
          <p className="clinic-muted mt-2">Load examinations in Worklist or switch to Dataset comparison.</p>
        </section>
      )}
    </div>
  );
}
