import { useMemo, useRef, useState } from 'react';
import { ArrowRight, RefreshCw, Upload, FolderUp, Search, Clock, ClipboardList, AlertTriangle, ShieldCheck, CheckCircle2, Database, Trash2 } from 'lucide-react';
import { ClinicalPriorityPanel, PriorityBadge, type PriorityActions } from '../components/ClinicalPriorityPanel';
import { Badge, Metric, Pager, Radiograph } from '../components/ui/ClinicalUI';
import { BODY_PARTS, regionLabel, confirmedChest, findingScore } from '../types/vigil';
import type { BodyPart, DashboardStats, Examination, QueueResponse, ReviewHistoryItem } from '../types/vigil';
import { fmtWait } from '../utils/format';
import { caseAssessment, decisionText, formatScore } from '../utils/clinicalLanguage';
interface WorklistPageProps extends PriorityActions {
  stats: DashboardStats | null; queue: QueueResponse | null; cases: Examination[]; reviews: ReviewHistoryItem[];
  selectedId: number | null; filterStatus:'all'|'pending'|'reviewed'; search:string; currentPage:number;
  loading:boolean; busyAction:string|null; error:string|null;
  onFilterChange:(v:'all'|'pending'|'reviewed')=>void; onSearchChange:(q:string)=>void; onPageChange:(page:number)=>void;
  onSelect:(id:number)=>void; onOpenStudio:(id:number)=>void; onUploadSingle:(file:File,part:BodyPart)=>void;
  onUploadBatch:(files:FileList,part:BodyPart)=>void; onImportSamples:()=>void; onReviewSuggested:(id:number)=>void;
  onOverrideReview:(id:number)=>void; onRefresh:()=>void; onClearAll:()=>void;
}
export function WorklistPage(p:WorklistPageProps) {
  const [bodyPart,setBodyPart]=useState<BodyPart>('unknown');
  const [uploadOpen,setUploadOpen]=useState(false);
  const [attentionOnly,setAttentionOnly]=useState(false);
  const single=useRef<HTMLInputElement>(null), batch=useRef<HTMLInputElement>(null);
  const disabled=!!p.busyAction;
  const ordered=useMemo(()=>p.queue ? [...p.queue.entries.map(e=>e.examination),...p.cases.filter(c=>c.review_status==='reviewed')]:p.cases,[p.queue,p.cases]);
  const rows=useMemo(()=>ordered.filter(e=>(p.filterStatus==='all'||e.review_status===p.filterStatus)&&(!attentionOnly||e.review_status==='pending'&&(e.needs_manual_review||e.prediction?.status!=='available'||e.priority_level==='emergency'||e.priority_level==='urgent'))&&[e.case_code,e.original_filename,e.dataset_name??'',regionLabel(e.body_part)].some(v=>v.toLowerCase().includes(p.search.trim().toLowerCase()))),[ordered,p.filterStatus,p.search,attentionOnly]);
  const pages=Math.max(1,Math.ceil(rows.length/10)),page=Math.max(1,Math.min(p.currentPage,pages));
  const selected=ordered.find(e=>e.id===p.selectedId)??ordered[0];
  const next=p.queue?.next_suggested;
  const cap=p.queue?.bypass_cap;
  const stats=p.stats;
  return <div className="space-y-5">
    <div className="page-heading"><div><h1>Radiology worklist</h1><p>Review examinations, see what needs attention, and manage clinician priorities.</p></div><div className="flex flex-wrap gap-2"><button className="clinic-btn" disabled={p.loading||disabled} onClick={p.onRefresh}><RefreshCw size={16} className={p.loading?'animate-spin':''}/>Refresh</button><button className="clinic-btn clinic-btn-primary" aria-expanded={uploadOpen} disabled={disabled} onClick={()=>setUploadOpen(v=>!v)}><Upload size={17}/>Add X-rays</button></div></div>
    {uploadOpen&&<section className="clinic-card card-pad space-y-3" aria-label="Upload examinations"><div className="flex justify-between gap-4"><div><h2 className="clinic-section-title">Add examinations</h2><p className="clinic-muted">Use de-identified PNG or JPEG X-rays only. Select the region for all files in a batch.</p></div><button className="clinic-btn" onClick={()=>setUploadOpen(false)}>Close</button></div>
      <div className="flex flex-wrap items-end gap-3"><label className="space-y-1"><span className="block text-sm font-medium">Body part</span><select className="clinic-field" value={bodyPart} disabled={disabled} onChange={e=>setBodyPart(e.target.value as BodyPart)}>{BODY_PARTS.map(x=><option key={x} value={x}>{regionLabel(x)}{x==='chest'?' (frontal)':''}</option>)}</select></label>
      <input ref={single} type="file" accept="image/png,image/jpeg" hidden onChange={e=>{const f=e.target.files?.[0];if(f)p.onUploadSingle(f,bodyPart);e.target.value=''}}/>
      <input ref={batch} type="file" accept="image/png,image/jpeg" multiple hidden onChange={e=>{if(e.target.files?.length)p.onUploadBatch(e.target.files,bodyPart);e.target.value=''}}/>
      <button className="clinic-btn clinic-btn-primary" disabled={disabled} onClick={()=>single.current?.click()}><Upload size={16}/>Single X-ray</button><button className="clinic-btn" disabled={disabled} onClick={()=>batch.current?.click()}><FolderUp size={16}/>Multiple X-rays</button><button className="clinic-btn" disabled={disabled} onClick={p.onImportSamples}><Database size={16}/>Import research samples</button></div>
      <p className="clinic-muted">If the body part is unknown, select Unassigned and confirm it in the examination screen.</p>
    </section>}
    {p.busyAction&&<div className="clinic-notice" role="status">Working on your request… Please wait before starting another action.</div>}
    {p.error&&<div className="clinic-notice danger" role="alert"><strong>Request failed.</strong> {p.error}</div>}
    <div className="clinic-metrics">
      <Metric label="Awaiting review" value={stats?.total_pending??'—'} icon={<ClipboardList size={16}/>} detail={stats?stats.total_reviewed+' completed':'Waiting for data'}/>
      <Metric label="Clinician emergencies" value={stats?.emergency_pending??'—'} icon={<AlertTriangle size={16}/>} tone={stats?.emergency_pending?'#9b3027':undefined} detail={stats?stats.emergency_unacknowledged+' awaiting acknowledgement':'Waiting for data'}/>
      <Metric label="Needs AI-check attention" value={stats?.manual_review_pending??'—'} icon={<ShieldCheck size={16}/>} detail={stats?stats.flagged_pending+' eligible AI flags':'Waiting for data'}/>
      <Metric label="Average waiting time" value={stats?fmtWait(stats.avg_wait_seconds):'—'} icon={<Clock size={16}/>} detail={stats?stats.protected_pending+' protected from routine overtaking':'Waiting for data'}/>
    </div>
    {!!stats?.emergency_unacknowledged&&<div role="status" className="clinic-notice danger"><strong>{stats.emergency_unacknowledged} emergency case(s) need acknowledgement.</strong> Select the case and acknowledge it. Acknowledging does not complete review or notify emergency services.</div>}
    <section className="clinic-card card-pad flex flex-wrap items-center justify-between gap-4">
      <div className="flex gap-3 items-start"><div className="rounded-lg bg-[#e3f0ed] p-3 text-[#176b70]"><ArrowRight size={22}/></div><div><div className="clinic-muted">Suggested next review</div><h2 className="clinic-section-title mt-1">{next?next.examination.case_code+' · '+regionLabel(next.examination.body_part):p.loading?'Checking worklist…':'No suggestion available'}</h2><p className="clinic-muted mt-1">{next?decisionText(next.decision_reason):p.queue?'No pending examination to suggest.':'Connect to the backend to load the current worklist.'}</p></div></div>
      {next&&<button className="clinic-btn clinic-btn-primary" onClick={()=>p.onOpenStudio(next.examination.id)}>Open examination <ArrowRight size={16}/></button>}
    </section>
    <div className="clinic-grid">
      <div className="space-y-4">
        <section className="clinic-card overflow-hidden">
          <div className="card-pad space-y-3"><div className="flex items-center justify-between gap-2"><div><h2 className="clinic-section-title">Examinations</h2><p className="clinic-muted">{stats?stats.urgent_pending+' urgent · '+stats.priority_unassigned+' without assigned priority':'Review order from backend'}</p></div><Badge>{stats ? stats.model_available?'Chest AI available':'Chest AI unavailable':'Status unavailable'}</Badge></div>
          <div className="flex flex-wrap items-center gap-2"><label className="flex items-center gap-2 clinic-field flex-1 min-w-[170px]"><Search size={16} className="text-[#647a85]"/><input className="min-w-0 w-full outline-none" aria-label="Search examinations" placeholder="Search case ID, file, body part…" value={p.search} onChange={e=>p.onSearchChange(e.target.value)}/></label><div className="clinic-tabs" aria-label="Filter examination status">{(['all','pending','reviewed'] as const).map(f=><button type="button" key={f} aria-pressed={p.filterStatus===f} onClick={()=>{setAttentionOnly(false);p.onFilterChange(f)}}>{f==='all'?'All':f==='pending'?'Pending':'Reviewed'}</button>)}</div></div>
          <label className="flex items-center gap-2 text-sm text-[#536975]"><input type="checkbox" checked={attentionOnly} onChange={e=>{setAttentionOnly(e.target.checked);if(e.target.checked)p.onFilterChange('pending');p.onPageChange(1)}}/>Only cases needing attention</label>
          </div>
          <div className="clinic-scroll"><table className="clinic-table"><thead><tr><th>Case / body part</th><th>Clinician priority</th><th>AI / review status</th><th>Wait</th></tr></thead><tbody>
            {rows.slice((page-1)*10,page*10).map(e=>{const a=caseAssessment(e);return <tr key={e.id} className={selected?.id===e.id?'selected':''}><td><button className="text-left hover:underline" aria-pressed={selected?.id===e.id} onClick={()=>p.onSelect(e.id)}>{e.case_code}<span className="block text-xs font-normal text-[#59717d]">{regionLabel(e.body_part)}{e.region_source==='legacy_unconfirmed'?' · unconfirmed':''}</span></button></td><td><PriorityBadge exam={e}/></td><td><Badge tone={a.tone}>{a.label}</Badge>{e.is_protected&&e.review_status==='pending'&&<span className="block mt-1 text-xs text-[#335d8a]">Waiting case protected</span>}</td><td className="tabular-nums whitespace-nowrap">{fmtWait(e.wait_seconds)}</td></tr>})}
          </tbody></table></div>
          {!rows.length&&<div className="clinic-empty"><ClipboardList size={30}/><h3 className="clinic-section-title">{p.loading?'Loading examinations…':p.cases.length?'No matching examinations':'No examinations yet'}</h3><p className="clinic-muted mt-1">{p.cases.length?'Try changing the search or filters.':'Add a de-identified X-ray or import research samples.'}</p>{!p.cases.length&&!p.loading&&<button className="clinic-btn clinic-btn-primary mt-4" onClick={()=>setUploadOpen(true)} disabled={disabled}><Upload size={16}/>Add examinations</button>}</div>}
          <Pager page={page} pages={pages} onChange={p.onPageChange}>{rows.length} examination(s)</Pager>
        </section>
        <section className="clinic-card card-pad"><details><summary className="clinic-section-title">Review history <span className="clinic-muted">({p.reviews.length})</span></summary><div className="mt-4 space-y-3">{p.reviews.length?p.reviews.map(r=><div key={r.id} className="border-b border-[#e2e9ed] pb-2"><div className="flex gap-3 justify-between"><strong>{r.case_code}</strong><span className="clinic-muted">{new Date(r.reviewed_at).toLocaleString()}</span></div><p className="text-sm">{decisionText(r.decision_reason)}</p><p className="clinic-muted">{r.action_type==='manual_override'?'Clinician selected case outside the suggestion':'Suggested review'} · {r.prior_bypass_count} previous routine overtakes{r.displaced_case_codes?.length?' · Other cases passed: '+r.displaced_case_codes.join(', '):''}</p></div>):<p className="clinic-muted">No completed reviews recorded.</p>}</div></details></section>
        <section className="clinic-card card-pad"><details><summary className="text-sm font-semibold text-[#526975]">Worklist information and maintenance</summary><p className="clinic-muted mt-3">Routine AI promotions are limited to {cap??'the configured number of'} overtakes or {p.queue?fmtWait(p.queue.wait_protection_seconds):'the configured waiting threshold'}. Clinician priorities can take precedence. This is not a clinical deadline. Refreshes every 15 seconds.</p>{p.cases.length>0&&<button className="clinic-btn clinic-btn-danger mt-3" onClick={p.onClearAll} disabled={disabled}><Trash2 size={15}/>Remove all research cases</button>}</details></section>
      </div>
      <aside className="clinic-card card-pad space-y-4">
        {selected?<><div className="flex justify-between items-start gap-2"><div><p className="clinic-muted">Selected examination</p><h2 className="text-xl font-semibold">{selected.case_code}</h2><p className="clinic-muted">{regionLabel(selected.body_part)} · {selected.source_type==='sample'?'Research sample':'Uploaded image'}</p></div><PriorityBadge exam={selected}/></div>
        <Radiograph key={selected.id+':'+selected.image_url} src={selected.image_url} alt={'Radiograph '+selected.case_code}/>
        <div className="flex justify-between items-center gap-2"><Badge tone={caseAssessment(selected).tone}>{caseAssessment(selected).label}</Badge><span className="clinic-muted">{fmtWait(selected.wait_seconds)} wait</span></div>
        <button className="clinic-btn clinic-btn-primary w-full" onClick={()=>p.onOpenStudio(selected.id)}>View image & findings <ArrowRight size={16}/></button>
        <dl className="clinic-dl"><div><dt>Routine overtakes</dt><dd>{selected.bypass_count}{cap!=null?'/'+cap:''}{selected.is_protected?' · protected':''}</dd></div><div><dt>{confirmedChest(selected)?'Pneumothorax research score':'Regional research score'}</dt><dd>{formatScore(selected.prediction?.status==='available'?findingScore(selected):null)}</dd></div></dl><div className="clinic-notice">All examinations require clinician review. An AI flag is not a diagnosis, and an unflagged scan is not necessarily normal.</div>
        <ClinicalPriorityPanel key={selected.id} exam={selected} disabled={disabled} onSetPriority={p.onSetPriority} onAcknowledge={p.onAcknowledge}/>
        {selected.review_status==='pending'?<details className="clinic-details"><summary>Complete review from worklist</summary><p className="clinic-muted my-2">Only complete a review after you have inspected the image and findings.</p><button className="clinic-btn w-full" disabled={disabled} onClick={()=>{if(next?.examination.id===selected.id){if(window.confirm('Confirm that you have reviewed this examination?'))p.onReviewSuggested(selected.id)}else if(window.confirm('Complete review outside the suggested order?'))p.onOverrideReview(selected.id)}}><CheckCircle2 size={16}/>{next?.examination.id===selected.id?'Complete suggested review':'Complete by clinician override'}</button></details>:<div className="clinic-notice">Review completed.</div>}
        </>:<div className="clinic-empty"><ClipboardList size={28}/><h3 className="clinic-section-title">No examination selected</h3><p className="clinic-muted">Select an examination to view it here.</p></div>}
      </aside>
    </div>
  </div>;
}
