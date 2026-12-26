"""
One build of the runtime, as its manifest says (maker/out/runtime.json, written by maker/runtime/manifest.py from the
build's own headers): its id, the numbers makerkit writes into a project (its records' sizes, its scenes', actors' and
objects' ids, the flags it has) and the font's widths. A project is written for exactly one build.
"""

import json

from . import oot
from .base import MakerError, need

FORMAT = 2


class Runtime:
    def __init__(self, manifest):
        if not isinstance(manifest, dict):
            manifest = json.load(open(manifest))
        need(manifest.get("format") == FORMAT, f"the runtime's manifest is format {manifest.get('format')!r}, this "
                                               f"makerkit's {FORMAT}")
        self.m = manifest
        self.id = int(manifest["id"], 16) if isinstance(manifest["id"], str) else manifest["id"]
        self.values = manifest["values"]
        self.actors = manifest["actors"]
        self.objects = manifest["objects"]
        self.scenes = manifest["scenes"]
        self.entrance_scenes = manifest["entrance_scenes"]
        self.sequences = manifest.get("sequences", {})
        self.parts = manifest.get("parts", [])
        # The game's own scenes in the plain ROM: each one's file and its rooms' as rows of its file table, and how many
        # rows it has (gameroom.py reads the game's rooms from the maker's own ROM with them)
        self.game_scenes = manifest.get("game_scenes")
        self.game_files = manifest.get("game_files")
        # The cutscenes' animation library (maker/runtime/parts/cutscene_anims.py): Link's and each look's, by name
        self.animations = manifest.get("animations") or {}
        self._models = None  # (its models by id, once one's asked for)

    @property
    def models(self):
        """The game's models a maker can place (maker/runtime/parts/models.py, which has what each entry is)"""
        return self.m.get("models") or {"groups": [], "files": {}, "list": []}

    def model(self, id):
        """A model by its id, or None (one of Ocarina of Time's, "oot:...", from its own list: oot.py)"""
        if oot.is_one(id):
            return oot.entry(id)
        if self._models is None:
            self._models = {m["id"]: m for m in self.models["list"]}
        return self._models.get(id)

    def animations_of(self, look):
        """Link's animations (look "link") or a person's look's: [{name, group, addr, frames, loop}]"""
        anims = self.animations.get("link") if look == "link" else (self.animations.get("looks") or {}).get(look)
        return anims or []

    def animation(self, look, name):
        """Animation `name` of Link's (look "link") or of a person's look: its entry (addr, frames, loop), or None"""
        return next((a for a in self.animations_of(look) if a.get("name") == name), None)

    def value(self, name):
        need(name in self.values, f"internal: the runtime's manifest has no {name} (an older runtime: build it again)",
             code="runtime-old")
        return self.values[name]

    def has(self, name):
        return name in self.values

    def actor(self, name):
        if isinstance(name, int):
            return name
        need(name in self.actors, f"{name} isn't an actor of the game's or the runtime's", code="actor-unknown")
        return self.actors[name]

    def object(self, name):
        if isinstance(name, int):
            return name
        need(name in self.objects, f"{name} isn't an object of the game's or the runtime's", code="object-unknown")
        return self.objects[name]

    def scene_id(self, name):
        if isinstance(name, int):
            return name
        need(name in self.scenes, f"{name} isn't a scene of the game's", code="game-scene-unknown")
        return self.scenes[name]

    def maker_scene(self, n):
        """(its scene id, its entrance scene) of the maker's scene n"""
        need(0 <= n < self.value("MOD_MAKER_SCENES"), f"the maker has scenes 0 to {self.value('MOD_MAKER_SCENES') - 1}")
        return self.value(f"SCENE_MOD_MAKER_{n}"), self.value(f"ENTR_SCENE_MOD_MAKER_{n}")

    def record_size(self, struct_name):
        return self.value(f"sizeof({struct_name})")

    def font_widths(self):
        return self.m["font_widths"]

    def box_line_max(self, box_type):
        return self.m.get("box_line_max", {}).get(str(box_type))

    def check_rom(self, table):
        """The ROM's runtime table against this manifest"""
        if table["runtime"] != self.id:
            raise MakerError(f"the ROM is runtime 0x{table['runtime']:08X}, the manifest 0x{self.id:08X}: give makerkit "
                             "the ROM and the manifest of one build (maker/out/)")
        need(table["pool_vrom"] == self.m["pool_vrom"], "the ROM's pool isn't where its manifest says")
