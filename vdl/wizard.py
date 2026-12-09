"""Interactive download options (quality, audio format, bitrate)."""

from __future__ import annotations

from dataclasses import replace

from rich.text import Text

from . import ui
from .downloader import Settings, selection_label

# (key, label, value)
_QUALITIES: tuple[tuple[str, str, str], ...] = (
    ("1", "best available", "best"),
    ("2", "2160p (4K)", "2160"),
    ("3", "1440p (2K)", "1440"),
    ("4", "1080p (Full HD)", "1080"),
    ("5", "720p (HD)", "720"),
    ("6", "480p", "480"),
    ("7", "360p", "360"),
    ("0", "smallest file", "worst"),
)

_AUDIO_FORMATS: tuple[tuple[str, str, str], ...] = (
    ("1", "mp3", "mp3"),
    ("2", "m4a (AAC)", "m4a"),
    ("3", "opus", "opus"),
    ("4", "flac (lossless)", "flac"),
    ("5", "wav (uncompressed)", "wav"),
)

_BITRATES: tuple[tuple[str, str, str], ...] = (
    ("1", "320 kbps", "320"),
    ("2", "256 kbps", "256"),
    ("3", "192 kbps", "192"),
    ("4", "128 kbps", "128"),
    ("5", "96 kbps", "96"),
    ("0", "best VBR", "0"),
)

_LOSSLESS = {"flac", "wav"}

# main menu: option number -> audio container
_AUDIO_BY_KEY = {
    "3": "mp3",
    "4": "m4a",
    "5": "opus",
    "6": "flac",
    "7": "wav",
}


def _ask(prompt: str, default: str = "") -> str | None:
    suffix = f" [dim]({default})[/]" if default else ""
    try:
        raw = ui.console.input(f"  [bold {ui._CYAN}]{prompt}[/]{suffix} [dim]›[/] ")
    except (EOFError, KeyboardInterrupt):
        ui.console.print()
        return None
    return raw.strip()


def _pick(
    title: str,
    options: tuple[tuple[str, str, str], ...],
    *,
    default_key: str,
) -> str | None:
    ui.console.print()
    ui.console.print(Text(title, style="bold #a78bfa"))
    for key, label, _ in options:
        ui.console.print(f"  [cyan]{key}[/]  {label}")
    valid = {key: value for key, _, value in options}

    while True:
        raw = _ask("choose", default_key)
        if raw is None:
            return None
        key = raw or default_key
        if key in valid:
            return valid[key]
        if key.lower() in {"q", "cancel"}:
            return None
        ui.warn(f"no option '{key}' — pick one of {', '.join(valid)}")


def _default_quality_key(settings: Settings) -> str:
    if settings.audio_only:
        return "1"
    return next((key for key, _, value in _QUALITIES if value == settings.quality), "1")


def _default_bitrate_key(settings: Settings) -> str:
    if settings.audio_only:
        return next(
            (key for key, _, value in _BITRATES if value == settings.audio_quality),
            "3",
        )
    return "3"  # 192 kbps


def configure(settings: Settings) -> Settings | None:
    """Ask the user how to download; return updated settings, or None to cancel."""
    updated = _configure(settings)
    if updated is not None:
        ui.console.print(
            Text.assemble(("  →  ", "dim"), (selection_label(updated), ui._CYAN))
        )
    return updated


def _configure(settings: Settings) -> Settings | None:
    ui.console.print()
    ui.console.print(Text("Download options", style="bold #a78bfa"))
    ui.console.print(
        f"  [cyan]0[/]  keep current [dim]({selection_label(settings)})[/]"
    )
    ui.console.print("  [cyan]1[/]  video · best quality")
    ui.console.print("  [cyan]2[/]  video · choose resolution")
    for key, label, _ in _AUDIO_FORMATS:
        number = int(key) + 2
        ui.console.print(f"  [cyan]{number}[/]  audio · {label}")
    ui.console.print("  [cyan]8[/]  custom yt-dlp format selector")
    ui.console.print()

    while True:
        raw = _ask("choose", "0")
        if raw is None:
            return None
        choice = raw or "0"

        if choice == "0":
            return settings

        if choice == "1":
            return replace(settings, audio_only=False, fmt=None, quality="best")

        if choice == "2":
            quality = _pick(
                "Video quality",
                _QUALITIES,
                default_key=_default_quality_key(settings),
            )
            if quality is None:
                return None
            return replace(settings, audio_only=False, fmt=None, quality=quality)

        if choice in _AUDIO_BY_KEY:
            audio_format = _AUDIO_BY_KEY[choice]
            bitrate = settings.audio_quality
            if audio_format not in _LOSSLESS:
                picked = _pick(
                    "Audio bitrate",
                    _BITRATES,
                    default_key=_default_bitrate_key(settings),
                )
                if picked is None:
                    return None
                bitrate = picked
            return replace(
                settings,
                audio_only=True,
                fmt=None,
                audio_format=audio_format,
                audio_quality=bitrate,
            )

        if choice == "8":
            selector = _ask("format selector")
            if selector is None:
                return None
            if not selector:
                ui.warn("the selector cannot be empty")
                continue
            return replace(settings, audio_only=False, fmt=selector)

        if choice.lower() in {"q", "cancel"}:
            return None
        ui.warn("no such option — try 0-8")
