"""Reads a shot list into a plan: what goes where, in ScreenFlow's units. See docs/SHOTLIST.md."""
import os
import shlex
from dataclasses import dataclass, field

from . import Problem, mac, timecode

MUSIC, MAIN, OVER = 0, 1, 2  # tracks, bottom to top
PLACES = {"top": 0.65, "center": 0.0, "bottom": -0.65}


@dataclass
class Zoom:
    start: int  # from the start of its clip
    duration: int
    scale: float  # 1 is the clip's size before any zoom
    on: tuple  # the spot to centre, from 0,0 (top left) to 1,1


@dataclass
class Item:
    kind: str  # clip, music or title
    start: int
    duration: int
    track: int
    line: int
    path: str = None
    info: dict = None
    source_start: int = 0
    volume: float = 1.0
    mute: bool = False
    text: str = None
    font: str = "GillSans"
    size: float = 96.0
    place: str = "center"
    zooms: list = field(default_factory=list)

    @property
    def end(self):
        return self.start + self.duration


@dataclass
class Plan:
    canvas: tuple = (1920, 1080)
    fps: int = 30
    items: list = field(default_factory=list)

    @property
    def end(self):
        return max(i.end for i in self.items)


VALUES = {"clip": {"from", "to", "for", "at", "volume"},
          "music": {"from", "to", "for", "at", "volume"},
          "title": {"for", "at", "size", "font", "place"},
          "zoom": {"at", "for", "on"}}
SWITCHES = {"clip": {"mute"}, "music": set(), "title": {"over"}, "zoom": set()}


def _words(kind, words):
    found = {}
    words = iter(words)
    for w in words:
        if w in found:
            raise Problem(f"'{w}' is there twice")
        if w in SWITCHES[kind]:
            found[w] = True
        elif w in VALUES[kind]:
            found[w] = next(words, None)
            if found[w] is None:
                raise Problem(f"'{w}' needs something after it")
        else:
            known = ", ".join(sorted(VALUES[kind] | SWITCHES[kind]))
            raise Problem(f"a {kind} doesn't know '{w}' (it knows: {known})")
    return found


def _number(text, what, low, high):
    try:
        n = float(text)
    except ValueError:
        n = None
    if n is None or not low <= n <= high:
        raise Problem(f"{what} must be a number from {low} to {high}, not '{text}'")
    return n


def parse(text, folder=".", probe=mac.probe):
    plan, now, last, open_music = Plan(), 0, None, []

    def media(kind, name, opts, number):
        nonlocal now, last
        path = os.path.abspath(os.path.join(folder, os.path.expanduser(name)))
        info = probe(path)
        if kind == "clip" and not info["width"]:
            raise Problem(f"{name} has no picture; use 'music' for sound")
        if kind == "music" and not info["channels"]:
            raise Problem(f"{name} has no sound")
        unit = timecode.frame_units(plan.fps)
        length = int(info["seconds"] * timecode.SCALE + 0.5) // unit * unit
        t = {k: timecode.parse(opts[k], plan.fps) for k in ("from", "to", "for", "at") if k in opts}
        if "to" in t and "for" in t:
            raise Problem("use 'to' or 'for', not both")
        begin = t.get("from", 0)
        stop = begin + t["for"] if "for" in t else t.get("to", length)
        if stop > length:
            raise Problem(f"{name} is only {timecode.show(length, plan.fps)} long")
        if stop <= begin:
            raise Problem("this ends before it starts")
        start = t.get("at", now if kind == "clip" else 0)
        item = Item(kind, start, stop - begin, MAIN if kind == "clip" else MUSIC, number, path=path,
                    info=info, source_start=begin, mute="mute" in opts,
                    volume=_number(opts.get("volume", "100"), "volume", 0, 200) / 100)
        plan.items.append(item)
        if kind == "clip":
            now, last = item.end, item
        elif "to" not in t and "for" not in t:
            open_music.append(item)

    def title(words, opts, number):
        nonlocal now, last
        if not words.strip():
            raise Problem("a title needs some words")
        if "for" not in opts:
            raise Problem("a title needs a length, like: for 2:00")
        if opts.get("place", "center") not in PLACES:
            raise Problem(f"place is one of {', '.join(PLACES)}")
        if "over" in opts and not last and "at" not in opts:
            raise Problem("'over' puts a title on the clip before it, and there isn't one")
        start = now
        if "at" in opts:
            start = timecode.parse(opts["at"], plan.fps)
        elif "over" in opts:
            start = last.start
        length = timecode.parse(opts["for"], plan.fps)
        if not length:
            raise Problem("a title can't last no time")
        item = Item("title", start, length, OVER if "over" in opts else MAIN, number,
                    text=words.replace("\\n", "\n"), font=opts.get("font", "GillSans"),
                    size=_number(opts.get("size", "96"), "size", 4, 1000),
                    place=opts.get("place", "center"))
        plan.items.append(item)
        if item.track == MAIN:
            now, last = item.end, item

    def zoom(amount, opts):
        clip = next((i for i in reversed(plan.items) if i.kind == "clip"), None)
        if not clip:
            raise Problem("a zoom goes after the clip it's for")
        if "at" not in opts:
            raise Problem("a zoom needs a time from the start of its clip, like: at 2:00")
        scale = _number(amount.rstrip("%"), "zoom", 10, 1000) / 100
        spot = opts.get("on", "50,50").split(",")
        if len(spot) != 2:
            raise Problem("'on' is a spot in the picture, across and down, like 30,60")
        spot = tuple(_number(s, "'on'", 0, 100) / 100 for s in spot)
        start = timecode.parse(opts["at"], plan.fps)
        length = timecode.parse(opts.get("for", f"0:{plan.fps // 2:02d}"), plan.fps)
        if not length:
            raise Problem("a zoom can't take no time; the shortest is one frame, 0:01")
        if start + length > clip.duration:
            raise Problem(f"this zoom ends after its clip, which is {timecode.show(clip.duration, plan.fps)} long")
        if clip.zooms and start < clip.zooms[-1].start + clip.zooms[-1].duration:
            raise Problem("this zoom starts before the last one has finished")
        clip.zooms.append(Zoom(start, length, scale, spot))

    for number, line in enumerate(text.splitlines(), 1):
        try:
            try:
                words = shlex.split(line, comments=True)
            except ValueError:
                raise Problem("a quote mark is missing")
            if not words:
                continue
            kind, rest = words[0], words[1:]
            if kind in ("canvas", "fps"):
                if plan.items:
                    raise Problem(f"'{kind}' goes before the first clip")
                if len(rest) != 1:
                    raise Problem(f"'{kind}' takes one value")
                if kind == "fps":
                    if not rest[0].isdigit():
                        raise Problem("fps is a whole number")
                    plan.fps = int(rest[0])
                    timecode.frame_units(plan.fps)
                else:
                    size = rest[0].lower().split("x")
                    if len(size) != 2 or not all(s.isdigit() and 16 <= int(s) <= 8192 for s in size):
                        raise Problem("canvas is a size, like 1920x1080")
                    plan.canvas = (int(size[0]), int(size[1]))
            elif kind in VALUES:
                if not rest:
                    raise Problem(f"a {kind} needs {({'title': 'its words', 'zoom': 'a size, like 150'}.get(kind, 'a file'))}")
                opts = _words(kind, rest[1:])
                if kind == "zoom":
                    zoom(rest[0], opts)
                elif kind == "title":
                    title(rest[0], opts, number)
                else:
                    media(kind, rest[0], opts, number)
            else:
                raise Problem(f"'{kind}' isn't something a shot list knows (canvas, fps, clip, zoom, title, music)")
        except Problem as err:
            raise Problem(f"line {number}: {err}")

    if not plan.items:
        raise Problem("the shot list is empty")
    # Music with no end of its own stops when the pictures do.
    shown = [i.end for i in plan.items if i.kind != "music"]
    if shown:
        for m in open_music:
            if m.start >= max(shown):
                raise Problem(f"line {m.line}: this music starts after everything has finished")
            m.duration = min(m.duration, max(shown) - m.start)
    for track in (MUSIC, MAIN, OVER):
        row = sorted((i for i in plan.items if i.track == track), key=lambda i: i.start)
        for a, b in zip(row, row[1:]):
            if b.start < a.end:
                raise Problem(f"line {max(a.line, b.line)}: this overlaps line {min(a.line, b.line)}, "
                              f"which runs {timecode.show(a.start, plan.fps)} to {timecode.show(a.end, plan.fps)}")
    return plan
