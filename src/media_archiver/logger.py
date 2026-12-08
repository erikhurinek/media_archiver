import logging
from pathlib import Path
from typing import ClassVar

from src.media_archiver.config import Config


class Logger:
    """Logger providing error, success, and verbose logs."""

    _loggers: ClassVar[dict[str, logging.Logger]] = {}
    _initialized: ClassVar[bool] = False

    @classmethod
    def init(cls) -> None:
        """Default constructor."""
        if cls._initialized:
            return

        root = Config.root()
        data = Config.data()
        log_dir = root / data.log_dir

        if not log_dir.exists():
            log_dir.mkdir(parents=True, exist_ok=True)

        cls._loggers: dict[str, logging.Logger] = {}
        for (file, level) in [(data.log_success, logging.INFO),
                              (data.log_error, logging.WARNING),
                              (data.log_debug, logging.DEBUG),
                             ]:
            cls._loggers[file] = cls._create_file_logger(file, log_dir / file, level)

        cls._loggers["stdout"] = cls._create_stdout_logger("stdout", logging.INFO)

        cls._initialized = True

    @classmethod
    def _create_file_logger(cls, name: str, path: Path, level: int) -> logging.Logger:
        logger = logging.getLogger(name)
        logger.setLevel(level)
        formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False
        return logger

    @classmethod
    def _create_stdout_logger(cls, name: str, level: int) -> logging.Logger:
        logger = logging.getLogger(name)
        logger.setLevel(level)
        handler = logging.StreamHandler()
        logger.addHandler(handler)
        logger.propagate = False
        return logger

    @classmethod
    def _get_logger(cls, name: str) -> logging.Logger:
        if not cls._initialized:
            cls.init()
        return cls._loggers[name]

    @classmethod
    def stdout(cls, msg: str, *args: object) -> None:
        """Log a message to the success log."""
        cls._get_logger("stdout").info(msg, *args)
        cls._get_logger(Config.data().log_debug).info(msg, *args)

    @classmethod
    def log(cls, msg: str, *args: object) -> None:
        """Log a success message."""
        cls._get_logger(Config.data().log_success).info(msg, *args)
        cls._get_logger(Config.data().log_debug).info(msg, *args)

    @classmethod
    def error(cls, msg: str, *args: object) -> None:
        """Log an error message."""
        cls._get_logger(Config.data().log_error).warning(msg, *args)
        cls._get_logger(Config.data().log_debug).warning(msg, *args)

    @classmethod
    def debug(cls, msg: str, *args: object) -> None:
        """Log a debug message."""
        cls._get_logger(Config.data().log_debug).debug(msg, *args)
        cls._get_logger(Config.data().log_success).debug(msg, *args)

    @classmethod
    def close(cls) -> None:
        """Close all loggers."""
        for logger in cls._loggers.values():
            for handler in logger.handlers:
                handler.flush()
                handler.close()
                logger.removeHandler(handler)
        cls._initialized = False

