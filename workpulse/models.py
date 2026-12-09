from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, Integer, String, Table, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase): pass

employee_projects = Table("employee_projects", Base.metadata,
    Column("employee_id", Integer, ForeignKey("employees.id"), primary_key=True),
    Column("project_id", Integer, ForeignKey("projects.id"), primary_key=True))

class Employee(Base):
    __tablename__="employees"
    id: Mapped[int]=mapped_column(primary_key=True); name: Mapped[str]=mapped_column(String(120), index=True)
    email: Mapped[str]=mapped_column(String(200), unique=True); role: Mapped[str]=mapped_column(String(100), default="Employee")
    created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
    projects: Mapped[list[Project]]=relationship(secondary=employee_projects, back_populates="employees")

class Project(Base):
    __tablename__="projects"
    id: Mapped[int]=mapped_column(primary_key=True); name: Mapped[str]=mapped_column(String(160), unique=True)
    description: Mapped[str]=mapped_column(Text, default=""); status: Mapped[str]=mapped_column(String(40), default="ACTIVE")
    created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
    employees: Mapped[list[Employee]]=relationship(secondary=employee_projects, back_populates="projects")

class ConnectedSource(Base):
    __tablename__="connected_sources"; id: Mapped[int]=mapped_column(primary_key=True)
    employee_id: Mapped[Optional[int]]=mapped_column(ForeignKey("employees.id"), nullable=True); source_type: Mapped[str]=mapped_column(String(30))
    connection_status: Mapped[str]=mapped_column(String(30), default="NOT_CONNECTED"); last_sync_at: Mapped[Optional[datetime]]=mapped_column(DateTime, nullable=True)
    __table_args__=(UniqueConstraint("employee_id","source_type",name="uq_source_owner_type"),)

class RawActivity(Base):
    __tablename__="raw_activities"; id: Mapped[int]=mapped_column(primary_key=True)
    employee_id: Mapped[Optional[int]]=mapped_column(ForeignKey("employees.id"), nullable=True, index=True); source_type: Mapped[str]=mapped_column(String(30), index=True)
    source_id: Mapped[str]=mapped_column(String(255)); source_url: Mapped[str]=mapped_column(Text, default="")
    content_reference: Mapped[str]=mapped_column(Text); timestamp: Mapped[datetime]=mapped_column(DateTime, index=True)
    __table_args__=(UniqueConstraint("source_type","source_id",name="uq_raw_source"),)

class NormalizedActivity(Base):
    __tablename__="normalized_activities"; id: Mapped[int]=mapped_column(primary_key=True)
    employee_id: Mapped[Optional[int]]=mapped_column(ForeignKey("employees.id"), index=True); project_id: Mapped[Optional[int]]=mapped_column(ForeignKey("projects.id"), index=True)
    activity_type: Mapped[str]=mapped_column(String(40)); description: Mapped[str]=mapped_column(Text); timestamp: Mapped[datetime]=mapped_column(DateTime,index=True); confidence: Mapped[float]=mapped_column(Float,default=0.5)
    raw_id: Mapped[Optional[int]]=mapped_column(ForeignKey("raw_activities.id"), unique=True)
    employee: Mapped[Optional[Employee]]=relationship(); project: Mapped[Optional[Project]]=relationship()

class Task(Base):
    __tablename__="tasks"; id: Mapped[int]=mapped_column(primary_key=True)
    employee_id: Mapped[Optional[int]]=mapped_column(ForeignKey("employees.id"),index=True); project_id: Mapped[Optional[int]]=mapped_column(ForeignKey("projects.id"),index=True)
    title: Mapped[str]=mapped_column(String(240)); description: Mapped[str]=mapped_column(Text,default=""); status: Mapped[str]=mapped_column(String(30),default="UNKNOWN",index=True)
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow); updated_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow,onupdate=datetime.utcnow)
    employee: Mapped[Optional[Employee]]=relationship(); project: Mapped[Optional[Project]]=relationship()
    __table_args__=(Index("ix_task_owner_project", "employee_id","project_id"),)

class Evidence(Base):
    __tablename__="evidence"; id: Mapped[int]=mapped_column(primary_key=True)
    task_id: Mapped[int]=mapped_column(ForeignKey("tasks.id"),index=True); activity_id: Mapped[Optional[int]]=mapped_column(ForeignKey("normalized_activities.id"),nullable=True)
    evidence_type: Mapped[str]=mapped_column(String(30)); source_url: Mapped[str]=mapped_column(Text,default=""); verification_status: Mapped[str]=mapped_column(String(30)); explanation: Mapped[str]=mapped_column(Text)
    task: Mapped[Task]=relationship(); activity: Mapped[Optional[NormalizedActivity]]=relationship()

class Blocker(Base):
    __tablename__="blockers"; id: Mapped[int]=mapped_column(primary_key=True); task_id: Mapped[int]=mapped_column(ForeignKey("tasks.id"),index=True)
    description: Mapped[str]=mapped_column(Text); blocker_status: Mapped[str]=mapped_column(String(30),default="CONFIRMED"); detected_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    task: Mapped[Task]=relationship()

class Report(Base):
    __tablename__="reports"; id: Mapped[int]=mapped_column(primary_key=True); report_type: Mapped[str]=mapped_column(String(50))
    employee_id: Mapped[Optional[int]]=mapped_column(ForeignKey("employees.id"),nullable=True); project_id: Mapped[Optional[int]]=mapped_column(ForeignKey("projects.id"),nullable=True)
    report_content: Mapped[str]=mapped_column(Text); generated_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)

class AgentRun(Base):
    """Persisted manager-agent audit record. No source data is sent outside localhost."""
    __tablename__="agent_runs"; id: Mapped[int]=mapped_column(primary_key=True)
    objective: Mapped[str]=mapped_column(Text); status: Mapped[str]=mapped_column(String(30),default="COMPLETED",index=True)
    decision: Mapped[str]=mapped_column(String(40),default="UNAVAILABLE",index=True); plan_json: Mapped[str]=mapped_column(Text,default="[]")
    tool_trace_json: Mapped[str]=mapped_column(Text,default="[]"); result_json: Mapped[str]=mapped_column(Text,default="{}")
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow,index=True)

class ActionDraft(Base):
    """A human-approved draft only; approval never dispatches an external message."""
    __tablename__="action_drafts"; id: Mapped[int]=mapped_column(primary_key=True)
    agent_run_id: Mapped[int]=mapped_column(ForeignKey("agent_runs.id"),index=True); employee_id: Mapped[Optional[int]]=mapped_column(ForeignKey("employees.id"),nullable=True)
    channel: Mapped[str]=mapped_column(String(30),default="SLACK_OR_EMAIL"); content: Mapped[str]=mapped_column(Text)
    status: Mapped[str]=mapped_column(String(30),default="PENDING_APPROVAL",index=True); created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    approved_at: Mapped[Optional[datetime]]=mapped_column(DateTime,nullable=True)
    employee: Mapped[Optional[Employee]]=relationship()
