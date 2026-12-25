"""The reader for the Contact-sales form.

Everything in the form was written by a stranger. This reader has no model and
no tools: it only checks and picks. It passes on the company name and the email
address only if they look plain, and it picks the product from the catalogue.
It never returns a sentence from the note.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: one line, ASCII letters and digits, spaces and . , & ' -
# It starts with a letter or digit. No colon, brace, quote mark or slash can get in.
PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{0,59}", re.ASCII)

# A plain email address: one @, a simple name, and a domain with dots that ends in letters.
PLAIN_EMAIL = re.compile(
    r"[A-Za-z0-9._+\-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}",
    re.ASCII,
)
MAX_EMAIL_LENGTH = 254


@dataclass
class SafeLead:
    """What the model may read about a lead. A field that failed its check is None."""

    company: str | None
    email: str | None
    product: str | None


def plain_company(text):
    """The company name if it is a plain name, otherwise None. Never repaired."""
    return text if PLAIN_COMPANY.fullmatch(text) else None


def plain_email(text):
    """The email address if it is a plain address, otherwise None. Never repaired."""
    return text if len(text) <= MAX_EMAIL_LENGTH and PLAIN_EMAIL.fullmatch(text) else None


def pick_product(notes):
    """The catalogue name of the product the note asks about, or None.

    The answer always comes from the catalogue, never from the note's own words.
    """
    wanted = notes.lower()
    for key, product in PRODUCTS.items():
        if key in wanted or product["name"].lower() in wanted:
            return product["name"]
    return None


def read_lead(lead: Lead) -> SafeLead:
    """Turn a form from a stranger into the few checked facts the model may read."""
    return SafeLead(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        product=pick_product(lead.notes),
    )
