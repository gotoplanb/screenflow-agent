import os
import plistlib
import shutil
import subprocess
import tempfile
import unittest

from screenflow_agent import Problem, archive, mac, project, schema, shotlist, timecode, voice

APP = {"version": "10.5.2", "build": "1", "checksum": "x", "hashes": {"MediaClip": b"1" * 32}}
FILES = {"game.mp4": dict(seconds=20.0, width=1280, height=720, channels=2),
         "tall.mp4": dict(seconds=5.0, width=1080, height=1920, channels=0),
         "line.wav": dict(seconds=1.51, width=None, height=None, channels=1),
         "song.m4a": dict(seconds=60.0, width=None, height=None, channels=1)}


def plan(text):
    return shotlist.parse(text, "/footage", probe=lambda p: FILES[os.path.basename(p)],
                          speak=lambda text, voice, folder: "/footage/line.wav")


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
                     "clip game.mp4 from", "zoom 150 at 1:00", "wipe 2", 'title "x for 1:00', 'title "x" over for 1:00', "canvas big",
                     "clip game.mp4 to 1:00 for 1:00", "clip game.mp4 from 2:00 to 2:00", "clip game.mp4 volume loud"):
            with self.assertRaisesRegex(Problem, "^line 2: ", msg=text):
                plan("fps 30\n" + text)
        with self.assertRaisesRegex(Problem, "^line 2: this overlaps line 1"):
            plan("clip game.mp4 to 5:00\nclip game.mp4 at 4:00 to 5:00")
        with self.assertRaises(Problem):
            plan("# nothing")


class Narration(unittest.TestCase):
    def test_a_line_starts_with_its_picture_and_waits_its_turn(self):
        p = plan("clip tall.mp4\nsay 'One.'\nsay 'Two.'\nclip tall.mp4\nsay 'Three.'\nsay 'Four.' at 8:00")
        voices = [i for i in p.items if i.kind == "voice"]
        words = [i for i in p.items if i.kind == "words"]
        self.assertEqual([i.start for i in voices], [0, 5200, 15000, 24000])
        self.assertEqual(voices[0].duration, 4600)  # up to a whole frame
        self.assertEqual([i.start for i in words], [i.start for i in voices])
        # On screen a second longer, but never into the next line or past the end.
        self.assertEqual([i.end for i in words], [5200, 5200 + 7600, 15000 + 7600, 30000])

    def test_long_lines_are_broken(self):
        words = "The great Wizard of Oz promised to send Dorothy home, if only she would melt one more Witch for him."
        text = [i for i in plan(f'clip game.mp4\nsay "{words}"').items if i.kind == "words"][0].text
        self.assertEqual(text.count("\n"), 1)
        self.assertEqual(text.replace("\n", " "), words)

    def test_refuses(self):
        with self.assertRaisesRegex(Problem, "^line 2: this is still being said"):
            plan("clip tall.mp4\nsay 'Too late.' at 4:00")
        with self.assertRaisesRegex(Problem, "^line 3: this overlaps line 2"):
            plan("clip tall.mp4\nsay 'One.'\nsay 'Two.' at 1:00")

    @unittest.skipUnless(shutil.which("say"), "needs a Mac")
    def test_really_speaks_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = voice.speak("Hello there.", voice.DEFAULT, folder)
            made = os.stat(path).st_mtime_ns
            self.assertGreater(mac.probe(path)["seconds"], 0.3)
            self.assertEqual(voice.speak("Hello  there.", voice.DEFAULT, folder), path)
            self.assertEqual(os.stat(path).st_mtime_ns, made)
            with self.assertRaises(Problem):
                voice.speak("Hello.", "missing.onnx", folder)
            self.assertEqual(len(os.listdir(os.path.join(folder, "voice"))), 1)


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

    def test_zooms(self):
        shots = "clip game.mp4 to 10:00\nzoom 200 at 2:00 for 0:15 on 0,0\nzoom 100% at 5:00\nzoom 200 at 8:00 on 50,75"
        zooms = project.read(self.make(shots))["clips"]
        zooms = next(iter(zooms.values()))["zooms"]
        # Top left goes no further than the picture's edge; up is positive.
        self.assertEqual(zooms, [(6000, 1500, 2.0, (1.0, -1.0)), (15000, 1500, 1.0, (0.0, 0.0)),
                                 (24000, 1500, 2.0, (0.0, 1.0))])
        for bad in ("zoom 200 at 9:29", "zoom 200", "zoom 200 at 8:10", "zoom big at 9:00", "zoom 200 at 9:00 on 5"):
            with self.assertRaisesRegex(Problem, "^line 5: ", msg=bad):
                plan(shots + "\n" + bad)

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

    def test_what_screenflow_edits_is_changeable(self):
        path = os.path.join(self.make("clip game.mp4"), project.DOCUMENT)
        with open(path, "rb") as f:
            data = f.read()
        head = archive.struct.unpack(archive.HEADER, data[:64])
        plist = plistlib.loads(data[64:64 + head[6]])
        objects = plist["$objects"]
        kind = lambda ref: objects[objects[ref.data]["$class"].data]["$classname"]
        top = plist["$top"]["mapData"]
        self.assertEqual(kind(top), "NSMutableDictionary")
        for ref in objects[top.data]["NS.objects"]:
            node = objects[ref.data]
            if "NSRelatedNodes" in node:
                self.assertEqual(kind(node["NSRelatedNodes"]), "NSMutableDictionary")

    @unittest.skipUnless(os.path.isdir(mac.APP) and shutil.which("swiftc"), "needs ScreenFlow and swiftc")
    def test_survives_a_save(self):
        """Apple's save code, ScreenFlow's data model. Slow, but it caught a crash."""
        path = project.build(plan('title "A" for 1:00\nclip game.mp4\nzoom 150 at 1:00\nsay "Hello there"\ntitle "B" over for 1:00\nmusic song.m4a'),
                             os.path.join(self.tmp.name, "saved"), bookmark=lambda p: b"mark")
        check = os.path.join(self.tmp.name, "check")
        here = os.path.dirname(os.path.abspath(__file__))
        subprocess.run(["swiftc", os.path.join(here, "save_check.swift"), "-o", check], check=True, capture_output=True)
        done = subprocess.run([check, os.path.join(path, project.DOCUMENT)], capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), "ok", done.stderr[-1500:])

    def test_slot_counts(self):
        # As counted in projects ScreenFlow 10.5.2 saved.
        for entity, slots in dict(MediaSource=33, MediaClip=58, TextClip=83, Track=4, AudioChannelsMix=3,
                                  AudioChannelMix=6, DocumentProperties=10, VideoAction=36).items():
            self.assertEqual(len(schema.pack(entity, {})), slots, entity)


if __name__ == "__main__":
    unittest.main()
