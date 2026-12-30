import ctypes as c
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


class Blob(c.Structure):
    _fields_ = [("length", c.c_uint32), ("data", c.c_void_p)]


def protect(raw, decrypt=False):
    buf = c.create_string_buffer(raw)
    source = Blob(len(raw), c.addressof(buf))
    result = Blob()
    api = c.windll.crypt32
    fn = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not fn(c.byref(source), None, None, None, None, 1, c.byref(result)):
        raise c.WinError()
    try:
        return c.string_at(result.data, result.length)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(result.data))


class Profiles:
    def __init__(self, path=None):
        self.path = path or Path(os.environ["LOCALAPPDATA"]) / "ZhiLian" / "models.dat"
        self.items = {}
        self.active = ""
        if self.path.exists():
            data = json.loads(protect(self.path.read_bytes(), True))
            self.items = data["items"]
            self.active = data["active"]

    def commit(self, items, active):
        encrypted = protect(json.dumps(dict(items=items,active=active)).encode())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(encrypted)
        try:
            tmp.replace(self.path)
        finally:
            tmp.unlink(missing_ok=True)
        self.items, self.active = items, active

    def save(self, name, data):
        self.commit({**self.items, name:data}, name)

    def remove(self, name):
        items = self.items.copy()
        del items[name]
        self.commit(items, next(iter(items), ""))
