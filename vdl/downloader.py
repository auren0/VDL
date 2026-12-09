"""yt-dlp integration: probing links and downloading with a pretty progress bar."""

from __future__ import annotations

import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from rich.progress import Progress
from rich.text import Text
from yt_dlp import YoutubeDL
from yt_dlp.version import __version__ as YTDLP_VERSION

from . import ui
from .platforms import detect_platform

__all__ = [
    "YTDLP_VERSION",
    "Outcome",
    "Settings",
    "download",
    "has_ffprobe",
    "probe",
    "resolve_ffmpeg",
    "selection_label",
]


# --------------------------------------------------------------------------- #
# settings
# --------------------------------------------------------------------------- #


@dataclass(slots=True)
class Settings:
    output_dir: Path
    quality: str = "best"
    audio_only: bool = False
    audio_format: str = "mp3"
    audio_quality: str = "192"
    fmt: str | None = None
    playlist: bool = False
    subtitles: bool = False
    subs_langs: tuple[str, ...] = ("en", "ru")
    thumbnail: bool = False
    metadata: bool = False
    outtmpl: str | None = None
    archive: bool = False
    restrict_filenames: bool = False
    compat: bool = False
    cookies_from_browser: tuple[Any, ...] | None = None
    cookies_file: str | None = None
    proxy: str | None = None
    rate_limit: str | None = None
    ffmpeg_location: str | None = None
    ffprobe_available: bool = False
    verbose: bool = False


@dataclass(slots=True)
class Outcome:
    url: str
    title: str = ""
    paths: list[Path] = field(default_factory=list)
    skipped: bool = False
    error: str | None = None
    hint: str | None = None
    warnings: list[str] = field(default_factory=list)
    elapsed: float = 0.0


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

_QUALITY_LABELS = {
    "best": "best quality",
    "worst": "smallest file",
}


def selection_label(settings: Settings) -> str:
    if settings.audio_only:
        if settings.audio_format in {"flac", "wav"}:
            return f"audio · {settings.audio_format}"
        bitrate = (
            "best VBR"
            if settings.audio_quality == "0"
            else f"{settings.audio_quality} kbps"
        )
        return f"audio · {settings.audio_format} · {bitrate}"
    if settings.fmt:
        return f"custom format · {settings.fmt}"
    if settings.quality in _QUALITY_LABELS:
        return f"{_QUALITY_LABELS[settings.quality]} · mp4/mkv"
    suffix = " · h264/mp4" if settings.compat else " · mp4/mkv"
    return f"up to {settings.quality}p{suffix}"


def resolve_ffmpeg(explicit: str | None = None) -> str | None:
    """Prefer a system ffmpeg; fall back to the bundled imageio-ffmpeg binary."""
    if explicit:
        path = Path(explicit).expanduser()
        return str(path) if path.exists() else explicit
    system = shutil.which("ffmpeg")
    if system:
        return system
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 - optional fallback, any failure means "no ffmpeg"
        return None


def has_ffprobe(ffmpeg_location: str | None) -> bool:
    """yt-dlp looks for ffprobe next to the ffmpeg binary it is told to use."""
    if ffmpeg_location:
        directory = Path(ffmpeg_location).parent
        return any((directory / name).exists() for name in ("ffprobe", "ffprobe.exe"))
    return bool(shutil.which("ffprobe"))


def select_format(settings: Settings) -> str:
    if settings.fmt:
        return settings.fmt
    if settings.audio_only:
        return "bestaudio/best"
    quality = settings.quality
    if quality == "best":
        base = "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b"
    elif quality == "worst":
        base = "wv*+wa/w"
    else:
        height = int(quality)
        base = (
            f"bv*[ext=mp4][height<={height}]+ba[ext=m4a]/"
            f"b[ext=mp4][height<={height}]/"
            f"bv*[height<={height}]+ba/b[height<={height}]/b"
        )
        if settings.compat:
            base = (
                f"bv*[vcodec^=avc1][height<={height}]+ba[acodec^=mp4a]/"
                f"b[ext=mp4][height<={height}]/" + base
            )
    if settings.compat and quality == "best":
        base = "bv*[vcodec^=avc1]+ba[acodec^=mp4a]/b[ext=mp4]/" + base
    return base


class _Logger:
    """Capture yt-dlp chatter so the UI stays clean."""

    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose
        self.messages: list[str] = []

    def debug(self, message: str) -> None:
        self.messages.append(message)
        if self.verbose and message.strip() and not message.startswith("[debug]"):
            ui.note(message)

    def info(self, message: str) -> None:
        self.messages.append(message)

    def warning(self, message: str) -> None:
        self.messages.append(message)
        if self.verbose:
            ui.warn(re.sub(r"^WARNING:\s*", "", message))

    def error(self, message: str) -> None:
        self.messages.append(message)


def build_options(
    settings: Settings,
    *,
    logger: _Logger | None = None,
    hook: Any = None,
    pp_hook: Any = None,
    probe_only: bool = False,
) -> dict[str, Any]:
    template = settings.outtmpl or str(
        settings.output_dir / "%(title).140B [%(id)s].%(ext)s"
    )
    if not os.path.isabs(template):
        template = str(settings.output_dir / template)

    options: dict[str, Any] = {
        "format": select_format(settings),
        "outtmpl": template,
        "noplaylist": not settings.playlist,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "logger": logger,
        "retries": 10,
        "fragment_retries": 10,
        "concurrent_fragment_downloads": 4,
        "continuedl": True,
        "overwrites": False,
        "windowsfilenames": os.name == "nt",
        "trim_file_name": 180,
        "postprocessors": [],
    }

    if settings.ffmpeg_location:
        options["ffmpeg_location"] = settings.ffmpeg_location
    if not settings.audio_only:
        options["merge_output_format"] = "mp4/mkv"
    if settings.cookies_from_browser:
        options["cookiesfrombrowser"] = settings.cookies_from_browser
    if settings.cookies_file:
        options["cookiefile"] = settings.cookies_file
    if settings.proxy:
        options["proxy"] = settings.proxy
    if settings.rate_limit:
        options["ratelimit"] = settings.rate_limit
    if settings.archive and not probe_only:
        options["download_archive"] = str(settings.output_dir / ".vdl-archive.txt")
    if settings.restrict_filenames:
        options["restrictfilenames"] = True

    if settings.subtitles:
        options.update(
            {
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": list(settings.subs_langs),
                "subtitlesformat": "srt/best",
            }
        )
    if settings.thumbnail:
        options["writethumbnail"] = True
        if settings.ffprobe_available:
            options["postprocessors"].append({"key": "EmbedThumbnail"})
    if settings.metadata:
        options["postprocessors"].append(
            {"key": "FFmpegMetadata", "add_metadata": True}
        )
    if settings.audio_only:
        options["postprocessors"].append(
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": settings.audio_format,
                "preferredquality": settings.audio_quality,
            }
        )
    if hook:
        options["progress_hooks"] = [hook]
    if pp_hook:
        options["postprocessor_hooks"] = [pp_hook]
    return options


# --------------------------------------------------------------------------- #
# error messages
# --------------------------------------------------------------------------- #

_ERROR_HINTS: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (
        ("sign in to confirm", "not a bot", "confirm you're not a bot"),
        "YouTube asked for a human check.",
        "re-run with --cookies-from-browser chrome (or edge/firefox) to borrow your browser session.",
    ),
    (
        ("private video", "this video is private"),
        "This video is private.",
        "you need access to it; try --cookies-from-browser with a logged-in account.",
    ),
    (
        ("members-only", "join this channel"),
        "This video is members-only.",
        "sign in with --cookies-from-browser to use your membership.",
    ),
    (
        (
            "log in for access",
            "may not be comfortable",
            "login required",
            "requested content is not available",
            "cookies for the authentication",
            "rate-limit reached",
        ),
        "This post needs a logged-in session (TikTok marks it as sensitive / 18+).",
        (
            "re-run with --cookies-from-browser chrome (or edge/firefox); "
            "close the browser if the cookie database is locked, "
            "or export cookies.txt and pass --cookies cookies.txt."
        ),
    ),
    (
        ("unsupported url",),
        "This link is not supported.",
        "run `vdl --help` — yt-dlp covers 1000+ sites, but not DRM services like Netflix.",
    ),
    (
        ("ffmpeg", "ffprobe"),
        "ffmpeg is unavailable, so streams cannot be merged or converted.",
        "install ffmpeg (winget install Gyan.FFmpeg) and retry.",
    ),
    (
        ("http error 429", "too many requests"),
        "The site is rate-limiting you.",
        "wait a bit, lower --jobs, or route traffic through --proxy.",
    ),
    (
        ("not available in your country", "geo-restricted", "geo restricted"),
        "This video is blocked in your region.",
        "use --proxy with an allowed country.",
    ),
    (
        ("unable to download webpage", "getaddrinfo", "connection", "timed out"),
        "Network problem while reaching the site.",
        "check your connection, VPN, or pass --proxy.",
    ),
    (
        ("could not copy", "cookie database", "failed to decrypt"),
        "Could not read cookies from the browser.",
        "close the browser completely and retry, or export a cookies.txt and use --cookies.",
    ),
    (
        ("video unavailable", "is unavailable", "has been removed", "does not exist"),
        "This video is unavailable.",
        "it may have been deleted, made private, or blocked in your region.",
    ),
)


def humanize_error(error: BaseException) -> tuple[str, str | None]:
    raw = re.sub(r"^ERROR:\s*", "", str(error)).strip()
    lowered = raw.lower()
    for needles, message, hint in _ERROR_HINTS:
        if any(needle in lowered for needle in needles):
            return message, hint
    clean = re.sub(r"^\[[^\]]+\]\s+[^\s:]+:\s+", "", raw)
    first_line = clean.splitlines()[0] if clean else "Unknown error."
    return first_line, None


# --------------------------------------------------------------------------- #
# probing (info / formats)
# --------------------------------------------------------------------------- #


def probe(
    url: str,
    settings: Settings,
    *,
    flat: bool = False,
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    options = build_options(settings, logger=_Logger(settings.verbose), probe_only=True)
    options["skip_download"] = True
    options["noplaylist"] = False
    if flat:
        options["extract_flat"] = "in_playlist"
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as error:  # noqa: BLE001 - any yt-dlp failure becomes a message
        message, hint = humanize_error(error)
        return None, message, hint
    if info is None:
        return None, "Nothing was found at this link.", None
    return info, None, None


# --------------------------------------------------------------------------- #
# progress tracking
# --------------------------------------------------------------------------- #

_PP_LABELS = {
    "Merger": "merging audio & video",
    "ExtractAudio": "extracting audio",
    "EmbedThumbnail": "embedding cover art",
    "Metadata": "writing metadata",
    "FixupM3u8": "fixing stream",
    "FixupMp4": "fixing stream",
    "FixupDASH": "fixing stream",
    "VideoRemuxer": "remuxing",
    "MoveFiles": "finishing",
    "MetadataParser": "parsing metadata",
}


class _Tracker:
    def __init__(self, progress: Progress, task_id: Any, url: str) -> None:
        self.progress = progress
        self.task_id = task_id
        self.platform = detect_platform(url)
        self.title = ""
        self.info: dict[str, Any] = {}
        self.filename: str | None = None

    def _description(self, suffix: str = "") -> Text:
        text = Text()
        if self.platform:
            text.append(f"{self.platform.name} ", style=f"bold {self.platform.color}")
        index = self.info.get("playlist_index")
        count = self.info.get("playlist_count")
        if index and count:
            text.append(f"{index}/{count}  ", style="dim")
        text.append(ui.truncate(self.title or "downloading", 52), style="bold")
        if suffix:
            text.append(f"  {suffix}", style="dim")
        return text

    def hook(self, data: dict[str, Any]) -> None:
        info = data.get("info_dict") or {}
        if info:
            self.info = info
            if info.get("title"):
                self.title = str(info["title"])

        status = data.get("status")
        if status == "downloading":
            filename = data.get("filename")
            if filename != self.filename:
                self.filename = filename
                self.progress.update(self.task_id, total=None, completed=0)
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            done = data.get("downloaded_bytes") or 0
            self.progress.update(
                self.task_id,
                total=total,
                completed=done,
                description=self._description(),
            )
        elif status == "finished":
            total = data.get("total_bytes") or data.get("downloaded_bytes") or 0
            self.progress.update(
                self.task_id,
                total=total,
                completed=total,
                description=self._description("processing"),
            )
        elif status == "error":
            self.progress.update(
                self.task_id,
                description=self._description("error"),
            )

    def postprocessor(self, data: dict[str, Any]) -> None:
        if data.get("status") != "started":
            return
        name = str(data.get("postprocessor") or "").split(".")[-1]
        label = (
            _PP_LABELS.get(name)
            or _PP_LABELS.get(name.removeprefix("FFmpeg"))
            or name.replace("FFmpeg", "").lower()
            or "processing"
        )
        self.progress.update(
            self.task_id,
            total=None,
            description=self._description(label),
        )


# --------------------------------------------------------------------------- #
# downloading
# --------------------------------------------------------------------------- #


def _iter_entries(info: dict[str, Any]) -> list[dict[str, Any]]:
    if ui.is_playlist(info):
        return [entry for entry in (info.get("entries") or []) if entry]
    return [info]


def _collect_paths(info: dict[str, Any], settings: Settings) -> list[Path]:
    paths: list[Path] = []
    for entry in _iter_entries(info):
        requested = entry.get("requested_downloads") or []
        candidate: str | None = None
        for item in requested:
            candidate = item.get("filepath") or item.get("_filename") or candidate
        candidate = candidate or entry.get("filepath") or entry.get("_filename")
        if not candidate:
            continue
        path = Path(candidate)
        if settings.audio_only:
            converted = path.with_suffix("." + settings.audio_format)
            if converted.exists():
                path = converted
        if path.exists():
            paths.append(path)
    return paths


def _find_existing(
    settings: Settings,
    *,
    video_id: str | None = None,
    title: str | None = None,
) -> list[Path]:
    if not video_id and not title:
        return []
    marker = f"[{video_id}]" if video_id else None
    prefix = ui.truncate(title, 40).rstrip("…") if title else None
    found: list[Path] = []
    try:
        candidates = sorted(settings.output_dir.iterdir())
    except OSError:
        return []
    for path in candidates:
        if not path.is_file() or path.suffix in {".part", ".ytdl", ".temp", ".json"}:
            continue
        if (
            marker
            and marker in path.name
            or prefix
            and len(prefix) > 8
            and path.name.startswith(prefix)
        ):
            found.append(path)
    return found


def _title_from_chatter(chatter: str) -> str:
    match = re.search(
        r"\[download\]\s+(?P<title>.+?)\s+has already been (?:recorded in the archive|downloaded)",
        chatter,
    )
    if not match:
        return ""
    title = match.group("title").strip().rstrip(":")
    if re.fullmatch(r"[A-Za-z0-9_-]{5,}", title):
        return ""
    return title


def _id_from_chatter(chatter: str) -> str | None:
    match = re.search(
        r"\[download\]\s+(?P<id>[^\s:]+):\s+has already been "
        r"(?:recorded in the archive|downloaded)",
        chatter,
    )
    return match.group("id") if match else None


def download(
    url: str,
    settings: Settings,
    progress: Progress,
    task_id: Any,
) -> Outcome:
    outcome = Outcome(url=url)
    started = time.monotonic()
    logger = _Logger(settings.verbose)
    tracker = _Tracker(progress, task_id, url)

    try:
        options = build_options(
            settings,
            logger=logger,
            hook=tracker.hook,
            pp_hook=tracker.postprocessor,
        )
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
    except Exception as error:  # noqa: BLE001 - report any failure nicely
        outcome.elapsed = time.monotonic() - started
        outcome.error, outcome.hint = humanize_error(error)
        if settings.verbose:
            outcome.warnings = logger.messages[-20:]
        return outcome

    outcome.elapsed = time.monotonic() - started
    chatter = "\n".join(logger.messages)

    if not info:
        if "has already been" in chatter:
            outcome.skipped = True
            outcome.title = _title_from_chatter(chatter)
            outcome.paths = _find_existing(
                settings,
                video_id=_id_from_chatter(chatter),
                title=outcome.title,
            )
            if not outcome.title and outcome.paths:
                outcome.title = re.sub(r"\s*\[[^\]]+\]$", "", outcome.paths[0].stem)
            return outcome
        outcome.error = "Nothing was downloaded."
        return outcome

    outcome.title = str(
        info.get("title") or (info.get("entries") or [{}])[0].get("title") or url
    )
    outcome.warnings = [
        re.sub(r"^WARNING:\s*", "", message)
        for message in logger.messages
        if message.startswith("WARNING")
    ]
    outcome.paths = _collect_paths(info, settings)

    if (
        "has already been recorded in the archive" in chatter
        or "has already been downloaded" in chatter
    ):
        outcome.skipped = True
        if not outcome.paths:
            outcome.paths = _find_existing(
                settings, video_id=info.get("id"), title=info.get("title")
            )
    elif not outcome.paths:
        outcome.paths = _find_existing(
            settings, video_id=info.get("id"), title=info.get("title")
        )

    return outcome
