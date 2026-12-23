"""ScreenFlowDocument.dat: a Core Data binary store holding two keyed archives."""
import plistlib
import struct
from plistlib import UID

from . import Problem

HEADER = ">8sIIQQQQQQ"
HEADER_SIZE = struct.calcsize(HEADER)
FLAGS = 0x08040800
SUPERS = {
    "NSArray": ["NSArray", "NSObject"],
    "NSMutableArray": ["NSMutableArray", "NSArray", "NSObject"],
    "NSDictionary": ["NSDictionary", "NSObject"],
    "NSMutableDictionary": ["NSMutableDictionary", "NSDictionary", "NSObject"],
    "NSMutableString": ["NSMutableString", "NSString", "NSObject"],
    "NSDictionaryMapNode": ["NSDictionaryMapNode", "NSStoreMapNode", "NSObject"],
    "NSMutableParagraphStyle": ["NSMutableParagraphStyle", "NSParagraphStyle", "NSObject"],
}


class Changeable(dict):
    """A dictionary ScreenFlow edits in place when it saves. As a plain one, saving crashes it."""


class ChangeableText(str):
    """The same, for words."""


class Obj:
    """An archived object. Numbers and bytes are stored in place, the rest by reference."""

    def __init__(self, cls, **fields):
        self.cls, self.fields = cls, fields

    def __eq__(self, other):
        return isinstance(other, Obj) and (self.cls, self.fields) == (other.cls, other.fields)

    def __repr__(self):
        return f"Obj({self.cls}, {self.fields})"


class _Encoder:
    def __init__(self):
        self.objects = ["$null"]
        self.classes, self.atoms, self.null = {}, {}, None

    def _put(self, value):
        self.objects.append(value)
        return UID(len(self.objects) - 1)

    def _class(self, name):
        if name not in self.classes:
            self.classes[name] = self._put(
                {"$classname": name, "$classes": SUPERS.get(name, [name, "NSObject"])})
        return self.classes[name]

    def ref(self, v):
        if v is None:
            if self.null is None:
                self.null = self._put({"$class": self._class("NSNull")})
            return self.null
        if isinstance(v, ChangeableText):
            return self._put({"NS.string": str(v), "$class": self._class("NSMutableString")})
        if isinstance(v, (bool, int, float, str, bytes)):
            key = (type(v), v)
            if key not in self.atoms:
                self.atoms[key] = self._put(v)
            return self.atoms[key]
        if isinstance(v, (list, tuple)):
            return self._put({"NS.objects": [self.ref(x) for x in v],
                              "$class": self._class("NSArray")})
        if isinstance(v, dict):
            return self._put({"NS.keys": [self.ref(k) for k in v],
                              "NS.objects": [self.ref(x) for x in v.values()],
                              "$class": self._class("NSMutableDictionary" if isinstance(v, Changeable)
                                                    else "NSDictionary")})
        if isinstance(v, Obj):
            out = {k: x if isinstance(x, (bool, int, float, bytes)) else self.ref(x)
                   for k, x in v.fields.items()}
            out["$class"] = self._class(v.cls)
            return self._put(out)
        raise TypeError(f"can't archive {type(v).__name__}")


def encode(name, value):
    e = _Encoder()
    top = e.ref(value)
    return plistlib.dumps({"$version": 100000, "$archiver": "NSKeyedArchiver",
                           "$top": {name: top}, "$objects": e.objects},
                          fmt=plistlib.FMT_BINARY, sort_keys=False)


def decode(data, name):
    try:
        plist = plistlib.loads(data)
        objects, top = plist["$objects"], plist["$top"][name]
    except Exception as err:
        raise Problem(f"this project's data can't be read ({err})")

    def value(v, busy):
        if not isinstance(v, UID):
            return v
        if v.data in busy:
            raise Problem("this project's data refers to itself")
        o, busy = objects[v.data], busy | {v.data}
        if not isinstance(o, dict):
            return None if v.data == 0 else o
        cls = objects[o["$class"].data]["$classname"]
        if cls == "NSNull":
            return None
        if cls in ("NSArray", "NSMutableArray", "NSSet", "NSMutableSet"):
            return [value(x, busy) for x in o["NS.objects"]]
        if cls in ("NSDictionary", "NSMutableDictionary"):
            return {value(k, busy): value(x, busy) for k, x in zip(o["NS.keys"], o["NS.objects"])}
        if cls in ("NSString", "NSMutableString"):
            return o["NS.string"]
        if cls in ("NSData", "NSMutableData"):
            return o["NS.data"]
        return Obj(cls, **{k: value(x, busy) for k, x in o.items() if k != "$class"})

    return value(top, frozenset())


def write_store(path, nodes, metadata):
    """nodes: {id: (entity, values, {relationship: [ids]})}"""
    rows = Changeable()
    for key, (entity, values, related) in nodes.items():
        fields = {"NSEntityName": entity, "NSPrimaryKey64": key, "NSAttributeValues": list(values)}
        if related:
            fields["NSRelatedNodes"] = Changeable((k, list(v)) for k, v in related.items())
        rows[key] = Obj("NSDictionaryMapNode", **fields)
    body, meta = encode("mapData", rows), encode("metadata", metadata)
    head = struct.pack(HEADER, b"CoreData", 1, FLAGS, HEADER_SIZE + len(body), len(meta),
                       HEADER_SIZE, len(body), max(nodes), 0)
    with open(path, "wb") as f:
        f.write(head + body + meta)


def read_store(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < HEADER_SIZE or data[:8] != b"CoreData":
        raise Problem(f"{path} isn't a ScreenFlow 10 document")
    _, _, _, meta_at, meta_len, body_at, body_len, _, _ = struct.unpack(HEADER, data[:HEADER_SIZE])
    rows = decode(data[body_at:body_at + body_len], "mapData")
    nodes = {k: (o.fields["NSEntityName"], o.fields["NSAttributeValues"],
                 o.fields.get("NSRelatedNodes") or {}) for k, o in rows.items()}
    return nodes, decode(data[meta_at:meta_at + meta_len], "metadata")
