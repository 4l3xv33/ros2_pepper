#!/usr/bin/env python3
"""Install a compact Pepper Humble bundle over SSH as the robot's normal user."""

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import tarfile


# Keep the transfer, checksum, extraction and activation under the same lock.
# Use only commands available on Pepper's factory Gentoo image.
INSTALL = r"""
set -eu
umask 077
digest=$1
required_kb=$2
case "$(uname -m)" in i?86) ;; *) echo "Expected a 32-bit x86 Pepper" >&2; exit 1;; esac
case "$(qicli call ALSystem.systemVersion)" in *2.5.*) ;; *) echo "Expected NAOqi 2.5" >&2; exit 1;; esac
base=$HOME/.pepper-ros2
mkdir -p "$base/releases"
exec 9>"$base/install.lock"
flock -n 9 || { echo "Another Pepper installation is running" >&2; exit 1; }
if [ -e "$base/current" ] && [ ! -L "$base/current" ]; then
    echo "$base/current already exists as a regular file or directory" >&2
    exit 1
fi
release=$base/releases/$digest
if [ ! -d "$release" ]; then
    available=$(df -Pk "$base" | awk 'END {print $4}')
    [ "$available" -ge "$required_kb" ] || { echo "Need $required_kb KiB free on Pepper" >&2; exit 1; }
    stage=$(mktemp -d "$base/releases/.install.XXXXXX")
    trap 'rm -rf "$stage"' EXIT
    trap 'exit 1' HUP INT TERM
    cat > "$stage/bundle.tar.gz"
    (cd "$stage" && echo "$digest  bundle.tar.gz" | sha256sum -c -) >&2
    mkdir "$stage/runtime"
    tar -xzf "$stage/bundle.tar.gz" -C "$stage/runtime"
    test -x "$stage/runtime/pepper-driver"
    mv "$stage/runtime" "$release"
fi
test -x "$release/pepper-driver"
python -c 'import os, sys, tempfile
base, digest = sys.argv[1:]
temp = tempfile.mkdtemp(prefix=".activate.", dir=base)
link = os.path.join(temp, "current")
try:
    os.symlink("releases/" + digest, link)
    os.rename(link, os.path.join(base, "current"))
finally:
    if os.path.islink(link): os.unlink(link)
    os.rmdir(temp)' "$base" "$digest"
echo "Installed $base/current/pepper-driver"
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", help="SSH destination, for example nao@192.168.0.92")
    parser.add_argument("bundle", type=Path, help="output of pack_runtime.py (.tar.gz)")
    parser.add_argument("-F", "--ssh-config", type=Path, help="use an SSH configuration file")
    args = parser.parse_args()
    digest = hashlib.sha256()
    with args.bundle.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r:gz") as archive:
            members = archive.getmembers()
            for member in members:
                path = PurePosixPath(member.name)
                if (not path.parts or path.parts[0] not in {"bin", "lib", "share", "pepper-driver"}
                        or ".." in path.parts or not (member.isfile() or member.isdir())):
                    parser.error(f"unexpected bundle entry {member.name!r}")
            if not any(m.name.removeprefix("./") == "pepper-driver" and m.isfile() for m in members):
                parser.error("expected the compact driver bundle from pack_runtime.py")
            expanded = sum(m.size for m in members)
        required_kb = (args.bundle.stat().st_size + expanded) // 1024 + 16384
        command = shlex.join(["sh", "-c", INSTALL, "install", digest.hexdigest(), str(required_kb)])
        ssh = ["ssh", "-T"]
        if args.ssh_config:
            ssh.extend(["-F", str(args.ssh_config)])
        source.seek(0)
        subprocess.run([*ssh, "--", args.destination, command], stdin=source, check=True)


if __name__ == "__main__":
    main()
