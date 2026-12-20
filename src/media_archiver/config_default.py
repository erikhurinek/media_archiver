CONFIG_DEFAULT = """
[[hwaccel]]
name = "none"
decode_flags = []
encoder = "libx265"
quality_flags = ["-crf", "28", "-preset", "medium"]

[[hwaccel]]
name = "nvidia"
decode_flags = ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
encoder = "hevc_nvenc"
quality_flags = ["-rc", "vbr", "-cq", "28", "-preset", "p4"]

[[hwaccel]]
name = "amd"
decode_flags = []
encoder = "hevc_amf"
quality_flags = ["-quality", "balanced", "-qp_i", "28", "-qp_p", "28"]

[[hwaccel]]
name = "intel"
decode_flags = ["-hwaccel", "qsv"]
encoder = "hevc_qsv"
quality_flags = ["-global_quality", "28", "-preset", "medium"]

[[hwaccel]]
name = "vaapi"
decode_flags = ["-hwaccel", "vaapi", "-hwaccel_device", "/dev/dri/renderD128", "-hwaccel_output_format", "vaapi"]
encoder = "hevc_vaapi"
quality_flags = ["-rc_mode", "CQP", "-qp", "28"]

[[hwaccel]]
name = "videotoolbox"
decode_flags = ["-hwaccel", "videotoolbox"]
encoder = "hevc_videotoolbox"
quality_flags = ["-q:v", "50", "-tag:v", "hvc1"]

[general]
video_extensions = ["mp4", "mkv", "avi", "mov", "wmv", "flv", "webm", "mpg", "mpeg", "ts", "m2ts"]
image_extensions = ["jpg", "jpeg", "png", "gif", "bmp", "tiff", "tif", "webp", "heic", "heif", "avif", "jxl"]
target_video_extension = "mkv"
target_image_extension = "jxl"
passthrough_video_codecs = ["hevc", "av1"]
passthrough_audio_codecs = ["opus"]
passthrough_image_formats = ["jxl", "avif"]
last_id_data_file = "last.json"
default_accel = "none"

required_binaries = ["ffmpeg", "ffprobe", "cjxl", "exiftool"]

log_dir = "logs"
log_success = "success.log"
log_error = "error.log"
log_debug = "debug.log"
"""
