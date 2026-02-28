"""
Deduplication tracker for Silver Tier watchers.

Persists processed message IDs to a JSON file so that restarts never
re-create action items for messages that were already handled.
"""

import json
import logging
from pathlib import Path
from typing import Set

logger = logging.getLogger(__name__)


class DedupeTracker:
    """
    Tracks processed message IDs using a JSON file for persistence.

    Thread-safety: not required — watchers are single-threaded pollers.
    File format: JSON object with a single key "processed" containing a list of IDs.
    """

    def __init__(self, dedupe_file: str) -> None:
        """
        Initialise the tracker and load any previously processed IDs.

        Args:
            dedupe_file: Path to the JSON persistence file.
        """
        self._file = Path(dedupe_file)
        self._processed: Set[str] = set()
        self._load()
        logger.debug(f"DedupeTracker loaded {len(self._processed)} processed IDs from {self._file}")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def is_processed(self, msg_id: str) -> bool:
        """Return True if msg_id was already handled."""
        return msg_id in self._processed

    def mark_processed(self, msg_id: str) -> None:
        """Record msg_id as handled and flush to disk."""
        if msg_id not in self._processed:
            self._processed.add(msg_id)
            self._save()
            logger.debug(f"Marked processed: {msg_id}")

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def _load(self) -> None:
        """Load processed IDs from JSON file (silent on missing/corrupt file)."""
        try:
            if self._file.exists():
                data = json.loads(self._file.read_text(encoding="utf-8"))
                self._processed = set(data.get("processed", []))
        except Exception as exc:
            logger.warning(f"Could not load dedupe file {self._file}: {exc}")
            self._processed = set()

    def _save(self) -> None:
        """Persist processed IDs to JSON file."""
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            payload = {"processed": sorted(self._processed)}
            self._file.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.error(f"Could not save dedupe file {self._file}: {exc}")
