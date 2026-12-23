from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text, LargeBinary, CheckConstraint
from sqlalchemy.orm import relationship

from ..db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Examination(Base):
    __tablename__ = "examinations"

    id = Column(Integer, primary_key=True, index=True)
    case_code = Column(String(32), unique=True, index=True, nullable=True)
    image_hash = Column(String(64), unique=True, index=True, nullable=False)
    image_path = Column(String(512), nullable=False)
    original_filename = Column(String(256), nullable=False)
    image_format = Column(String(16), nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    contrast_std = Column(Float, nullable=True)
    quality_warnings = Column(JSON, default=list, nullable=False)

    source_type = Column(String(32), default="upload", nullable=False)  # upload | sample
    body_part = Column(String(24), nullable=False, default="unknown", server_default="unknown")
    region_source = Column(String(32), nullable=False, default="unassigned", server_default="unassigned")
    region_version = Column(Integer, nullable=False, default=0, server_default="0")
    dataset_name = Column(String(128), nullable=True)
    ground_truth_label = Column(String(64), nullable=True)

    upload_timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    review_status = Column(String(32), default="pending", nullable=False, index=True)  # pending | reviewed
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    bypass_count = Column(Integer, default=0, nullable=False)
    manual_priority = Column(Boolean, default=False, nullable=False)
    priority_level = Column(String(16), nullable=False, default="unassigned", server_default="unassigned")
    priority_reason = Column(Text, nullable=True)
    priority_updated_at = Column(DateTime(timezone=True), nullable=True)
    emergency_acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    priority_version = Column(Integer, nullable=False, default=0, server_default="0")
    needs_manual_review = Column(Boolean, default=False, nullable=False)

    prediction = relationship("ModelPrediction", back_populates="examination", uselist=False, cascade="all, delete-orphan")
    reviews = relationship("ReviewHistory", back_populates="examination", cascade="all, delete-orphan")


class ModelPrediction(Base):
    __tablename__ = "model_predictions"

    id = Column(Integer, primary_key=True, index=True)
    examination_id = Column(Integer, ForeignKey("examinations.id", ondelete="CASCADE"), unique=True, nullable=False)

    model_name = Column(String(128), nullable=False)
    model_version = Column(String(64), nullable=False)
    device = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False)  # available | unavailable | error
    error_message = Column(Text, nullable=True)

    target_finding = Column(String(64), default="Pneumothorax", nullable=False)
    pneumothorax_score = Column(Float, nullable=True)
    pathology_scores = Column(JSON, default=dict, nullable=False)
    model_evidence = Column(JSON, nullable=True)  # old examinations lack comparison evidence
    calibrated = Column(Boolean, default=False, nullable=False)
    inference_latency_ms = Column(Float, nullable=True)

    heatmap_path = Column(String(512), nullable=True)
    heatmap_status = Column(String(32), default="unavailable", nullable=False)  # available | unavailable | error

    tta_mean_score = Column(Float, nullable=True)
    tta_std_score = Column(Float, nullable=True)
    tta_passes = Column(Integer, nullable=True)
    stability_label = Column(String(32), nullable=True)

    shift_status = Column(String(48), default="Reference data insufficient", nullable=False)
    shift_distance = Column(Float, nullable=True)
    shift_reference_size = Column(Integer, default=0, nullable=False)
    shift_threshold = Column(Float, nullable=True)
    reference_version = Column(String(16), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    examination = relationship("Examination", back_populates="prediction")


class ReviewHistory(Base):
    __tablename__ = "review_history"

    id = Column(Integer, primary_key=True, index=True)
    examination_id = Column(Integer, ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False)
    action_type = Column(String(32), nullable=False)  # suggested_review | manual_override
    decision_reason = Column(Text, nullable=False)
    displaced_case_codes = Column(JSON, default=list, nullable=False)
    prior_bypass_count = Column(Integer, default=0, nullable=False)
    wait_seconds = Column(Float, nullable=False)
    reviewed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    examination = relationship("Examination", back_populates="reviews")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(64), nullable=False, index=True)
    examination_id = Column(Integer, nullable=True)
    case_code = Column(String(32), nullable=True)
    details = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class ModelMetadata(Base):
    __tablename__ = "model_metadata"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(128), nullable=False)
    checkpoint = Column(String(128), nullable=False)
    device = Column(String(32), nullable=False)
    loaded = Column(Boolean, default=False, nullable=False)
    load_error = Column(Text, nullable=True)
    pathologies = Column(JSON, default=list, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)



class StoredMedia(Base):
    """Binary research media, not loaded by normal examination queries."""
    __tablename__ = "stored_media"
    __table_args__ = (
        CheckConstraint("kind IN ('image', 'heatmap')", name="ck_stored_media_kind"),
        CheckConstraint("byte_count > 0", name="ck_stored_media_size"),
    )

    id = Column(String(32), primary_key=True)
    examination_id = Column(Integer, ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(16), nullable=False)
    content_type = Column(String(32), nullable=False)
    sha256 = Column(String(64), nullable=False)
    byte_count = Column(Integer, nullable=False)
    data = Column(LargeBinary, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
