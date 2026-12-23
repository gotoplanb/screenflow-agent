"""What we ask of the Mac: ffprobe, file references, text sizes, and ScreenFlow's version."""
import base64
import json
import os
import plistlib
import subprocess

from . import Problem

APP = "/Applications/ScreenFlow.app"
# The document format this was worked out against (ScreenFlow 10.5.2).
KNOWN_MODEL = "ymogyb+Vx3ZTJSyu7D4usOEYRkL03p5S5Ir4tZyWavc="

_JS = """
ObjC.import('AppKit');
function run(argv) {
  const ask = JSON.parse(argv[0]);
  if (ask.path) {
    const url = $.NSURL.fileURLWithPath(ask.path);
    const mark = url.bookmarkDataWithOptionsIncludingResourceValuesForKeysRelativeToURLError(0, $(), $(), null);
    return JSON.stringify(ObjC.unwrap(mark.base64EncodedStringWithOptions(0)));
  }
  const font = $.NSFont.fontWithNameSize(ask.font, ask.size);
  if (font.isNil()) return 'null';
  const style = $.NSDictionary.dictionaryWithObjectForKey(font, 'NSFont');
  const size = $.NSString.stringWithString(ask.text).sizeWithAttributes(style);
  return JSON.stringify([size.width, size.height]);
}
"""


def _ask(**question):
    done = subprocess.run(["osascript", "-l", "JavaScript", "-e", _JS, json.dumps(question)],
                          capture_output=True, text=True)
    if done.returncode:
        raise Problem(f"macOS couldn't answer: {done.stderr.strip()}")
    return json.loads(done.stdout)


def bookmark(path):
    return base64.b64decode(_ask(path=path))


def text_size(text, font, size):
    found = _ask(text=text, font=font, size=size)
    if not found:
        raise Problem(f"there's no font called '{font}' on this Mac (use its PostScript name, like GillSans)")
    return found


def app_info(app=APP):
    """ScreenFlow's version and its document fingerprint. Refuses a format we don't know."""
    try:
        with open(f"{app}/Contents/Info.plist", "rb") as f:
            info = plistlib.load(f)
        with open(f"{app}/Contents/Resources/Scarlett.momd/VersionInfo.plist", "rb") as f:
            model = plistlib.load(f)
        name = model["NSManagedObjectModel_CurrentVersionName"]
        checksum = model["NSManagedObjectModel_VersionChecksums"][name]
        hashes = model["NSManagedObjectModel_VersionHashes"][name]
        version, build = info["CFBundleShortVersionString"], info["CFBundleVersion"]
    except FileNotFoundError:
        raise Problem(f"ScreenFlow 10 isn't at {app}")
    except KeyError as err:
        raise Problem(f"this ScreenFlow doesn't describe its format the way we expect ({err})")
    if checksum != KNOWN_MODEL:
        raise Problem(f"ScreenFlow {version} uses a document format this tool hasn't been tested with, "
                      "so nothing was written")
    return {"version": version, "build": build, "checksum": checksum, "hashes": hashes}


def probe(path):
    """Length, picture size and sound of a media file."""
    if not os.path.isfile(path):
        raise Problem(f"there's no file at {path}")
    try:
        done = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
                               path], capture_output=True, text=True)
    except FileNotFoundError:
        raise Problem("ffprobe is needed to read media files: brew install ffmpeg")
    if done.returncode:
        raise Problem(f"{path} can't be read as video or sound")
    data = json.loads(done.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not video and not audio:
        raise Problem(f"{path} has no video or sound")
    seconds = float((video or audio).get("duration") or data["format"].get("duration") or 0)
    if seconds <= 0:
        raise Problem(f"{path} has no length (still pictures aren't supported yet)")
    width = height = None
    if video:
        width, height = video["width"], video["height"]
        turn = next((d["rotation"] for d in video.get("side_data_list", []) if "rotation" in d), 0)
        if int(turn) % 180:
            width, height = height, width
    return {"seconds": seconds, "width": width, "height": height,
            "channels": int(audio["channels"]) if audio else 0}
