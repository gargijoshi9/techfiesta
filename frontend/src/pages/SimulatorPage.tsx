import { useEffect, useState } from 'react';
import { Badge, Pager } from '../components/ui/ClinicalUI';
import { TimedSimulation } from './TimedSimulation';
import { api } from '../services/api';
import type { QueueComparison } from '../types/vigil';
import { formatScore } from '../utils/clinicalLanguage';
interface SimulatorPageProps {comparison:QueueComparison|null;cap:number;loading:boolean;onChangeCap:(cap:number)=>void}
const explanations=['Review in arrival order, except clinician-assigned urgent or emergency cases.','Move eligible AI-flagged cases forward without limiting routine overtakes.','Move eligible AI-flagged cases forward while protecting examinations from repeated overtaking.'];
const titles=['Arrival order (FIFO)','AI-first review','VIGIL protected review'];
export function SimulatorPage({comparison,cap,loading,onChangeCap}:SimulatorPageProps) {
  const [page,setPage]=useState(1),[mode,setMode]=useState<'recorded'|'replay'|'simulation'>('recorded'),[highlight,setHighlight]=useState('');
  const [replaySplit,setReplaySplit]=useState<'demonstration'|'evaluation'>('demonstration');
  const [replayMode,setReplayMode]=useState<'research_calibrated_pneumo'|'live_global'>('research_calibrated_pneumo');
  const [replayData,setReplayData]=useState<QueueComparison|null>(null);
  const [replayLoading,setReplayLoading]=useState(false);
  const [replayError,setReplayError]=useState<string|null>(null);

  useEffect(()=>{
    if(mode!=='replay') return;
    let cancelled=false;
    setReplayLoading(true);setReplayError(null);
    api.getDatasetReplay(replaySplit,cap,replayMode)
      .then(d=>{if(!cancelled){setReplayData(d);setPage(1);}})
      .catch(e=>{if(!cancelled) setReplayError(e instanceof Error?e.message:'Failed to load dataset replay');})
      .finally(()=>{if(!cancelled) setReplayLoading(false);});
    return ()=>{cancelled=true;};
  },[mode,replaySplit,replayMode,cap]);

  const activeData=mode==='replay'?replayData:comparison;
  const activeLoading=mode==='replay'?replayLoading:loading;
  const rows=activeData?.rows??[], policies=activeData?.policies??[];
  const pages=Math.max(1,Math.ceil(rows.length/10)),safePage=Math.min(page,pages);
  const flags=rows.filter(r=>r.is_flagged).length;
  const same=policies.length===3&&policies.every(p=>p.order.join('|')===policies[0].order.join('|'));
  const stale=activeData!=null&&activeData.bypass_cap!==cap;
  return <div className="space-y-5">
    <div className="page-heading"><div><h1>Review order comparison</h1><p>Understand how AI-assisted review order affects other examinations.</p></div><div className="clinic-card px-4 py-2"><label className="flex gap-3 items-center font-medium">Maximum routine overtakes<select className="clinic-field" value={cap} disabled={activeLoading} onChange={e=>{setPage(1);onChangeCap(Number(e.target.value))}}>{[0,1,2,3,4,5,6].map(v=><option key={v}>{v}</option>)}</select></label><p className="clinic-muted text-xs mt-1">Comparison only · live worklist unchanged</p></div></div>
    <div className="flex flex-wrap justify-between gap-2 items-center"><div className="clinic-tabs" aria-label="Comparison data source"><button aria-pressed={mode==='recorded'} onClick={()=>{setMode('recorded');setPage(1);}}>Recorded examinations</button><button aria-pressed={mode==='replay'} onClick={()=>{setMode('replay');setPage(1);}}>Real dataset replay</button><button aria-pressed={mode==='simulation'} onClick={()=>setMode('simulation')}>Simulated workload</button></div><Badge tone={mode==='recorded'?'blue':mode==='replay'?'teal':'amber'}>{mode==='recorded'?'Live worklist data':mode==='replay'?'Real NIH dataset replay':'Synthetic research data'}</Badge></div>
    <div hidden={mode==='simulation'} className="space-y-5">
      {mode==='replay'&&<div className="clinic-card card-pad flex flex-wrap gap-4 items-center justify-between">
        <div className="flex flex-wrap gap-3 items-center">
          <label className="flex gap-2 items-center text-sm font-medium">Dataset split<select className="clinic-field" value={replaySplit} onChange={e=>setReplaySplit(e.target.value as 'demonstration'|'evaluation')}><option value="demonstration">Demonstration cohort (40 real CXRs)</option><option value="evaluation">Held-out evaluation (500 real CXRs)</option></select></label>
          <label className="flex gap-2 items-center text-sm font-medium">Eligibility gate<select className="clinic-field" value={replayMode} onChange={e=>setReplayMode(e.target.value as 'research_calibrated_pneumo'|'live_global')}><option value="research_calibrated_pneumo">Research calibrated Pneumothorax gate</option><option value="live_global">Live global 3-finding gate</option></select></label>
        </div>
        <span className="clinic-muted text-xs">Retrospective rank replay · ground truth excluded from scheduling</span>
      </div>}
      {replayError&&mode==='replay'&&<div className="clinic-notice warn">{replayError}</div>}
      <div className="clinic-notice">{mode==='replay'?'Retrospective rank replay on cached real NIH ChestX-ray14 predictions. Ground-truth labels are never used by the scheduler; they are shown only to measure positive review positions.':'This comparison treats all recorded cases as available at once. It shows review positions, not measured waiting times. Clinician emergency and urgent priority apply to all three policies.'}</div>
      {stale&&<div className="clinic-notice warn">Updating results for the selected limit… Previously calculated results are hidden.</div>}
      {!stale&&rows.length>0&&<><div className="grid gap-3 sm:grid-cols-3">{policies.map((p,i)=><section key={p.policy_name} className="clinic-card card-pad space-y-4" style={i===2?{borderTop:'3px solid #176b70'}:{borderTop:'3px solid #acbdc6'}}><h2 className="clinic-section-title">{titles[i]??p.policy_name}</h2><p className="clinic-muted min-h-[42px]">{explanations[i]}</p><div><div className="clinic-muted">Most times any case was passed</div><div className="text-3xl font-semibold tabular-nums">{p.max_bypasses}</div></div><dl className="clinic-dl"><div><dt>Average flagged review position</dt><dd>{p.flagged_mean_rank??'Not available'}</dd></div>{p.positive_mean_rank!=null&&<div><dt>Mean positive review position</dt><dd>{p.positive_mean_rank}</dd></div>}<div><dt>Largest position change</dt><dd>{p.max_displacement}</dd></div><div><dt>Cases reaching protection limit</dt><dd>{i===2?p.protected_count:'Not used'}</dd></div></dl></section>)}</div>
      {activeData?.has_ground_truth&&activeData.positive_promoted_count!=null&&<div className="clinic-notice"><strong>Dataset replay summary:</strong> {activeData.eligible_count} of {activeData.total_cases} cases eligible ({activeData.positive_promoted_count} ground-truth positive, {activeData.negative_promoted_count} ground-truth negative promoted). Protection stopped {activeData.protection_blocked_displacements ?? 0} further displacement(s) at cap {activeData.bypass_cap}.</div>}
      {same&&<div className="clinic-notice warn"><strong>All three policies currently give the same review order.</strong> {flags===0?'No examination is eligible for earlier AI review under the selected gate (for example, global cross-model disagreement or scores below threshold).':'The case order and priorities do not create a different order under these settings.'} This is a valid result; no flags or thresholds have been changed to force a difference.</div>}
      <section className="clinic-card card-pad space-y-4"><div className="flex flex-wrap justify-between gap-3 items-center"><div><h2 className="clinic-section-title">Follow one examination</h2><p className="clinic-muted">Select a case to compare its position in each review list.</p></div><select className="clinic-field" aria-label="Highlight comparison case" value={highlight} onChange={e=>setHighlight(e.target.value)}><option value="">Select a case</option>{rows.map(r=><option key={r.case_code}>{r.case_code}</option>)}</select></div><div className="grid gap-3 sm:grid-cols-3">{policies.map((p,i)=><div key={p.policy_name} className="border border-[#dce5e9] rounded-lg p-3"><h3 className="font-semibold mb-3">{titles[i]}</h3><ol className="space-y-1 max-h-[300px] overflow-y-auto">{p.order.map((code,idx)=>{const r=rows.find(r=>r.case_code===code);return <li key={code}><button className={'flex w-full items-center justify-between rounded-md p-2 text-left '+(highlight===code?'bg-[#dcefeb] ring-1 ring-[#176b70]':'hover:bg-[#f0f5f6]')} onClick={()=>setHighlight(code)}><span className="tabular-nums text-[#536975] mr-2">{idx+1}.</span><strong className="mr-auto">{code}</strong>{r?.is_flagged&&<Badge tone="blue">Flagged</Badge>}{i===2&&r?.is_protected&&<Badge tone="amber">Protected</Badge>}</button></li>})}</ol></div>)}</div></section>
      <section className="clinic-card overflow-hidden"><div className="card-pad"><h2 className="clinic-section-title">Case-by-case comparison</h2><p className="clinic-muted">Lower position means earlier review in the replay.</p></div><div className="clinic-scroll"><table className="clinic-table"><thead><tr><th>Case</th><th>Arrival</th><th>AI-first</th><th>VIGIL</th><th>Change</th><th>Bypasses &amp; protection</th><th>AI eligibility</th><th>Blocked reason / status</th><th>Research score</th></tr></thead><tbody>{rows.slice((safePage-1)*10,safePage*10).map(r=>{const delta=r.positions_gained??(r.fifo_rank-r.vigil_rank);return <tr key={r.case_code} className={highlight===r.case_code?'selected':''}><td><button className="hover:underline" onClick={()=>setHighlight(r.case_code)}>{r.case_code}</button></td><td>{r.fifo_rank}</td><td>{r.flags_first_rank}</td><td>{r.vigil_rank}</td><td className="tabular-nums">{delta>0?`+${delta}`:delta}</td><td>{r.vigil_bypasses}{r.is_protected?` · ${r.protection_reason??'protected'}`:''}</td><td><Badge tone={r.is_flagged?'blue':'neutral'}>{r.is_flagged?'Eligible':'Not flagged'}</Badge></td><td className="text-xs text-[#526572]">{r.is_flagged?'Eligible for promotion':(r.blocked_reason??'Not eligible')}</td><td>{formatScore(r.calibrated_score??r.pneumothorax_score)}</td></tr>})}</tbody></table></div><Pager page={safePage} pages={pages} onChange={setPage}/></section>
      </>}
      {!stale&&!rows.length&&<section className="clinic-card clinic-empty"><h2 className="clinic-section-title">{activeLoading?'Loading review comparison…':'No examinations to compare'}</h2><p className="clinic-muted mt-2">Add scans in Worklist, switch to Real dataset replay, or use the synthetic workload simulator.</p><button className="clinic-btn mt-4" onClick={()=>setMode('simulation')}>Open simulated workload</button></section>}
    </div>
    <div hidden={mode!=='simulation'}><TimedSimulation cap={cap}/></div>
  </div>;
}
