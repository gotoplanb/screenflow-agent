# Shot lists

One thing per line. `#` starts a comment. Put quotes round anything with a space in it.

Times are `seconds:frames` (`15:15`), `minutes:seconds:frames` (`1:02:10`), or seconds with an `s` (`15.5s`, moved to the nearest frame).

## Settings (before the first clip)
- `canvas 1920x1080`: the picture's size. This is the default.
- `fps 30`: 24, 25, 30, 50 or 60. 30 is the default.

- `voice NAME`: who reads the `say` lines, all of them on this Mac. A [Piper](https://github.com/OHF-Voice/piper1-gpl) voice file (`~/voices/en_US-ryan-high.onnx`), or a macOS voice (`Samantha`, the default). For Piper, have `piper` installed or put its path in `SCREENFLOW_AGENT_PIPER`.

## `clip FILE`
Clips play one after another. Each is scaled to fit the canvas.
- `from T`, `to T`: the part of the file to use. `for T` gives a length instead of `to`.
- `at T`: start at this time in the finished video. What follows carries on from its end.
- `volume 80`: a percentage, 0 to 200.
- `mute`: no sound.

## `zoom PERCENT`
Zooms the clip above it. 100 is the clip's normal size, and it stays zoomed until another zoom or the clip's end.
- `at T`: when it starts, counted from the start of the clip. Always needed.
- `for T`: how long the move takes. Half a second if you don't say.
- `on ACROSS,DOWN`: the spot to centre, as percentages from the top left. `50,50` is the middle. It stops at the picture's edge.

## `title "WORDS"`
Takes its own turn between clips. `\n` starts a new line.
- `for T`: how long. Always needed.
- `over`: goes on top of the clip or title before it, starting when that does.
- `at T`: start at this time.
- `size 96`, `font GillSans` (the font's PostScript name), `place top`, `center`, `bottom`, or how far down the picture as a percentage.

## `say "WORDS"`
A line of narration. It's spoken by the `voice`, and its words appear as a lower third, on a track of their own each.
- It starts with the clip or title above it, or just after the last line if that's still being said. `at T` picks a time.
- `volume 100` for the voice, `size 48` for the words.

The voice is a stand-in. To record your own in ScreenFlow, read the lower thirds as they come up with the voice track muted, then delete that track. Keep the words as subtitles, or delete their track too. `screenflow-agent script SHOTLIST` prints the lines with their times.

Spoken lines are kept in a `voice` folder beside the shot list, and only made again when the words or the voice change.

## `music FILE`
Plays under everything from the start, and stops when the pictures do.
- `from`, `to`, `for`, `at` and `volume`, as for clips.

File names are relative to the shot list. Mistakes are reported with their line number, and nothing is written.
