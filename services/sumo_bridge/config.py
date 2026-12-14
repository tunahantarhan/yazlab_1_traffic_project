import os
from dataclasses import dataclass
from pathlib import Path

import yaml

# docker içinde PROJECT_ROOT=/app verilir, lokalde repo kökü kullanılır
PROJECT_ROOT = Path(os.environ.get("PROJECT_ROOT", Path(__file__).resolve().parents[2]))


@dataclass
class KafkaConfig:
    bootstrap: str
    topic_raw: str
    topic_control: str
    topic_actions: str


def load_dotenv(path=PROJECT_ROOT / ".env"):
    # docker dışında çalışırken .env değerleri sadece ortamda yoksa alınır
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def load_settings():
    path = Path(os.environ.get("SETTINGS_PATH", PROJECT_ROOT / "config" / "settings.yaml"))
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_kafka_config():
    return KafkaConfig(
        bootstrap=os.environ["KAFKA_BOOTSTRAP"],
        topic_raw=os.environ["KAFKA_TOPIC_RAW"],
        topic_control=os.environ["KAFKA_TOPIC_CONTROL"],
        topic_actions=os.environ["KAFKA_TOPIC_ACTIONS"],
    )


def resolve_path(value):
    # settings içindeki göreli yollar proje köküne göre çözülür
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path
