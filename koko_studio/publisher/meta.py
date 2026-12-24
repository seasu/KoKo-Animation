"""Meta Graph API publisher for Facebook Page Reels (with IG cross-post) & Threads."""

from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Any

from koko_studio.publish_schema import PlatformPostSpec

GRAPH_API_VERSION = "v22.0"


def _unix_timestamp(iso_str: str) -> int | None:
    if not iso_str:
        return None
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    return int(dt.timestamp())


def publish_facebook_reel(
    public_video_url: str,
    spec: PlatformPostSpec,
    publish_at_iso: str = "",
    video_path: str | Path | None = None,
) -> dict[str, str]:
    """Publish or schedule a 9:16 Reel to a Facebook Page via Meta Graph API.

    Supports direct binary upload to rupload.facebook.com when `video_path` is given
    (zero external R2/S3 hosting required!), or hosted URL transfer via `public_video_url`.
    """
    from pathlib import Path
    import requests  # type: ignore

    page_id = os.environ.get("META_PAGE_ID", "")
    access_token = os.environ.get("META_PAGE_ACCESS_TOKEN", "")
    if not (page_id and access_token):
        raise RuntimeError("Missing Meta Page secrets (META_PAGE_ID, META_PAGE_ACCESS_TOKEN).")

    base = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{page_id}/video_reels"
    # Step 1: Initialize upload session
    init_resp = requests.post(
        base,
        data={"upload_phase": "start", "access_token": access_token},
        timeout=30,
    )
    init_resp.raise_for_status()
    video_id = init_resp.json()["video_id"]

    # Step 2: Direct binary upload (preferred, no R2 needed) or hosted URL transfer
    upload_url = f"https://rupload.facebook.com/video-upload/{GRAPH_API_VERSION}/{video_id}"
    if video_path is not None and Path(video_path).exists():
        raw_bytes = Path(video_path).read_bytes()
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {access_token}",
                "offset": "0",
                "file_size": str(len(raw_bytes)),
            },
            data=raw_bytes,
            timeout=180,
        )
    elif public_video_url:
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {access_token}",
                "file_url": public_video_url,
            },
            timeout=120,
        )
    else:
        raise RuntimeError("Either video_path or public_video_url is required for Facebook Reels upload.")
    up_resp.raise_for_status()

    # Step 3: Finish & publish (or schedule if > 10 min in future)
    finish_data: dict[str, Any] = {
        "upload_phase": "finish",
        "video_id": video_id,
        "description": spec.formatted_text(),
        "access_token": access_token,
    }
    sched_ts = _unix_timestamp(publish_at_iso)
    if sched_ts and sched_ts > int(time.time()) + 660:
        finish_data["video_state"] = "SCHEDULED"
        finish_data["scheduled_publish_time"] = sched_ts
    else:
        finish_data["video_state"] = "PUBLISHED" if spec.privacy == "public" else "DRAFT"

    fin_resp = requests.post(base, data=finish_data, timeout=60)
    fin_resp.raise_for_status()
    return {"post_id": str(video_id), "url": f"https://www.facebook.com/reel/{video_id}"}


def publish_threads_video(
    public_video_url: str,
    spec: PlatformPostSpec,
    poll_timeout_sec: int = 120,
) -> dict[str, str]:
    """Publish a 9:16 video post to Threads via official Meta Threads API."""
    import requests  # type: ignore

    user_id = os.environ.get("THREADS_USER_ID", "")
    access_token = os.environ.get("THREADS_ACCESS_TOKEN", "")
    if not (user_id and access_token):
        raise RuntimeError("Missing Threads secrets (THREADS_USER_ID, THREADS_ACCESS_TOKEN).")

    base = f"https://graph.threads.net/v1.0/{user_id}"
    create_resp = requests.post(
        f"{base}/threads",
        data={
            "media_type": "VIDEO",
            "video_url": public_video_url,
            "text": spec.formatted_text()[:500],
            "access_token": access_token,
        },
        timeout=30,
    )
    create_resp.raise_for_status()
    creation_id = create_resp.json()["id"]

    # Poll until container finishes processing
    deadline = time.time() + poll_timeout_sec
    while time.time() < deadline:
        st_resp = requests.get(
            f"https://graph.threads.net/v1.0/{creation_id}",
            params={"fields": "status", "access_token": access_token},
            timeout=20,
        )
        st_resp.raise_for_status()
        status = st_resp.json().get("status", "")
        if status == "FINISHED":
            break
        if status == "ERROR":
            raise RuntimeError(f"Threads container failed: {st_resp.text}")
        time.sleep(4)

    pub_resp = requests.post(
        f"{base}/threads_publish",
        data={"creation_id": creation_id, "access_token": access_token},
        timeout=30,
    )
    pub_resp.raise_for_status()
    post_id = pub_resp.json()["id"]
    return {"post_id": str(post_id), "url": f"https://www.threads.net/t/{post_id}"}
