"""Times as ScreenFlow shows them: seconds:frames, minutes:seconds:frames, or hours too."""
import re

from . import Problem

SCALE = 3000  # ScreenFlow's units per second


def frame_units(fps):
    if fps <= 0 or SCALE % fps:
        raise Problem(f"{fps} frames a second doesn't divide evenly; use 24, 25, 30, 50 or 60")
    return SCALE // fps


def parse(text, fps):
    """'15:15' (or '15.5s') to units, always on a whole frame."""
    unit = frame_units(fps)
    if re.fullmatch(r"\d+(\.\d+)?s", text):
        return round(float(text[:-1]) * fps) * unit
    if not re.fullmatch(r"\d+(:\d+){1,3}", text):
        raise Problem(f"'{text}' isn't a time; write seconds:frames, like 15:15")
    *big, seconds, frames = [int(p) for p in text.split(":")]
    if frames >= fps:
        raise Problem(f"'{text}' has {frames} frames, but a second is only {fps}")
    if big and seconds >= 60 or len(big) == 2 and big[1] >= 60:
        raise Problem(f"'{text}' has 60 or more in a seconds or minutes place")
    for i, b in enumerate(reversed(big)):
        seconds += b * 60 ** (i + 1)
    return (seconds * fps + frames) * unit


def show(units, fps):
    frames = round(units / frame_units(fps))
    seconds, frames = divmod(frames, fps)
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes}:{seconds:02d}:{frames:02d}" if minutes else f"{seconds}:{frames:02d}"
