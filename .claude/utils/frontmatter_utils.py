"""
Frontmatter utilities for Silver Tier action item files.

Wraps python-frontmatter so callers don't need to import it directly.
Falls back to plain-text write if frontmatter is not installed.
"""

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def save_action_item(post: Any, file_path: Path) -> None:
    """
    Write a frontmatter Post object to file_path.

    Creates parent directories as needed.

    Args:
        post: A frontmatter.Post instance (metadata + body).
        file_path: Destination path for the markdown file.

    Raises:
        OSError: If the file cannot be written.
    """
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        import frontmatter
        text = frontmatter.dumps(post)
    except ImportError:
        # Graceful fallback: write body only (no YAML front-matter)
        logger.warning(
            "python-frontmatter not installed; writing body only to %s", file_path
        )
        text = getattr(post, "content", str(post))

    file_path.write_text(text, encoding="utf-8")
    logger.debug(f"Saved action item: {file_path}")
