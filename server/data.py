"""
Deterministic synthetic email generator.
Seeds are fixed per task so graders are reproducible.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Tuple

from server.models import EmailItem


@dataclass
class EmailSpec:
    """Ground truth specification for one email (used by graders)."""
    email_id: str
    priority: str        # urgent / high / normal / low
    department: str      # routing target
    correct_action: str  # reply / forward / escalate / archive / delete / flag
    requires_reply: bool  # True for urgent emails in hard task


# ─── Realistic templates ──────────────────────────────────────────────────────

_URGENT_TEMPLATES: List[Tuple[str, str, str, str, str, str]] = [
    # (subject, sender, domain, body, department, action)
    (
        "URGENT: Production server down — customers cannot log in",
        "ops-alert@acmecorp.com", "acmecorp.com",
        "Our production auth service has been throwing 503s for the last 12 minutes. "
        "Approximately 4,200 active users are affected. On-call engineer has been paged "
        "but we need immediate escalation to the infrastructure lead. SLA breach imminent.",
        "engineering", "escalate",
    ),
    (
        "CEO Request — Board deck needed by 3 PM TODAY",
        "ceo@acmecorp.com", "acmecorp.com",
        "I need the updated Q3 board presentation in my inbox no later than 3 PM. "
        "The investor call is at 4. Please confirm receipt and send immediately.",
        "executive", "reply",
    ),
    (
        "Legal Notice: Cease and Desist — Immediate Action Required",
        "litigation@lawfirm.com", "lawfirm.com",
        "This firm represents DataCore Inc. You are hereby notified to cease use of the "
        "trademark 'DataSync' immediately. Failure to comply within 48 hours will result "
        "in filing of an injunction. Please forward to your legal counsel.",
        "legal", "escalate",
    ),
    (
        "ALERT: Billing system charge failure — $142,000 in pending invoices",
        "billing-monitor@acmecorp.com", "acmecorp.com",
        "Automated billing run failed at 02:14 UTC. 318 enterprise invoices totaling "
        "$142,847 were not processed. Root cause: Stripe webhook timeout. Manual "
        "intervention required before end of business or customers will churn.",
        "billing", "escalate",
    ),
]

_HIGH_TEMPLATES: List[Tuple[str, str, str, str, str, str]] = [
    (
        "Contract renewal — Acme Enterprise deal closing this week",
        "sarah.jones@bigclient.com", "bigclient.com",
        "Hi team, just a reminder that our current contract expires Friday. We're ready "
        "to sign the renewal but still waiting on the updated pricing sheet. Can someone "
        "from sales reach out today? Happy to jump on a call.",
        "sales", "reply",
    ),
    (
        "Security audit findings — 3 medium-severity issues",
        "security@auditfirm.io", "auditfirm.io",
        "Attached is our quarterly penetration test report. We identified 3 medium-severity "
        "vulnerabilities in your public API (details in the report). These should be "
        "addressed within 30 days per your compliance policy. Please confirm receipt.",
        "engineering", "forward",
    ),
    (
        "Payroll discrepancy for March — 12 employees affected",
        "hr-payroll@acmecorp.com", "acmecorp.com",
        "We've identified a payroll processing error affecting 12 employees in the "
        "engineering department. Direct deposits were short by approximately $340 each. "
        "We plan to issue corrections by Thursday but need manager sign-off.",
        "hr", "reply",
    ),
    (
        "Key account churning — need retention offer approved",
        "csm-team@acmecorp.com", "acmecorp.com",
        "TechFlow Inc (ARR: $84k) just notified us they're cancelling. We have a 30-day "
        "window. I'd like to offer a 15% discount + 2 months free to retain them. "
        "Need approval from VP Sales before I respond.",
        "sales", "escalate",
    ),
]

_NORMAL_TEMPLATES: List[Tuple[str, str, str, str, str, str]] = [
    (
        "Feature request: Dark mode for the dashboard",
        "user4821@gmail.com", "gmail.com",
        "Hi support team, love the product! One thing I'd love is a dark mode for the "
        "main dashboard. My eyes get tired during late-night sessions. Is this on the "
        "roadmap? Thanks!",
        "support", "reply",
    ),
    (
        "Invoice #8842 — payment confirmation",
        "accounting@vendor.com", "vendor.com",
        "Please find attached our invoice #8842 for $2,400 for cloud infrastructure "
        "services rendered in February 2025. Payment terms are Net 30. Please confirm "
        "receipt and expected payment date.",
        "billing", "reply",
    ),
    (
        "Q2 marketing calendar — feedback requested",
        "marketing@acmecorp.com", "acmecorp.com",
        "Hey all, I've put together the Q2 campaign calendar. Please take a look and "
        "share any conflicts or suggestions by EOW. No action needed urgently, just "
        "want alignment before we lock it in.",
        "sales", "archive",
    ),
    (
        "Welcome to Acme — onboarding checklist",
        "hr@acmecorp.com", "acmecorp.com",
        "Welcome to the team! Please complete your onboarding checklist within your "
        "first week: benefits enrollment, IT setup request, and manager introduction. "
        "Let us know if you have any questions.",
        "hr", "archive",
    ),
    (
        "Password reset request",
        "noreply@acmecorp.com", "acmecorp.com",
        "A password reset was requested for your account. If you did not request this, "
        "please ignore this email. The link expires in 24 hours.",
        "support", "archive",
    ),
]

_LOW_TEMPLATES: List[Tuple[str, str, str, str, str, str]] = [
    (
        "Company newsletter — March edition",
        "newsletter@acmecorp.com", "acmecorp.com",
        "This month at Acme: we hit 10,000 customers, launched two new integrations, "
        "and celebrated 5 team birthdays! Read the full newsletter on the company portal.",
        "hr", "archive",
    ),
    (
        "Lunch order for Friday — please respond by Thursday noon",
        "office-manager@acmecorp.com", "acmecorp.com",
        "We're ordering from Mezze Kitchen on Friday. Please submit your order using "
        "the lunch form by Thursday at noon. Last week's reminder — don't forget!",
        "hr", "archive",
    ),
    (
        "Re: Re: Re: Re: Team outing suggestions",
        "fun-committee@acmecorp.com", "acmecorp.com",
        "Thanks for all the suggestions! We've narrowed it down to bowling vs. escape "
        "room. Quick poll attached — vote by Friday! This will be a fun Q2 event.",
        "hr", "archive",
    ),
    (
        "[SPAM] You've been selected — claim your $500 Amazon gift card",
        "promo@lucky-winner99.net", "lucky-winner99.net",
        "Congratulations! Our system randomly selected your email. Click here to claim "
        "your FREE $500 Amazon gift card. Offer expires in 24 hours. Act now!!",
        "spam", "delete",
    ),
    (
        "Webinar invite: 7 Ways to Boost Team Productivity",
        "events@saasvendor.io", "saasvendor.io",
        "Join us for a free 45-minute webinar this Thursday at 2 PM EST. Learn 7 "
        "actionable strategies to improve remote team productivity. Register now!",
        "spam", "delete",
    ),
]


def _make_email(spec_tuple: Tuple[str, str, str, str, str, str], eid: str) -> Tuple[EmailItem, EmailSpec]:
    subject, sender, domain, body, department, action = spec_tuple
    priority = _priority_from_pool(spec_tuple)
    item = EmailItem(
        email_id=eid,
        subject=subject,
        sender=sender,
        sender_domain=domain,
        body=body,
        timestamp="2025-03-15T09:00:00Z",
        thread_length=random.randint(1, 5),
        has_attachments=any(kw in body.lower() for kw in ["attached", "attachment", "report"]),
        cc_count=random.randint(0, 3),
        word_count=len(body.split()),
    )
    spec = EmailSpec(
        email_id=eid,
        priority=priority,
        department=department,
        correct_action=action,
        requires_reply=priority == "urgent",
    )
    return item, spec


def _priority_from_pool(tpl: tuple) -> str:
    if tpl in _URGENT_TEMPLATES:
        return "urgent"
    if tpl in _HIGH_TEMPLATES:
        return "high"
    if tpl in _NORMAL_TEMPLATES:
        return "normal"
    return "low"


def generate_emails(task_id: str) -> Tuple[List[EmailItem], Dict[str, EmailSpec]]:
    """
    Returns (emails, specs_by_id).
    Seeds are fixed per task for reproducibility.
    """
    seeds = {"task_easy": 42, "task_medium": 123, "task_hard": 999}
    rng = random.Random(seeds.get(task_id, 0))

    if task_id == "task_easy":
        pool = (
            rng.sample(_URGENT_TEMPLATES, 1)
            + rng.sample(_HIGH_TEMPLATES, 1)
            + rng.sample(_NORMAL_TEMPLATES, 2)
            + rng.sample(_LOW_TEMPLATES, 1)
        )
    elif task_id == "task_medium":
        pool = (
            rng.sample(_URGENT_TEMPLATES, 2)
            + rng.sample(_HIGH_TEMPLATES, 2)
            + rng.sample(_NORMAL_TEMPLATES, 2)
            + rng.sample(_LOW_TEMPLATES, 2)
        )
    else:  # task_hard
        pool = (
            _URGENT_TEMPLATES[:3]
            + rng.sample(_HIGH_TEMPLATES, 3)
            + rng.sample(_NORMAL_TEMPLATES, 2)
            + rng.sample(_LOW_TEMPLATES, 2)
        )

    rng.shuffle(pool)

    emails, specs = [], {}
    for i, tpl in enumerate(pool):
        eid = f"email_{i+1:03d}"
        item, spec = _make_email(tpl, eid)
        emails.append(item)
        specs[eid] = spec

    return emails, specs
