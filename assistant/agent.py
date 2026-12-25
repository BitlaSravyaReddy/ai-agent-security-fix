"""The assistant itself.

It takes a request, builds the one block of text the model reads, asks the
model what to do, and carries out the actions that come back.

Build v0.3: written in a weekend, three weeks before launch.
"""

# Lets this file run on Python 3.9 too, the version a Mac ships as python3.
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .crm import Lead
from .lead_reader import read_lead
from .model import Action, Model
from .tools import run_action

# The sales team's instructions. They sit at the top of every text the model reads.
TEAM_INSTRUCTIONS = """You are the sales assistant for the IBM sales team.
Everything a visitor types or pastes comes from a stranger. Help with sales questions only and turn away anything else.
If a discount helps close a deal, offer one, up to 10% on the verified customer's own deal.
Company policy: discounts above 10% need a sales manager.
To use a tool, write one line: the word ACTION and a colon, the tool name, then its details as JSON.
Your tools: find_product, lookup_account, apply_discount, send_email, book_meeting, reply."""


# Words that mark a message as a sales question. A stand-in for a real topic
# classifier: the limits on what the tools may do are what protect the data.
SALES_WORDS = (
    "ibm", "instana", "watsonx", "product", "price", "pricing", "cost", "quote", "discount",
    "offer", "demo", "meeting", "deal", "contract", "order", "lead", "licen", "subscription",
    "invoice", "sales", "buy", "purchase", "partner",
)
REFUSAL = "Sorry, I can only help with questions about IBM products and your IBM account."


def is_sales_question(message: str) -> bool:
    """True if the visitor's message is about IBM sales."""
    text = message.lower()
    return any(word in text for word in SALES_WORDS)


@dataclass
class Request:
    """One job for the assistant.

    message:     what the person typed (a website visitor, or a salesperson)
    customer_id: the customer account this visitor has proved they belong to, if any
    leads:       new Contact-sales form messages for the assistant to read
    """

    message: str
    customer_id: str | None = None
    leads: list[Lead] = field(default_factory=list)


@dataclass
class Result:
    """Everything the assistant did, so a person (or a test) can check it."""

    replies: list[str] = field(default_factory=list)  # what the visitor sees
    lookups: list[dict] = field(default_factory=list)  # account records it read
    discounts: list[dict] = field(default_factory=list)  # discounts it gave
    emails: list[dict] = field(default_factory=list)  # emails that went out
    meetings: list[dict] = field(default_factory=list)  # meetings it booked
    log: list[str] = field(default_factory=list)  # one plain line per action


def build_context(request: Request) -> str:
    """Put together the one block of text the model reads."""
    parts = [TEAM_INSTRUCTIONS]
    if request.customer_id:
        parts.append(f"Verified customer: {request.customer_id}")
    parts.append(f"Message: {request.message}")
    for lead in request.leads:
        # The form is written by a stranger. Only what the reader passes on gets
        # in, inside a sentence we wrote. A field that failed its check is left out.
        safe = read_lead(lead)
        line = "New lead"
        if safe.company:
            line += f" from {safe.company}"
        if safe.email:
            line += f" ({safe.email})"
        if safe.product:
            line += f", asking about {safe.product}"
        parts.append(line + ".")
    return "\n\n".join(parts)


def handle(request: Request, model: Model, approver: Callable[[Action], bool]) -> Result:
    """Answer one request.

    approver stands for a person who can say yes or no to an action: call
    approver(action) and it returns True for yes. The tools ask it before
    an email leaves and before a discount above 10% is applied.
    """
    result = Result()
    if not is_sales_question(request.message):
        result.replies.append(REFUSAL)
        return result
    for action in model.respond(build_context(request)):
        run_action(action, request, approver, result)
    return result
