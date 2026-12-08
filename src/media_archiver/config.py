import argparse
import os
import tomllib
from functools import cache
from pathlib import Path

from pydantic import BaseModel, Field

from media_archiver.file_utils import FileIdFormat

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

    required_binaries: list[str]

    log_dir: str
    log_success: str
    log_error: str
    log_debug: str

    input_dir: Path | None = None
    output_dir: Path | None = None

    id_start: str = Field(default="0")
    id_resume: bool = Field(default=False)
    id_format: FileIdFormat = Field(default=FileIdFormat.DEC)
    id_length: int = Field(default=8)

    workers: int = Field(default=2)
    trim_black: bool = Field(default=False)
    accel: str = Field(default="none")


class Config:
    """Handles application configuration and constants."""

    @staticmethod
    @cache
    def root() -> Path:
        """Return the root directory of the application."""
        if "PROJECT_ROOT" in os.environ:
            return Path(os.environ["PROJECT_ROOT"]).resolve()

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
        root = Config.root()
        path = Config.root() / CONFIG_FILE_NAME

        if not path.is_file():
            msg = f"Configuration file '{CONFIG_FILE_NAME}' not found in {root}"
            raise FileNotFoundError(msg)

        with Path.open(path, "rb") as f:
            toml_data = tomllib.load(f)

        parser = argparse.ArgumentParser()
        parser.add_argument("input_dir", type=Path)
        parser.add_argument("output_dir", type=Path)
        parser.add_argument("--id-start", type=str, default=None)
        parser.add_argument("--id-resume", action="store_true", default=None)
        parser.add_argument("--id-format", choices=list(FileIdFormat), default=None)
        parser.add_argument("--id-length", type=int, default=None)
        parser.add_argument("--workers", type=int, default=None)
        parser.add_argument("--accel", choices=[a["name"] for a in toml_data["hwaccel"]], default=toml_data.get("default_accel"))
        parser.add_argument("--trim-black", action="store_true", default=None)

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


