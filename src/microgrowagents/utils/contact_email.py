"""The contact address sent to literature APIs (Unpaywall, CrossRef and similar).

No address is stored in the repository (#1602). The caller passes one (for example a
script's ``--email``) or sets ``MGA_CONTACT_EMAIL``. Without either, :func:`contact_email`
raises: Unpaywall rejects a request without an address, and the PDF extractor treats that
rejection as "no open-access copy", so an unset address would otherwise look like a
genuine empty result.
"""

from __future__ import annotations

import os

ENV = "MGA_CONTACT_EMAIL"


class MissingContactEmail(RuntimeError):
    """No contact address was given and ``MGA_CONTACT_EMAIL`` is unset."""


def contact_email(value: str | None = None) -> str:
    """Return ``value`` if given, else ``$MGA_CONTACT_EMAIL``; raise if neither is set."""
    address = (value or os.environ.get(ENV, "")).strip()
    if not address:
        raise MissingContactEmail(
            f"No contact address for the literature APIs: set {ENV} (or pass --email where "
            "the script accepts it). Unpaywall refuses requests without one (#1602)."
        )
    return address
