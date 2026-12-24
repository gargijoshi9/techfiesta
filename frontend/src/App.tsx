import { useCallback, useEffect, useRef, useState } from 'react';
import { Header, type Tab } from './components/layout/Header';
import { api } from './services/api';
import { WorklistPage } from './pages/WorklistPage';
import { StudioPage } from './pages/StudioPage';
import { SimulatorPage } from './pages/SimulatorPage';
import { ReliabilityPage } from './pages/ReliabilityPage';
import type {
  AuditEvent,
  BodyPart,
  DashboardStats,
  Examination,
  ModelMetrics,
  ModelStatus,
  PriorityLevel,
  QueueComparison,
  QueueResponse,
  ReviewHistoryItem,
} from './types/vigil';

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

  // Preserved Worklist state across tab switches
  const [worklistMode, setWorklistModeState] = useState<'live' | 'research'>('live');
  const [worklistFilter, setWorklistFilter] = useState<'all' | 'pending' | 'reviewed'>('all');
  const [worklistSearch, setWorklistSearch] = useState('');
  const [worklistPage, setWorklistPage] = useState(1);
  const worklistScrollRef = useRef(0);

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
        api.getAudit(100),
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

  useEffect(() => {
    if (tab !== 'worklist' || busyAction || loading) return;
    const timer = window.setTimeout(() => { void loadAll(); }, 15000);
    return () => window.clearTimeout(timer);
  }, [tab, busyAction, loading, loadAll]);

  const switchTab = (nextTab: Tab) => {
    if (tab === 'worklist' && nextTab !== 'worklist') {
      worklistScrollRef.current = window.scrollY;
    }
    setTab(nextTab);
    if (nextTab === 'worklist') {
      requestAnimationFrame(() => window.scrollTo(0, worklistScrollRef.current));
    } else {
      window.scrollTo(0, 0);
    }
  };

  const handleUploadSingle = async (file: File, bodyPart: BodyPart) => {
    setBusyAction('upload');
    setError(null);
    try {
      const created = await api.uploadCase(file, bodyPart);
      setSelectedId(created.id);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleUploadBatch = async (files: FileList, bodyPart: BodyPart) => {
    setBusyAction('batch');
    setError(null);
    try {
      const res = await api.uploadBatch(files, bodyPart);
      await loadAll();
      if (res.errors.length > 0) {
        setError(`Batch uploaded ${res.uploaded} file(s) with ${res.errors.length} error(s).`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Batch upload failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRegionUpdate = async (id: number, part: BodyPart, version: number, reason: string) => {
    setBusyAction('region'); setError(null);
    try { await api.updateRegion(id, part, version, reason); await loadAll(); }
    catch (err) { setError(err instanceof Error ? err.message : 'Region update failed.'); }
    finally { setBusyAction(null); }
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

  const handleImportDemonstration = async () => {
    setBusyAction('import_demo');
    setError(null);
    try {
      await api.importDemonstration();
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Demonstration import failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleWorklistModeChange = async (mode: 'live' | 'research') => {
    api.setWorklistMode(mode);
    setWorklistModeState(mode);
    setSelectedId(null);
    setWorklistPage(1);
    await loadAll();
  };

  const handleResetResearch = async () => {
    if (!window.confirm('Reset the isolated Research Worklist session? Shared Neon records will not be affected.')) return;
    setBusyAction('reset_research');
    setError(null);
    try {
      await api.resetResearchSession();
      setSelectedId(null);
      setWorklistPage(1);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Research session reset failed.');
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
      await loadAll();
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

  const handlePriority = async (exam: Examination, level: PriorityLevel, reason: string) => {
    setBusyAction('priority');
    setError(null);
    try {
      await api.setPriority(exam.id, level, reason, exam.priority_version);
      await loadAll();
    } catch (err) {
      await loadAll();
      setError(err instanceof Error ? err.message : 'Priority update failed.');
      throw err;
    } finally {
      setBusyAction(null);
    }
  };

  const handleAcknowledge = async (exam: Examination) => {
    setBusyAction('priority');
    setError(null);
    try {
      await api.acknowledgePriority(exam.id, exam.priority_version);
      await loadAll();
    } catch (err) {
      await loadAll();
      setError(err instanceof Error ? err.message : 'Acknowledgement failed.');
      throw err;
    } finally {
      setBusyAction(null);
    }
  };

  const handleDeleteCase = async (id: number) => {
    if (!window.confirm('Remove this examination from the configured database?')) return;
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
    if (!window.confirm('Remove all uploaded and imported research examinations from the configured database? This may affect teammates using the same database.')) return;
    setBusyAction('clear');
    setError(null);
    try {
      await api.clearAllCases();
      setSelectedId(null);
      setWorklistPage(1);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Clear failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleChangeCap = (newCap: number) => {
    setSimCap(newCap);
  };

  return (
    <div className="clinic-shell">
      <Header tab={tab} onSelectTab={switchTab} />

      <main className="clinic-main">
        {tab === 'worklist' && (
          <WorklistPage
            stats={stats}
            queue={queue}
            cases={cases}
            reviews={reviews}
            selectedId={selectedId}
            worklistMode={worklistMode}
            filterStatus={worklistFilter}
            search={worklistSearch}
            currentPage={worklistPage}
            loading={loading}
            busyAction={busyAction}
            error={error}
            onWorklistModeChange={handleWorklistModeChange}
            onFilterChange={(v) => {
              setWorklistFilter(v);
              setWorklistPage(1);
            }}
            onSearchChange={(v) => {
              setWorklistSearch(v);
              setWorklistPage(1);
            }}
            onPageChange={setWorklistPage}
            onSelect={(id) => setSelectedId(id)}
            onOpenStudio={(id) => {
              setSelectedId(id);
              switchTab('studio');
            }}
            onUploadSingle={handleUploadSingle}
            onUploadBatch={handleUploadBatch}
            onImportSamples={handleImportSamples}
            onImportDemonstration={handleImportDemonstration}
            onResetResearch={handleResetResearch}
            onReviewSuggested={handleReviewSuggested}
            onOverrideReview={handleOverrideReview}
            onSetPriority={handlePriority}
            onAcknowledge={handleAcknowledge}
            onRefresh={loadAll}
            onClearAll={handleClearAll}
          />
        )}
        {tab !== 'worklist' && error && <p role="alert" className="mb-4 rounded-lg border border-[#f0bfab] bg-white p-3 text-[#963d16]">{error}</p>}
        {tab === 'studio' && (
          <StudioPage
            onUpdateRegion={handleRegionUpdate}
            cases={cases}
            selectedId={selectedId}
            busyAction={busyAction}
            onSelect={(id) => setSelectedId(id)}
            onBackToWorklist={() => switchTab('worklist')}
            onReview={(id) => {
              if (queue?.next_suggested?.examination.id === id) {
                void handleReviewSuggested(id);
              } else if (window.confirm('Review outside the suggested order as a clinician override?')) {
                void handleOverrideReview(id);
              }
            }}
            onDelete={handleDeleteCase}
            onSetPriority={handlePriority}
            onAcknowledge={handleAcknowledge}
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

        <footer className="clinic-footer">
          VIGIL · Research use only. All examinations require clinician review. Not a diagnostic or emergency alert system.
        </footer>
      </main>
    </div>
  );
}

export default App;
