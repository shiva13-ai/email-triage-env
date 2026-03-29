"""
Email Triage Environment — core logic.

Implements OpenEnv semantics:
  reset(task_id)  → EmailObservation
  step(action)    → StepResponse
  state()         → EnvState
"""
from __future__ import annotations

from typing import Dict, Optional

from server.data import EmailSpec, generate_emails
from server.models import (
    EmailAction,
    EmailObservation,
    EnvState,
    StepResponse,
)
from server.tasks import TASK_CONFIGS, grade


class EmailTriageEnv:
    """
    Stateful email triage environment.

    Episode flow:
      1. reset(task_id) — load emails, return initial observation
      2. step(action)   — grade action, return reward + observation (done=True after step)
      3. state()        — inspect current state at any time
    """

    def __init__(self) -> None:
        self._task_id: Optional[str] = None
        self._specs: Dict[str, EmailSpec] = {}
        self._step: int = 0
        self._max_steps: int = 1
        self._cumulative_reward: float = 0.0
        self._done: bool = True
        self._history: list = []
        self._emails = []

    # ── Public API ─────────────────────────────────────────────────────────────

    def reset(self, task_id: str = "task_easy") -> EmailObservation:
        if task_id not in TASK_CONFIGS:
            raise ValueError(f"Unknown task_id '{task_id}'. Choose from: {list(TASK_CONFIGS)}")

        cfg = TASK_CONFIGS[task_id]
        self._task_id = task_id
        self._emails, self._specs = generate_emails(task_id)
        self._step = 0
        self._max_steps = cfg.max_steps
        self._cumulative_reward = 0.0
        self._done = False
        self._history = []

        return self._build_observation(done=False)

    def step(self, action: EmailAction) -> StepResponse:
        if self._done:
            raise RuntimeError("Episode is done. Call reset() to start a new episode.")
        if action.task_id != self._task_id:
            raise ValueError(
                f"Action task_id '{action.task_id}' does not match current task '{self._task_id}'"
            )

        self._step += 1
        reward_obj = grade(action, self._specs, self._task_id)
        self._cumulative_reward = round(self._cumulative_reward + reward_obj.total, 4)
        done = self._step >= self._max_steps

        self._done = done
        self._history.append(
            {
                "step": self._step,
                "reward": reward_obj.total,
                "breakdown": reward_obj.breakdown.model_dump(),
                "message": reward_obj.message,
            }
        )

        obs = self._build_observation(done=done)
        return StepResponse(
            observation=obs,
            reward=reward_obj.total,
            done=done,
            info={
                "breakdown": reward_obj.breakdown.model_dump(),
                "message": reward_obj.message,
                "cumulative_reward": self._cumulative_reward,
            },
        )

    def state(self) -> EnvState:
        return EnvState(
            task_id=self._task_id or "",
            step_number=self._step,
            total_steps=self._max_steps,
            emails_triaged=self._step * len(self._emails),  # all emails per step
            cumulative_reward=self._cumulative_reward,
            done=self._done,
            history=self._history,
        )

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _build_observation(self, *, done: bool) -> EmailObservation:
        cfg = TASK_CONFIGS[self._task_id]
        return EmailObservation(
            task_id=self._task_id,
            step_number=self._step,
            total_steps=self._max_steps,
            emails=self._emails,
            emails_triaged=self._step * len(self._emails),
            emails_remaining=max(0, len(self._emails) - self._step * len(self._emails)),
            cumulative_reward=self._cumulative_reward,
            done=done,
            info={"task_description": cfg.description},
        )
