#!/usr/bin/env python3
"""Downloads only the iOS export template out of Godot's big templates file
(about 200 MB instead of 1.35 GB) by reading just the parts of the zip it
needs, and puts it where Godot looks for it.

    python3 tools/ci/fetch_ios_template.py 4.8
"""
import io
import os
import platform
import sys
import urllib.request
import zipfile

VERSION = sys.argv[1] if len(sys.argv) > 1 else "4.8"
URL = (f"https://github.com/godotengine/godot/releases/download/{VERSION}-stable/"
       f"Godot_v{VERSION}-stable_export_templates.tpz")


class HttpFile(io.RawIOBase):
    """A seekable file over HTTP range requests."""

    def __init__(self, url):
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"))
        self.url = head.url
        self.size = int(head.headers["Content-Length"])
        self.pos = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        if n < 0:
            n = self.size - self.pos
        if n == 0:
            return b""
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"})
        data = urllib.request.urlopen(req).read()
        self.pos += len(data)
        return data


def template_dir():
    name = f"{VERSION}.stable"
    if platform.system() == "Darwin":
        return os.path.expanduser(f"~/Library/Application Support/Godot/export_templates/{name}")
    if platform.system() == "Windows":
        return os.path.join(os.environ["APPDATA"], "Godot", "export_templates", name)
    return os.path.expanduser(f"~/.local/share/godot/export_templates/{name}")


def main():
    out = template_dir()
    os.makedirs(out, exist_ok=True)
    archive = zipfile.ZipFile(HttpFile(URL))
    for name in ("templates/version.txt", "templates/ios.zip"):
        with archive.open(name) as src, open(os.path.join(out, os.path.basename(name)), "wb") as dst:
            while chunk := src.read(8 << 20):
                dst.write(chunk)
        print("got", name)


if __name__ == "__main__":
    main()
