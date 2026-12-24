export interface ModelPrediction {
  model_name: string;
  model_version: string;
  device: string;
  status: 'available' | 'unavailable' | 'error';
  error_message: string | null;
  target_finding: string;
  pneumothorax_score: number | null;
  calibrated_pneumothorax_score?: number | null;
  calibration_version?: string | null;
  pathology_scores: Record<string, number>;
  model_evidence?: {
    models: { name: string; checkpoint: string; device: string; status: string; scores: Record<string, number>; error?: string | null }[];
    findings: Record<string, { scores: Record<string, number>; spread: number | null; status: 'agreement' | 'disagreement' | 'insufficient_models' }>;
    review_reasons: string[];
    comparison_threshold: number;
    spread_threshold: number;
    score_semantics: string;
  } | null;
  calibrated: boolean;
  inference_latency_ms: number | null;
  heatmap_status: 'available' | 'unavailable' | 'error';
  heatmap_url: string | null;
  tta_mean_score: number | null;
  tta_std_score: number | null;
  tta_passes: number | null;
  stability_label: string | null;
  shift_status: string;
  shift_distance: number | null;
  shift_reference_size: number;
  reference_version?: string | null;
  shift_threshold: number | null;
}

export type PriorityLevel = "unassigned" | "routine" | "urgent" | "emergency";

export interface Examination {
  id: number;
  case_code: string;
  image_hash: string;
  original_filename: string;
  image_format: string;
  width: number;
  height: number;
  contrast_std: number | null;
  quality_warnings: string[];
  source_type: string;
  body_part: BodyPart;
  region_source: string;
  region_version: number;
  dataset_name: string | null;
  ground_truth_label: string | null;
  upload_timestamp: string;
  review_status: 'pending' | 'reviewed';
  reviewed_at: string | null;
  bypass_count: number;
  manual_priority: boolean;
  priority_level: PriorityLevel;
  priority_reason: string | null;
  priority_updated_at: string | null;
  emergency_acknowledged_at: string | null;
  priority_version: number;
  review_advisories: string[];
  needs_manual_review: boolean;
  wait_seconds: number;
  is_protected: boolean;
  protection_reason?: 'bypass' | 'waiting_time' | null;
  is_flagged: boolean;
  eligibility_mode?: string;
  eligibility_reason?: string | null;
  image_url: string;
  prediction: ModelPrediction | null;
}

export interface QueueEntry {
  position: number;
  examination: Examination;
  decision_reason: string;
  is_next_suggested: boolean;
}

export interface QueueResponse {
  bypass_cap: number;
  wait_protection_seconds: number;
  flag_threshold: number;
  total_pending: number;
  next_suggested: QueueEntry | null;
  entries: QueueEntry[];
}

export interface DashboardStats {
  total_examinations: number;
  total_pending: number;
  total_reviewed: number;
  flagged_pending: number;
  protected_pending: number;
  manual_review_pending: number;
  emergency_pending: number;
  emergency_unacknowledged: number;
  urgent_pending: number;
  priority_unassigned: number;
  avg_wait_seconds: number;
  avg_inference_latency_ms: number | null;
  model_available: boolean;
  model_name: string;
  device: string;
  distribution_warning_count: number;
}

export interface PolicySummary {
  policy_name: string;
  order: string[];
  max_bypasses: number;
  protected_count: number;
  max_displacement: number;
  flagged_mean_rank: number | null;
  positive_mean_rank?: number | null;
}

export interface PolicyComparisonRow {
  case_code: string;
  arrival_rank: number;
  fifo_rank: number;
  flags_first_rank: number;
  vigil_rank: number;
  positions_gained?: number;
  vigil_bypasses: number;
  pneumothorax_score: number | null;
  calibrated_score?: number | null;
  is_flagged: boolean;
  is_protected: boolean;
  protection_reason?: string | null;
  blocked_reason?: string | null;
  manual_review_required?: boolean;
  clinical_priority?: string;
  ground_truth_positive?: boolean | null;
}

export interface QueueComparison {
  dataset_name?: string;
  split?: string;
  mode?: string;
  replay_type?: string;
  total_cases: number;
  bypass_cap: number;
  flag_threshold: number;
  has_ground_truth: boolean;
  eligible_count?: number;
  positive_count?: number;
  negative_count?: number;
  positive_promoted_count?: number;
  negative_promoted_count?: number;
  protection_blocked_displacements?: number;
  policies: PolicySummary[];
  rows: PolicyComparisonRow[];
}

export interface ModelStatus {
  regional_models: {region: string; status: string}[];
  loaded: boolean;
  model_name: string;
  checkpoint: string;
  device: string;
  available_devices: Record<string, boolean>;
  secondary_models?: { name: string; checkpoint: string; device: string; loaded: boolean; error: string | null }[];
  pathologies: string[];
  load_error: string | null;
  reference_version?: string;
  reference_size: number;
  reference_threshold?: number | null;
  flag_threshold: number;
  bypass_cap: number;
}

export interface ModelMetrics {
  model_name: string;
  checkpoint: string;
  device: string;
  loaded: boolean;
  processed_count: number;
  available_count: number;
  avg_inference_latency_ms: number | null;
  reference_version?: string;
  reference_size: number;
  reference_threshold?: number | null;
  distribution_warning_count: number;
  stability_counts: Record<string, number>;
  evaluation: {
    dataset_name?: string;
    evaluated_at?: string;
    model_name?: string;
    evaluated_configuration?: string;
    active_live_configuration?: string;
    sample_count: number;
    failed_inference_count?: number;
    exploratory: boolean;
    calibrated?: boolean;
    calibration_method?: string;
    threshold: number;
    sensitivity: number;
    specificity: number;
    precision?: number;
    f1: number;
    accuracy?: number;
    balanced_accuracy?: number;
    auroc: number | null;
    auprc?: number | null;
    brier_score?: number | null;
    ece?: number | null;
    confusion_matrix: { tn: number; fp: number; fn: number; tp: number };
    median_latency_ms: number | null;
    p95_latency_ms?: number | null;
    baseline_op_norm_0_50?: {
      threshold: number;
      sensitivity: number;
      specificity: number;
      precision: number;
      f1: number;
      auroc: number | null;
      auprc: number | null;
      brier_score: number | null;
      ece: number | null;
      tp: number;
      tn: number;
      fp: number;
      fn: number;
    };
    limitation_notice?: string;
    charts?: string[];
  } | null;
}

export interface AuditEvent {
  id: number;
  event_type: string;
  examination_id: number | null;
  case_code: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface ReviewHistoryItem {
  id: number;
  case_code: string;
  action_type: string;
  decision_reason: string;
  displaced_case_codes: string[];
  prior_bypass_count: number;
  wait_seconds: number;
  reviewed_at: string;
}

export interface SimulationRow {
  case_code: string; arrival_seconds: number; start_seconds: number;
  wait_seconds: number; service_seconds: number; positive: boolean;
  flagged: boolean; manual_review: boolean; emergency: boolean;
  bypasses: number; reason: string;
}
export interface SimulationPolicy {
  policy: 'fifo' | 'flags' | 'vigil'; completed: number;
  mean_wait_seconds: number | null; p95_wait_seconds: number | null;
  max_wait_seconds: number; positive_count: number; positive_mean_wait_seconds: number | null;
  missed_positive_count: number; missed_positive_mean_wait_seconds: number | null;
  missed_positive_max_wait_seconds: number | null; manual_review_count: number;
  manual_review_mean_wait_seconds: number | null; max_bypasses: number;
  protection_violations: number; first_run: SimulationRow[];
}
export interface QueueSimulation {
  source: 'synthetic'; seed: number; cases_per_run: number; repeats: number;
  arrival_mean_seconds: number; service_mean_seconds: number;
  bypass_cap: number; wait_protection_seconds: number; policies: SimulationPolicy[];
}

export const BODY_PARTS = ['unknown', 'chest', 'hand', 'wrist', 'elbow', 'shoulder', 'forearm', 'humerus', 'finger', 'knee', 'ankle', 'foot', 'hip', 'leg', 'spine'] as const;
export type BodyPart = typeof BODY_PARTS[number];
export const regionLabel = (part: BodyPart) => part === 'unknown' ? 'Unassigned' : part[0].toUpperCase() + part.slice(1);
export const confirmedChest = (exam: Examination) => exam.body_part === 'chest' && ['operator', 'sample_manifest'].includes(exam.region_source);
export const findingScore = (exam: Examination) => confirmedChest(exam) ? exam.prediction?.pneumothorax_score : exam.prediction?.pathology_scores?.Abnormality;
