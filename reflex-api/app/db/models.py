"""SQLAlchemy ORM models for Reflex (Phase 3)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('detected','correlating','diagnosing','planning',"
            "'awaiting_approval','executing','verifying','resolved','escalated','failed')",
            name="ck_incidents_status",
        ),
        CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_incidents_severity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    affected_services: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    root_cause_signature: Mapped[Optional[str]] = mapped_column(Text)
    root_cause_summary: Mapped[Optional[str]] = mapped_column(Text)
    time_to_detect_ms: Mapped[Optional[int]] = mapped_column(Integer)
    time_to_resolve_ms: Mapped[Optional[int]] = mapped_column(Integer)
    scenario_id: Mapped[Optional[str]] = mapped_column(Text)

    signals: Mapped[list["Signal"]] = relationship(back_populates="incident")
    agent_events: Mapped[list["AgentEvent"]] = relationship(back_populates="incident")
    actions: Mapped[list["Action"]] = relationship(back_populates="incident")


class Signal(Base):
    __tablename__ = "signals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    service: Mapped[str] = mapped_column(Text, nullable=False)
    metric: Mapped[str] = mapped_column(Text, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    baseline: Mapped[Optional[float]] = mapped_column(Float)
    z_score: Mapped[Optional[float]] = mapped_column(Float)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    incident_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id")
    )

    incident: Mapped[Optional[Incident]] = relationship(back_populates="signals")


class AgentEvent(Base):
    __tablename__ = "agent_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    incident_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id")
    )
    agent_name: Mapped[str] = mapped_column(Text, nullable=False)
    step_type: Mapped[str] = mapped_column(Text, nullable=False)
    input_summary: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)
    output: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    reasoning: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    evidence: Mapped[Optional[dict[str, Any] | list[Any]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    incident: Mapped[Optional[Incident]] = relationship(back_populates="agent_events")


class Action(Base):
    __tablename__ = "actions"
    __table_args__ = (
        CheckConstraint("risk_tier IN (1, 2, 3)", name="ck_actions_risk_tier"),
        CheckConstraint(
            "status IN ('proposed','rejected','approved','executing','succeeded','failed')",
            name="ck_actions_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    incident_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id")
    )
    action_type: Mapped[str] = mapped_column(Text, nullable=False)
    target_service: Mapped[str] = mapped_column(Text, nullable=False)
    params: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)
    risk_tier: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_effectiveness: Mapped[Optional[float]] = mapped_column(Float)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    is_chosen: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[Optional[str]] = mapped_column(Text)

    incident: Mapped[Optional[Incident]] = relationship(back_populates="actions")
    approvals: Mapped[list["Approval"]] = relationship(back_populates="action")


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint(
            "decision IS NULL OR decision IN ('approved','rejected','auto_approved_grace_period')",
            name="ck_approvals_decision",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    action_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("actions.id")
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    decision: Mapped[Optional[str]] = mapped_column(Text)
    decided_by: Mapped[Optional[str]] = mapped_column(Text)
    reasoning_snapshot: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)

    action: Mapped[Optional[Action]] = relationship(back_populates="approvals")


class ActionEffectiveness(Base):
    __tablename__ = "action_effectiveness"
    __table_args__ = (PrimaryKeyConstraint("root_cause_signature", "action_type"),)

    root_cause_signature: Mapped[str] = mapped_column(Text, nullable=False)
    action_type: Mapped[str] = mapped_column(Text, nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    avg_time_to_resolve_ms: Mapped[Optional[int]] = mapped_column(Integer)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
