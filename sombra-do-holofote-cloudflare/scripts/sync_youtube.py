#!/usr/bin/env python3
"""Sincroniza automaticamente os documentários e Shorts do Sombra do Holofote via YouTube Data API v3."""

import datetime
import json
import os
import re
import sys
import urllib.parse
import urllib.request

CHANNEL_ID = os.environ.get("YOUTUBE_CHANNEL_ID", "UCkfTNU7T5mUPF2XICoclcLw")
API_KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "episodios.json")

MONTHS_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def api_get(endpoint: str, params: dict) -> dict:
    params["key"] = API_KEY
    url = f"https://www.googleapis.com/youtube/v3/{endpoint}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_iso_duration(iso_str: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_str or "")
    if not m:
        return 0
    h = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return h * 3600 + mins * 60 + s


def format_duration(sec: int) -> str:
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def format_date_pt(iso_date: str) -> tuple[str, str]:
    dt = datetime.datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
    return dt.strftime("%Y-%m-%d"), f"{dt.day:02d} {MONTHS_PT[dt.month - 1]} {dt.year}"


def format_subs(count: int) -> str:
    if count >= 1_000_000:
        return f"{count / 1_000_000:.2f}".replace(".", ",") + "M"
    if count >= 1_000:
        return f"{count / 1_000:.2f}".replace(".", ",") + "K"
    return str(count)


def extract_chapters(description: str) -> list[dict]:
    chapters = []
    for line in (description or "").splitlines():
        m = re.match(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{2})\s+[-–—•]?\s*(.+)$", line.strip())
        if m:
            h = int(m.group(1) or 0)
            mins = int(m.group(2))
            secs = int(m.group(3))
            title = m.group(4).strip()
            chapters.append({"title": title, "sec": h * 3600 + mins * 60 + secs})
    return chapters


def extract_synopsis(description: str) -> str:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", description or "") if p.strip()]
    clean = []
    for p in paragraphs:
        upper = p.upper()
        if any(k in upper for k in ("CAPÍTULOS", "CAPITULOS", "FONTES", "NOTA EDITORIAL", "ERRATA")):
            break
        clean.append(re.sub(r"\s+", " ", p))
        if len(" ".join(clean)) >= 260:
            break
    text = " ".join(clean)
    return text[:340].rsplit(" ", 1)[0] + "..." if len(text) > 345 else text


def infer_categories(title: str, description: str) -> list[str]:
    blob = f"{title} {description}".lower()
    cats = []
    if any(k in blob for k in ("sbt", "silvio santos", "ratinho", "praça é nossa", "gugu", "casa dos artistas")):
        cats.append("SBT")
    if any(k in blob for k in ("globo", "trapalhões", "escolinha", "casseta", "faustão", "boni")):
        cats.append("Globo")
    if any(k in blob for k in ("redetv", "band", "pânico", "cqc", "manchete", "record")):
        cats.append("RedeTV! & Band")
    if any(k in blob for k in ("pânico", "trapalhões", "praça é nossa", "escolinha", "casseta", "humor", "comédia")):
        cats.append("Humor & Bastidores")
    if any(k in blob for k in ("guerra", "confronto", "audiência", "ibope", "quase perdeu", "trono")):
        cats.append("Guerras da TV")
    return cats or ["Humor & Bastidores"]


def main() -> int:
    if not API_KEY:
        print("YOUTUBE_API_KEY não configurada; mantendo episodios.json atual.", file=sys.stderr)
        return 0

    ch_data = api_get("channels", {"part": "contentDetails,statistics", "id": CHANNEL_ID})
    items = ch_data.get("items", [])
    if not items:
        raise RuntimeError(f"Canal não encontrado: {CHANNEL_ID}")

    uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    subs_count = int(items[0].get("statistics", {}).get("subscriberCount", 0))

    video_ids = []
    page_token = None
    while len(video_ids) < 100:
        params = {"part": "contentDetails", "playlistId": uploads_id, "maxResults": 50}
        if page_token:
            params["pageToken"] = page_token
        pl = api_get("playlistItems", params)
        for it in pl.get("items", []):
            vid = it["contentDetails"]["videoId"]
            if vid not in video_ids:
                video_ids.append(vid)
        page_token = pl.get("nextPageToken")
        if not page_token:
            break

    episodes = []
    shorts = []

    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        vdata = api_get("videos", {"part": "snippet,contentDetails,statistics", "id": ",".join(batch)})
        for v in vdata.get("items", []):
            vid = v["id"]
            snip = v["snippet"]
            stats = v.get("statistics", {})
            dur_sec = parse_iso_duration(v["contentDetails"].get("duration", ""))
            title = snip.get("title", "").strip()
            desc = snip.get("description", "")
            thumbs = snip.get("thumbnails", {})
            thumb = (
                thumbs.get("maxres", {}).get("url")
                or thumbs.get("standard", {}).get("url")
                or thumbs.get("high", {}).get("url")
                or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            )
            pub_iso, pub_label = format_date_pt(snip.get("publishedAt", "2026-01-01T00:00:00Z"))

            if dur_sec <= 180 or "#shorts" in title.lower() or "#shorts" in desc.lower():
                shorts.append(
                    {
                        "id": vid,
                        "title": title,
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "thumb": thumb,
                        "duration": format_duration(dur_sec),
                    }
                )
            else:
                chapters = extract_chapters(desc)
                if not chapters:
                    chapters = [{"title": "Episódio Completo", "sec": 0}]
                episodes.append(
                    {
                        "id": vid,
                        "title": title,
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "thumb": thumb,
                        "durationSec": dur_sec,
                        "durationLabel": format_duration(dur_sec),
                        "views": int(stats.get("viewCount", 0)),
                        "likes": int(stats.get("likeCount", 0)),
                        "publishedAt": pub_iso,
                        "publishedLabel": pub_label,
                        "categories": infer_categories(title, desc),
                        "synopsis": extract_synopsis(desc),
                        "chapters": chapters,
                    }
                )

    payload = {
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "channel": {
            "id": CHANNEL_ID,
            "handle": "@SombradoHolofote",
            "subscribersLabel": format_subs(subs_count) if subs_count else "5,11K",
        },
        "episodes": episodes,
        "shorts": shorts[:8],
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Sincronizado: {len(episodes)} documentários e {len(shorts)} Shorts.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
