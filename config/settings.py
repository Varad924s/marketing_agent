import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    SERPER_API_KEY: str = os.getenv("SERPER_API_KEY", "")
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")

    MASTODON_INSTANCE: str = os.getenv(
        "MASTODON_INSTANCE", "https://mastodon.social"
    )

    MASTODON_TOKEN: str = os.getenv("MASTODON_TOKEN", "")

    FLASK_DEBUG: bool = os.getenv(
        "FLASK_DEBUG", "False"
    ).lower() in ["true", "1", "yes"]

    PORT: int = int(os.getenv("PORT", 5000))


config = Config()