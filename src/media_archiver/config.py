import argparse
import os
import sys
import tomllib
from functools import cache
from pathlib import Path

from pydantic import BaseModel, Field

from media_archiver.config_default import CONFIG_DEFAULT
from media_archiver.file_utils import FileIdFormat

# GitHub workflow will add a _version.py file with the current commit hash and version
# number. This will be bundled with the executable in PyInstaller.
# It is not present when compiling from source.
try:
    from media_archiver._version import __commit__, __version__
except ImportError:
    __version__, __commit__ = "dev", "unknown"

CONFIG_FILE_NAME = "config.toml"


class HWAccel(BaseModel):
    """Describes a hardware acceleration option."""

    name: str
    decode_flags: list[str]
    encoder: str
    quality_flags: list[str]


class ConfigData(BaseModel):
    """Describes the configuration data for the application."""

    hwaccel: list[HWAccel]
    video_extensions: list[str]
    image_extensions: list[str]
    target_video_extension: str
    target_image_extension: str
    passthrough_video_codecs: list[str]
    passthrough_audio_codecs: list[str]
    passthrough_image_formats: list[str]
    last_id_data_file: str
    default_accel: str

    no_image: bool = Field(default=False)
    no_video: bool = Field(default=False)
    no_exiftool_metadata: bool = Field(default=False)

    required_binaries: list[str]

    log_dir: str
    log_success: str
    log_error: str
    log_debug: str

    input_dir: Path | None = None
    output_dir: Path | None = None

    id_start: str | None = Field(default=None)
    id_resume: bool | None = Field(default=None)
    id_format: FileIdFormat | None = Field(default=None)
    id_length: int | None = Field(default=None)

    workers: int = Field(default=2)
    trim_black: bool = Field(default=False)
    accel: str = Field(default="none")


class Config:
    """Handles application configuration and constants."""

    @staticmethod
    def config_path() -> Path:
        """Return the path to the configuration file."""
        if env_path := os.environ.get("MEDIA_ARCHIVER_CONFIG"):
            return Path(env_path).expanduser()
        return Config.root() / CONFIG_FILE_NAME

    @staticmethod
    def _write_default() -> Path:
        """Write the default configuration file to the config path."""
        path = Config.config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with Path.open(path, "w", encoding="utf-8") as f:
            f.write(CONFIG_DEFAULT)
        return path

    @staticmethod
    @cache
    def root() -> Path:
        """Return the root directory of the application."""
        if "PROJECT_ROOT" in os.environ:
            return Path(os.environ["PROJECT_ROOT"]).resolve()

        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent

        current = Path(__file__).resolve().parent
        for parent in (current, *current.parents):
            if (parent / "pyproject.toml").is_file():
                return parent

        msg = "Could not determine project root"
        raise RuntimeError(msg)

    @staticmethod
    @cache
    def data() -> ConfigData:
        """Return the configuration data loaded from the TOML file."""
        path = Config.config_path()

        if not path.is_file():
            toml_data = tomllib.loads(CONFIG_DEFAULT)
        else:
            toml_data = tomllib.load(path.open("rb"))

        parser = argparse.ArgumentParser(
            prog="media_archiver",
            description="Media Archiver: Re-encodes and formats video and images, "
            "preserving directory structure and metadata.",
            epilog="Further configuration settings are specified in "
            f"{CONFIG_FILE_NAME}. The location of this file will be displayed "
            "on startup and created if it does not exist. ",
        )
        parser.add_argument(
            "input_dir",
            type=Path,
            help="Input directory containing media.",
        )
        parser.add_argument(
            "output_dir",
            type=Path,
            help="Output directory for processed media."
            "Will be created if it does not exist.",
        )
        parser.add_argument(
            "--id-start",
            type=str,
            default=None,
            help="Starting ID for file naming.",
        )
        parser.add_argument(
            "--id-resume",
            action="store_true",
            default=None,
            help="Resume ID from last processed file.",
        )
        parser.add_argument(
            "--id-format",
            choices=list(FileIdFormat),
            default=None,
            help="Format for file IDs.",
        )
        parser.add_argument(
            "--id-length",
            type=int,
            default=None,
            help="Padding length for file IDs.",
        )
        parser.add_argument(
            "--workers",
            type=int,
            default=None,
            help="Number of worker threads for processing.",
        )
        parser.add_argument(
            "--accel",
            choices=[a["name"] for a in toml_data["hwaccel"]],
            default=toml_data.get("default_accel"),
            help="Hardware acceleration option to use.",
        )
        parser.add_argument(
            "--trim-black",
            action="store_true",
            default=None,
            help="Trim black frames from the start and end of videos.",
        )
        parser.add_argument(
            "--no-image",
            action="store_true",
            default=None,
            help="Skip image processing.",
        )
        parser.add_argument(
            "--no-video",
            action="store_true",
            default=None,
            help="Skip video processing.",
        )
        parser.add_argument(
            "--no-exiftool-metadata",
            action="store_true",
            default=None,
            help="Skip metadata processing via exiftool.",
        )
        parser.add_argument(
            "-v",
            "--version",
            action="version",
            version=f"%(prog)s {__version__} ({__commit__})",
            help="Show program version and exit.",
        )

        args_data = {
            key: value
            for key, value in vars(parser.parse_args()).items()
            if value is not None
        }

        general_data = toml_data.get("general", {})
        base_data = {
            **{k: v for k, v in toml_data.items() if k != "general"},
            **general_data,
        }
        joined = base_data | args_data

        return ConfigData.model_validate(joined)
