import threading
from collections import Counter
from enum import StrEnum


class MediaType(StrEnum):
    """Media categories for stat counting."""

    VIDEO="video"
    IMAGE="image"
    OTHER="other"


class OutcomeType(StrEnum):
    """Outcome categories for stat counting."""

    COMPRESS="compressed"
    COPY="copied"
    ERROR="error"


class Stats:
    """A thread-safe counter for the result of certain file processing."""

    def __init__(self) -> None:
        """Default constructor."""
        self._counts = Counter()
        self._lock = threading.Lock()

    def increment(self, media_type: MediaType, outcome: OutcomeType) -> None:
        """Increment the count for a specific outcome of a media type."""
        with self._lock:
            self._counts[(media_type, outcome)] +=1

    def summarise(self) -> list[str]:
        """Return a summary of the stats as a list of string."""
        with self._lock:
            counts = dict(self._counts)

        lines = []
        for media in (MediaType.VIDEO, MediaType.IMAGE):
            compressed = counts.get((media, "compressed"), 0)
            copied = counts.get((media, OutcomeType.COPY), 0)
            errors = counts.get((media, OutcomeType.ERROR), 0)
            lines.append(
                f"  {media.capitalize():<5} - compressed: {compressed}, "
                f"copied: {copied}, errors: {errors}",
            )
        skipped = counts.get((MediaType.OTHER, OutcomeType.ERROR), 0)
        if skipped:
            lines.append(f"  Skipped (unrecognised): {skipped}")
        return lines

