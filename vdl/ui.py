"""Everything that makes the terminal look nice."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from rich.table import Column, Table
from rich.text import Text

from .platforms import detect_platform

console = Console(highlight=False)

_GRADIENT = ((56, 189, 248), (167, 139, 250), (244, 114, 182))
_ACCENT = "#a78bfa"
_CYAN = "#67e8f9"

BANNER = r"""
██╗   ██╗ ██████╗  ██╗
██║   ██║ ██╔══██╗ ██║
██║   ██║ ██║  ██║ ██║
╚██╗ ██╔╝ ██║  ██║ ██║
 ╚████╔╝  ██████╔╝ ███████╗
  ╚═══╝   ╚═════╝  ╚══════╝""".lstrip("\n")


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #


def _mix(
    first: tuple[int, int, int], second: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    return tuple(round(a + (b - a) * t) for a, b in zip(first, second))  # type: ignore[return-value]


def _gradient_color(t: float) -> str:
    if t < 0.5:
        r, g, b = _mix(_GRADIENT[0], _GRADIENT[1], t * 2)
    else:
        r, g, b = _mix(_GRADIENT[1], _GRADIENT[2], (t - 0.5) * 2)
    return f"#{r:02x}{g:02x}{b:02x}"


def truncate(text: str, width: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: max(1, width - 1)].rstrip() + "…"


def human_bytes(value: float | None) -> str:
    if value is None or value < 0:
        return ""
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{size:.0f} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return ""


def human_count(value: int | None) -> str:
    if value is None:
        return "—"
    number = float(value)
    for unit in ("", "K", "M", "B"):
        if number < 1000 or unit == "B":
            if unit == "":
                return f"{int(number)}"
            return f"{number:.1f}{unit}"
        number /= 1000
    return ""


def human_duration(seconds: float | None) -> str:
    if seconds is None:
        return ""
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def human_elapsed(seconds: float) -> str:
    total = int(seconds)
    if total < 60:
        return f"{total}s"
    minutes, secs = divmod(total, 60)
    if minutes < 60:
        return f"{minutes}m {secs:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m"


def human_date(value: str | None) -> str:
    if not value or len(value) != 8 or not value.isdigit():
        return ""
    return f"{value[:4]}-{value[4:6]}-{value[6:]}"


# --------------------------------------------------------------------------- #
# chrome
# --------------------------------------------------------------------------- #


def banner(version: str, ytdlp_version: str) -> None:
    console.print()
    lines = BANNER.splitlines()
    for index, line in enumerate(lines):
        t = index / max(1, len(lines) - 1)
        console.print(Text("  " + line, style=f"bold {_gradient_color(t)}"))
    console.print(
        Text("  video downloader for the whole internet", style="italic #c4b5fd")
    )
    console.print(Text(f"  v{version}  ·  yt-dlp {ytdlp_version}", style="dim"))
    console.print()


def header_line(selection: str, output_dir: Path) -> Text:
    return Text.assemble(
        ("vdl ", f"bold {_ACCENT}"),
        ("· ", "dim"),
        (selection, _CYAN),
        ("  →  ", "dim"),
        (str(output_dir), "white"),
    )


def url_line(url: str) -> Text:
    platform = detect_platform(url)
    text = Text()
    if platform:
        text.append("● ", style=platform.color)
        text.append(platform.name, style=f"bold {platform.color}")
        text.append("  ")
    text.append(url, style="dim")
    return text


def queued_description(url: str) -> Text:
    platform = detect_platform(url)
    text = Text()
    if platform:
        text.append(f"{platform.name} ", style=f"bold {platform.color}")
    text.append("queued", style="dim")
    return text


def make_progress() -> Progress:
    return Progress(
        SpinnerColumn(style="cyan"),
        TextColumn(
            "{task.description}",
            table_column=Column(ratio=4, no_wrap=True, overflow="ellipsis"),
        ),
        BarColumn(
            bar_width=None,
            complete_style="cyan",
            finished_style="green",
            pulse_style="cyan",
            table_column=Column(ratio=3),
        ),
        TaskProgressColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        console=console,
        expand=True,
    )


# --------------------------------------------------------------------------- #
# info rendering
# --------------------------------------------------------------------------- #


def is_playlist(info: dict[str, Any]) -> bool:
    return info.get("_type") in {"playlist", "multi_video"}


def _platform_title(info: dict[str, Any], url: str, kind: str) -> Text:
    platform = detect_platform(info.get("webpage_url") or url)
    text = Text()
    if platform:
        text.append("● ", style=platform.color)
        text.append(platform.name, style=f"bold {platform.color}")
        text.append(f"  {kind}", style="dim")
    else:
        text.append(kind, style="bold")
    return text


def video_panel(info: dict[str, Any], url: str) -> Panel:
    platform = detect_platform(info.get("webpage_url") or url)
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="dim", no_wrap=True, min_width=9)
    grid.add_column(overflow="fold")

    grid.add_row("Title", Text(info.get("title") or "Untitled", style="bold white"))

    channel = info.get("channel") or info.get("uploader") or info.get("creator")
    if channel:
        grid.add_row("Channel", Text(str(channel)))

    duration = info.get("duration")
    if duration:
        grid.add_row("Duration", Text(human_duration(duration)))

    if info.get("view_count") is not None:
        grid.add_row("Views", Text(human_count(info.get("view_count"))))
    if info.get("like_count") is not None:
        grid.add_row("Likes", Text(human_count(info.get("like_count"))))

    uploaded = human_date(info.get("upload_date"))
    if uploaded:
        grid.add_row("Uploaded", Text(uploaded))

    if info.get("album"):
        grid.add_row("Album", Text(str(info["album"])))
    if info.get("artist") and not channel:
        grid.add_row("Artist", Text(str(info["artist"])))

    grid.add_row("Link", Text(info.get("webpage_url") or url, style="dim"))

    return Panel(
        grid,
        title=_platform_title(info, url, "video"),
        title_align="left",
        border_style=platform.color if platform else "grey50",
        padding=(0, 1),
    )


def playlist_panel(info: dict[str, Any], url: str) -> Panel:
    platform = detect_platform(info.get("webpage_url") or url)
    entries: Iterable[dict[str, Any]] = info.get("entries") or []
    entries = [entry for entry in entries if entry][:20]

    body = Table.grid(padding=(0, 1))
    body.add_column(overflow="fold")

    if info.get("title"):
        body.add_row(Text(info["title"], style="bold white"))
    body.add_row(
        Text(f"{info.get('playlist_count') or len(entries)} entries", style="dim")
    )

    table = Table(box=box.SIMPLE, pad_edge=False, show_header=False, padding=(0, 1))
    table.add_column(justify="right", style="dim", no_wrap=True)
    table.add_column(overflow="fold")
    table.add_column(justify="right", style="dim", no_wrap=True)

    for index, entry in enumerate(entries, start=1):
        title = entry.get("title") or "?"
        duration = entry.get("duration")
        table.add_row(str(index), Text(truncate(title, 70)), human_duration(duration))
    body.add_row(table)

    total = info.get("playlist_count") or 0
    if total and total > len(entries):
        body.add_row(Text(f"… and {total - len(entries)} more", style="dim"))

    return Panel(
        body,
        title=_platform_title(info, url, "playlist"),
        title_align="left",
        border_style=platform.color if platform else "grey50",
        padding=(0, 1),
    )


def _short_codec(codec: str | None) -> str:
    if not codec or codec == "none":
        return "—"
    base = codec.split(".")[0].lower()
    return {
        "avc1": "h264",
        "avc3": "h264",
        "hev1": "hevc",
        "hvc1": "hevc",
        "vp09": "vp9",
        "av01": "av1",
        "mp4a": "aac",
    }.get(base, base)


def formats_table(info: dict[str, Any]) -> Table:
    table = Table(
        box=box.SIMPLE_HEAD,
        header_style=f"bold {_ACCENT}",
        padding=(0, 1),
        title="available formats",
        title_justify="left",
        title_style="dim",
    )
    table.add_column("id", style="cyan", no_wrap=True)
    table.add_column("ext", no_wrap=True)
    table.add_column("resolution", no_wrap=True)
    table.add_column("fps", justify="right", no_wrap=True)
    table.add_column("video", no_wrap=True)
    table.add_column("audio", no_wrap=True)
    table.add_column("size", justify="right", no_wrap=True)
    table.add_column("note", overflow="ellipsis", max_width=26)

    formats = info.get("formats") or []
    rows = 0
    for fmt in formats:
        if not fmt or not fmt.get("format_id"):
            continue
        if fmt.get("ext") in {"mhtml", "none"}:
            continue
        if str(fmt.get("format_id", "")).startswith("sb"):
            continue
        vcodec = fmt.get("vcodec")
        acodec = fmt.get("acodec")
        if vcodec in (None, "none") and acodec in (None, "none"):
            continue

        height = fmt.get("height")
        if height:
            resolution = (
                f"{height}p" if fmt.get("width") is None else f"{fmt['width']}x{height}"
            )
        elif vcodec in (None, "none"):
            resolution = "audio"
        else:
            resolution = "—"

        size = fmt.get("filesize") or fmt.get("filesize_approx")
        size_text = human_bytes(size)
        if size and not fmt.get("filesize"):
            size_text = "≈" + size_text

        fps = fmt.get("fps")
        fps_text = f"{fps:g}" if isinstance(fps, (int, float)) else ""

        table.add_row(
            str(fmt["format_id"]),
            str(fmt.get("ext") or "—"),
            resolution,
            fps_text,
            _short_codec(vcodec),
            _short_codec(acodec),
            size_text or "—",
            truncate(str(fmt.get("format_note") or ""), 26),
        )
        rows += 1

    if not rows:
        table.add_row("—", "—", "—", "", "—", "—", "—", "no formats reported")
    return table


# --------------------------------------------------------------------------- #
# status output
# --------------------------------------------------------------------------- #


def print_video(info: dict[str, Any], url: str, target: str | None = None) -> None:
    console.print(video_panel(info, url))
    if target:
        console.print(Text.assemble(("  target  ", "dim"), (target, _CYAN)))
    console.print(
        Text("  nothing was downloaded — drop -s / -F to save it", style="dim")
    )
    console.print()


def print_playlist(info: dict[str, Any], url: str, target: str | None = None) -> None:
    console.print(playlist_panel(info, url))
    if target:
        console.print(Text.assemble(("  target  ", "dim"), (target, _CYAN)))
    if not info.get("entries"):
        console.print(Text("  playlist is empty or private", style="yellow"))
    console.print()


def print_formats(info: dict[str, Any]) -> None:
    console.print(formats_table(info))
    console.print()


def print_outcome(outcome: Any) -> None:
    if outcome.error:
        body = Text(outcome.error)
        if outcome.hint:
            body.append("\n\n")
            body.append("hint  ", style="bold yellow")
            body.append(outcome.hint, style="yellow")
        console.print(
            Panel(
                body,
                title="[bold red]✖ failed[/]",
                title_align="left",
                border_style="red",
                padding=(0, 1),
            )
        )
        console.print()
        return

    if outcome.skipped:
        console.print(
            Text.assemble(
                ("↷ ", "yellow"),
                ("skipped  ", "bold yellow"),
                (truncate(outcome.title or outcome.url, 70), "dim"),
            )
        )
        console.print()
        return

    console.print(
        Text.assemble(
            ("✔ ", "green"),
            ("saved  ", "bold green"),
            (truncate(outcome.title or outcome.url, 70), "white"),
        )
    )
    paths: list[Path] = list(outcome.paths or [])
    for path in paths[:3]:
        try:
            size = human_bytes(path.stat().st_size)
        except OSError:
            size = ""
        console.print(
            Text.assemble(
                ("  →  ", "dim"),
                (f"{size}  " if size else "", "dim"),
                (str(path), "dim"),
            )
        )
    if len(paths) > 3:
        console.print(Text(f"  … and {len(paths) - 3} more files", style="dim"))
    if not paths and outcome.elapsed:
        console.print(
            Text(f"  finished in {human_elapsed(outcome.elapsed)}", style="dim")
        )
    console.print()


def print_summary(outcomes: list[Any], elapsed: float) -> None:
    if len(outcomes) < 2:
        return
    saved = sum(1 for item in outcomes if not item.error and not item.skipped)
    skipped = sum(1 for item in outcomes if item.skipped)
    failed = sum(1 for item in outcomes if item.error)
    size = 0
    for item in outcomes:
        for path in item.paths or []:
            try:
                size += path.stat().st_size
            except OSError:
                pass

    line = Text()
    if saved:
        line.append(f"✔ {saved} saved", style="green")
    if skipped:
        line.append(("  ·  " if line else ""), style="dim")
        line.append(f"↷ {skipped} skipped", style="yellow")
    if failed:
        line.append(("  ·  " if line else ""), style="dim")
        line.append(f"✖ {failed} failed", style="red")
    line.append(("  ·  " if line else ""), style="dim")
    line.append(f"{human_bytes(size)}  ·  {human_elapsed(elapsed)}", style="dim")

    console.rule(style="grey30")
    console.print(line)
    console.print()


def warn(message: str) -> None:
    console.print(Text.assemble(("! ", "yellow"), (message, "yellow")))


def note(message: str) -> None:
    console.print(Text(message, style="dim"))


def hint(message: str) -> None:
    console.print(Text.assemble(("› ", _ACCENT), (message, "dim")))
