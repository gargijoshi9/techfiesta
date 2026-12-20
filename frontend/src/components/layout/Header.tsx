import React from 'react';
import { Activity, BarChart3, Layers, ShieldCheck } from 'lucide-react';

export type Tab = 'worklist' | 'studio' | 'simulator' | 'reliability';

interface HeaderProps {
  tab: Tab;
  onSelectTab: (tab: Tab) => void;
}

const NAV_ITEMS: { id: Tab; label: string; icon: typeof Layers }[] = [
  { id: 'worklist', label: 'Worklist', icon: Layers },
  { id: 'studio', label: 'Examination Studio', icon: Activity },
  { id: 'simulator', label: 'Queue Policy', icon: BarChart3 },
  { id: 'reliability', label: 'Model Reliability', icon: ShieldCheck },
];

export const Header: React.FC<HeaderProps> = ({ tab, onSelectTab }) => (
  <header className="sticky top-0 z-30 border-b border-[#1b414e] bg-[#102F39] text-white">
    <div className="mx-auto flex w-[min(92%,1280px)] flex-wrap items-center gap-4 py-3">
      <div className="flex items-center">
        <span className="font-mono text-lg font-bold tracking-[0.22em]">
          <span className="text-[#73DFCA]">∨</span> VIGIL
        </span>
      </div>

      <nav className="flex flex-wrap items-center gap-1" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectTab(item.id)}
              className={`inline-flex h-9 items-center gap-2 rounded-lg px-3.5 text-[14px] font-medium transition ${
                active
                  ? 'bg-[#1f4956] text-white ring-1 ring-[#73DFCA]/40'
                  : 'text-[#c2d4da] hover:bg-white/10 hover:text-white'
              }`}
            >
              <Icon className={`h-4 w-4 ${active ? 'text-[#73DFCA]' : ''}`} />
              {item.label}
            </button>
          );
        })}
      </nav>

      <div className="ml-auto inline-flex items-center gap-2 rounded-full border border-[#285463] bg-[#163c48] px-3 py-1 text-[12px] font-medium text-[#d5ecef]">
        <span className="h-2 w-2 rounded-full bg-[#73DFCA]" />
        Research prototype
      </div>
    </div>
  </header>
);
