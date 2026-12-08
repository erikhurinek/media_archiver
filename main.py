from src.media_archiver.logger import Logger
from src.media_archiver.main import main

if __name__ == "__main__":
    Logger.init()

    try:
        main()
    except Exception as e:
        Logger.error("An unexpected error occurred: %s", e)
        raise
    finally:
        Logger.close()
