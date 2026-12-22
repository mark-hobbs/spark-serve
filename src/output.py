"""Format deployment steps and shell commands for terminals and logs."""

import os
import shlex
import sys


def interactive() -> bool:
    """Check whether the output supports in-place updates."""
    return sys.stdout.isatty() and os.getenv("TERM") != "dumb"


def style(text: str, code: str) -> str:
    """Apply an ANSI style when the terminal allows colour."""
    if interactive() and "NO_COLOR" not in os.environ:
        return f"\033[{code}m{text}\033[0m"
    return text


def heading(title: str) -> None:
    """Start a new deployment stage."""
    print()
    print(
        style(
            title,
            "1",
        ),
        flush=True,
    )


def success(message: str) -> None:
    """Report a completed step."""
    tick = style(
        "✓",
        "32",
    )
    print(
        f"  {tick} {message}",
        flush=True,
    )


def duration(seconds: int) -> str:
    """Format elapsed seconds in hours, minutes and seconds."""
    hours, remainder = divmod(
        seconds,
        3600,
    )
    minutes, seconds = divmod(
        remainder,
        60,
    )
    parts = [f"{hours}h" if hours else "", f"{minutes}m" if minutes else ""]
    if seconds or not any(parts):
        parts.append(f"{seconds}s")
    return " ".join(part for part in parts if part)


def show_command(command: list[str]) -> None:
    """Wrap long shell commands before flags and the vLLM invocation."""
    line = "$ " + shlex.join(command[:2])
    arguments = command[2:]
    for index, arg in enumerate(arguments):
        word = shlex.quote(arg)
        length = len(line) + 1 + len(word)
        if arg.startswith("-") and index + 1 < len(arguments):
            following = arguments[index + 1]
            if not following.startswith("-"):
                length += 1 + len(shlex.quote(following))
        if arg == "vllm" or (
            length > 76
            and (
                arg.startswith("-")
                or index == 0
                or not arguments[index - 1].startswith("-")
            )
        ):
            print(f"{line} \\")
            line = "   "
        line += f" {word}"
    print(
        line,
        flush=True,
    )
