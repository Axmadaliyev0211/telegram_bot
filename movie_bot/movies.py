import json
import os

DB_FILE = "movies_db.json"


def _load() -> dict:
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def next_code(data: dict) -> str:
    movies = {k: v for k, v in data.items() if k != "channels"}
    if not movies:
        return "001"
    last = max(int(k) for k in movies.keys())
    return str(last + 1).zfill(3)


def add_movie(title: str, file_id: str) -> str:
    data = _load()
    code = next_code(data)
    data[code] = {
        "title": title,
        "poster": None,
        "parts": [{"label": "1-qism", "file_id": file_id, "available": True}],
        "ratings": [],
        "year": None,
        "genre": None,
    }
    _save(data)
    return code


def add_part(code: str, file_id: str, available: bool = True) -> int:
    data = _load()
    parts = data[code]["parts"]
    part_num = len(parts) + 1
    parts.append({"label": f"{part_num}-qism", "file_id": file_id, "available": available})
    _save(data)
    return part_num


def add_offline_part(code: str) -> int:
    """Hali yuklanmagan (offline) qism qo'shadi."""
    data = _load()
    parts = data[code]["parts"]
    part_num = len(parts) + 1
    parts.append({"label": f"{part_num}-qism", "file_id": "", "available": False})
    _save(data)
    return part_num


def set_part_available(code: str, part_idx: int, file_id: str):
    """Offline qismni online qiladi."""
    data = _load()
    data[code]["parts"][part_idx]["file_id"] = file_id
    data[code]["parts"][part_idx]["available"] = True
    _save(data)


def delete_part(code: str, part_idx: int):
    data = _load()
    parts = data[code]["parts"]
    if 0 <= part_idx < len(parts):
        parts.pop(part_idx)
        # Labellarni qayta tartiblaymiz
        for i, p in enumerate(parts):
            p["label"] = f"{i+1}-qism"
        _save(data)


def add_rating(code: str, uid: int, stars: int):
    data = _load()
    ratings = data[code].setdefault("ratings", [])
    # Avvalgi bahoni yangilash
    for r in ratings:
        if r["uid"] == uid:
            r["stars"] = stars
            _save(data)
            return
    ratings.append({"uid": uid, "stars": stars})
    _save(data)


def get_rating(code: str) -> tuple[float, int]:
    """(o'rtacha, soni) qaytaradi."""
    movie = _load().get(code, {})
    ratings = movie.get("ratings", [])
    if not ratings:
        return 0.0, 0
    avg = sum(r["stars"] for r in ratings) / len(ratings)
    return round(avg, 1), len(ratings)


def toggle_favorite(uid: int, code: str) -> bool:
    """Sevimliga qo'shadi/olib tashlaydi. True = qo'shildi."""
    data = _load()
    favs = data.setdefault(f"fav_{uid}", [])
    if code in favs:
        favs.remove(code)
        _save(data)
        return False
    favs.append(code)
    _save(data)
    return True


def get_favorites(uid: int) -> list:
    return _load().get(f"fav_{uid}", [])


def update_info(code: str, year: str = None, genre: str = None):
    data = _load()
    if year:
        data[code]["year"] = year
    if genre:
        data[code]["genre"] = genre
    _save(data)


def get_movie(code: str) -> dict | None:
    return _load().get(code)


def get_all() -> dict:
    data = _load()
    return {k: v for k, v in data.items()
            if k != "channels" and not k.startswith("fav_")}


def delete_movie(code: str):
    data = _load()
    data.pop(code, None)
    _save(data)


def update_title(code: str, new_title: str):
    data = _load()
    if code in data:
        data[code]["title"] = new_title
        _save(data)


def update_poster(code: str, file_id: str):
    data = _load()
    if code in data:
        data[code]["poster"] = file_id
        _save(data)


def search_movies(query: str) -> dict:
    query = query.lower()
    return {
        code: m for code, m in get_all().items()
        if query in m["title"].lower()
        or query in (m.get("genre") or "").lower()
        or query == code
    }
