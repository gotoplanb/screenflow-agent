import os
import tempfile
import unittest

from screenflow_agent import Problem, archive, project, schema, shotlist, timecode

APP = {"version": "10.5.2", "build": "1", "checksum": "x", "hashes": {"MediaClip": b"1" * 32}}
FILES = {"game.mp4": dict(seconds=20.0, width=1280, height=720, channels=2),
         "tall.mp4": dict(seconds=5.0, width=1080, height=1920, channels=0),
         "song.m4a": dict(seconds=60.0, width=None, height=None, channels=1)}


def plan(text):
    return shotlist.parse(text, "/footage", probe=lambda p: FILES[os.path.basename(p)])


class Times(unittest.TestCase):
    def test_same_as_screenflow_shows(self):
        self.assertEqual(timecode.parse("15:15", 30), 46500)
        self.assertEqual(timecode.parse("17:09", 30), 51900)
        self.assertEqual(timecode.parse("1:02:03", 30), (62 * 30 + 3) * 100)
        self.assertEqual(timecode.parse("15.5s", 30), 46500)
        for text in ("0:00", "17:09", "1:02:03", "59:29"):
            self.assertEqual(timecode.show(timecode.parse(text, 30), 30), text)

    def test_refuses(self):
        for text in ("15:30", "15", "x", "1:75:00", "-1:00"):
            with self.assertRaises(Problem, msg=text):
                timecode.parse(text, 30)
        with self.assertRaises(Problem):
            timecode.frame_units(29)


class ShotLists(unittest.TestCase):
    def test_runs_in_order(self):
        p = plan('title "Hello" for 2:00\nclip game.mp4 from 3:00 to 5:15\ntitle "Wow" over for 1:00\n'
                 'clip game.mp4 for 1:00 mute\nmusic song.m4a volume 40')
        self.assertEqual([(i.start, i.duration, i.track) for i in p.items],
                         [(0, 6000, 1), (6000, 7500, 1), (6000, 3000, 2), (13500, 3000, 1), (0, 16500, 0)])
        self.assertEqual(p.items[1].source_start, 9000)
        self.assertTrue(p.items[3].mute)
        self.assertEqual(p.items[4].volume, 0.4)

    def test_says_which_line(self):
        for text in ("clip game.mp4 to 21:00", "clip song.m4a", "music tall.mp4", 'title "x"', "clip game.mp4 frm 1:00",
                     "clip game.mp4 from", "zoom 2", 'title "x for 1:00', 'title "x" over for 1:00', "canvas big",
                     "clip game.mp4 to 1:00 for 1:00", "clip game.mp4 from 2:00 to 2:00", "clip game.mp4 volume loud"):
            with self.assertRaisesRegex(Problem, "^line 2: ", msg=text):
                plan("fps 30\n" + text)
        with self.assertRaisesRegex(Problem, "^line 2: this overlaps line 1"):
            plan("clip game.mp4 to 5:00\nclip game.mp4 at 4:00 to 5:00")
        with self.assertRaises(Problem):
            plan("# nothing")


class Projects(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def make(self, text, name="draft"):
        return project.build(plan(text), os.path.join(self.tmp.name, name), app=APP,
                             bookmark=lambda p: b"mark", text_size=lambda *a: (100.2, 40))

    def contents(self, path):
        with open(os.path.join(path, project.DOCUMENT), "rb") as f:
            return f.read()

    def test_reads_back(self):
        path = self.make('canvas 1920x1080\nclip game.mp4 from 3:00 to 5:15\nclip tall.mp4\n'
                         'title "Hi\\nthere" for 1:15 place bottom\nmusic song.m4a')
        found = project.read(path)
        clips = sorted(found["clips"].values(), key=lambda c: (c["track"], c["start"]))
        self.assertEqual([(c["name"], c["kind"], c["start"], c["duration"], c["from"]) for c in clips],
                         [("song", "file", 0, 27000, 0), ("game", "file", 0, 7500, 9000),
                          ("tall", "file", 7500, 15000, 0), ("Hi\nthere", "title", 22500, 4500, 0)])
        self.assertEqual(clips[1]["scale"], (1.5, 1.5))
        self.assertEqual(clips[2]["scale"], (0.5625, 0.5625))
        self.assertEqual((found["fps"], found["canvas"]), (30, "{1920, 1080}"))
        self.assertEqual(sorted(os.listdir(path)), ["Media", project.DOCUMENT, "version.plist"])

    def test_links_go_both_ways(self):
        nodes, _ = archive.read_store(os.path.join(self.make("clip game.mp4 to 1:00\nclip game.mp4 to 2:00"),
                                                   project.DOCUMENT))
        back = {"source": "clips", "clips": "source", "audioMix": "clip", "clip": "audioMix",
                "channels": "mix", "mix": "channels"}
        for key, (_, _, related) in nodes.items():
            for name, others in related.items():
                for other in others:
                    self.assertIn(key, nodes[other][2][back[name]])
        self.assertEqual(sum(e == "MediaSource" for e, _, _ in nodes.values()), 1)

    def test_never_overwrites(self):
        path = self.make("clip game.mp4")
        before = self.contents(path)
        with self.assertRaisesRegex(Problem, "already exists"):
            self.make("clip tall.mp4")
        self.assertEqual(before, self.contents(path))
        self.assertEqual(os.listdir(self.tmp.name), ["draft.screenflow"])

    def test_compare(self):
        a = project.read(self.make("clip game.mp4 to 5:00", "a"))
        b = project.read(self.make("clip game.mp4 from 0:10 to 5:00\nclip tall.mp4", "b"))
        self.assertEqual(project.compare(a, a), [])
        self.assertEqual(project.compare(a, b)[:2], ["game: duration 5:00 -> 4:20", "game: from 0:00 -> 0:10"])

    def test_bad_file(self):
        os.mkdir(os.path.join(self.tmp.name, "x.screenflow"))
        with open(os.path.join(self.tmp.name, "x.screenflow", project.DOCUMENT), "wb") as f:
            f.write(b"nope")
        with self.assertRaises(Problem):
            project.read(os.path.join(self.tmp.name, "x.screenflow"))

    def test_slot_counts(self):
        # As counted in projects ScreenFlow 10.5.2 saved.
        for entity, slots in dict(MediaSource=33, MediaClip=58, TextClip=83, Track=4, AudioChannelsMix=3,
                                  AudioChannelMix=6, DocumentProperties=10).items():
            self.assertEqual(len(schema.pack(entity, {})), slots, entity)


if __name__ == "__main__":
    unittest.main()
