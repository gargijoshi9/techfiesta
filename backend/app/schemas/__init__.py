from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field
from ..services.clinical_priority import PriorityLevel
from ..ml.region_policy import BodyPart


class ModelPredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    model_name: str
    model_version: str
    device: str
    status: str
    error_message: Optional[str] = None
    target_finding: str
    pneumothorax_score: Optional[float] = None
    calibrated_pneumothorax_score: Optional[float] = None
    calibration_version: Optional[str] = None
    pathology_scores: dict[str, float] = {}
    model_evidence: Optional[dict[str, Any]] = None
    calibrated: bool
    inference_latency_ms: Optional[float] = None
    heatmap_status: str
    heatmap_url: Optional[str] = None
    tta_mean_score: Optional[float] = None
    tta_std_score: Optional[float] = None
    tta_passes: Optional[int] = None
    stability_label: Optional[str] = None
    shift_status: str
    shift_distance: Optional[float] = None
    shift_reference_size: int = 0
    shift_threshold: Optional[float] = None
    reference_version: Optional[str] = None


class ExaminationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_code: str
    image_hash: str
    original_filename: str
    image_format: str
    width: int
    height: int
    contrast_std: Optional[float] = None
    quality_warnings: list[str] = []
    source_type: str
    body_part: BodyPart = "unknown"
    region_source: str = "unassigned"
    region_version: int = 0
    dataset_name: Optional[str] = None
    ground_truth_label: Optional[str] = None
    upload_timestamp: datetime
    review_status: str
    reviewed_at: Optional[datetime] = None
    bypass_count: int
    manual_priority: bool
    priority_level: PriorityLevel = "unassigned"
    priority_reason: Optional[str] = None
    priority_updated_at: Optional[datetime] = None
    emergency_acknowledged_at: Optional[datetime] = None
    priority_version: int = 0
    review_advisories: list[str] = Field(default_factory=list)
    needs_manual_review: bool
    wait_seconds: float = 0.0
    is_protected: bool = False
    protection_reason: Optional[str] = None
    is_flagged: bool = False
    eligibility_mode: str = "live_global"
    eligibility_reason: Optional[str] = None
    image_url: str = ""
    prediction: Optional[ModelPredictionOut] = None


class RegionUpdate(BaseModel):
    body_part: BodyPart
    expected_version: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)


class QueueEntryOut(BaseModel):
    position: int
    examination: ExaminationOut
    decision_reason: str
    is_next_suggested: bool


class QueueResponse(BaseModel):
    bypass_cap: int
    wait_protection_seconds: int
    flag_threshold: float
    total_pending: int
    next_suggested: Optional[QueueEntryOut] = None
    entries: list[QueueEntryOut]


class ReviewRequest(BaseModel):
    action_type: Optional[str] = "suggested_review"
    notes: Optional[str] = None


class OverrideRequest(BaseModel):
    manual_priority: Optional[bool] = None
    review_now: bool = False
    reason: Optional[str] = None


class PriorityRequest(BaseModel):
    level: PriorityLevel
    reason: str = Field(min_length=1, max_length=500)
    expected_version: int = Field(ge=0)


class AcknowledgeRequest(BaseModel):
    expected_version: int = Field(ge=0)


class ReviewResultOut(BaseModel):
    reviewed_case_code: str
    action_type: str
    decision_reason: str
    displaced_case_codes: list[str]
    prior_bypass_count: int
    wait_seconds: float
    reviewed_at: datetime


class DashboardStatsOut(BaseModel):
    total_examinations: int
    total_pending: int
    total_reviewed: int
    flagged_pending: int
    protected_pending: int
    manual_review_pending: int
    emergency_pending: int = 0
    emergency_unacknowledged: int = 0
    urgent_pending: int = 0
    priority_unassigned: int = 0
    avg_wait_seconds: float
    avg_inference_latency_ms: Optional[float] = None
    model_available: bool
    model_name: str
    device: str
    distribution_warning_count: int


class PolicyComparisonRow(BaseModel):
    case_code: str
    arrival_rank: int
    fifo_rank: int
    flags_first_rank: int
    vigil_rank: int
    positions_gained: int = 0
    vigil_bypasses: int
    pneumothorax_score: Optional[float] = None
    calibrated_score: Optional[float] = None
    is_flagged: bool
    is_protected: bool
    protection_reason: Optional[str] = None
    blocked_reason: Optional[str] = None
    manual_review_required: bool = False
    clinical_priority: str = "unassigned"
    ground_truth_positive: Optional[bool] = None


class PolicySummaryOut(BaseModel):
    policy_name: str
    order: list[str]
    max_bypasses: int
    protected_count: int
    max_displacement: int
    flagged_mean_rank: Optional[float] = None
    positive_mean_rank: Optional[float] = None


class QueueComparisonOut(BaseModel):
    total_cases: int
    bypass_cap: int
    flag_threshold: float
    has_ground_truth: bool
    policies: list[PolicySummaryOut]
    rows: list[PolicyComparisonRow]


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    examination_id: Optional[int] = None
    case_code: Optional[str] = None
    details: dict[str, Any] = {}
    created_at: datetime


class ModelStatusOut(BaseModel):
    loaded: bool
    model_name: str
    checkpoint: str
    device: str
    available_devices: dict[str, bool]
    secondary_models: list[dict[str, Any]] = []
    regional_models: list[dict[str, str]] = []
    pathologies: list[str]
    load_error: Optional[str] = None
    reference_version: str = "v2"
    reference_size: int = 0
    reference_threshold: Optional[float] = None
    flag_threshold: float
    bypass_cap: int


class HealthOut(BaseModel):
    status: str
    database: str
    database_dialect: str
    storage_backend: str
    shared_images: bool
    model_loaded: bool
    device: str

