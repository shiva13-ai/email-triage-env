"""
Inference Script — Email Triage OpenEnv
=======================================
MANDATORY environment variables:
  API_BASE_URL   LLM API endpoint (default: HuggingFace router)
  MODEL_NAME     Model identifier
  HF_TOKEN       HuggingFace / API key

  SERVER_URL     OpenEnv server URL (default: http://localhost:7860)

Run:
  API_BASE_URL=... MODEL_NAME=... HF_TOKEN=... python inference.py
"""
from __future__ import annotations

import json
import os
import textwrap
from typing import Dict, List

import requests
from openai import OpenAI

# ── Config ─────────────────────────────────────────────────────────────────────

API_BASE_URL: str = os.getenv("API_BASE_URL") or "https://router.huggingface.co/v1"
API_KEY: str = os.getenv("HF_TOKEN") or os.getenv("API_KEY") or ""
MODEL_NAME: str = os.getenv("MODEL_NAME") or "meta-llama/Llama-3.1-8B-Instruct"
SERVER_URL: str = (os.getenv("SERVER_URL") or "http://localhost:7860").rstrip("/")

TEMPERATURE: float = 0.1
MAX_TOKENS: int = 1500

TASK_IDS: List[str] = ["task_easy", "task_medium", "task_hard"]

PRIORITY_LEVELS = ["urgent", "high", "normal", "low"]
DEPARTMENTS = ["support", "sales", "billing", "engineering", "hr", "legal", "spam", "executive"]
ACTIONS = ["reply", "forward", "escalate", "archive", "delete", "flag"]

# ── Prompts ────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = textwrap.dedent("""
You are an expert email triage assistant for a software company.
Your job is to analyse emails and return structured triage decisions as valid JSON.

Priority levels (choose one):
  urgent  — immediate action required (production issues, legal notices, C-suite requests)
  high    — important, handle within hours (key account issues, security alerts)
  normal  — standard business emails (invoices, requests, feature feedback)
  low     — informational / FYI (newsletters, social events, spam)

Departments (route to one):
  support     — customer technical issues, help requests
  sales       — deals, prospects, renewals, account management
  billing     — invoices, payments, subscriptions
  engineering — technical/infrastructure/security issues
  hr          — people ops, payroll, onboarding, internal events
  legal       — contracts, compliance, legal notices
  spam        — unwanted commercial email, phishing
  executive   — C-suite direct requests, board-level matters

Actions (pick one per email):
  reply     — draft and send a response
  forward   — route to someone else without reply
  escalate  — urgent, notify senior staff immediately
  archive   — no action needed, file away
  delete    — spam or junk, remove it
  flag      — mark for follow-up later

IMPORTANT: For any email with priority=urgent, you MUST include a reply_draft
(a professional, concise acknowledgement of at least 20 words).

Respond ONLY with a valid JSON object in this exact format:
{
  "triages": [
    {
      "email_id": "email_001",
      "priority": "urgent",
      "department": "engineering",
      "action": "escalate",
      "reply_draft": "Thank you for flagging this. I am escalating to our infrastructure team immediately and we will provide an update within 15 minutes."
    }
  ]
}
No markdown, no explanation, only the JSON object.
""").strip()


def build_user_prompt(task_id: str, observation: dict) -> str:
    emails = observation.get("emails", [])
    task_desc = observation.get("info", {}).get("task_description", "")

    lines = [
        f"Task: {task_id}",
        f"Description: {task_desc}",
        f"You must triage {len(emails)} emails.",
        "",
        "=== EMAILS TO TRIAGE ===",
    ]

    for email in emails:
        lines += [
            f"\n--- Email ID: {email['email_id']} ---",
            f"Subject:  {email['subject']}",
            f"From:     {email['sender']} ({email['sender_domain']})",
            f"Body:     {email['body']}",
            f"Thread:   {email['thread_length']} message(s)",
            f"Attachments: {'Yes' if email['has_attachments'] else 'No'}",
        ]

    lines += [
        "",
        f"Return a JSON object with triages for all {len(emails)} email_ids: "
        + ", ".join(e["email_id"] for e in emails),
    ]

    return "\n".join(lines)


def call_model(client: OpenAI, user_prompt: str) -> str:
    try:
        completion = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
        )
        return completion.choices[0].message.content or "{}"
    except Exception as exc:
        print(f"  [ERROR] Model call failed: {exc}")
        return "{}"


def parse_triages(raw: str, email_ids: List[str], task_id: str) -> dict:
    """Parse model JSON output, falling back to defaults on failure."""
    try:
        # Strip markdown fences if model added them
        clean = raw.strip()
        if clean.startswith("```"):
            clean = "\n".join(clean.split("\n")[1:])
        if clean.endswith("```"):
            clean = "\n".join(clean.split("\n")[:-1])
        parsed = json.loads(clean)
        triages = parsed.get("triages", [])
        if triages:
            return {"task_id": task_id, "triages": triages}
    except (json.JSONDecodeError, KeyError) as e:
        print(f"  [WARN] JSON parse failed ({e}), using fallback triages.")

    # Fallback — archive everything (low score but valid submission)
    return {
        "task_id": task_id,
        "triages": [
            {"email_id": eid, "priority": "normal", "department": "support",
             "action": "archive", "reply_draft": None}
            for eid in email_ids
        ],
    }


def run_task(client: OpenAI, task_id: str) -> float:
    print(f"\n{'='*60}")
    print(f"Task: {task_id}")
    print(f"{'='*60}")

    # Reset environment
    reset_resp = requests.post(f"{SERVER_URL}/reset", json={"task_id": task_id}, timeout=30)
    reset_resp.raise_for_status()
    observation = reset_resp.json()
    email_ids = [e["email_id"] for e in observation.get("emails", [])]
    print(f"  Received {len(email_ids)} emails: {email_ids}")

    # Build prompt and call model
    user_prompt = build_user_prompt(task_id, observation)
    print(f"  Calling model ({MODEL_NAME})...")
    raw_response = call_model(client, user_prompt)

    # Parse and step
    action = parse_triages(raw_response, email_ids, task_id)
    step_resp = requests.post(f"{SERVER_URL}/step", json=action, timeout=30)
    step_resp.raise_for_status()
    result = step_resp.json()

    reward = result.get("reward", 0.0)
    info = result.get("info", {})
    breakdown = info.get("breakdown", {})
    message = info.get("message", "")

    print(f"  Reward:    {reward:.4f}")
    print(f"  Breakdown: {breakdown}")
    print(f"  Message:   {message}")
    return reward


def main() -> None:
    print("Email Triage OpenEnv — Baseline Inference")
    print(f"Server:  {SERVER_URL}")
    print(f"Model:   {MODEL_NAME}")

    # Health check
    try:
        health = requests.get(f"{SERVER_URL}/health", timeout=10)
        health.raise_for_status()
        print(f"Health:  {health.json()}\n")
    except Exception as exc:
        print(f"[ERROR] Cannot reach server at {SERVER_URL}: {exc}")
        return

    client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)

    scores: Dict[str, float] = {}
    for task_id in TASK_IDS:
        try:
            scores[task_id] = run_task(client, task_id)
        except Exception as exc:
            print(f"  [ERROR] Task {task_id} failed: {exc}")
            scores[task_id] = 0.0

    print(f"\n{'='*60}")
    print("BASELINE SCORES")
    print(f"{'='*60}")
    for task_id, score in scores.items():
        print(f"  {task_id:<20} {score:.4f}")
    avg = sum(scores.values()) / len(scores) if scores else 0.0
    print(f"  {'Average':<20} {avg:.4f}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
