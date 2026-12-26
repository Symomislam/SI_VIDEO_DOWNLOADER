
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"

load_dotenv(ENV_FILE)

@dataclass(frozen=True)
class Settings:
    bot_token: str
    owner_id: int
    database_path: Path
    storage_path: Path
    download_path: Path
    temp_path: Path
    default_language: str

def get_settings(require_token=False):
    token = os.getenv("BOT_TOKEN", "").strip()
    owner_raw = os.getenv("OWNER_ID", "0").strip()

    try:
        owner_id = int(owner_raw)
    except ValueError:
        raise ValueError("OWNER_ID must be a valid integer")

    if require_token and not token:
        raise ValueError("BOT_TOKEN is missing from .env")

    if token and ":" not in token:
        raise ValueError("BOT_TOKEN format appears invalid")

    language = os.getenv("DEFAULT_LANGUAGE", "bn").strip().lower()
    if language not in ("bn", "en"):
        raise ValueError("DEFAULT_LANGUAGE must be bn or en")

    return Settings(
        bot_token=token,
        owner_id=owner_id,
        database_path=ROOT / "database" / "si_video_downloader.db",
        storage_path=ROOT / "storage",
        download_path=ROOT / "storage" / "downloads",
        temp_path=ROOT / "storage" / "temp",
        default_language=language,
    )
