"""
FastAPI server — exposes OpenEnv standard endpoints:
  POST /reset          { task_id: str }  → EmailObservation
  POST /step           EmailAction       → StepResponse
  GET  /state                            → EnvState
  GET  /health                           → { status: ok }
  GET  /tasks                            → task metadata
"""
from __future__ import annotations

import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from server.env import EmailTriageEnv
from server.models import EmailAction, EmailObservation, EnvState, StepResponse
from server.tasks import TASK_CONFIGS

app = FastAPI(
    title="Email Triage OpenEnv",
    description="An OpenEnv-compliant environment for AI agent email triage tasks.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# One global env instance (single-agent, single-episode model)
_env = EmailTriageEnv()


# ── Request models ─────────────────────────────────────────────────────────────

class ResetRequest(BaseModel):
    task_id: Optional[str] = "task_easy"


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "environment": "email-triage-env", "version": "0.1.0"}


@app.get("/tasks")
def list_tasks():
    """Return metadata for all available tasks."""
    return {
        task_id: {
            "name": cfg.name,
            "difficulty": cfg.difficulty,
            "description": cfg.description,
            "n_emails": cfg.n_emails,
            "weights": cfg.weights,
        }
        for task_id, cfg in TASK_CONFIGS.items()
    }


@app.post("/reset", response_model=EmailObservation)
def reset(req: ResetRequest = None):
    """Start a new episode. Returns initial observation with emails to triage."""
    task_id = (req.task_id if req else None) or "task_easy"
    try:
        obs = _env.reset(task_id=task_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return obs


@app.post("/step", response_model=StepResponse)
def step(action: EmailAction):
    """Submit triage decisions. Returns reward + done signal."""
    try:
        result = _env.step(action)
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return result


@app.get("/state", response_model=EnvState)
def state():
    """Return current episode state without modifying it."""
    return _env.state()


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 7860))
    uvicorn.run("server.main:app", host="0.0.0.0", port=port, reload=False)
