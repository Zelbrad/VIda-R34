"""The vehicle skeleton: named bones with their local transforms, as in GTA V's RAGE vehicles.

GTA VI vehicles keep GTA V's bone names (chassis, bodyshell, bonnet, boot, door_dside_f, door_droop_dside_f,
wing_lf, window_lf, wheel_lf, bumper_f, ...). The bone numbers the meshlets and vertex streams use are indices
into this table, so a bone can be named instead of numbered, and its pivot (a door's hinge is its door_droop_*
parent) can be read and moved.

Bone entry, 80 bytes:
  +0x00 quaternion x, y, z, w (f32)      local rotation
  +0x10 translation x, y, z (f32)        local position, relative to the parent
  +0x1C u32 joaat(name)
  +0x20 scale x, y, z (f32)
  +0x30 u64 virtual pointer to the name (ASCII, zero-terminated)
  +0x40 u16 flags, u16 ?, u16 next sibling (0xFFFF none), u16 parent (0xFFFF root), u16 index, u16 id hash, u16, u16
The table is found by its root bone: an entry named "chassis" (vehicles) with index 0 and no parent.
"""
import math, struct
import numpy as np

ENTRY = 0x50


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF; h = (h + (h << 10)) & 0xFFFFFFFF; h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF; h ^= h >> 11; h = (h + (h << 15)) & 0xFFFFFFFF
    return h


class Bone:
    __slots__ = ('index', 'name', 'parent', 'rotation', 'translation', 'offset')

    def __repr__(self):
        return f'Bone({self.index}, {self.name!r}, parent {self.parent})'


class Skeleton:
    """The bones of a decoded resource, in index order, with world positions."""

    def __init__(self, data, virt, root='chassis'):
        self.d, self.virt = data, virt
        start = self._find(root)
        if start is None: raise ValueError(f'no skeleton with a root bone "{root}" in this resource')
        self.bones = []
        i = 0
        while True:
            e = start + ENTRY * i
            if e + ENTRY > virt: break
            name = self._name(e)
            if name is None or joaat(name) != struct.unpack_from('<I', data, e + 0x1C)[0]: break
            t = struct.unpack_from('<8H', data, e + 0x40)
            if t[4] != i: break
            b = Bone(); b.index, b.name, b.parent, b.offset = i, name, (None if t[3] == 0xFFFF else t[3]), e
            b.rotation = struct.unpack_from('<4f', data, e); b.translation = struct.unpack_from('<3f', data, e + 0x10)
            self.bones.append(b); i += 1
        self.by_name = {b.name: b for b in self.bones}

    def _name(self, e):
        p = struct.unpack_from('<Q', self.d, e + 0x30)[0]
        if not (0x50000000 <= p < 0x50000000 + self.virt): return None
        o = p - 0x50000000; end = self.d.find(b'\0', o, o + 96)
        s = self.d[o:end]
        return s.decode('ascii') if s and end > 0 and all(32 < c < 127 for c in s) else None

    def _find(self, root):
        h = struct.pack('<I', joaat(root)); at = 0
        while True:
            i = self.d.find(h, at, self.virt)
            if i < 0: return None
            e = i - 0x1C
            if e >= 0 and self._name(e) == root:
                t = struct.unpack_from('<8H', self.d, e + 0x40)
                if t[3] == 0xFFFF and t[4] == 0: return e
            at = i + 4

    def __len__(self): return len(self.bones)

    def __getitem__(self, key):
        return self.by_name[key] if isinstance(key, str) else self.bones[key]

    def index(self, name):
        if name not in self.by_name: raise KeyError(f'no bone named "{name}" in the donor (mci skeleton lists them)')
        return self.by_name[name].index

    def world(self, bone):
        """The bone's world transform as (3x3 rotation, position)."""
        b = self[bone]
        R, p = _rot(b.rotation), np.array(b.translation)
        while b.parent is not None:
            b = self.bones[b.parent]
            Rp = _rot(b.rotation)
            p = Rp @ p + np.array(b.translation); R = Rp @ R
        return R, p

    def position(self, bone): return self.world(bone)[1]

    def children(self, bone):
        i = self[bone].index
        return [b for b in self.bones if b.parent == i]

    def set_translation(self, data, bone, xyz):
        """Write a bone's local translation into `data` (a bytearray of the same resource)."""
        struct.pack_into('<3f', data, self[bone].offset + 0x10, *map(float, xyz))


def _rot(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
