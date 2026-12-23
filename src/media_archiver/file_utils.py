import itertools
import threading
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field


class FileIdFormat(StrEnum):
    """An enum of possible file Id formats."""

    DEC = "dec"
    HEX = "hex"

    @classmethod
    def default(cls) -> "FileIdFormat":
        """The default IdFormat value."""  # noqa: D401
        return FILE_ID_FORMAT_DEFAULT

    def to_str(self, value: int) -> str:
        """Convert an integer to a string representation of a FileId."""
        if self == FileIdFormat.DEC:
            return str(value)
        if self == FileIdFormat.HEX:
            return f"{value:x}".lower()
        msg = f"Unknown FileIdFormat: {self}"
        raise ValueError(msg)

    def to_int(self, value: str) -> int:
        """Convert a string representation of a FileId to an integer."""
        if self == FileIdFormat.DEC:
            return int(value)
        if self == FileIdFormat.HEX:
            return int(value, 16)
        msg = f"Unknown FileIdFormat: {self}"
        raise ValueError(msg)


FILE_ID_FORMAT_DEFAULT = FileIdFormat.DEC
PADDING_LENGTH_DEFAULT = 8


class FileId(BaseModel):
    """Represents a file Id."""

    raw_value: int
    fmt: FileIdFormat = Field(default=FILE_ID_FORMAT_DEFAULT)
    padding_length: int = Field(default=PADDING_LENGTH_DEFAULT)

    def display(self) -> str:
        """Return a string representation of the FileId."""
        return self.fmt.to_str(self.raw_value).zfill(self.padding_length)


class FileIdCounter:
    """Thread-safe counter."""

    fmt: FileIdFormat
    padding_length: int

    def __init__(self, start: int = 0,
                 fmt: FileIdFormat = FILE_ID_FORMAT_DEFAULT,
                 padding_length: int = PADDING_LENGTH_DEFAULT,
                 ) -> None:
        """Initialise an AtomicCounter."""
        self._counter = itertools.count(start)
        self._lock = threading.Lock()
        self._current = start - 1
        self.fmt = fmt
        self.padding_length = padding_length

    def current(self) -> FileId:
        """Return a copy of the current value of the counter."""
        with self._lock:
            return FileId(raw_value=self._current, fmt=self.fmt,
                          padding_length=self.padding_length)

    def peek(self) -> FileId:
        """Return a copy of the next value of the counter without incrementing it."""
        with self._lock:
            next_value = self._current + 1
            return FileId(raw_value=next_value, fmt=self.fmt,
                          padding_length=self.padding_length)

    def next(self) -> FileId:
        """Increment the counter by 1."""
        with self._lock:
            self._current = next(self._counter)
            return FileId(raw_value = self._current, fmt = self.fmt,
                          padding_length = self.padding_length)


def mirror_path(src: Path, input_base: Path, output_base: Path, new_stem: str,
                new_extension: str) -> Path:
    """Return a mirrored path in the output directory with a new stem and extension.

    The period in the new_extension should not be included.
    """
    relative_path = src.relative_to(input_base)
    return output_base / relative_path.parent / f"{new_stem}.{new_extension}"


def collect_files(base_dir: Path) -> list[Path]:
    """Recursively collect all files in a directory in alphabetical order."""
    return sorted([p for p in base_dir.rglob("*") if p.is_file()])

