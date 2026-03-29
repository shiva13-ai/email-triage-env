"""
Typed Pydantic models for the Email Triage OpenEnv environment.
"""
from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


# ── Observation ────────────────────────────────────────────────────────────────

class EmailItem(BaseModel):
    email_id: str
    subject: str
    sender: str
    sender_domain: str
    body: str
    timestamp: str
    thread_length: int = Field(ge=1)
    has_attachments: bool
    cc_count: int = Field(ge=0)
    word_count: int = Field(ge=0)


class EmailObservation(BaseModel):
    task_id: str
    step_number: int
    total_steps: int
    emails: List[EmailItem]
    emails_triaged: int
    emails_remaining: int
    cumulative_reward: float
    done: bool
    info: dict = Field(default_factory=dict)


# ── Action ─────────────────────────────────────────────────────────────────────

PriorityLevel = Literal["urgent", "high", "normal", "low"]
DepartmentName = Literal[
    "support", "sales", "billing", "engineering", "hr", "legal", "spam", "executive"
]
TriageAction = Literal["reply", "forward", "escalate", "archive", "delete", "flag"]


class SingleEmailTriage(BaseModel):
    email_id: str
    priority: PriorityLevel
    department: DepartmentName
    action: TriageAction
    reply_draft: Optional[str] = None  # Required for urgent emails in hard task


class EmailAction(BaseModel):
    task_id: str
    triages: List[SingleEmailTriage]


# ── Reward ─────────────────────────────────────────────────────────────────────

class RewardBreakdown(BaseModel):
    priority_score: float = Field(ge=0.0, le=1.0)
    routing_score: float = Field(ge=0.0, le=1.0)
    action_score: float = Field(ge=0.0, le=1.0)
    reply_quality_score: float = Field(ge=0.0, le=1.0)
    penalty: float = Field(le=0.0)


class EmailReward(BaseModel):
    total: float = Field(ge=0.0, le=1.0)
    breakdown: RewardBreakdown
    message: str


# ── Step Response ──────────────────────────────────────────────────────────────

class StepResponse(BaseModel):
    observation: EmailObservation
    reward: float
    done: bool
    info: dict = Field(default_factory=dict)


# ── State ──────────────────────────────────────────────────────────────────────

class EnvState(BaseModel):
    task_id: str
    step_number: int
    total_steps: int
    emails_triaged: int
    cumulative_reward: float
    done: bool
    history: List[dict] = Field(default_factory=list)
