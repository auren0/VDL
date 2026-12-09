"""Platform detection and link normalisation."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class Platform:
    name: str
    color: str
    hosts: tuple[str, ...]


PLATFORMS: tuple[Platform, ...] = (
    Platform("YouTube", "red", ("youtube.com", "youtu.be", "youtube-nocookie.com")),
    Platform("TikTok", "bright_magenta", ("tiktok.com",)),
    Platform("Instagram", "magenta", ("instagram.com", "instagr.am")),
    Platform("X", "white", ("x.com", "twitter.com", "t.co")),
    Platform("Facebook", "blue", ("facebook.com", "fb.watch", "fb.com")),
    Platform("Reddit", "orange3", ("reddit.com", "redd.it")),
    Platform("Vimeo", "cyan", ("vimeo.com",)),
    Platform("Twitch", "purple", ("twitch.tv",)),
    Platform("Pinterest", "red", ("pinterest.com", "pin.it")),
    Platform("Snapchat", "yellow", ("snapchat.com",)),
    Platform("LinkedIn", "bright_blue", ("linkedin.com",)),
    Platform("SoundCloud", "orange1", ("soundcloud.com",)),
    Platform("Bilibili", "bright_cyan", ("bilibili.com", "b23.tv")),
    Platform("Dailymotion", "blue", ("dailymotion.com", "dai.ly")),
    Platform("Rutube", "blue", ("rutube.ru",)),
    Platform("VK", "bright_blue", ("vk.com", "vkvideo.ru")),
    Platform("OK", "orange3", ("ok.ru",)),
    Platform("Kick", "green", ("kick.com",)),
    Platform("Tumblr", "blue", ("tumblr.com",)),
    Platform("Streamable", "cyan", ("streamable.com",)),
    Platform("Loom", "bright_violet", ("loom.com",)),
    Platform("Telegram", "cyan", ("t.me", "telegram.me")),
    Platform("BBC", "red", ("bbc.co.uk", "bbc.com")),
)


def normalize_url(raw: str) -> str:
    """Turn a pasted link into something yt-dlp understands."""
    value = raw.strip().strip("<>\"'")
    if not value:
        return value
    if value.startswith("//"):
        value = "https:" + value
    elif "://" not in value:
        value = "https://" + value
    return value


def looks_like_url(raw: str) -> bool:
    parsed = urlparse(normalize_url(raw))
    host = (parsed.hostname or "").lower()
    return bool(host) and ("." in host or host == "localhost")


def detect_platform(url: str) -> Platform | None:
    try:
        host = (urlparse(normalize_url(url)).hostname or "").lower()
    except ValueError:
        return None
    host = host.removeprefix("www.").removeprefix("m.").removeprefix("mobile.")
    for platform in PLATFORMS:
        for known in platform.hosts:
            if host == known or host.endswith("." + known):
                return platform
    return None
