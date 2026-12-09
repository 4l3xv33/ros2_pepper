#!/usr/bin/env python3
"""Rebuild Pepper's patched 32-bit driver from the pinned RoboBreizh development archive."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from fetch_runtime import archive_is_valid


DRIVER_SRC = Path("catkin_ros2/src/naoqi_driver2")
DRIVER_BUILD = Path("catkin_ros2/build/naoqi_driver")


def build(archive, output):
    if not archive_is_valid(archive):
        raise ValueError("Expected the verified pepper_os.tar.lzma from fetch_runtime.py")
    patches = Path(__file__).resolve().parents[1] / "patches"
    node = output.with_name("naoqi_driver_node")
    if output == node:
        raise ValueError("Output must name the driver library")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pepper-build-") as temporary:
        nao = Path(temporary).resolve() / "nao"
        nao.mkdir()
        print("Extracting the 32-bit development environment", flush=True)
        subprocess.run([
            "tar", "--lzma", "--no-same-owner", "-xf", str(archive.resolve()), "-C", str(nao),
            "--exclude=gentoo/var/db", "--exclude=gentoo/var/cache", "--exclude=gentoo/usr/local/portage",
            "--exclude=gentoo/usr/share/doc", "--exclude=gentoo/usr/share/man", "--exclude=gentoo/usr/share/locale",
            "gentoo", "ros2_humble", "catkin_ros2",
        ], check=True)
        for patch in ("onboard-sensors.patch", "onboard-lifecycle.patch"):
            with (patches / patch).open("rb") as changes:
                subprocess.run(["patch", "--batch", "--fuzz=0", "-p1"], cwd=nao / DRIVER_SRC, stdin=changes, check=True)
        # The publisher's CMake cache, symlinks and ELF interpreter use these absolute paths.
        command = ["bwrap", "--unshare-net"]
        for directory in ("/usr", "/lib", "/lib64", "/bin", "/etc"):
            command.extend(["--ro-bind", directory, directory])
        command.extend([
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/home",
            "--symlink", "/data/home/nao", "/home/nao", "--bind", str(nao), "/data/home/nao",
            "--symlink", "/data/home/nao/gentoo", "/tmp/gentoo", "--chdir", "/data/home/nao",
            "--clearenv", "--setenv", "HOME", "/home/nao", "--setenv", "EPREFIX", "/tmp/gentoo",
            "--setenv", "PATH", "/tmp/gentoo/usr/bin:/tmp/gentoo/bin:/usr/bin:/bin",
            "--setenv", "LD_LIBRARY_PATH", "/tmp/gentoo/usr/lib:/tmp/gentoo/lib",
            "--setenv", "SHELL", "/tmp/gentoo/bin/bash", "--setenv", "LANG", "C",
            "--", "/usr/bin/linux32", "/tmp/gentoo/bin/bash", "--noprofile", "--norc", "-ec",
            ". /tmp/gentoo/etc/profile\n"
            ". /home/nao/ros2_humble/install/local_setup.bash\n"
            ". /home/nao/catkin_ros2/install/local_setup.bash\n"
            "cd /data/home/nao/catkin_ros2/build/naoqi_driver\n"
            "make -j3 -f CMakeFiles/naoqi_driver.dir/build.make libnaoqi_driver.so\n"
            "exec make -f CMakeFiles/naoqi_driver_node.dir/build.make naoqi_driver_node",
        ])
        subprocess.run(command, check=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as staging:
            stage = Path(staging)
            shutil.copy2(nao / DRIVER_BUILD / "libnaoqi_driver.so", stage / "libnaoqi_driver.so")
            shutil.copy2(nao / DRIVER_BUILD / "naoqi_driver_node", stage / "naoqi_driver_node")
            os.replace(stage / "libnaoqi_driver.so", output)
            os.replace(stage / "naoqi_driver_node", node)
    print(f"Built {output} and {node}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path, help="output shared library; naoqi_driver_node is written alongside it")
    args = parser.parse_args()
    try:
        build(args.archive, args.output)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Build failed: {exc}\n")
