"""YouTube Data API v3 publisher (16:9 + 9:16 Shorts + native publishAt schedule)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from koko_studio.publish_schema import PlatformPostSpec


def build_youtube_metadata(
    spec: PlatformPostSpec,
    publish_at_iso: str = "",
    category_id: str = "1",  # 1 = Film & Animation
) -> dict[str, Any]:
    """Build YouTube Data API v3 videos.insert body with safe schedule handling."""
    from datetime import datetime, timezone

    # Only set YouTube native publishAt when the scheduled timestamp is strictly in the future
    # (YouTube API rejects past publishAt with invalidPublishAt)
    use_schedule = False
    if publish_at_iso:
        try:
            dt = datetime.fromisoformat(publish_at_iso.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            use_schedule = dt > datetime.now(timezone.utc)
        except ValueError:
            use_schedule = False

    status: dict[str, Any] = {
        "privacyStatus": "private" if use_schedule else spec.privacy,
        "selfDeclaredMadeForKids": False,
    }
    if use_schedule:
        status["publishAt"] = publish_at_iso

    return {
        "snippet": {
            "title": spec.title[:100],
            "description": spec.formatted_text(),
            "tags": [t.lstrip("#") for t in spec.hashtags][:25],
            "categoryId": category_id,
        },
        "status": status,
    }


def download_gdrive_file(file_id: str, dest: str | Path) -> Path:
    """Download a public Google Drive file (supports large files with virus-scan confirm token)."""
    import re
    import requests  # type: ignore

    out_path = Path(dest)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    base_url = "https://drive.usercontent.google.com/download"
    params = {"id": file_id, "export": "download", "confirm": "t"}
    resp = session.get(base_url, params=params, stream=True, timeout=120)
    resp.raise_for_status()

    # Fallback if Google returned an HTML confirmation interstitial
    ctype = resp.headers.get("content-type", "").lower()
    if "text/html" in ctype:
        html = resp.text
        m_uuid = re.search(r'name="uuid"\s+value="([^"]+)"', html)
        if m_uuid:
            params["uuid"] = m_uuid.group(1)
            resp = session.get(base_url, params=params, stream=True, timeout=120)
            resp.raise_for_status()

    with out_path.open("wb") as f:
        for chunk in resp.iter_content(chunk_size=1024 * 1024):
            if chunk:
                f.write(chunk)
    return out_path


def upload_youtube_captions(
    video_id: str,
    caption_path: str | Path,
    language: str = "zh-Hant",
    name: str = "繁體中文／English",
) -> dict[str, str]:
    """Attach (or replace) an .srt CC caption track on an existing YouTube video (requires youtube.force-ssl)."""
    from google.oauth2.credentials import Credentials  # type: ignore
    from googleapiclient.discovery import build  # type: ignore
    from googleapiclient.http import MediaFileUpload  # type: ignore

    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "")
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "")
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "")
    if not (client_id and client_secret and refresh_token):
        raise RuntimeError("Missing YouTube OAuth secrets.")

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
    )
    youtube = build("youtube", "v3", credentials=creds)

    # Check if an identical language track already exists so we update instead of duplicating
    existing = youtube.captions().list(part="snippet", videoId=video_id).execute().get("items", [])
    match_id = next((c["id"] for c in existing if c["snippet"].get("language") == language), "")
    media = MediaFileUpload(str(caption_path), mimetype="application/octet-stream")
    if match_id:
        res = youtube.captions().update(
            part="snippet",
            body={"id": match_id, "snippet": {"isDraft": False}},
            media_body=media,
        ).execute()
        return {"caption_id": res["id"], "action": "updated", "video_id": video_id, "language": language}

    res = youtube.captions().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": video_id,
                "language": language,
                "name": name,
                "isDraft": False,
            }
        },
        media_body=media,
    ).execute()
    return {"caption_id": res["id"], "action": "inserted", "video_id": video_id, "language": language}


def upload_youtube_video(
    video_path: str | Path,
    spec: PlatformPostSpec,
    publish_at_iso: str = "",
    thumbnail_path: str | Path | None = None,
    playlist_id: str = "",
    category_id: str = "1",
    caption_path: str | Path | None = None,
    caption_lang: str = "zh-Hant",
) -> dict[str, str]:
    """Upload MP4 to YouTube using OAuth2 refresh token from environment secrets."""
    from google.oauth2.credentials import Credentials  # type: ignore
    from googleapiclient.discovery import build  # type: ignore
    from googleapiclient.http import MediaFileUpload  # type: ignore

    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "")
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "")
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "")
    if not (client_id and client_secret and refresh_token):
        raise RuntimeError(
            "Missing YouTube OAuth secrets (YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN)."
        )

    # Omit explicit scopes so Google honors all scopes granted to the refresh token
    # (works seamlessly for both legacy youtube.upload+youtube and new youtube.upload+youtube.force-ssl tokens)
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
    )
    youtube = build("youtube", "v3", credentials=creds)
    body = build_youtube_metadata(spec, publish_at_iso=publish_at_iso, category_id=category_id or "1")

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True, chunksize=4 * 1024 * 1024)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]
    if thumbnail_path and Path(thumbnail_path).exists():
        t_path = Path(thumbnail_path)
        t_mime = "image/jpeg" if t_path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(str(t_path), mimetype=t_mime),
        ).execute()

    if caption_path and Path(caption_path).exists():
        try:
            youtube.captions().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "language": caption_lang or "zh-Hant",
                        "name": "繁體中文／English",
                        "isDraft": False,
                    }
                },
                media_body=MediaFileUpload(str(caption_path), mimetype="application/octet-stream"),
            ).execute()
            print(f"[YouTube] Uploaded CC captions ({caption_lang}) -> {video_id}")
        except Exception as e:
            print(f"[YouTube] Caption upload skipped (check youtube.force-ssl scope): {e}")

    if playlist_id:
        youtube.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id},
                }
            },
        ).execute()

    return {"post_id": video_id, "url": f"https://www.youtube.com/watch?v={video_id}"}
