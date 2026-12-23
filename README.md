# screenflow-agent

Write a shot list in plain text, get a ScreenFlow project with the clips, cuts and titles in place, then polish it in ScreenFlow as usual. You or an AI agent can write the shot list.

```
canvas 1920x1080
title "PARTY CRAWLER" for 2:00 size 140
clip gameplay.mp4 from 3:00 to 8:15 mute
say "It starts with one crawler, and one very odd door."
zoom 150 at 2:00 on 50,40
title "Bring a crew" over for 3:00 place bottom
music theme.m4a volume 60
```

Times are `seconds:frames`, the same as ScreenFlow's clock, so "trim it at 15:15" means the same spot to everyone.

## Use it

Needs a Mac with ScreenFlow 10.5, Python 3.9 or later, and ffmpeg (`brew install ffmpeg`).

```
git clone https://github.com/gotoplanb/screenflow-agent && cd screenflow-agent
python3 -m screenflow_agent check  examples/teaser.shots     # print the timeline (needs the files it names)
python3 -m screenflow_agent script my.shots                  # the narration, to read aloud
python3 -m screenflow_agent build  my.shots draft.screenflow # make the project
python3 -m screenflow_agent show   draft.screenflow          # print any project's timeline
python3 -m screenflow_agent compare before.screenflow after.screenflow
```

Everything a shot list can say is in [docs/SHOTLIST.md](docs/SHOTLIST.md).

- **It only makes new projects.** It never changes one that exists, so your polishing is safe.
- **Your footage stays where it is.** Projects point to the files, so don't move them.
- **It stops if ScreenFlow's document format changes**, rather than write something that might not open.

## Where it's up to

| | |
|---|---|
| Titles and clip positions | Opened, edited and saved in ScreenFlow 10.5.2 |
| Reading projects, comparing versions | Works on projects ScreenFlow saved |
| Outside video and sound files | Open in the right places in ScreenFlow 10.5.2; edited and saved in ScreenFlow 10.5.2 |
| Zooms | Read from a zoom made in ScreenFlow; made by us, opened in ScreenFlow |
| Narration (`say`) | A stand-in voice and lower thirds to read from; not yet confirmed in ScreenFlow |
| Transitions, still pictures | Not yet |
| MCP server | Planned, on top of the same code |

`show` and `compare` cover clips and titles. They count things they can't read yet, such as transitions, instead of ignoring them.

The format isn't published. [docs/FORMAT.md](docs/FORMAT.md) has what we've worked out.

Not made by or connected with Telestream. ScreenFlow is their trademark.
