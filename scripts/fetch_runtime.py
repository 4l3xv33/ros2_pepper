#!/usr/bin/env python3
"""Download the published RoboBreizh i686 ROS 2 Humble runtime."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
from urllib.request import Request, urlopen


REPOSITORY = "neaum/pepper_os_ros2_humble_32b"
# Final layer of manifest sha256:d31e48014dabe0d0e7d3aa5f14b80fb531ae942ad982cae84cadc1f452f4d2b3.
LAYER_SHA256 = "63cb3546dea1dfa146dda063f81bbf98a8e60604f606d56f256dac2e5a93f98c"
ARCHIVE_SHA256 = "d831adcc952f759d993bb26d8a710b8cd484bdae59c51078e40b72a367a391f1"
LAYER_SIZE = 1957221675
ARCHIVE_SIZE = 1956634770
MEMBER = "tmp/pepper_os.tar.lzma"
BLOCK = 1024 * 1024


class LayerReader:
    """Count and hash the original compressed bytes as tarfile consumes them."""

    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.size = 0

    def read(self, size):
        data = self.stream.read(size)
        self.size += len(data)
        if self.size > LAYER_SIZE:
            raise ValueError("Registry layer exceeds its published size")
        self.digest.update(data)
        return data


def archive_is_valid(path):
    if not path.is_file() or path.stat().st_size != ARCHIVE_SIZE:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as archive:
        for block in iter(lambda: archive.read(BLOCK), b""):
            digest.update(block)
    return digest.hexdigest() == ARCHIVE_SHA256


def unpack_layer(stream, output):
    reader = LayerReader(stream)
    digest = hashlib.sha256()
    found = False
    with tarfile.open(fileobj=reader, mode="r|gz", bufsize=BLOCK) as layer:
        for member in layer:
            if member.name != MEMBER:
                continue
            if found or not member.isreg() or member.size != ARCHIVE_SIZE:
                raise ValueError("Unexpected runtime archive member in registry layer")
            found = True
            with layer.extractfile(member) as source:
                for block in iter(lambda: source.read(BLOCK), b""):
                    output.write(block)
                    digest.update(block)
    # tarfile stops at the tar end marker, before all compressed bytes in some layers.
    while reader.read(BLOCK):
        pass
    if reader.size != LAYER_SIZE or reader.digest.hexdigest() != LAYER_SHA256:
        raise ValueError("Registry layer failed size or SHA-256 verification")
    if not found or output.tell() != ARCHIVE_SIZE or digest.hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Runtime archive failed size or SHA-256 verification")


def fetch(target):
    if archive_is_valid(target):
        print(f"Verified existing runtime {target}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    token_url = f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{REPOSITORY}:pull"
    with urlopen(token_url, timeout=60) as response:
        token = json.load(response)["token"]
    url = f"https://registry-1.docker.io/v2/{REPOSITORY}/blobs/sha256:{LAYER_SHA256}"
    request = Request(url)
    request.add_unredirected_header("Authorization", "Bearer " + token)
    print(f"Downloading the 1.96 GB Pepper runtime to {target}", flush=True)
    temporary = None
    try:
        with urlopen(request, timeout=90) as stream:
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=target.name + ".", delete=False) as output:
                temporary = Path(output.name)
                unpack_layer(stream, output)
        os.replace(temporary, target)
        print(f"Verified SHA-256 {ARCHIVE_SHA256}")
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", default="pepper_os.tar.lzma", type=Path)
    args = parser.parse_args()
    try:
        fetch(args.output)
    except (OSError, ValueError, KeyError, tarfile.TarError, EOFError) as exc:
        print(f"Could not fetch the Pepper runtime: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
