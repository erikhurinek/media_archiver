from tqdm import tqdm


class ProgressBarCollection:
    """A collection of progress bars.

    Multiple threads should not update the same progress bar simultaneously.
    """

    _overall_bar: tqdm
    _worker_bars: list[tqdm]

    def __init__(self, total_files: int, overall_desc: str, worker_desc: str) -> None:
        """Initialize the progress bar collection."""
        self._overall_bar = tqdm(total=total_files, desc=overall_desc, position=0, unit="file")
        self._worker_bars = [
            tqdm(total=1, position=i + 1, desc=worker_desc, bar_format="{desc}", leave=False)
            for i in range(total_files)
        ]

    def set_desc(self, worker_index: int, desc: str) -> None:
        """Set the description for a specific worker's progress bar."""
        self._worker_bars[worker_index].set_description(
            f"[Worker {worker_index + 1}] {desc}",
        )

    def update(self, n: int = 1) -> None:
        """Update the overall progress bar."""
        self._overall_bar.update(n)

    def close(self) -> None:
        """Close all progress bars."""
        for bar in self._worker_bars:
            bar.close()
        self._overall_bar.close()

