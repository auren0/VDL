"""Command line interface."""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from rich.text import Text

from . import __version__, downloader, ui, wizard
from .downloader import Outcome, Settings
from .platforms import looks_like_url, normalize_url

BROWSERS = (
    "brave",
    "chrome",
    "chromium",
    "edge",
    "firefox",
    "opera",
    "safari",
    "vivaldi",
    "whale",
)

_RESET = "\x1b[0m"


def _use_color() -> bool:
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


class _HelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Colour-aware argparse formatter."""

    def _format_action_invocation(self, action: argparse.Action) -> str:
        invocation = super()._format_action_invocation(action)
        if not _use_color():
            return invocation
        return f"\x1b[36m{invocation}{_RESET}"

    def format_help(self) -> str:
        text = super().format_help()
        if not _use_color():
            return text
        lines = []
        for line in text.splitlines():
            if line.startswith("usage:"):
                lines.append(f"\x1b[1;36m{line}{_RESET}")
            elif re.fullmatch(r"[a-z][a-z &]*:", line):
                lines.append(f"\x1b[1;35m{line}{_RESET}")
            else:
                lines.append(line)
        return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vdl",
        add_help=False,
        formatter_class=_HelpFormatter,
        description=(
            "vdl - a pretty video downloader for the whole internet.\n"
            "Powered by yt-dlp: YouTube, TikTok, Instagram, X, Reddit, Vimeo, Twitch and 1000+ more."
        ),
        epilog=(
            "examples:\n"
            "  vdl https://youtu.be/VIDEO             best quality, into ~/Downloads\n"
            "  vdl URL -q 1080 -o D:\\Video            cap the resolution, pick a folder\n"
            "  vdl URL -a --audio-format m4a          audio only, converted with ffmpeg\n"
            "  vdl URL --playlist                     download a whole playlist/channel\n"
            "  vdl URL -s                             inspect a link, download nothing\n"
            "  vdl URL -F                             list every available format\n"
            "  vdl URL -i                             pick quality/audio/bitrate first\n"
            "  vdl URL --cookies-from-browser chrome  use your browser login\n"
            "  vdl                                    interactive mode\n\n"
            "notes:\n"
            "  Private, age-restricted or login-walled posts need --cookies-from-browser.\n"
            "  ffmpeg is bundled through imageio-ffmpeg; a system ffmpeg is used when found.\n"
            "  Run `vdl --update` now and then - sites change and yt-dlp keeps up."
        ),
    )

    parser.add_argument(
        "urls",
        nargs="*",
        metavar="URL",
        help="video / playlist link(s); quote links containing & or ?",
    )

    download = parser.add_argument_group("download")
    download.add_argument(
        "-q",
        "--quality",
        metavar="HEIGHT",
        choices=["best", "2160", "1440", "1080", "720", "480", "360", "worst"],
        default="best",
        help="max video height in pixels, or best/worst (default: best)",
    )
    download.add_argument(
        "-a",
        "--audio",
        action="store_true",
        help="download audio only and convert it",
    )
    download.add_argument(
        "--audio-format",
        choices=["mp3", "m4a", "opus", "wav", "flac"],
        default="mp3",
        help="audio container when using -a (default: mp3)",
    )
    download.add_argument(
        "--audio-quality",
        metavar="KBPS",
        default="192",
        help="audio bitrate in kbps, 0 = best VBR (default: 192)",
    )
    download.add_argument(
        "-f",
        "--format",
        metavar="SELECTOR",
        help="raw yt-dlp format selector, overrides --quality",
    )
    download.add_argument(
        "--playlist",
        action="store_true",
        help="download every entry of a playlist / channel",
    )
    download.add_argument(
        "--subs",
        action="store_true",
        help="also save subtitles",
    )
    download.add_argument(
        "--subs-lang",
        metavar="LANGS",
        default="en,ru",
        help="comma-separated subtitle languages (default: en,ru)",
    )
    download.add_argument(
        "--thumbnail",
        action="store_true",
        help="embed the cover art",
    )
    download.add_argument(
        "--metadata",
        action="store_true",
        help="write title/artist/date metadata",
    )
    download.add_argument(
        "--compat",
        action="store_true",
        help="prefer H.264/AAC MP4 that plays everywhere",
    )
    download.add_argument(
        "-s",
        "--info",
        action="store_true",
        help="show video info, download nothing",
    )
    download.add_argument(
        "-i",
        "--ask",
        action="store_true",
        help="ask for quality / audio format / bitrate before downloading",
    )
    download.add_argument(
        "-F",
        "--formats",
        action="store_true",
        help="list available formats and exit",
    )

    output = parser.add_argument_group("output")
    output.add_argument(
        "-o",
        "--output",
        metavar="PATH",
        help="destination folder (default: ~/Downloads)",
    )
    output.add_argument(
        "--filename",
        metavar="TEMPLATE",
        help="custom yt-dlp output template, e.g. '%%(uploader)s - %%(title)s.%%(ext)s'",
    )
    output.add_argument(
        "--restrict-filenames",
        action="store_true",
        help="ASCII-only file names without spaces",
    )
    output.add_argument(
        "--archive",
        action="store_true",
        help="remember downloads in .vdl-archive.txt and skip them later",
    )

    access = parser.add_argument_group("network & access")
    access.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER[:PROFILE]",
        help="reuse cookies from chrome, edge, firefox, brave, opera, vivaldi…",
    )
    access.add_argument(
        "--cookies",
        metavar="FILE",
        help="Netscape-format cookies.txt",
    )
    access.add_argument("--proxy", metavar="URL", help="proxy for all requests")
    access.add_argument(
        "--rate-limit",
        metavar="RATE",
        help="speed cap, e.g. 5M or 800K",
    )
    access.add_argument(
        "--ffmpeg-location",
        metavar="PATH",
        help="path to ffmpeg or its folder",
    )

    other = parser.add_argument_group("other")
    other.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=1,
        metavar="N",
        help="download N links in parallel (default: 1)",
    )
    other.add_argument("-v", "--verbose", action="store_true", help="show yt-dlp logs")
    other.add_argument(
        "--no-banner",
        action="store_true",
        help="hide the ASCII banner",
    )
    other.add_argument(
        "--update",
        action="store_true",
        help="update yt-dlp (the extraction engine) and exit",
    )
    other.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"vdl {__version__} · yt-dlp {downloader.YTDLP_VERSION}",
    )
    other.add_argument(
        "-h",
        "--help",
        action="help",
        help="show this help and exit",
    )
    return parser


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def default_output() -> Path:
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.cwd()


def parse_urls(values: list[str]) -> list[str]:
    urls: list[str] = []
    for value in values:
        for part in re.split(r"[\s,]+", value.strip()):
            if part:
                urls.append(normalize_url(part))
    return urls


def parse_cookies(value: str) -> tuple[Any, ...]:
    browser, _, profile = value.partition(":")
    browser = browser.strip().lower()
    if browser not in BROWSERS:
        raise ValueError(
            f"unknown browser '{browser}' (choose from {', '.join(BROWSERS)})"
        )
    return (browser, profile.strip() or None, None, None)


def build_settings(args: argparse.Namespace) -> Settings:
    output = Path(args.output).expanduser() if args.output else default_output()
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)

    cookies = None
    if args.cookies_from_browser:
        cookies = parse_cookies(args.cookies_from_browser)

    subs = tuple(part.strip() for part in args.subs_lang.split(",") if part.strip())
    ffmpeg = downloader.resolve_ffmpeg(args.ffmpeg_location)

    return Settings(
        output_dir=output,
        quality=args.quality,
        audio_only=args.audio,
        audio_format=args.audio_format,
        audio_quality=args.audio_quality,
        fmt=args.format,
        playlist=args.playlist,
        subtitles=args.subs,
        subs_langs=subs or ("en",),
        thumbnail=args.thumbnail,
        metadata=args.metadata,
        outtmpl=args.filename,
        archive=args.archive,
        restrict_filenames=args.restrict_filenames,
        compat=args.compat,
        cookies_from_browser=cookies,
        cookies_file=args.cookies,
        proxy=args.proxy,
        rate_limit=args.rate_limit,
        ffmpeg_location=ffmpeg,
        ffprobe_available=downloader.has_ffprobe(ffmpeg),
        verbose=args.verbose,
    )


def _update_engine() -> int:
    ui.console.print(ui.header_line("updating yt-dlp", Path(sys.prefix)))
    ui.console.print()
    code = subprocess.call(
        [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"]
    )
    if code == 0:
        ui.console.print("[green]✔[/] yt-dlp is up to date")
        return 0
    ui.warn("yt-dlp update failed — see the pip output above")
    return 1


def _print_settings(settings: Settings) -> None:
    ui.console.print(
        ui.header_line(downloader.selection_label(settings), settings.output_dir)
    )
    if not settings.ffmpeg_location:
        ui.warn(
            "ffmpeg was not found; merging high-quality streams and audio conversion will fail."
        )
        ui.console.print(
            "  install it with [cyan]winget install Gyan.FFmpeg[/] or pass --ffmpeg-location"
        )
    elif settings.thumbnail and not settings.ffprobe_available:
        ui.warn(
            "ffprobe is missing, so cover art will be saved next to the video instead of embedded."
        )
        ui.console.print(
            "  install full ffmpeg for embedding: [cyan]winget install Gyan.FFmpeg[/]"
        )
    ui.console.print()


def _show_info(urls: list[str], settings: Settings, formats: bool) -> int:
    failed = 0
    for url in urls:
        ui.console.print(ui.url_line(url))
        info, error, hint = downloader.probe(url, settings, flat=True)
        if error or not info:
            outcome = Outcome(url=url, error=error or "Nothing found.", hint=hint)
            ui.print_outcome(outcome)
            failed += 1
            continue

        target = downloader.selection_label(settings)
        if ui.is_playlist(info):
            ui.print_playlist(info, url, target)
            if formats:
                ui.note("  formats are per-video — run -F on a single link")
                ui.console.print()
        else:
            ui.print_video(info, url, target)
            if formats:
                ui.print_formats(info)
    return 0 if failed == 0 else 1


def _download_all(urls: list[str], settings: Settings, jobs: int) -> int:
    outcomes: list[Outcome] = []
    started = time.monotonic()
    progress = ui.make_progress()

    with progress:
        if jobs > 1 and len(urls) > 1:
            tasks = {
                url: progress.add_task(ui.queued_description(url), total=None)
                for url in urls
            }
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                futures = {
                    pool.submit(
                        downloader.download, url, settings, progress, tasks[url]
                    ): url
                    for url in urls
                }
                for future in as_completed(futures):
                    url = futures[future]
                    try:
                        outcome = future.result()
                    except Exception as error:  # noqa: BLE001
                        outcome = Outcome(url=url, error=str(error))
                    progress.remove_task(tasks[url])
                    ui.print_outcome(outcome)
                    outcomes.append(outcome)
        else:
            for url in urls:
                ui.console.print(ui.url_line(url))
                task = progress.add_task("[dim]resolving…[/]", total=None)
                outcome = downloader.download(url, settings, progress, task)
                progress.remove_task(task)
                ui.print_outcome(outcome)
                outcomes.append(outcome)

    ui.print_summary(outcomes, time.monotonic() - started)
    return 0 if all(item.error is None for item in outcomes) else 1


def _interactive(settings: Settings, args: argparse.Namespace) -> int:
    session = settings
    ui.console.print(
        Text.assemble(
            ("Paste a link and press Enter", "bold"),
            ("   ·   ", "dim"),
            ("q", f"bold {ui._CYAN}"),
            (" to quit", "dim"),
        )
    )
    ui.console.print()
    while True:
        try:
            raw = ui.console.input(f"[bold {ui._CYAN}]URL[/] [dim]›[/] ")
        except (EOFError, KeyboardInterrupt):
            ui.console.print()
            break

        value = raw.strip()
        if not value or value.lower() in {"q", "quit", "exit", ":q"}:
            break

        urls = parse_urls([value])
        valid = [url for url in urls if looks_like_url(url)]
        if not valid:
            ui.warn("that does not look like a link")
            continue
        if len(valid) != len(urls):
            ui.warn("ignored a few tokens that did not look like links")

        if args.info or args.formats:
            _show_info(valid, session, args.formats)
            continue

        chosen = wizard.configure(session)
        if chosen is None:
            continue
        session = chosen
        _download_all(valid, session, 1)

    ui.console.print(
        Text.assemble(("bye ", "dim"), ("·", "dim"), (" see you soon", "dim"))
    )
    return 0


# --------------------------------------------------------------------------- #
# entry point
# --------------------------------------------------------------------------- #


def run(args: argparse.Namespace) -> int:
    if args.update:
        return _update_engine()

    try:
        settings = build_settings(args)
    except (ValueError, OSError) as error:
        ui.console.print(f"[red]✖[/] {error}")
        return 2

    urls = parse_urls(args.urls)
    show_banner = not args.no_banner and ui.console.is_terminal

    if show_banner:
        ui.banner(__version__, downloader.YTDLP_VERSION)

    if urls:
        valid = [url for url in urls if looks_like_url(url)]
        for url in urls:
            if url not in valid:
                ui.warn(f"not a link, skipped: {url}")
        urls = valid

    if not urls:
        if not args.urls:
            if not sys.stdin.isatty():
                ui.console.print(
                    "[red]✖[/] nothing to download — pass a link, e.g. "
                    "[cyan]vdl https://youtu.be/...[/]"
                )
                return 2
            if show_banner:
                _print_settings(settings)
            return _interactive(settings, args)
        ui.console.print("[red]✖[/] no usable links were given")
        ui.hint("run `vdl --help` to see examples")
        return 2

    if show_banner:
        _print_settings(settings)

    if args.info or args.formats:
        return _show_info(urls, settings, args.formats)

    if args.ask:
        chosen = wizard.configure(settings)
        if chosen is None:
            ui.console.print("[dim]cancelled[/]")
            return 130
        settings = chosen

    return _download_all(urls, settings, args.jobs)


def main(argv: list[str] | None = None) -> int:
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            with contextlib.suppress(Exception):
                stream.reconfigure(encoding="utf-8", errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    try:
        return run(args)
    except KeyboardInterrupt:
        ui.console.print("\n[dim]cancelled[/]")
        return 130
    except Exception as error:
        if getattr(args, "verbose", False):
            raise
        ui.console.print(f"[red]✖[/] unexpected error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
