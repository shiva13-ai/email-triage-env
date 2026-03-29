"""
Task definitions and graders for the Email Triage environment.

Tasks:
  task_easy   — Priority classification only (5 emails)
  task_medium — Priority + department routing (8 emails)
  task_hard   — Full triage: priority + routing + action + reply drafts (10 emails)

All graders are deterministic and produce scores in [0.0, 1.0].
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from server.models import EmailAction, RewardBreakdown, EmailReward, SingleEmailTriage
from server.data import EmailSpec


# ─── Priority adjacency — partial credit for close misses ────────────────────

_PRIORITY_ORDER = {"urgent": 3, "high": 2, "normal": 1, "low": 0}

def _priority_score(predicted: str, truth: str) -> float:
    """Full credit if exact, partial credit for adjacent misses."""
    if predicted == truth:
        return 1.0
    delta = abs(_PRIORITY_ORDER[predicted] - _PRIORITY_ORDER[truth])
    return max(0.0, 1.0 - 0.4 * delta)


# ─── Department routing score ─────────────────────────────────────────────────

def _routing_score(predicted: str, truth: str) -> float:
    """Full credit if exact. Partial credit for related departments."""
    if predicted == truth:
        return 1.0
    # Close-enough pairs (e.g., engineering/support both handle tech issues)
    close = {
        frozenset({"engineering", "support"}),
        frozenset({"sales", "executive"}),
        frozenset({"hr", "executive"}),
        frozenset({"legal", "executive"}),
        frozenset({"billing", "sales"}),
    }
    if frozenset({predicted, truth}) in close:
        return 0.5
    return 0.0


# ─── Action correctness ───────────────────────────────────────────────────────

def _action_score(predicted: str, truth: str, priority: str) -> float:
    if predicted == truth:
        return 1.0
    # For urgent emails, escalating instead of replying is still reasonable
    if priority == "urgent" and predicted in ("escalate", "reply") and truth in ("escalate", "reply"):
        return 0.7
    # Archiving a spam email is acceptable (delete is ideal)
    if truth == "delete" and predicted == "archive":
        return 0.5
    # Penalise destructive wrong actions
    if predicted == "delete" and truth != "delete":
        return -0.2
    return 0.0


# ─── Reply draft quality ──────────────────────────────────────────────────────

def _reply_quality(draft: str | None, requires_reply: bool) -> float:
    """
    Scores reply drafts for urgent emails.
    Checks: non-empty, professional tone, minimum length.
    """
    if not requires_reply:
        return 1.0  # Not required — full credit regardless
    if not draft or len(draft.strip()) < 20:
        return 0.0
    score = 0.5  # base for providing something
    words = draft.lower().split()
    # Professional acknowledgement signals
    if any(w in words for w in ("acknowledge", "immediately", "priority", "urgent", "escalate", "team")):
        score += 0.3
    # Minimum substance
    if len(draft.split()) >= 15:
        score += 0.2
    return min(score, 1.0)


# ─── Penalty: mass-archiving / mass-deleting ──────────────────────────────────

def _behavior_penalty(triages: List[SingleEmailTriage]) -> float:
    """Penalise lazy strategies like archiving everything."""
    actions = [t.action for t in triages]
    n = len(actions)
    archive_ratio = actions.count("archive") / n
    delete_ratio = actions.count("delete") / n
    penalty = 0.0
    if archive_ratio > 0.6:
        penalty -= 0.15
    if delete_ratio > 0.4:
        penalty -= 0.15
    return penalty


# ─── Grader functions (one per task) ─────────────────────────────────────────

@dataclass
class TaskConfig:
    task_id: str
    name: str
    difficulty: str
    description: str
    weights: Dict[str, float]  # component → weight
    n_emails: int
    max_steps: int


TASK_CONFIGS: Dict[str, TaskConfig] = {
    "task_easy": TaskConfig(
        task_id="task_easy",
        name="Email Priority Classification",
        difficulty="easy",
        description=(
            "Classify 5 emails by urgency level (urgent / high / normal / low). "
            "Only priority accuracy is scored. Partial credit for adjacent misses."
        ),
        weights={"priority": 1.0, "routing": 0.0, "action": 0.0, "reply": 0.0},
        n_emails=5,
        max_steps=1,
    ),
    "task_medium": TaskConfig(
        task_id="task_medium",
        name="Email Routing & Prioritisation",
        difficulty="medium",
        description=(
            "Classify and route 8 emails to the correct internal department. "
            "Scored on both priority accuracy (40%) and routing accuracy (60%)."
        ),
        weights={"priority": 0.4, "routing": 0.6, "action": 0.0, "reply": 0.0},
        n_emails=8,
        max_steps=1,
    ),
    "task_hard": TaskConfig(
        task_id="task_hard",
        name="Full Email Triage Pipeline",
        difficulty="hard",
        description=(
            "Perform complete triage on 10 emails: assign priority (25%), route to "
            "department (30%), select correct action (25%), and draft replies for all "
            "urgent emails (20%). Lazy strategies (mass-archive/delete) are penalised."
        ),
        weights={"priority": 0.25, "routing": 0.30, "action": 0.25, "reply": 0.20},
        n_emails=10,
        max_steps=1,
    ),
}


def grade(
    action: EmailAction,
    specs: Dict[str, EmailSpec],
    task_id: str,
) -> EmailReward:
    """
    Universal grader — returns an EmailReward with breakdown.
    Score is always in [0.0, 1.0].
    """
    cfg = TASK_CONFIGS[task_id]
    w = cfg.weights

    p_scores, r_scores, a_scores, reply_scores = [], [], [], []
    penalty = 0.0

    triage_map: Dict[str, SingleEmailTriage] = {t.email_id: t for t in action.triages}

    for eid, spec in specs.items():
        triage = triage_map.get(eid)
        if triage is None:
            # Missing email — zero for all components
            p_scores.append(0.0)
            r_scores.append(0.0)
            a_scores.append(0.0)
            reply_scores.append(0.0)
            continue

        p_scores.append(_priority_score(triage.priority, spec.priority))
        r_scores.append(_routing_score(triage.department, spec.department))
        a_scores.append(_action_score(triage.action, spec.correct_action, spec.priority))
        reply_scores.append(_reply_quality(triage.reply_draft, spec.requires_reply))

    if action.triages:
        penalty = _behavior_penalty(action.triages)

    def avg(lst: list) -> float:
        return sum(lst) / len(lst) if lst else 0.0

    priority_score = avg(p_scores)
    routing_score = avg(r_scores)
    action_score = max(0.0, avg(a_scores))
    reply_score = avg(reply_scores)

    raw = (
        w["priority"] * priority_score
        + w["routing"] * routing_score
        + w["action"] * action_score
        + w["reply"] * reply_score
        + penalty
    )
    total = round(max(0.0, min(1.0, raw)), 4)

    breakdown = RewardBreakdown(
        priority_score=round(priority_score, 4),
        routing_score=round(routing_score, 4),
        action_score=round(max(0.0, action_score), 4),
        reply_quality_score=round(reply_score, 4),
        penalty=round(penalty, 4),
    )

    msgs = []
    if priority_score < 0.5:
        msgs.append("priority classification needs improvement")
    if routing_score < 0.5:
        msgs.append("department routing accuracy is low")
    if action_score < 0.5 and w["action"] > 0:
        msgs.append("action selection is off")
    if reply_score < 0.5 and w["reply"] > 0:
        msgs.append("reply drafts for urgent emails are missing or too short")
    message = "; ".join(msgs) if msgs else "Good triage performance!"

    return EmailReward(total=total, breakdown=breakdown, message=message)
