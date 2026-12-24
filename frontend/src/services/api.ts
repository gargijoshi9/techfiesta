import type {
  AuditEvent,
  BodyPart,
  DashboardStats,
  Examination,
  ModelMetrics,
  ModelStatus,
  QueueComparison,
  QueueResponse,
  QueueSimulation,
  PriorityLevel,
  ReviewHistoryItem,
} from '../types/vigil';

let currentWorklistMode: 'live' | 'research' = 'live';

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set('X-Vigil-Mode', currentWorklistMode);
  const res = await fetch(url, { ...init, headers });
  if (!res.ok) {
    let msg = `HTTP ${res.status} ${res.statusText}`;
    try {
      const data = await res.json();
      if (data?.detail) msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  setWorklistMode: (mode: 'live' | 'research') => { currentWorklistMode = mode; },
  getWorklistMode: () => currentWorklistMode,
  getStats: () => request<DashboardStats>('/api/dashboard/stats'),
  getQueue: () => request<QueueResponse>('/api/queue'),
  getCases: (status?: string, search?: string) => {
    const params = new URLSearchParams();
    if (status && status !== 'all') params.set('status', status);
    if (search && search.trim()) params.set('search', search.trim());
    const qs = params.toString();
    return request<Examination[]>(`/api/cases${qs ? '?' + qs : ''}`);
  },
  uploadCase: (file: File, bodyPart: BodyPart) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('body_part', bodyPart);
    return request<Examination>('/api/cases/upload', { method: 'POST', body: fd });
  },
  uploadBatch: (files: FileList | File[], bodyPart: BodyPart) => {
    const fd = new FormData();
    fd.append('body_part', bodyPart);
    Array.from(files).forEach((f) => fd.append('files', f));
    return request<{ uploaded: number; results: unknown[]; errors: unknown[] }>('/api/cases/upload-batch', {
      method: 'POST',
      body: fd,
    });
  },
  suggestAnatomy: (id: number) => request<{status: string; message: string | null; scores: Record<string, number>}>(`/api/cases/${id}/anatomy-suggestion`),
  updateRegion: (id: number, body_part: BodyPart, expected_version: number, reason: string) => request<Examination>(`/api/cases/${id}/region`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({body_part, expected_version, reason})}),
  importSamples: () =>
    request<{ imported: number; skipped_duplicates: number; errors: unknown[] }>('/api/cases/import-samples', {
      method: 'POST',
    }),
  importDemonstration: () =>
    request<{ imported: number; skipped_duplicates: number; errors: unknown[] }>('/api/cases/import-demonstration', {
      method: 'POST',
    }),
  resetResearchSession: () =>
    request<{ reset: boolean; deleted_count: number }>('/api/cases/reset-research', {
      method: 'POST',
    }),
  reviewCase: (id: number, actionType: 'suggested_review' | 'manual_override' = 'suggested_review') =>
    request(`/api/cases/${id}/review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action_type: actionType }),
    }),
  overrideCase: (id: number, payload: { manual_priority?: boolean; review_now?: boolean; reason?: string }) =>
    request(`/api/cases/${id}/override`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  setPriority: (id: number, level: PriorityLevel, reason: string, expected_version: number) =>
    request<Examination>(`/api/cases/${id}/priority`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ level, reason, expected_version }),
    }),
  acknowledgePriority: (id: number, expected_version: number) =>
    request<Examination>(`/api/cases/${id}/priority/acknowledge`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ expected_version }),
    }),
  priorityHistory: (id: number) => request<AuditEvent[]>(`/api/cases/${id}/priority/history`),
  deleteCase: (id: number) => request<{ deleted: string }>(`/api/cases/${id}`, { method: 'DELETE' }),
  clearAllCases: () => request<{ deleted_count: number }>('/api/cases', { method: 'DELETE' }),
  getQueueComparison: (cap: number) => request<QueueComparison>(`/api/queue/compare?cap=${cap}`),
  getDatasetReplay: (split: 'demonstration' | 'evaluation', cap: number, mode: 'live_global' | 'research_calibrated_pneumo') =>
    request<QueueComparison>(`/api/queue/replay?split=${split}&cap=${cap}&mode=${mode}`),
  simulateQueue: (params: Record<string, number>) => request<QueueSimulation>(
    "/api/queue/simulate?" + new URLSearchParams(Object.entries(params).map(([k,v]) => [k,String(v)]))),
  getModelStatus: () => request<ModelStatus>('/api/model/status'),
  getModelMetrics: () => request<ModelMetrics>('/api/model/metrics'),
  getAudit: (limit = 40) => request<AuditEvent[]>(`/api/audit?limit=${limit}`),
  getReviews: (limit = 30) => request<ReviewHistoryItem[]>(`/api/reviews?limit=${limit}`),
};
