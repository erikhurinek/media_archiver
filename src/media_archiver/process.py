from pathlib import Path
from shutil import copy2, which

from src.media_archiver.config import Config, HWAccel
from src.media_archiver.counters import MediaType, OutcomeType, Stats
from src.media_archiver.encode import copy_metadata, encode_image, encode_video
from src.media_archiver.file_utils import FileIdCounter, FileIdFormat, mirror_path
from src.media_archiver.logger import Logger
from src.media_archiver.probe import (
    probe_audio_video_codecs,
    probe_black_frames,
    probe_image_format,
)


def process_video(src: Path, dst: Path, stats: Stats, trim_black: bool,
                  hwaccel: HWAccel) -> None:
    """Process a video file."""
    if Config.data().no_video:
        Logger.error("[skip] %s: video processing is disabled", src)
        stats.increment(MediaType.VIDEO, OutcomeType.ERROR)
        return

    v_codec, a_codec, ok = probe_audio_video_codecs(src)
    if not ok:
        Logger.error("[probe] %s: failed to probe codecs", src)
        stats.increment(MediaType.VIDEO, OutcomeType.ERROR)
        return

    video_ok = v_codec in Config.data().passthrough_video_codecs if v_codec else False
    has_audio = a_codec is not None
    audio_ok = (not has_audio) or (a_codec in Config.data().passthrough_audio_codecs)

    trim_start, trim_end = probe_black_frames(src) if trim_black else (None, None)
    needs_trim = trim_start is not None or trim_end is not None

    dst.parent.mkdir(parents=True, exist_ok=True)
    if video_ok and audio_ok and not needs_trim:
        ok = encode_video(src, dst, True, True, has_audio, hwaccel, None, None)
        if ok:
            Logger.log("%s -> %s [REMUXED] [VIDEO]", src, dst)
            stats.increment(MediaType.VIDEO, OutcomeType.COPY)
        else:
            Logger.error(f"[remux failed] {src}")
            stats.increment(MediaType.VIDEO, OutcomeType.ERROR)
    else:
        ok = encode_video(src, dst, video_ok, audio_ok, has_audio, hwaccel,
                          trim_start, trim_end)
        if ok:
            action = "TRIMMED" if needs_trim and video_ok and audio_ok else "COMPRESSED"
            Logger.log("%s -> %s [%s] [VIDEO]", src, dst, action)
            stats.increment(MediaType.VIDEO, OutcomeType.COMPRESS)
        else:
            Logger.error("[encode] %s", src)
            stats.increment(MediaType.VIDEO, OutcomeType.ERROR)


def process_image(src: Path, dst: Path, stats: Stats) -> None:
    """Process an image file."""
    if Config.data().no_image:
        Logger.error("[skip] %s: image processing is disabled", src)
        stats.increment(MediaType.IMAGE, OutcomeType.ERROR)
        return

    fmt = probe_image_format(src)
    if fmt is None:
        Logger.error("[image] %s: unknown format", src)
        stats.increment(MediaType.IMAGE, OutcomeType.ERROR)
        return

    dst.parent.mkdir(parents=True, exist_ok=True)
    if fmt in Config.data().passthrough_image_formats:
        dst = dst.with_name(f"{dst.name}.{fmt}")
        try:
            copy2(src, dst)
            Logger.log("%s -> %s [COPIED] [IMAGE]", src, dst)
            stats.increment(MediaType.IMAGE, OutcomeType.COPY)
        except OSError as exc:
            Logger.error("[copy] %s -> %s: %s", src, dst, exc)
            stats.increment(MediaType.IMAGE, OutcomeType.ERROR)
    else:
        ok = encode_image(src, dst, fmt)
        if ok:
            if fmt != "jpeg":
                if Config.data().no_exiftool_metadata:
                    Logger.error("[metadata] %s -> %s: metadata copying is disabled", src, dst)
                elif not copy_metadata(src, dst):
                    Logger.error("[metadata] %s -> %s: failed to copy metadata", src, dst)
                else:
                    Logger.log("[metadata] %s -> %s: metadata copied", src, dst)
            Logger.log("%s -> %s [COMPRESSED] [IMAGE]", src, dst)
            stats.increment(MediaType.IMAGE, OutcomeType.COMPRESS)
        else:
            Logger.error("[encode] %s -> %s: failed to encode", src, dst)
            stats.increment(MediaType.IMAGE, OutcomeType.ERROR)


def process_file(src: Path, input_root: Path, output_root: Path,
                 counter: FileIdCounter | None, hw: HWAccel, trim_black: bool,
                 stats: Stats) -> None:
    """Process a single video or image file."""
    ext = src.suffix.lower().lstrip(".")
    config = Config.data()
    is_video = ext in config.video_extensions
    is_image = ext in config.image_extensions

    if not is_video and not is_image:
        Logger.error("[skip] %s: unsupported file type", src)
        stats.increment(MediaType.OTHER, OutcomeType.ERROR)

    file_id = counter.next() if counter else None
    stem = file_id.display() if file_id else src.stem
    media_type = MediaType.VIDEO if is_video else MediaType.IMAGE
    extension = config.target_video_extension if is_video else config.target_image_extension
    dst = mirror_path(src, input_root, output_root, stem, extension)

    if dst.exists():
        Logger.error("[skip] %s: destination file already exists", dst)
        stats.increment(media_type, OutcomeType.ERROR)
        return

    if is_video:
        process_video(src, dst, stats, trim_black, hw)
    elif is_image:
        process_image(src, dst, stats)


