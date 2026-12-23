import json
import multiprocessing
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from queue import Queue
from shutil import which
from typing import cast

from src.media_archiver.config import Config, ConfigData
from src.media_archiver.counters import MediaType, OutcomeType, Stats
from src.media_archiver.encode import encoder_available
from src.media_archiver.file_utils import (
    FILE_ID_FORMAT_DEFAULT,
    PADDING_LENGTH_DEFAULT,
    FileId,
    FileIdCounter,
    FileIdFormat,
    collect_files,
)
from src.media_archiver.logger import Logger
from src.media_archiver.process import process_file
from src.media_archiver.progress import ProgressBarCollection


def check_required_binaries() -> None:
    """Check if all required binaries are available in the system PATH."""
    missing = [
        binary for binary in Config.data().required_binaries if which(binary) is None
    ]

    if missing:
        msg = f"Missing required binaries: {', '.join(missing)}"
        raise RuntimeError(msg)


def resolve_config() -> ConfigData:
    """Return the configuration data.

    Warns the user if a default file was created.
    Otherwise informs them of the location.
    """
    data = Config.data()

    if not Config.config_path().exists():
        path = Config._write_default()
        msg = f"Configuration file not found. Default written to {path}"
        Logger.error(msg, stdout=True)

    path = Config.config_path()
    Logger.stdout("Using configuration file at %s", path)

    return data


def resolve_file_id_counter() -> FileIdCounter | None:
    """Resolve the FileIdCounter based on configuration and resume data."""
    data = Config.data()

    # We allow resume data to be overridden by arguments and configuration file.
    # Therefore, we declare these variables here and resolve them in order of
    # precedence.
    start: int | None = None
    fmt: FileIdFormat | None = None
    padding_length: int | None = None

    # Check for resume data
    if data.id_resume:
        resume_file = Path(data.log_dir) / data.last_id_data_file
        if resume_file.exists():
            last_id_data = json.load(resume_file.open("r"))
            last_id = FileId.model_validate(last_id_data)
            start = cast("int", last_id.raw_value) + 1
            fmt = cast("FileIdFormat", last_id.fmt)
            padding_length = cast("int", last_id.padding_length)
        else:
            msg = f"Resume file not found: {resume_file}"
            raise RuntimeError(msg)

    # Save what has been specified
    fmt_specified = data.id_format is not None
    padding_length_specified = data.id_length is not None

    # Resolve format and padding length
    fmt = fmt or data.id_format or FILE_ID_FORMAT_DEFAULT
    padding_length = padding_length or data.id_length or PADDING_LENGTH_DEFAULT

    # Resolve start id if it's been specifed in the configuration file.
    if data.id_start is not None:
        start = fmt.to_int(data.id_start)

    # If we have a start id, we can create the FileIdCounter.
    if start is not None:
        return FileIdCounter(start=start, fmt=fmt, padding_length=padding_length)

    # If start is still None, we assume that the user didn't want to use the
    # FileIdCounter.
    # Warn the user if format or padding length was specified, as this is likely a
    # mistake.
    if fmt_specified:
        Logger.stdout(
            "[Warning] File ID format specified but starting ID could not "
            "be resolved. File ID counter will not be used.",
        )
    if padding_length_specified:
        Logger.stdout(
            "[Warning] File ID padding length specified but starting ID could "
            "not be resolved. File ID counter will not be used.",
        )

    return None


def write_file_id_counter(file_id_counter: FileIdCounter) -> None:
    """Write the current state of the FileIdCounter to a JSON file."""
    data = Config.data()
    resume_file = Path(data.log_dir) / data.last_id_data_file

    last_id = FileId(
        raw_value=file_id_counter._current,
        fmt=file_id_counter.fmt,
        padding_length=file_id_counter.padding_length,
    )

    resume_file.parent.mkdir(parents=True, exist_ok=True)
    with resume_file.open("w") as f:
        json.dump(last_id.model_dump(), f, indent=4)


def main() -> None:  # noqa: C901, ignore too complex
    """Main entry."""  # noqa: D401
    multiprocessing.freeze_support()

    data = resolve_config()
    check_required_binaries()

    input_dir = data.input_dir
    output_dir = data.output_dir

    if not input_dir or not input_dir.exists():
        msg = f"Input directory does not exist: {input_dir}"
        raise RuntimeError(msg)

    if not output_dir:
        msg = "Output directory is not specified."
        raise RuntimeError(msg)

    output_dir.mkdir(parents=True, exist_ok=True)

    file_id_counter = resolve_file_id_counter()
    if file_id_counter is None:
        Logger.log(
            "[File ID] File ID counter is not used, file basenames used instead.",
            stdout=True,
        )
    else:
        Logger.log(
            "[File ID] Starting ID: %s, Format: %s, Padding Length: %d",
            file_id_counter.peek().display(),
            file_id_counter.fmt.name,
            file_id_counter.padding_length,
            stdout=True,
        )

    stats = Stats()
    files = collect_files(input_dir)
    progress = ProgressBarCollection(
        total_files=len(files),
        overall_desc="Overall",
        worker_desc="idle",
    )
    progress_bar_queue: Queue[int] = Queue()
    for i in range(data.workers):
        progress_bar_queue.put(i)
        progress.set_desc(i, "idle")

    hw = None
    if data.accel is not None:
        hw = next((a for a in data.hwaccel if a.name == data.accel), None)
    if hw is None:
        msg = f"Hardware acceleration '{data.accel}' not found in configuration."
        raise RuntimeError(msg)

    if not encoder_available(hw.encoder):
        msg = f"Encoder '{hw.encoder}' is not available in the ffmpeg build, {which('ffmpeg')}"
        raise RuntimeError(msg)

    def run_task(src: Path) -> None:
        slot = progress_bar_queue.get()
        try:
            progress.set_desc(slot, src.name)
            process_file(
                src,
                input_dir,
                output_dir,
                file_id_counter,
                hw,
                Config.data().trim_black,
                stats,
            )
        finally:
            progress.set_desc(slot, "idle")
            progress_bar_queue.put(slot)

    with ThreadPoolExecutor(max_workers=data.workers) as pool:
        futures = {pool.submit(run_task, src): src for src in files}
        for fut in as_completed(futures):
            exc = fut.exception()
            if exc:
                Logger.error("[worker error] %s: %s", futures[fut], exc)
                stats.increment(MediaType.OTHER, OutcomeType.ERROR)
            progress.update(1)

    progress.close()

    if file_id_counter is not None:
        write_file_id_counter(file_id_counter)
        Logger.log("Final ID: %s", file_id_counter.current().display(), stdout=True)

    for line in stats.summarise():
        Logger.stdout(line)
