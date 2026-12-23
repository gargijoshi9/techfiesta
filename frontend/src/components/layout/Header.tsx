import { Activity, BarChart3, ClipboardList, ShieldCheck, ScanLine } from 'lucide-react';
export type Tab = 'worklist' | 'studio' | 'simulator' | 'reliability';
const items = [
  { id:'worklist', label:'Worklist', icon:ClipboardList },
  { id:'studio', label:'Examinations', icon:ScanLine },
  { id:'simulator', label:'Review order', icon:BarChart3 },
  { id:'reliability', label:'AI reliability', icon:ShieldCheck },
] as const;
export function Header({tab,onSelectTab}: {tab:Tab;onSelectTab:(tab:Tab)=>void}) {
  return <header className="clinic-header"><div className="clinic-header-inner">
    <div className="clinic-logo"><span className="clinic-logo-mark"><Activity size={21}/></span><div><strong>VIGIL</strong><small>Radiology review</small></div></div>
    <nav className="clinic-nav" aria-label="Main navigation">{items.map(({id,label,icon:Icon})=><button key={id} type="button" aria-current={id===tab?'page':undefined} onClick={()=>onSelectTab(id)}><Icon size={17}/>{label}</button>)}</nav>
    <span className="clinic-research"><ShieldCheck size={15} className="inline mr-1"/> Research prototype</span>
  </div></header>;
}
