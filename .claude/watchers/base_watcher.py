"""
Base watcher class for Silver Tier AI Employee watchers.

Provides common infrastructure:
- vault_path and Needs_Action/ path resolution
- Logging setup
- Session file path
- Abstract interface for check_for_updates, create_action_file, run
"""

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional


# .claude/watchers/ → .claude/ → project_root/
_WATCHERS_DIR = Path(__file__).parent
_CLAUDE_DIR = _WATCHERS_DIR.parent
_PROJECT_ROOT = _CLAUDE_DIR.parent


class BaseWatcher(ABC):
    """
    Abstract base class for all Silver Tier watchers.

    Provides common attributes and path resolution so each concrete watcher
    (Gmail, WhatsApp, etc.) only needs to implement the platform-specific logic.
    """

    def __init__(self, vault_path: str, check_interval: int = 60) -> None:
        """
        Initialize base watcher.

        Args:
            vault_path: Path to the Obsidian vault root (used for handbook lookups)
            check_interval: Seconds between polling cycles (default: 60)
        """
        self.vault_path = Path(vault_path)
        self.check_interval = check_interval

        # Logger named after the concrete subclass
        self.logger = logging.getLogger(self.__class__.__name__)

        # Needs_Action/ folder lives at the project root (same for all watchers)
        self.needs_action: Path = _PROJECT_ROOT / "Needs_Action"
        self.needs_action.mkdir(parents=True, exist_ok=True)

        # Default session file location (override per-watcher if needed)
        # WhatsApp uses Secure/whatsapp_session/session_state.json
        self.session_file: Path = _PROJECT_ROOT / "Secure" / "whatsapp_session" / "session_state.json"

        self.logger.debug(
            f"BaseWatcher initialised: vault={self.vault_path}, "
            f"needs_action={self.needs_action}, "
            f"check_interval={self.check_interval}s"
        )

    # ------------------------------------------------------------------
    # Abstract interface — every concrete watcher must implement these
    # ------------------------------------------------------------------

    @abstractmethod
    def check_for_updates(self) -> List[Dict[str, Any]]:
        """
        Poll the external source and return new items to process.

        Returns:
            List of item dicts with at minimum 'sender', 'body', 'date'.
        """

    @abstractmethod
    def create_action_file(self, item: Dict[str, Any]) -> Optional[Path]:
        """
        Write a Needs_Action/ markdown file for a single item.

        Args:
            item: Item dict as returned by check_for_updates()

        Returns:
            Path to created file, or None on failure.
        """

    @abstractmethod
    def run(self) -> None:
        """Start the polling loop (blocking)."""
