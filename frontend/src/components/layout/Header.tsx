import { useEffect, useRef, useState } from 'react';
import { Activity, BarChart3, ChevronDown, ClipboardList, FlaskConical, ShieldCheck, ScanLine, Timer } from 'lucide-react';

export type Tab = 'worklist' | 'studio' | 'simulator' | 'reliability' | 'simulation';

const primaryItems = [
  { id: 'worklist', label: 'Worklist', icon: ClipboardList },
  { id: 'studio', label: 'Examinations', icon: ScanLine },
  { id: 'simulator', label: 'Review order', icon: BarChart3 },
] as const;

export function Header({ tab, onSelectTab }: { tab: Tab; onSelectTab: (tab: Tab) => void }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  return (
    <header className="clinic-header">
      <div className="clinic-header-inner">
        <div className="clinic-logo">
          <span className="clinic-logo-mark"><Activity size={20} /></span>
          <div><strong>VIGIL</strong><small>Radiology review</small></div>
        </div>
        <nav className="clinic-nav" aria-label="Main navigation">
          {primaryItems.map(({ id, label, icon: Icon }) => (
            <button key={id} type="button" aria-current={id === tab ? 'page' : undefined} onClick={() => onSelectTab(id)}>
              <Icon size={17} />{label}
            </button>
          ))}
          <div className="relative" ref={menuRef}>
            <button
              type="button"
              aria-expanded={menuOpen}
              aria-haspopup="menu"
              aria-current={tab === 'reliability' || tab === 'simulation' ? 'page' : undefined}
              onClick={() => setMenuOpen((v) => !v)}
            >
              <FlaskConical size={16} />Research analytics<ChevronDown size={14} />
            </button>
            {menuOpen && (
              <div
                role="menu"
                className="absolute left-0 top-full z-40 mt-1.5 min-w-[210px] rounded-lg border border-[#2d4754] bg-[#142d3a] p-1 shadow-lg"
              >
                <button
                  type="button"
                  role="menuitem"
                  className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-[13px] font-medium text-white hover:bg-[#294653]"
                  onClick={() => {
                    setMenuOpen(false);
                    onSelectTab('reliability');
                  }}
                >
                  <ShieldCheck size={15} className="text-[#73DFCA]" />
                  AI reliability
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-[13px] font-medium text-white hover:bg-[#294653]"
                  onClick={() => {
                    setMenuOpen(false);
                    onSelectTab('simulation');
                  }}
                >
                  <Timer size={15} className="text-[#73DFCA]" />
                  Simulated workload
                </button>
              </div>
            )}
          </div>
        </nav>
        <span className="clinic-research"><ShieldCheck size={15} className="inline mr-1" /> Research prototype</span>
      </div>
    </header>
  );
}
