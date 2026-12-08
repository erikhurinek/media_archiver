import json
import subprocess
from pathlib import Path

from src.media_archiver.logger import Logger


def probe_image_format(path: Path) -> str | None:  # noqa: C901, PLR0911 Ignore complexity and number of returns
    """Check the image header bytes to determine the image format."""
    try:
        with path.open("rb") as f:
            header = f.read(32)
    except OSError:
        return None

    if header[:2] == b"\xff\xd8":
        return "jpeg"
    if header[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if header[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if header[:2] == b"BM":
        return "bmp"
    if header[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    if header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand in (b"avif", b"avis"):
            return "avif"
        if brand in (b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1"):
            return "heic"
    if header[:2] == b"\xff\x0a":  # raw JXL codestream
        return "jxl"
    if header[:12] == b"\x00\x00\x00\x0cJXL \r\n\x87\n":  # ISOBMFF JXL container
        return "jxl"
    return None


def probe_audio_video_codecs(path: Path) -> tuple[str | None, str | None, bool]:
    """Check the media file to determine the audio and video codecs."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", "stream=codec_name,codec_type",
        "-of", "json",
        str(path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30,)
        Logger.debug("[probe] %s\n%s\n%s", path, result.stdout, result.stderr)
        streams = json.loads(result.stdout).get("streams", [])
    except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as exc:
        Logger.error("[probe] %s: %s", path, exc)
        return None, None, False

    v_codec = a_codec = None
    for s in streams:
        if s.get("codec_type") == "video" and v_codec is None:
            v_codec = s.get("codec_name", "").lower()
        elif s.get("codec_type") == "audio" and a_codec is None:
            a_codec = s.get("codec_name", "").lower()
    return v_codec, a_codec, True


def probe_black_frames(path: Path, min_duration: float = 0.1,
                       pixel_threshold: float = 0.1) -> tuple[float | None, float | None]:
    """Detect black frames in a video file using ffprobe's blackdetect filter."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", "frame_tags=lavfi.black_start,lavfi.black_end",
        "-of", "json",
        "-f", "lavfi",
        f"amovie={path}:s=v,blackdetect=d={min_duration}:pix_th={pixel_threshold}",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        Logger.debug("[blackdetect] %s\n%s\n%s", path, result.stdout, result.stderr)
        data = json.loads(result.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as exc:
        Logger.error("[blackdetect] %s: %s", path, exc)
        return None, None

    starts = []
    ends = []
    for frame in data.get("frames", []):
        tags = frame.get("tags", {})
        if "lavfi.black_start" in tags:
            starts.append(float(tags["lavfi.black_start"]))
        if "lavfi.black_end" in tags:
            ends.append(float(tags["lavfi.black_end"]))

    if not starts:
        Logger.debug("[blackdetect] %s: no black frames detected", path)
        return None, None

    segments = list(zip(starts, ends, strict=True)) if ends else [(starts[0], None)]
    content_start = segments[0][1] if segments[0][0] < 0.5 and segments[0][1] is not None else None
    content_end = segments[-1][0] if len(segments) > 1 or content_start is None else None

    Logger.debug("[blackdetect] %s: content_start=%s, content_end=%s", path, content_start, content_end)
    return content_start, content_end

