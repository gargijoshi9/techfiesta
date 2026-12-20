import { useCallback, useEffect, useState } from 'react';
import { Activity, BarChart3, Layers, ShieldCheck } from 'lucide-react';
import { api } from './services/api';
import { WorklistPage } from './pages/WorklistPage';
import { StudioPage } from './pages/StudioPage';
import { SimulatorPage } from './pages/SimulatorPage';
import { ReliabilityPage } from './pages/ReliabilityPage';
import type {
  AuditEvent,
  DashboardStats,
  Examination,
  ModelMetrics,
  ModelStatus,
  QueueComparison,
  QueueResponse,
  ReviewHistoryItem,
} from './types/vigil';

type Tab = 'worklist' | 'studio' | 'simulator' | 'reliability';

export function App() {
  const [tab, setTab] = useState<Tab>('worklist');
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [queue, setQueue] = useState<QueueResponse | null>(null);
  const [cases, setCases] = useState<Examination[]>([]);
  const [reviews, setReviews] = useState<ReviewHistoryItem[]>([]);
  const [comparison, setComparison] = useState<QueueComparison | null>(null);
  const [simCap, setSimCap] = useState<number>(2);
  const [modelStatus, setModelStatus] = useState<ModelStatus | null>(null);
  const [modelMetrics, setModelMetrics] = useState<ModelMetrics | null>(null);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [st, qRes, cRes, revRes, cmpRes, mStat, mMet, audRes] = await Promise.all([
        api.getStats(),
        api.getQueue(),
        api.getCases(),
        api.getReviews(),
        api.getQueueComparison(simCap),
        api.getModelStatus(),
        api.getModelMetrics(),
        api.getAudit(),
      ]);
      setStats(st);
      setQueue(qRes);
      setCases(cRes);
      setReviews(revRes);
      setComparison(cmpRes);
      setModelStatus(mStat);
      setModelMetrics(mMet);
      setAudit(audRes);
      setSelectedId((prev) => {
        if (prev && cRes.some((c) => c.id === prev)) return prev;
        return qRes.next_suggested?.examination.id ?? cRes[0]?.id ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to connect to VIGIL backend API.');
    } finally {
      setLoading(false);
    }
  }, [simCap]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleUploadSingle = async (file: File) => {
    setBusyAction('upload');
    setError(null);
    try {
      const created = await api.uploadCase(file);
      setSelectedId(created.id);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleUploadBatch = async (files: FileList) => {
    setBusyAction('batch');
    setError(null);
    try {
      const res = await api.uploadBatch(files);
      if (res.errors.length > 0) {
        setError(`Batch uploaded ${res.uploaded} file(s) with ${res.errors.length} error(s).`);
      }
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Batch upload failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleImportSamples = async () => {
    setBusyAction('import');
    setError(null);
    try {
      await api.importSamples();
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sample import failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleReviewSuggested = async (id: number) => {
    setBusyAction('review');
    setError(null);
    try {
      await api.reviewCase(id, 'suggested_review');
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Review failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleOverrideReview = async (id: number) => {
    setBusyAction('override');
    setError(null);
    try {
      await api.overrideCase(id, { review_now: true, reason: 'Clinician manual override' });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Override failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleTogglePriority = async (id: number, current: boolean) => {
    setBusyAction('priority');
    setError(null);
    try {
      await api.overrideCase(id, { manual_priority: !current });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Priority update failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleDeleteCase = async (id: number) => {
    setBusyAction('delete');
    setError(null);
    try {
      await api.deleteCase(id);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleClearAll = async () => {
    if (!window.confirm('Remove all uploaded/imported research examinations from the local database?')) return;
    setBusyAction('clear');
    setError(null);
    try {
      await api.clearAllCases();
      setSelectedId(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Clear failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleChangeCap = async (newCap: number) => {
    setSimCap(newCap);
    try {
      const cmp = await api.getQueueComparison(newCap);
      setComparison(cmp);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update comparison.');
    }
  };

  const navItems: { id: Tab; label: string; icon: typeof Layers }[] = [
    { id: 'worklist', label: 'Worklist', icon: Layers },
    { id: 'studio', label: 'Examination Studio', icon: Activity },
    { id: 'simulator', label: 'Queue Policy', icon: BarChart3 },
    { id: 'reliability', label: 'Model Reliability', icon: ShieldCheck },
  ];

  return (
    <div className="min-h-screen bg-[#F1F4F6] text-[#152E39]">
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
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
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

      <main className="mx-auto w-[min(92%,1280px)] py-6">
        {tab === 'worklist' && (
          <WorklistPage
            stats={stats}
            queue={queue}
            cases={cases}
            reviews={reviews}
            selectedId={selectedId}
            loading={loading}
            busyAction={busyAction}
            error={error}
            onSelect={(id) => setSelectedId(id)}
            onOpenStudio={(id) => {
              setSelectedId(id);
              setTab('studio');
            }}
            onUploadSingle={handleUploadSingle}
            onUploadBatch={handleUploadBatch}
            onImportSamples={handleImportSamples}
            onReviewSuggested={handleReviewSuggested}
            onOverrideReview={handleOverrideReview}
            onTogglePriority={handleTogglePriority}
            onRefresh={loadAll}
            onClearAll={handleClearAll}
          />
        )}
        {tab === 'studio' && (
          <StudioPage
            cases={cases}
            selectedId={selectedId}
            busyAction={busyAction}
            onSelect={(id) => setSelectedId(id)}
            onReview={handleReviewSuggested}
            onDelete={handleDeleteCase}
          />
        )}
        {tab === 'simulator' && (
          <SimulatorPage
            comparison={comparison}
            cap={simCap}
            loading={loading}
            onChangeCap={handleChangeCap}
          />
        )}
        {tab === 'reliability' && (
          <ReliabilityPage status={modelStatus} metrics={modelMetrics} audit={audit} />
        )}

        <footer className="mt-8 flex flex-wrap justify-between gap-2 border-t border-[#ccdadd] pt-4 text-xs text-[#506776]">
          <span>VIGIL · PICT TechFiesta 2027 HC-05 · Research &amp; triage decision-support prototype</span>
          <span>Not for autonomous diagnosis or clinical deployment. Every radiograph requires radiologist review.</span>
        </footer>
      </main>
    </div>
  );
}

export default App;
