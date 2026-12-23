import argparse
import os
import sys

from . import Problem, __version__, project, shotlist, timecode


def _plan(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as err:
        raise Problem(f"can't read {path}: {err.strerror}")
    return shotlist.parse(text, os.path.dirname(os.path.abspath(path)))


def _rows(rows, fps):
    for track, start, length, name, zooms in sorted(rows):
        name = name.replace("\n", " / ")
        print(f"  track {track}  {timecode.show(start, fps):>8}  for {timecode.show(length, fps):>7}  {name}")
        for at, takes, scale in zooms:
            print(f"           zoom to {scale:.0%} at {timecode.show(at, fps)}, taking {timecode.show(takes, fps)}")


def _show_plan(plan):
    print(f"{plan.canvas[0]}x{plan.canvas[1]}, {plan.fps} fps, {timecode.show(plan.end, plan.fps)} long")
    _rows([(i.track, i.start, i.duration, i.text or os.path.basename(i.path),
            [(z.start, z.duration, z.scale) for z in i.zooms]) for i in plan.items], plan.fps)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="screenflow-agent", description="Draft ScreenFlow projects from a shot list.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("check", help="read a shot list and print its timeline")
    c.add_argument("shotlist")
    c = commands.add_parser("script", help="print the narration to read, with its times")
    c.add_argument("shotlist")
    c = commands.add_parser("build", help="make a new ScreenFlow project from a shot list")
    c.add_argument("shotlist")
    c.add_argument("project")
    c = commands.add_parser("show", help="print a project's timeline")
    c.add_argument("project")
    c = commands.add_parser("compare", help="say what changed between two projects")
    c.add_argument("before")
    c.add_argument("after")
    args = parser.parse_args(argv)
    try:
        if args.command in ("check", "build"):
            plan = _plan(args.shotlist)
            _show_plan(plan)
            if args.command == "build":
                print(f"Made {project.build(plan, args.project)}")
        elif args.command == "script":
            plan = _plan(args.shotlist)
            for i in plan.items:
                if i.kind == "voice":
                    print(f"{timecode.show(i.start, plan.fps):>8}  {i.text}")
        elif args.command == "show":
            found = project.read(args.project)
            print(f"canvas {found['canvas']}, {found['fps']} fps")
            _rows([(c["track"], c["start"], c["duration"], c["name"],
                    [z[:3] for z in c["zooms"]]) for c in found["clips"].values()], found["fps"])
            for kind, count in sorted(found["other"].items()):
                print(f"  also {count} {kind} (not read yet)")
        else:
            print("\n".join(project.compare(project.read(args.before), project.read(args.after))) or "No changes.")
    except Problem as err:
        print(f"screenflow-agent: {err}", file=sys.stderr)
        return 1
    return 0
