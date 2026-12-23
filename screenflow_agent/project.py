"""Turns a plan into a .screenflow project, and reads projects back."""
import datetime
import hashlib
import base64
import math
import os
import plistlib
import shutil
import tempfile
import uuid

from . import Problem, archive, mac, schema, shotlist, timecode
from .archive import Changeable, ChangeableText, Obj

DOCUMENT = "ScreenFlowDocument.dat"
_EPOCH = datetime.datetime(2001, 1, 1, tzinfo=datetime.timezone.utc)

CLIP = dict(
    activeMediaType=6, alpha=1.0, audioAutoLevel=0, audioDucking=0, audioDuckingPercent=0.1,
    audioEffect=0, audioEffectAmount=0.5, audioEffectName=ChangeableText("Presence"),
    audioRemoveBackgroundNoiseSuppressionAmount=0.8, blobStyle=0, blurSize=4.0, brightness=1.0,
    contentsRectData="[-1 -1 1 1]", contrast=1.0, dropShadow=0, enabled=1, forceAudioToStereo=0,
    freezeFrame=0, inPoint=0, locked=0, muteVolume=0, positionX=0.0, positionY=0.0, positionZ=0.0,
    reflection=0, reflectionOffset=0.3, reverse=0, rotationX=0.0, rotationY=0.0, rotationZ=0.0,
    roundedCornerAmount=0.0, saturation=1.0, scaleX=1.0, scaleY=1.0, shadowAngle=-45.0,
    shadowColor=Obj("NSColor", NSColorSpace=2, NSRGB=b"0 0 0\0"), shadowOffset=40.0,
    shadowOpacity=0.75, speed=1.0, volume=1.0)

# How a zoom differs from the clip it's on, besides where and how big.
ACTION = dict({k: CLIP[k] for k in schema.VIDEO_ACTION if k in CLIP}, interpolation=4,
              enableVideoMotionEffect=0, lockDurationToMotionDuration=0,
              videoMotionEffect=ChangeableText("Spring"))

SOURCE = dict(audioChannelCount=0, clutchAudioStreamID=-1, clutchVideoStreamID=-1, hasAudio=0,
              hasVideo=0, livesInPackage=0, shownInMediaLibrary=1, thumbnailInPointTimescale=0,
              thumbnailInPointValue=0, videoLongestGOPLength=0)

_MOVE = dict(buildMode="byLine", direction="w", distance=0.5, easing="easeInOutQuad", fade=True,
             overlap=0.0)
TITLE = dict(
    backgroundColor=Obj("NSColor", NSColorSpace=1, NSRGB=b"0 0 0 0.75\0"), backgroundImageFillType=1,
    backgroundType=0, buildInAnimationDurationSeconds=0.75, buildInAnimationEnabled=0,
    buildInAnimationName=ChangeableText("move"), buildInAnimationProperties=_MOVE,
    buildOutAnimationDurationSeconds=0.75, buildOutAnimationEnabled=0, buildOutAnimationName=ChangeableText("move"),
    buildOutAnimationProperties=_MOVE, cornerRound=20.0, innerMarginLeft=0.0, innerMarginTop=0.0,
    margin=25.0, useBackground=1, wrappingMode=0)


def _date():
    now = datetime.datetime.now(datetime.timezone.utc)
    return Obj("NSDate", **{"NS.time": (now - _EPOCH).total_seconds()})


def _styled(text, font, size):
    return Obj("NSAttributedString", NSString=text, NSAttributes={
        "Fill": True, "FillType": 0, "Stroke": False, "NSStrokeWidth": 3,
        "NSColor": Obj("NSColor", NSColorSpace=3, NSWhite=b"1\0"),
        "NSFont": Obj("NSFont", NSName=font, NSSize=float(size), NSfFlags=16),
        "NSParagraphStyle": Obj("NSMutableParagraphStyle", NSAlignment=2,  # centred, as archived
                               
                                NSAllowsTighteningForTruncation=1, NSDefaultTabInterval=28.0,
                                NSTabStops=[], NSTextLists=[])})


def _aim(spot, size, canvas):
    """Where a picture goes to centre a spot, without showing past its edge."""
    over = max(size / canvas - 1, 0)
    return min(max((0.5 - spot) * 2 * size / canvas, -over), over)


class _Nodes:
    def __init__(self):
        self.rows = {}

    def add(self, entity, values, **related):
        key = len(self.rows) + 1
        self.rows[key] = (entity, schema.pack(entity, values), related)
        return key

    def link(self, key, name, other):
        self.rows[key][2].setdefault(name, []).append(other)


def _nodes(plan, dest, bookmark, text_size):
    out, sources = _Nodes(), {}
    width, height = plan.canvas
    top = max(i.track for i in plan.items)
    out.add("DocumentProperties", dict(
        activeRect=f"{{{{0, 0}}, {{{width}, {height}}}}}", audioMonitorActive=1,
        canvasSize=f"{{{width}, {height}}}", filePath=dest,
        frameStepDuration=timecode.frame_units(plan.fps), maximumVisibleZorder=top,
        propertyDictionary=Changeable(snapping=True, showWaveforms=True, currentTransportTime=0,
                                      documentSaveCounter=1, zoom=0.5),
        timeScale=timecode.SCALE, volume=1.0))
    for z in range(-1, top + 1):
        out.add("Track", dict(audioEnabled=1, videoEnabled=1, zorder=z))
    for item in plan.items:
        clip = dict(CLIP, startTime=item.start, duration=item.duration, zorder=item.track)
        if item.kind in ("title", "words"):
            w, h = text_size(item.text, item.font, item.size)
            source = out.add("MediaSource", dict(SOURCE, contentUUID=str(uuid.uuid4()).upper(),
                                                 hasVideo=1, prettyName="Text Clip", type="text"))
            clip.update(TITLE, contentSizeAsString=f"{{{math.ceil(w)}, {math.ceil(h) + 2}}}",
                        textString=_styled(item.text, item.font, item.size),
                        positionY=1 - item.place / 50)
            key = out.add("TextClip", clip)
        else:
            info = item.info
            if item.path not in sources:
                sources[item.path] = out.add("MediaSource", dict(
                    SOURCE, addedWhen=_date(), audioChannelCount=info["channels"],
                    contentUUID=str(uuid.uuid4()).upper(), durationAsSeconds=info["seconds"],
                    durationTimescale=timecode.SCALE,
                    durationValue=int(info["seconds"] * timecode.SCALE), filePath=item.path,
                    filePathBookmark=bookmark(item.path), hasAudio=int(info["channels"] > 0),
                    hasVideo=int(bool(info["width"])), order=len(sources),
                    prettyName=os.path.splitext(os.path.basename(item.path))[0], type="file",
                    videoHeight=info["height"], videoWidth=info["width"]))
            source = sources[item.path]
            clip.update(inPoint=item.source_start, volume=item.volume, muteVolume=int(item.mute))
            if item.kind == "voice":
                clip["prettyName"] = f"Voice: {item.text}"
            if info["width"]:
                clip["scaleX"] = clip["scaleY"] = min(width / info["width"], height / info["height"])
            key = out.add("MediaClip", clip)
            for n, z in enumerate(item.zooms, 1):
                scale = clip["scaleX"] * z.scale
                out.link(key, "actions", out.add("VideoAction", dict(
                    ACTION, order=n, startTime=z.start, duration=z.duration, scaleX=scale, scaleY=scale,
                    positionX=_aim(z.on[0], info["width"] * scale, width),
                    positionY=-_aim(z.on[1], info["height"] * scale, height)), clip=[key]))
            if info["channels"]:
                mix = out.add("AudioChannelsMix", {}, clip=[key])
                out.link(key, "audioMix", mix)
                for n in range(info["channels"]):
                    pan = float(n % 2) if info["channels"] > 1 else 0.5
                    out.link(mix, "channels", out.add(
                        "AudioChannelMix", dict(gain=1.0, hidden=0, pan=pan), mix=[mix]))
        out.link(key, "source", source)
        out.link(source, "clips", key)
    return out.rows


def _metadata(app, seconds):
    hashes = app["hashes"]
    digest = hashlib.sha512(b"".join(k.encode() + hashes[k] for k in sorted(hashes))).digest()
    return {"NSStoreType": "Binary", "NSStoreUUID": str(uuid.uuid4()).upper(),
            "NSPersistenceFrameworkVersion": 1634, "NSPersistenceMaximumFrameworkVersion": 1634,
            "NSStoreModelVersionHashes": Changeable(hashes), "NSStoreModelVersionHashesVersion": 3,
            "NSStoreModelVersionHashesDigest": base64.b64encode(digest).decode(),
            "NSStoreModelVersionChecksumKey": app["checksum"], "NSStoreModelVersionIdentifiers": ["9.0"],
            "CFBundleVersion": app["build"], "CFBundleShortVersionString": app["version"],
            "kMDItemDurationSeconds": seconds}


def build(plan, dest, app=None, bookmark=mac.bookmark, text_size=mac.text_size):
    """Writes a new project. Never touches one that's already there."""
    dest = os.path.abspath(os.path.expanduser(dest))
    if not dest.endswith(".screenflow"):
        dest += ".screenflow"
    if os.path.lexists(dest):
        raise Problem(f"{dest} already exists, and this only makes new projects; pick another name")
    app = app or mac.app_info()
    nodes = _nodes(plan, dest, bookmark, text_size)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    work = tempfile.mkdtemp(prefix=".screenflow-agent-", dir=os.path.dirname(dest))
    try:
        os.chmod(work, 0o755)
        os.mkdir(os.path.join(work, "Media"))
        archive.write_store(os.path.join(work, DOCUMENT), nodes,
                            _metadata(app, plan.end / timecode.SCALE))
        with open(os.path.join(work, "version.plist"), "wb") as f:
            plistlib.dump({"CreationVersion": app["version"], "CreationVersionTag": app["build"],
                           "SCAsynchronousSavingEnabled": False}, f, fmt=plistlib.FMT_BINARY)
        os.rename(work, dest)
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    return dest


def read(path):
    """A project's timeline: its canvas, frame rate and clips, by id."""
    path = os.path.expanduser(path)
    document = os.path.join(path, DOCUMENT)
    if not os.path.isfile(document):
        raise Problem(f"there's no ScreenFlow project at {path}")
    nodes, _ = archive.read_store(document)
    named = {k: (e, schema.unpack(e, v), r) for k, (e, v, r) in nodes.items()}
    props = next((v for e, v, _ in named.values() if e == "DocumentProperties"), None)
    if not props:
        raise Problem("this project is laid out in a way this tool doesn't know")
    clips, other = {}, {}
    for key, (entity, v, related) in named.items():
        if not entity.endswith("Clip"):
            if entity not in schema.ENTITIES:
                other[entity] = other.get(entity, 0) + 1
            continue
        if v is None:
            raise Problem(f"this project has a {entity} this tool can't read")
        source = named.get((related.get("source") or [None])[0], (None, None, None))[1] or {}
        text = v.get("textString")
        zooms = []
        for n in related.get("actions", []):
            act = named[n][1] if named[n][0] == "VideoAction" else None
            if act:
                zooms.append((act["startTime"], act["duration"], round(act["scaleX"] / (v["scaleX"] or 1), 3),
                              (round(act["positionX"], 3), round(act["positionY"], 3))))
        zooms.sort()
        clips[key] = {
            "name": text.fields["NSString"] if text else v["prettyName"] or source.get("prettyName") or entity,
            "kind": "title" if text else source.get("type") or entity, "track": v["zorder"],
            "start": v["startTime"], "duration": v["duration"], "from": v["inPoint"],
            "scale": (v["scaleX"], v["scaleY"]), "position": (v["positionX"], v["positionY"]),
            "volume": round(v["volume"], 4), "speed": v["speed"], "mute": bool(v["muteVolume"]),
            "zooms": zooms}
    return {"canvas": props["canvasSize"], "fps": round(timecode.SCALE / props["frameStepDuration"]),
            "clips": clips, "other": other}


def compare(before, after):
    """What changed between two versions of a project, in words."""
    a, b, fps = before["clips"], after["clips"], after["fps"]
    t = lambda units: timecode.show(units, fps)
    zoom = lambda z: f"to {z[2]:.0%} at {t(z[0])} for {t(z[1])}"
    lines = []
    for key in sorted(set(a) | set(b)):
        if key not in b:
            lines.append(f"{a[key]['name']}: removed")
        elif key not in a:
            lines.append(f"{b[key]['name']}: added at {t(b[key]['start'])} for {t(b[key]['duration'])}")
        else:
            for field in a[key]:
                x, y = a[key][field], b[key][field]
                if field == "zooms":
                    lines += [f"{b[key]['name']}: zoom {zoom(z)} removed" for z in x if z not in y]
                    lines += [f"{b[key]['name']}: zoom {zoom(z)} added" for z in y if z not in x]
                elif x != y:
                    if field in ("start", "duration", "from"):
                        x, y = t(x), t(y)
                    lines.append(f"{b[key]['name']}: {field} {x} -> {y}")
    for kind in sorted(set(before["other"]) | set(after["other"])):
        x, y = before["other"].get(kind, 0), after["other"].get(kind, 0)
        if x != y:
            lines.append(f"{kind}: {x} -> {y}")
    return lines
