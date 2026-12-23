"""X.com (Twitter) Free Tier native video publisher + anti-throttling reply-link flow."""

from __future__ import annotations

import os
import re
from pathlib import Path

from koko_studio.publish_schema import PlatformPostSpec

URL_RE = re.compile(r"https?://\S+")


def build_x_post_and_reply(spec: PlatformPostSpec, youtube_url: str = "") -> tuple[str, str]:
    """Build algorithm-friendly X post pair:

    1. Main post: native MP4 + short copy with NO external URLs (prevents reach penalty).
    2. Optional reply tweet: YouTube link for traffic conversion.
    """
    main_text = URL_RE.sub("", spec.formatted_text()).strip()
    if len(main_text) > 275:
        main_text = main_text[:272].rstrip() + "..."

    reply_text = ""
    if youtube_url.strip():
        reply_text = f"フル版はこちら（YouTube 16:9）👇\n{youtube_url.strip()}"
    return main_text, reply_text


def publish_x_video(
    video_path: str | Path,
    spec: PlatformPostSpec,
    youtube_url: str = "",
) -> dict[str, str]:
    """Upload native MP4 via X v1.1 chunked upload and publish via v2 + reply link."""
    import tweepy  # type: ignore

    api_key = os.environ.get("X_API_KEY", "")
    api_secret = os.environ.get("X_API_SECRET", "")
    access_token = os.environ.get("X_ACCESS_TOKEN", "")
    access_secret = os.environ.get("X_ACCESS_SECRET", "")
    if not (api_key and api_secret and access_token and access_secret):
        raise RuntimeError(
            "Missing X.com secrets (X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_SECRET)."
        )

    auth = tweepy.OAuth1UserHandler(api_key, api_secret, access_token, access_secret)
    api_v1 = tweepy.API(auth)
    client_v2 = tweepy.Client(
        consumer_key=api_key,
        consumer_secret=api_secret,
        access_token=access_token,
        access_token_secret=access_secret,
    )

    media = api_v1.media_upload(
        filename=str(video_path),
        media_category="tweet_video",
        chunked=True,
    )
    main_text, reply_text = build_x_post_and_reply(spec, youtube_url=youtube_url)
    tweet = client_v2.create_tweet(text=main_text, media_ids=[media.media_id])
    tweet_id = str(tweet.data["id"])

    reply_id = ""
    if reply_text:
        rep = client_v2.create_tweet(text=reply_text, in_reply_to_tweet_id=tweet_id)
        reply_id = str(rep.data["id"])

    return {"post_id": tweet_id, "url": f"https://x.com/i/status/{tweet_id}", "reply_id": reply_id}
