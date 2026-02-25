"""
Action item schema for Silver Tier AI Employee.

Defines the ActionItemSchema dataclass and helper functions used by all
watchers to classify and persist incoming items.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

@dataclass
class ActionItemSchema:
    """
    Structured representation of an action item created from an external source.

    All fields map directly to the YAML front-matter written into Needs_Action/ files.
    """
    # Source / routing
    type: str = "general"               # e.g. 'whatsapp', 'email', 'linkedin'
    action_type: str = "review"         # e.g. 'send_message', 'send_email', 'notification'

    # Timestamps & status
    received: str = ""                  # ISO-8601 datetime string
    status: str = "pending"             # pending | approved | rejected | done

    # Approval workflow
    approval_required: bool = True

    # Classification
    priority: str = "Medium"            # High | Medium | Low
    risk_level: str = "Low"             # Low | Medium | High | Critical

    # Content
    sender: str = ""
    subject: str = ""
    body: str = ""

    # Optional extras (not always populated)
    external_id: Optional[str] = None   # Message ID, email UID, etc.
    retry_count: int = 0


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

# Keywords that push priority to High
_HIGH_PRIORITY_KEYWORDS = [
    "urgent", "asap", "emergency", "critical", "important",
    "help", "invoice", "payment", "overdue",
]

# Keywords that push risk to High
_HIGH_RISK_KEYWORDS = [
    "confidential", "sensitive", "legal", "compliance",
    "delete", "remove", "terminate", "lawsuit",
]

# Default risk levels per source type
_TYPE_RISK_DEFAULTS: Dict[str, str] = {
    "whatsapp": "Low",
    "email": "Low",
    "linkedin": "Low",
    "system": "Low",
}


def determine_priority(source_type: str, item: Dict[str, Any]) -> str:
    """
    Infer priority from message content and unread count.

    Args:
        source_type: Source channel (e.g. 'whatsapp', 'email').
        item: Item dict with at least 'body' and optionally 'unread_count'.

    Returns:
        'High', 'Medium', or 'Low'.
    """
    body_lower = str(item.get("body", "")).lower()
    unread_count = int(item.get("unread_count", 1))

    # Keyword-based upgrade
    for kw in _HIGH_PRIORITY_KEYWORDS:
        if kw in body_lower:
            return "High"

    # Volume-based upgrade (many unread = likely urgent)
    if unread_count >= 5:
        return "High"
    if unread_count >= 3:
        return "Medium"

    return "Medium"


def determine_risk_level(source_type: str, item: Dict[str, Any]) -> str:
    """
    Infer risk level from message content and source type.

    Args:
        source_type: Source channel (e.g. 'whatsapp', 'email').
        item: Item dict with at least 'body'.

    Returns:
        'Low', 'Medium', 'High', or 'Critical'.
    """
    body_lower = str(item.get("body", "")).lower()

    for kw in _HIGH_RISK_KEYWORDS:
        if kw in body_lower:
            return "High"

    return _TYPE_RISK_DEFAULTS.get(source_type, "Low")
