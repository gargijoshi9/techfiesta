import React from 'react';
import { Activity, BarChart3, Layers, ShieldCheck } from 'lucide-react';
import type { ModelStatus } from '../../types/vigil';

export type Tab = 'worklist' | 'studio' | 'simulator' | 'reliability';

interface HeaderProps {
  tab: Tab;
  modelStatus: ModelStatus | null;
  onSelectTab: (tab: Tab) => void;
}

const NAV_ITEMS: { id: Tab; label: string; icon: typeof Layers }[] = [
  { id: 'worklist', label: 'Worklist', icon: Layers },
  { id: 'studio', label: 'Examination Studio', icon: Activity },
  { id: 'simulator', label: 'Queue Policy', icon: BarChart3 },
  { id: 'reliability', label: 'Model Reliability', icon: ShieldCheck },
];

export const Header: React.FC<HeaderProps> = ({ tab, modelStatus, onSelectTab }) => (
  <header className="border-b border-[#1a3d49] bg-[#102C36] text-white">
    <div className="mx-auto flex w-[min(92%,1280px)] flex-wrap items-center gap-4 py-3.5">
      <div className="flex items-center gap-2.5">
        <span className="font-mono text-lg font-bold tracking-[0.22em]">
          <span className="text-[#60e2cc]">∨</span> VIGIL
        </span>
        <span className="border-l border-[#2b4e5a] pl-2.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8bb0b8]">
          HC-05 · Chest Triage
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
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                active ? 'bg-[#274853] font-semibold text-white' : 'text-[#b6cbcf] hover:bg-white/10 hover:text-white'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
            </button>
          );
        })}
      </nav>

      <div className="ml-auto inline-flex items-center gap-2 rounded-full border border-[#274f5c] bg-[#173945] px-3 py-1 font-mono text-[10px] font-bold uppercase tracking-wider text-[#87edda]">
        <span
          className={`h-2 w-2 rounded-full ${
            modelStatus?.loaded ? 'bg-[#60e2cc]' : 'bg-[#FFCD90]'
          }`}
        />
        {modelStatus?.loaded
          ? `Research prototype · ${modelStatus.device.toUpperCase()}`
          : 'Research prototype · Check backend'}
      </div>
    </div>
  </header>
);
