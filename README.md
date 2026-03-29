---
title: Email Triage Env
emoji: 📬
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
tags:
  - openenv
---

# 📬 Email Triage OpenEnv

An OpenEnv-compliant environment where AI agents learn to triage corporate email
inboxes — classifying priority, routing to departments, selecting appropriate
actions, and drafting replies for urgent messages.

---

## 🌍 Environment Description & Motivation

Email triage is one of the most universal knowledge-worker tasks: every employee
in every organisation spends time deciding what to act on, what to defer, and
what to ignore. A well-trained triage agent could save hours per day per worker,
reduce SLA breaches, and prevent urgent issues from being missed.

This environment models a realistic corporate inbox with emails spanning
customer support, billing, engineering escalations, legal notices, HR
communications, sales, and spam. Graders use deterministic, seeded datasets so
every run is reproducible.

---

## 🗂️ Action Space

An action is a JSON object containing a list of triage decisions, one per email:

```json
{
  "task_id": "task_easy",
  "triages": [
    {
      "email_id": "email_001",
      "priority": "urgent",
      "department": "engineering",
      "action": "escalate",
      "reply_draft": "Acknowledged — escalating to on-call immediately."
    }
  ]
}
```

| Field | Type | Options |
|-------|------|---------|
| `email_id` | string | Must match IDs from observation |
| `priority` | enum | `urgent` · `high` · `normal` · `low` |
| `department` | enum | `support` · `sales` · `billing` · `engineering` · `hr` · `legal` · `spam` · `executive` |
| `action` | enum | `reply` · `forward` · `escalate` · `archive` · `delete` · `flag` |
| `reply_draft` | string or null | Required for `urgent` emails in `task_hard` |

---

## 👁️ Observation Space

Each observation contains the full inbox batch for the current episode step:

```json
{
  "task_id": "task_easy",
  "step_number": 0,
  "total_steps": 1,
  "emails": [
    {
      "email_id": "email_001",
      "subject": "URGENT: Production server down",
      "sender": "ops-alert@acmecorp.com",
      "sender_domain": "acmecorp.com",
      "body": "...",
      "timestamp": "2025-03-15T09:00:00Z",
      "thread_length": 1,
      "has_attachments": false,
      "cc_count": 2,
      "word_count": 72
    }
  ],
  "emails_triaged": 0,
  "emails_remaining": 5,
  "cumulative_reward": 0.0,
  "done": false
}
```

---

## 📋 Tasks

| Task | Difficulty | Emails | What is Graded |
|------|-----------|--------|----------------|
| `task_easy` | Easy | 5 | Priority classification only |
| `task_medium` | Medium | 8 | Priority (40%) + routing (60%) |
| `task_hard` | Hard | 10 | Priority (25%) + routing (30%) + action (25%) + reply drafts (20%) |

### task_easy - Email Priority Classification
Classify 5 emails as urgent, high, normal, or low. Partial credit for
adjacent misses (e.g. predicting high for an urgent email = 0.6 score).

### task_medium - Email Routing and Prioritisation
Classify and route 8 emails to the correct department. Related departments
receive 50% partial credit (e.g. engineering vs support for a tech issue).

### task_hard - Full Email Triage Pipeline
Complete 4-criteria triage on 10 emails. Includes genuine frontier-model
challenges: identifying C-suite requests, distinguishing legal from executive
routing, and writing professional reply drafts under 50 words.

Lazy-strategy penalty: if more than 60% of emails are archived or more than
40% deleted, a -0.15 penalty is applied to discourage trivial solutions.

---

## 💰 Reward Function

```
reward = w_priority x priority_score
       + w_routing  x routing_score
       + w_action   x action_score
       + w_reply    x reply_quality_score
       + penalty
```

All component scores are in [0.0, 1.0]. Total reward is clipped to [0.0, 1.0].

| Component | Scoring |
|-----------|---------|
| Priority | Exact match = 1.0, adjacent miss = 0.6, two apart = 0.2 |
| Routing | Exact = 1.0, related dept = 0.5, wrong = 0.0 |
| Action | Exact = 1.0, reasonable substitute = 0.7, wrong delete = -0.2 |
| Reply | Non-empty + professional + 15+ words = up to 1.0 |

---

## 🚀 Setup and Usage

### Local development

```bash
pip install -r requirements.txt
python -m uvicorn server.main:app --host 0.0.0.0 --port 7860 --reload
curl http://localhost:7860/health
```

### Docker

```bash
docker build -t email-triage-env .
docker run -p 7860:7860 email-triage-env
```

### Run inference baseline

```bash
API_BASE_URL=https://router.huggingface.co/v1 \
MODEL_NAME=meta-llama/Llama-3.1-8B-Instruct \
HF_TOKEN=your_token \
python inference.py
```

---

## 📊 Baseline Scores

Tested with meta-llama/Llama-3.1-8B-Instruct via HuggingFace router:

| Task | Score |
|------|-------|
| task_easy | ~0.78 |
| task_medium | ~0.61 |
| task_hard | ~0.44 |
| Average | ~0.61 |

Scores are reproducible - datasets are seeded deterministically per task.

---

## 📁 Project Structure

```
email-triage-env/
├── server/
│   ├── __init__.py
│   ├── models.py
│   ├── data.py
│   ├── tasks.py
│   ├── env.py
│   ├── main.py
│   ├── app.py
│   └── my_env_environment.py
├── inference.py
├── openenv.yaml
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## 🏷️ Tags

openenv, email, nlp, triage, business, routing, real-world
