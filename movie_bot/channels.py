import json
import os

DB_FILE = "movies_db.json"
MAX_CHANNELS = 5


def _load() -> dict:
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_channels() -> list:
    """[{"title": "Kanal nomi", "url": "https://t.me/...", "chat_id": "@..."}]"""
    return _load().get("channels", [])


def add_channel(title: str, url: str, chat_id: str) -> str | None:
    """Kanal qo'shadi. Limit oshsa None qaytaradi."""
    data = _load()
    channels = data.get("channels", [])
    if len(channels) >= MAX_CHANNELS:
        return None
    # Takrorlanishni tekshirish
    if any(c["chat_id"] == chat_id for c in channels):
        return "exists"
    channels.append({"title": title, "url": url, "chat_id": chat_id})
    data["channels"] = channels
    _save(data)
    return "ok"


def remove_channel(index: int) -> bool:
    data = _load()
    channels = data.get("channels", [])
    if index < 0 or index >= len(channels):
        return False
    channels.pop(index)
    data["channels"] = channels
    _save(data)
    return True
