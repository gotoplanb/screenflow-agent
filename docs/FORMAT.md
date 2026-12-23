# The ScreenFlow 10 project format

Worked out from projects saved by ScreenFlow 10.5.2. It isn't published by Telestream and may change.

A `.screenflow` project is a folder: `ScreenFlowDocument.dat`, `version.plist`, `Media/` (its own recordings) and `thumbnail.jpg` (not needed).

## ScreenFlowDocument.dat
A Core Data binary store: a 64-byte header, then two binary property lists made by `NSKeyedArchiver`.

Header, big-endian (`>8sIIQQQQQQ`): `CoreData`, 1, flags, metadata offset, metadata length, body offset (64), body length, highest object id, 0.

- **Body** (`mapData`): id to `NSDictionaryMapNode`, each with an entity name, its id, a list of values, and related ids by relationship name (empty ones are left out). Relationships are stored on both sides.
- **Metadata**: the store's id, versions, and the hash of each entity. We read the hashes from the installed app. The digest is the base64 SHA-512 of each name and hash, in name order.

Some containers must be the changeable kind, because Core Data edits them in place when ScreenFlow saves. The outer `mapData` dictionary has to be an `NSMutableDictionary`: with a plain `NSDictionary` the project opens and plays, then crashes ScreenFlow on the first save. We match ScreenFlow's own types everywhere, including each `NSRelatedNodes`.

## Values
Values have no names, only positions: lasting attributes in alphabetical order, the parent entity's first, then an empty slot for each calculated attribute and relationship. `screenflow_agent/schema.py` lists them. ScreenFlow's data model (`Scarlett.momd` in the app) has every entity's attributes, and Core Data can print it.

## What they mean
- Time is 3000 units a second. `frameStepDuration` is one frame: 100 at 30 fps.
- `zorder` is the track; higher is in front. There's a `Track` for each, and one at -1.
- `positionX` and `positionY` are fractions of half the canvas from its centre, with up positive.
- `scaleX` and `scaleY` multiply the media's size in pixels.
- A `MediaSource` is a file, shared by every clip cut from it. `type` is `file`, `screen`, `camera` or `text`.
- A title is a `TextClip` with a `text` source of its own. `contentSizeAsString` is the text's measured size.

- A zoom is a `VideoAction` on a clip: the scale and position to end on, with `startTime` counted from the clip's start and `order` from 1. `interpolation` 4 is what ScreenFlow uses by default.

- Centred text is `NSAlignment` 2 in the archive, though AppKit calls it 1.

## Not worked out yet
`Transition`, how a stereo file's channels are panned, and still pictures. For each, save a small project before and after one change and compare them.
