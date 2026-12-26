"""
The cutscenes part (makerkit/parts/cutscenes.py; maker/README.md, "Cutscenes") against a runtime's manifest
(MAKER_RUNTIME, or maker/out/runtime.json): the sample's three cutscenes as records (each clip's in the order they begin,
Link and no one by the runtime's own numbers), a once cutscene's own kept flag, the film's actor put in its room for a
cutscene played as Link comes in (by a door, its spot and reach), an event's record naming its cutscene, the words that
close by themselves a copy of their message with a fade, acts from the animation library (Link's and a look's, by
address, their length their animation's) and the rig's pose keys as records (a moving one's places, turns and flips, an exact one's
arms and legs from hanging straight), a stop motion film a clip and a doll's keys for each it moves, and the mistakes, each where it is:
someone not in the scene, an animation not of the person's look, a door not its room's, both a look and a cutscene on
an event, a cutscene unknown, a bend out of range or of no joint, a key past its clip, too many keys or clips, a doll not in the scene, a speed or a
frame out of range.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import copy
import json
import os
import struct
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402


def runtime():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    return makerkit.Runtime(json.loads(Path(path).read_text())) if Path(path).exists() else None


def sample():
    return json.loads((MAKER / "projects/cutscenes.json").read_text())


CLIP = ">hhBBBBhH3h3h3h3h3BB"
# A pose key: its frame, its ease, a pad, the bends, the lift, how straight, a pad, the spot, the yaw, the flip
KEY = ">hBB45hhBB3hHh"


@unittest.skipIf(runtime() is None, "no runtime manifest (maker/build-runtime.sh)")
@unittest.skipIf(runtime() is not None and not runtime().has("ACTOR_EN_MAKER_CUTSCENE"), "a runtime without cutscenes")
class Cutscenes(unittest.TestCase):
    def setUp(self):
        self.rt = runtime()
        self.v = self.rt.value

    def signed(self, name):
        n = self.v(name)
        return n - (1 << 32) if n >= 1 << 31 else n

    def errors(self, project):
        result = makerkit.check(project, self.rt)
        return {(d["code"], d["path"]) for d in result["diagnostics"] if d["level"] == "error"}

    def test_the_sample_as_records(self):
        result = makerkit.check(sample(), self.rt)
        self.assertTrue(result["ok"], result["diagnostics"])
        ctx = result["context"]
        size, films = ctx.tables[self.v("MOD_MAKER_TABLE_CUTSCENES")]
        self.assertEqual(size, self.v("sizeof(ModMakerCutsceneRec)"))
        self.assertEqual(len(films), 3)
        csize, clips = ctx.tables[self.v("MOD_MAKER_TABLE_CLIPS")]
        self.assertEqual(csize, self.v("sizeof(ModMakerClipRec)"))
        project = sample()
        for k, (cs, rec) in enumerate(zip(project["cutscenes"], films)):
            first, count, frames, plays, flags = struct.unpack_from(">HHHBB", rec)
            # (a stop motion clip is one for each doll its pictures move)
            want = sum(len({who for pic in c["pictures"] for who in pic["dolls"]}) if t["kind"] == "puppet" else 1
                       for t in cs["tracks"] for c in t["clips"])
            self.assertEqual(count, want, cs["name"])
            starts = [struct.unpack_from(CLIP, clips[first + i])[0] for i in range(count)]
            self.assertEqual(starts, sorted(starts), f"{cs['name']}'s clips in the order they begin")
            self.assertEqual(bool(flags & self.v("EN_MAKER_CUTSCENE_ONCE")), cs.get("once", True))
            # Its length: its last clip's end
            ends = [struct.unpack_from(CLIP, clips[first + i])[:2] for i in range(count)]
            self.assertEqual(frames, max(a + b for a, b in ends))
        # Link and no one by the runtime's numbers: the hall's note is no one's, the hello's walks Ada's and Link's
        hello = [struct.unpack_from(CLIP, clips[i]) for i in range(struct.unpack_from(">HH", films[0])[1])]
        whos = {c[6] for c in hello}
        self.assertIn(self.signed("EN_MAKER_CUTSCENE_LINK"), whos)
        self.assertIn(self.signed("EN_MAKER_CUTSCENE_NOBODY"), whos)

    def test_a_once_cutscene_has_a_kept_flag_and_its_starts(self):
        ctx = makerkit.check(sample(), self.rt)["context"]
        _, films = ctx.tables[self.v("MOD_MAKER_TABLE_CUTSCENES")]
        flags = {struct.unpack_from(">HHHBB", rec)[3]: rec for rec in films[:2]}
        self.assertEqual(set(flags), {self.v("EN_MAKER_CUTSCENE_PLAYS_EVENT"), self.v("EN_MAKER_CUTSCENE_PLAYS_DOOR")})
        # The door's: its spot and reach in the record, the film's actor in the hall for it (its params the record)
        door = flags[self.v("EN_MAKER_CUTSCENE_PLAYS_DOOR")]
        x, y, z, reach = struct.unpack_from(">3hH", door, 8 + len(ctx.flag_bytes(None, "the test")))
        self.assertGreater(reach, 0)
        hall = ctx.scenes_seen[0].scene.rooms[1]
        films_here = [pl for pl in hall.places if pl.actor == "ACTOR_EN_MAKER_CUTSCENE"]
        self.assertEqual([pl.params for pl in films_here], [1])
        # The events' records name the hello and the puppets (each its index and one)
        _, events = ctx.tables[self.v("MOD_MAKER_TABLE_EVENTS")]
        self.assertEqual([rec[self.v("offsetof(ModMakerEventRec, cutscene)")] for rec in events], [1, 3])

    def test_words_that_close_by_themselves_are_a_copy_with_a_fade(self):
        ctx = makerkit.check(sample(), self.rt)["context"]
        copies = [k for k in ctx.text.messages if k.startswith("cutscene ")]
        self.assertEqual(sorted(copies), ["cutscene hello: ada_line2 (40)", "cutscene into_hall: hall_note (36)"])
        self.assertTrue(ctx.text.messages["cutscene hello: ada_line2 (40)"]["text"].endswith("{fade:40}"))
        self.assertNotIn("cutscene hello: ada_line1 (40)", ctx.text.messages)

    def test_mistakes_where_they_are(self):
        base = "/cutscenes/0/tracks"
        p = sample()
        p["cutscenes"][0]["tracks"][1]["clips"][0]["who"] = "bram"
        self.assertIn(f"{base}/1/clips/0/who", {path for _, path in self.errors(p)})
        p = sample()
        ada = next(k for k, t in enumerate(p["cutscenes"][0]["tracks"]) if t.get("who") == "ada")
        p["cutscenes"][0]["tracks"][ada]["clips"][0] = {"at": 0, "do": "act", "act": "nod"}
        self.assertIn(("anim-unknown", f"{base}/{ada}/clips/0/act"), self.errors(p))
        p = sample()
        p["cutscenes"][1]["plays"] = {"door": 5}
        self.assertIn("cutscene-door", {code for code, _ in self.errors(p)})
        p = sample()
        event = p["scenes"][0]["rooms"][0]["put"][1]
        event["look"] = {"at": [0, 0, 0]}
        self.assertTrue(self.errors(p))
        p = sample()
        p["scenes"][0]["rooms"][0]["put"][1]["cutscene"] = "nothing"
        self.assertTrue(any(path.startswith("/scenes/0/rooms/0/put/1") for _, path in self.errors(p)))

    def test_acts_from_the_library_and_poses_as_records(self):
        result = makerkit.check(sample(), self.rt)
        ctx = result["context"]
        _, films = ctx.tables[self.v("MOD_MAKER_TABLE_CUTSCENES")]
        _, clips = ctx.tables[self.v("MOD_MAKER_TABLE_CLIPS")]
        first, count = struct.unpack_from(">HH", films[0])
        hello = [struct.unpack_from(CLIP, clips[first + i]) for i in range(count)]
        acts = [c for c in hello if c[3] == self.v("EN_MAKER_CUTSCENE_DO_ACT")]
        # Link's wave and Ada's open arms: each its library's address, from frame 0 to its end at the game's speed,
        # its length the animation's (no "seconds" given), blended in over 5 frames
        for who, look, name in (("EN_MAKER_CUTSCENE_LINK", "link", "wave"), (None, "woman", "open_arms")):
            anim = self.rt.animation(look, name)
            got = [c for c in acts if ((c[8] & 0xFFFF) << 16 | (c[9] & 0xFFFF)) == anim["addr"]]
            self.assertEqual(len(got), 1, name)
            c = got[0]
            if who:
                self.assertEqual(c[6], self.signed(who))
            self.assertEqual((c[10], c[11], c[12], c[13]), (0, -1, 100, 5), name)
            self.assertEqual(c[1], anim["frames"], f"{name}'s length is its animation's")
        # The pose clips' keys: the cutscene's first and count, Ada's second key a second in, her head's bend in the
        # runtime's angles (its nod the other way round about her right-hand axis)
        size, keys = ctx.tables[self.v("MOD_MAKER_TABLE_POSE_KEYS")]
        self.assertEqual(size, self.v("sizeof(ModMakerPoseKeyRec)"))
        cs = sample()["cutscenes"][0]
        want = sum(len(c["keys"]) for t in cs["tracks"] for c in t["clips"] if c.get("do") == "pose")
        self.assertEqual(size, struct.calcsize(KEY))
        tail = 8 + len(ctx.flag_bytes(None, "the test")) + 8
        self.assertEqual(struct.unpack_from(">HH", films[0], tail), (0, want))
        poses = [c for c in hello if c[3] == self.v("EN_MAKER_CUTSCENE_DO_POSE")]
        ada = next(c for c in poses if c[6] != self.signed("EN_MAKER_CUTSCENE_LINK"))
        rec = struct.unpack(KEY, keys[ada[7] + 1])
        head = makerkit.parts.cutscenes.JOINTS.index("head")
        a = makerkit.parts.cutscenes.angle
        s16 = makerkit.parts.cutscenes.signed16
        self.assertEqual(rec[0], 20)
        self.assertEqual(rec[3 + head * 3:6 + head * 3], (s16(a(-20)), s16(a(15)), 0))
        link = next(c for c in poses if c[6] == self.signed("EN_MAKER_CUTSCENE_LINK"))
        self.assertTrue(link[5] & self.v("EN_MAKER_CUTSCENE_HOLD"), "Link's pose is held")

    def test_pose_and_act_mistakes_where_they_are(self):
        base = "/cutscenes/0/tracks"

        def posed(change):
            p = sample()
            k = next(k for k, t in enumerate(p["cutscenes"][0]["tracks"]) if t.get("name") == "Ada's pose")
            change(p["cutscenes"][0]["tracks"][k]["clips"][0])
            return k, self.errors(p)
        k, errs = posed(lambda c: c["keys"][1]["bends"].update(head=[200, 0, 0]))
        self.assertIn(("pose-bend", f"{base}/{k}/clips/0/keys/1/bends/head"), errs)
        k, errs = posed(lambda c: c["keys"][1]["bends"].update(tail=[1, 0, 0]))
        self.assertIn("pose-bend", {code for code, _ in errs})
        k, errs = posed(lambda c: c["keys"][1].update(at=5))
        self.assertIn(("pose-keys", f"{base}/{k}/clips/0/keys/1/at"), errs)
        k, errs = posed(lambda c: c.update(keys=[{"at": i * 0.05, "bends": {}} for i in range(self.v("EN_MAKER_CUTSCENE_KEYS") + 1)],
                                          seconds=self.v("EN_MAKER_CUTSCENE_KEYS") // 20 + 1))
        self.assertTrue(errs)  # (past the longest clip, or past the keys: whichever is asked first)
        k, errs = posed(lambda c: c["keys"][1].update(move=[0, 9999, 0]))
        self.assertIn(f"{base}/{k}/clips/0/keys/1/move", {path for _, path in errs})
        k, errs = posed(lambda c: c["keys"][1].update(spin=99999))
        self.assertIn(f"{base}/{k}/clips/0/keys/1/spin", {path for _, path in errs})
        k, errs = posed(lambda c: c.update(do="act", act="open_arms", speed=9, keys=None))
        self.assertIn("speed", {path.rsplit("/", 1)[-1] for _, path in errs})
        k, errs = posed(lambda c: c.update(do="act", act="open_arms", first_frame=999, keys=None))
        self.assertIn("first_frame", {path.rsplit("/", 1)[-1] for _, path in errs})

    def puppets(self, project=None):
        """The puppets film's clips and all the pose keys, as numbers"""
        result = makerkit.check(project or sample(), self.rt)
        self.assertTrue(result["ok"], result["diagnostics"])
        tables = result["context"].tables
        first, count = struct.unpack_from(">HH", tables[self.v("MOD_MAKER_TABLE_CUTSCENES")][1][2])
        clips = tables[self.v("MOD_MAKER_TABLE_CLIPS")][1][first:first + count]
        keys = tables[self.v("MOD_MAKER_TABLE_POSE_KEYS")][1]
        start = struct.unpack_from(">HH", tables[self.v("MOD_MAKER_TABLE_CUTSCENES")][1][2],
                                   8 + len(result["context"].flag_bytes(None, "the test")) + 8)[0]
        return [struct.unpack(CLIP, c) for c in clips], [struct.unpack(KEY, k) for k in keys[start:]]

    def test_a_stop_motion_film_is_a_clip_a_doll(self):
        clips, keys = self.puppets()
        clip = next(t for t in sample()["cutscenes"][2]["tracks"] if t["kind"] == "puppet")["clips"][0]
        dolls = [c for c in clips if c[3] == self.v("EN_MAKER_CUTSCENE_DO_PUPPET")]
        self.assertEqual(len(dolls), 2)
        lasts = clip["each"] * sum(p.get("hold", 1) for p in clip["pictures"])
        for c in dolls:
            who = "link" if c[6] == self.signed("EN_MAKER_CUTSCENE_LINK") else "ada"
            self.assertEqual(c[:2], (5, lasts), who)
            # Its keys: one for each picture that changes it, stepped to, straight, where its doll stands
            stances, at_frame, last = [], 0, None
            for picture in clip["pictures"]:
                if picture["dolls"][who] != last:
                    last = picture["dolls"][who]
                    stances.append((at_frame, last))
                at_frame += clip["each"] * picture.get("hold", 1)
            self.assertEqual(c[8], len(stances), who)
            for k, (frame, doll) in zip(keys[c[7]:c[7] + c[8]], stances):
                self.assertEqual((k[0], k[1]), (frame, self.v("EN_MAKER_CUTSCENE_EASE_STEP")))
                self.assertEqual((k[48], k[49]), (doll.get("lift", 0), self.v("MODPOSE_STRAIGHT")))
                self.assertEqual(list(k[51:54]), doll["pos"])
                self.assertEqual(k[54], makerkit.parts.cutscenes.angle(doll["yaw"]) & 0xFFFF)
        # A doll a picture leaves out stays as it was: no key for it
        p = sample()
        film = next(t for t in p["cutscenes"][2]["tracks"] if t["kind"] == "puppet")["clips"][0]
        for picture in film["pictures"][1:]:
            del picture["dolls"]["ada"]
        again, _ = self.puppets(p)
        self.assertEqual([c[8] for c in again if c[3] == dolls[0][3] and c[6] != self.signed("EN_MAKER_CUTSCENE_LINK")],
                         [1])

    def test_a_moving_pose_as_records(self):
        clips, keys = self.puppets()
        clip = next(t for t in sample()["cutscenes"][2]["tracks"] if t["kind"] == "actor")["clips"][1]
        c = next(c for c in clips if c[3] == self.v("EN_MAKER_CUTSCENE_DO_POSE") and c[0] == round(clip["at"] * 20))
        self.assertTrue(c[5] & self.v("EN_MAKER_CUTSCENE_MOVES"))
        mine = keys[c[7]:c[7] + c[8]]
        self.assertEqual(len(mine), len(clip["keys"]))
        for k, key in zip(mine, clip["keys"]):
            left, up, ahead = (round(n) for n in key.get("move", [0, 0, 0]))
            self.assertEqual((k[48], k[51:54], k[55]), (up, (left, 0, ahead), key.get("flip", 0)))
        # The whole stance ("exact"): in from what they did over the first key, out to it over the last
        straight = self.v("MODPOSE_STRAIGHT")
        self.assertEqual([k[49] for k in mine], [0] + [straight] * (len(mine) - 2) + [0])
        # A pose that only bends moves no one
        p = sample()
        pose = next(t for t in p["cutscenes"][2]["tracks"] if t["kind"] == "actor")["clips"][1]
        for key in pose["keys"]:
            for word in ("move", "spin", "flip"):
                key.pop(word, None)
        still, _ = self.puppets(p)
        still = next(x for x in still if x[3] == c[3] and x[0] == c[0])
        self.assertFalse(still[5] & self.v("EN_MAKER_CUTSCENE_MOVES"))

    def test_puppet_mistakes_where_they_are(self):
        base = "/cutscenes/2/tracks/1/clips/0"

        def filmed(change):
            p = sample()
            change(p["cutscenes"][2]["tracks"][1]["clips"][0])
            return self.errors(p)
        doll = {"pos": [0, 0, 0]}
        self.assertIn(("puppet-pictures", f"{base}/pictures"), filmed(lambda c: c.update(pictures=[])))
        self.assertIn(f"{base}/pictures/1/dolls/bram", {path for _, path in filmed(
            lambda c: c["pictures"][1]["dolls"].update(bram=doll))})
        self.assertIn(("pose-bend", f"{base}/pictures/2/dolls/link/bends/head"), filmed(
            lambda c: c["pictures"][2]["dolls"]["link"]["bends"].update(head=[0, 0, 190])))
        self.assertIn(f"{base}/each", {path for _, path in filmed(lambda c: c.update(each=0))})
        self.assertTrue(filmed(lambda c: c.update(pictures=[{"hold": 40, "dolls": {"link": doll}}] * 400)))

    def test_a_model_moves_but_plays_none_of_the_librarys(self):
        p = json.loads((MAKER / "projects/models.json").read_text())
        scene = p["scenes"][0]
        room = next(r for r in scene["rooms"] if any(t.get("name") == "rancher" for t in r.get("put", [])))

        def film(*clips):
            p["cutscenes"] = [{"name": "ranch", "scene": scene["name"], "room": room["name"], "plays": "enter",
                               "tracks": [{"kind": "actor", "who": "rancher", "clips": list(clips)}]}]
            return self.errors(p)
        self.assertEqual(film({"at": 0, "seconds": 1, "do": "pose", "keys": [
            {"at": 0, "bends": {}}, {"at": 1, "bends": {}, "move": [0, 60, 0], "spin": 360}]}), set())
        self.assertEqual(film({"at": 0, "do": "act", "act": "stand"}),
                         {("anim-unknown", "/cutscenes/0/tracks/0/clips/0/act")})

    def test_a_room_with_no_objects_keeps_the_last_rooms(self):
        # The hall has no object list of its own: the game keeps the foyer's (its woman's object) as Link comes in
        rooms = {r["name"]: r for r in makerkit.check(sample(), self.rt)["measures"]["scenes"][0]["rooms"]}
        self.assertEqual(rooms["hall"]["objects"].get("kept"), "foyer")
        self.assertEqual(rooms["hall"]["objects"]["used"], rooms["foyer"]["objects"]["used"])
        self.assertNotIn("kept", rooms["foyer"]["objects"])


if __name__ == "__main__":
    unittest.main()
