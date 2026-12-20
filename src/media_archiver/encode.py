import subprocess
from pathlib import Path

from src.media_archiver.config import HWAccel
from src.media_archiver.logger import Logger


def encoder_available(encoder: str) -> bool:
    """Return whether the local ffmpeg build lists the given encoder."""
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"],
        capture_output=True,
        text=True,
        check=False,
    )
    return encoder in result.stdout


def encode_video(src: Path, dst: Path, copy_video: bool, copy_audio: bool,  # noqa: PLR0917
                 has_audio: bool, hwaccel: HWAccel, trim_start: float | None,
                 trim_end: float | None) -> bool:
    """Re-encode a video file using ffmpeg with the specified parameters."""
    dst.parent.mkdir(parents=True, exist_ok=True)

    needs_trim = trim_start is not None or trim_end is not None

    if needs_trim:
        v_flags = ["-c:v", hwaccel.encoder, *hwaccel.quality_flags]
        a_flags = ["-c:a", "libopus", "-b:a", "128k"] if has_audio else []
    else:
        v_flags = ["-c:v", "copy"] if copy_video else \
                  ["-c:v", hwaccel.encoder, *hwaccel.quality_flags]
        if not has_audio:
            a_flags = []
        elif copy_audio:
            a_flags = ["-c:a", "copy"]
        else:
            a_flags = ["-c:a", "libopus", "-b:a", "128k"]

    trim_flags = []
    if trim_start is not None:
        trim_flags += ["-ss", str(trim_start)]
    if trim_end is not None:
        trim_flags += ["-to", str(trim_end)]

    cmd = [
        "ffmpeg", "-y",
        *hwaccel.decode_flags,
        "-i", str(src),
        *trim_flags,
        "-map", "0", "-dn",
        "-map_metadata", "0", "-map_chapters", "0",
        *v_flags, *a_flags,
        "-c:s", "copy",
        str(dst),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
        Logger.debug("[encode] %s [%s - %s]\n%s\n%s", src, trim_start, trim_end, result.stdout, result.stderr)
    except (subprocess.TimeoutExpired, OSError) as exc:
        Logger.error("[encode] %s [%s - %s]: %s", src, trim_start, trim_end, exc)
        return False
    else:
        return result.returncode == 0


def encode_image(src: Path, dst: Path, fmt: str) -> bool:
    """Encode to JPEG-XML using cjxl."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "jpeg":
        cmd = ["cjxl", str(src), str(dst), "--effort", "7", "--num_threads=0"]
    else:
        cmd = ["cjxl", str(src), str(dst), "-q", "90", "--effort", "7", "--num_threads=0"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=600)
        Logger.debug(f"[cjxl] {src} -> {dst}\n{result.stdout}\n{result.stderr}")
    except (subprocess.TimeoutExpired, OSError) as exc:
        Logger.debug("[cjxl] %s -> %s: %s", src, dst, exc)
        return False
    else:
        return result.returncode == 0


def copy_metadata(src: Path, dst: Path) -> bool:
    """Copy all metadata from src to dst using exiftool.

    Used for non-JPEG image sources where cjxl does not guarantee EXIF/XMP
    preservation.
    Returns True on success.
    """
    cmd = [
        "exiftool",
        "-overwrite_original",  # no _original backup file left behind
        "-preserve",  # preserve dst file timestamps
        "-TagsFromFile", str(src),  # copy all metadata tags from src
        "-All:All",  # copy every tag group verbatim
        str(dst),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
        Logger.debug("[exiftool] %s -> %s\n%s\n%s", src, dst, result.stdout, result.stderr)
    except (subprocess.TimeoutExpired, OSError) as exc:
        Logger.error("[exiftool] %s -> %s: %s", src, dst, exc)
        return False
    else:
        return result.returncode == 0


