"""Bluesky AT Protocol native MP4 video publisher (100% free, zero app review)."""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path

from koko_studio.publish_schema import PlatformPostSpec


def publish_bluesky_video(
    video_path: str | Path,
    spec: PlatformPostSpec,
    poll_timeout_sec: int = 120,
) -> dict[str, str]:
    """Upload MP4 (<=60s) to Bluesky via AT Protocol and publish feed post."""
    import requests  # type: ignore

    handle = os.environ.get("BLUESKY_HANDLE", "")
    app_password = os.environ.get("BLUESKY_APP_PASSWORD", "")
    if not (handle and app_password):
        raise RuntimeError("Missing Bluesky secrets (BLUESKY_HANDLE, BLUESKY_APP_PASSWORD).")

    pds = "https://bsky.social"
    sess = requests.post(
        f"{pds}/xrpc/com.atproto.server.createSession",
        json={"identifier": handle, "password": app_password},
        timeout=20,
    )
    sess.raise_for_status()
    sess_data = sess.json()
    did = sess_data["did"]
    jwt = sess_data["accessJwt"]

    # Request service auth token for video.bsky.app
    svc = requests.get(
        f"{pds}/xrpc/com.atproto.server.getServiceAuth",
        params={"aud": f"did:web:{pds.split('://')[1]}", "lxm": "com.atproto.repo.uploadBlob"},
        headers={"Authorization": f"Bearer {jwt}"},
        timeout=20,
    )
    svc.raise_for_status()
    video_token = svc.json()["token"]

    video_bytes = Path(video_path).read_bytes()
    up = requests.post(
        "https://video.bsky.app/xrpc/app.bsky.video.uploadVideo",
        params={"did": did, "name": Path(video_path).name},
        headers={"Authorization": f"Bearer {video_token}", "Content-Type": "video/mp4"},
        data=video_bytes,
        timeout=120,
    )
    up.raise_for_status()
    job_id = up.json()["jobId"]

    blob = None
    deadline = time.time() + poll_timeout_sec
    while time.time() < deadline:
        st = requests.get(
            "https://video.bsky.app/xrpc/app.bsky.video.getJobStatus",
            params={"jobId": job_id},
            headers={"Authorization": f"Bearer {video_token}"},
            timeout=20,
        )
        st.raise_for_status()
        job = st.json().get("jobStatus", {})
        if job.get("blob"):
            blob = job["blob"]
            break
        if job.get("state") == "JOB_STATE_FAILED":
            raise RuntimeError(f"Bluesky video job failed: {job}")
        time.sleep(3)

    if not blob:
        raise TimeoutError("Timed out waiting for Bluesky video processing.")

    post_record = {
        "$type": "app.bsky.feed.post",
        "text": spec.formatted_text()[:300],
        "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "embed": {"$type": "app.bsky.embed.video", "video": blob},
    }
    pub = requests.post(
        f"{pds}/xrpc/com.atproto.repo.createRecord",
        headers={"Authorization": f"Bearer {jwt}"},
        json={"repo": did, "collection": "app.bsky.feed.post", "record": post_record},
        timeout=20,
    )
    pub.raise_for_status()
    uri = pub.json()["uri"]
    rkey = uri.split("/")[-1]
    return {"post_id": rkey, "url": f"https://bsky.app/profile/{handle}/post/{rkey}"}
