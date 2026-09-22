"""Database records for reproducible synthetic research experiments."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ResearchSequence(db.Model):
    """Durable per-year counters; issued references survive record deletion."""

    __tablename__ = "research_sequences"
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class SyntheticScenario(db.Model):
    __tablename__ = "synthetic_scenarios"
    __table_args__ = (
        CheckConstraint("difficulty IN ('Basic','Intermediate','Advanced')", name="ck_scenario_difficulty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    expected_incident_type: Mapped[str] = mapped_column(String(40), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    ground_truth_version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class Experiment(db.Model):
    __tablename__ = "research_experiments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Created','Running','Completed','Completed With Warnings','Failed')",
            name="ck_research_experiment_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    experiment_reference: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    experiment_type: Mapped[str] = mapped_column(String(50), nullable=False, default="Full Pipeline")
    scenario_id: Mapped[int] = mapped_column(ForeignKey("synthetic_scenarios.id", ondelete="RESTRICT"), nullable=False, index=True)
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    run_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    dataset_size: Mapped[str] = mapped_column(String(20), nullable=False, default="Base")
    ai_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="Fake Provider")
    replay_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="Instant")
    modules_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Created", index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    application_version: Mapped[str] = mapped_column(String(20), nullable=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    manual_baseline_ms: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    scenario: Mapped[SyntheticScenario] = relationship()
    creator = relationship("User")
    runs: Mapped[list["ExperimentRun"]] = relationship(
        back_populates="experiment", cascade="all, delete-orphan", order_by="ExperimentRun.run_number"
    )


class ExperimentRun(db.Model):
    __tablename__ = "research_experiment_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Created','Running','Completed','Completed With Warnings','Failed')",
            name="ck_research_run_status",
        ),
        db.UniqueConstraint("experiment_id", "run_number", name="uq_research_experiment_run_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(18), unique=True, nullable=False, index=True)
    experiment_id: Mapped[int] = mapped_column(ForeignKey("research_experiments.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), unique=True, index=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("synthetic_scenarios.id", ondelete="RESTRICT"), nullable=False, index=True)
    run_number: Mapped[int] = mapped_column(Integer, nullable=False)
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Created", index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    parser_result: Mapped[str | None] = mapped_column(Text)
    timeline_result: Mapped[str | None] = mapped_column(Text)
    detection_result: Mapped[str | None] = mapped_column(Text)
    claim_result: Mapped[str | None] = mapped_column(Text)
    ai_result: Mapped[str | None] = mapped_column(Text)
    report_result: Mapped[str | None] = mapped_column(Text)
    performance_result: Mapped[str | None] = mapped_column(Text)
    traceability_result: Mapped[str | None] = mapped_column(Text)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_summary: Mapped[str | None] = mapped_column(Text)
    error_summary: Mapped[str | None] = mapped_column(Text)
    artifact_directory: Mapped[str | None] = mapped_column(String(255))
    ground_truth_hash: Mapped[str | None] = mapped_column(String(64))
    dataset_hash: Mapped[str | None] = mapped_column(String(64))
    result_hash: Mapped[str | None] = mapped_column(String(64))
    manifest_hash: Mapped[str | None] = mapped_column(String(64))
    replay_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Ready")
    replay_position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    replay_speed: Mapped[str] = mapped_column(String(10), nullable=False, default="Instant")
    simulated_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    experiment: Mapped[Experiment] = relationship(back_populates="runs")
    scenario: Mapped[SyntheticScenario] = relationship()
    case = relationship("Case")
    metrics: Mapped[list["MetricResult"]] = relationship(
        back_populates="experiment_run", cascade="all, delete-orphan", order_by="MetricResult.id"
    )
    errors: Mapped[list["ResearchErrorAnalysis"]] = relationship(
        back_populates="experiment_run", cascade="all, delete-orphan", order_by="ResearchErrorAnalysis.id"
    )


class MetricResult(db.Model):
    __tablename__ = "research_metric_results"
    __table_args__ = (
        db.UniqueConstraint("experiment_run_id", "metric_category", "metric_name", name="uq_research_run_metric"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    experiment_run_id: Mapped[int] = mapped_column(ForeignKey("research_experiment_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    metric_category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    metric_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    metric_value: Mapped[float | None] = mapped_column(Float)
    numerator: Mapped[float | None] = mapped_column(Float)
    denominator: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(30), nullable=False, default="ratio")
    calculation_method: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    experiment_run: Mapped[ExperimentRun] = relationship(back_populates="metrics")


class GroundTruthRecord(db.Model):
    __tablename__ = "research_ground_truth_records"
    __table_args__ = (
        db.UniqueConstraint("experiment_run_id", "truth_type", "reference_key", name="uq_research_run_truth"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("synthetic_scenarios.id", ondelete="RESTRICT"), nullable=False, index=True)
    experiment_run_id: Mapped[int] = mapped_column(ForeignKey("research_experiment_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    truth_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    reference_key: Mapped[str] = mapped_column(String(160), nullable=False)
    expected_value: Mapped[str | None] = mapped_column(Text)
    expected_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expected_category: Mapped[str | None] = mapped_column(String(40))
    expected_severity: Mapped[str | None] = mapped_column(String(20))
    expected_detection_rule: Mapped[str | None] = mapped_column(String(30), index=True)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class ResearchErrorAnalysis(db.Model):
    __tablename__ = "research_error_analysis"

    id: Mapped[int] = mapped_column(primary_key=True)
    experiment_run_id: Mapped[int] = mapped_column(ForeignKey("research_experiment_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    expected_result: Mapped[str | None] = mapped_column(Text)
    actual_result: Mapped[str | None] = mapped_column(Text)
    source_records_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    possible_cause: Mapped[str | None] = mapped_column(Text)
    researcher_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    experiment_run: Mapped[ExperimentRun] = relationship(back_populates="errors")

