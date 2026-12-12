#!/usr/bin/env python3
"""Build the onboard ROS 2 driver and its NAOqi package on an x86-64 Linux host."""

import argparse
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from xml.etree import ElementTree

import build_driver
import fetch_runtime
from pack_runtime import SDK, open_archive, pack


SOURCE = Path(__file__).resolve().parent


def make_package(stage, output_dir):
    """Package the assembled runtime/ tree with the NAOqi service manifest."""
    for name in ("manifest.xml", "pepper-ros2.pml", "start-driver"):
        shutil.copy2(SOURCE / name, stage / name)
    manifest = ElementTree.parse(stage / "manifest.xml").getroot()
    filename = f"{manifest.attrib['uuid']}-{manifest.attrib['version']}.pkg"
    package = stage / filename
    subprocess.run(["qipkg", "make-package", "pepper-ros2.pml", "-o", str(package)], cwd=stage, check=True)
    subprocess.run(["qipkg", "validate-package", str(package)], check=True)
    return package.replace(output_dir / filename)


def build(output_dir):
    for tool in ("qipkg", "bwrap", "linux32", "tar", "lzma", "patch", "readelf", "strip"):
        if shutil.which(tool) is None:
            raise FileNotFoundError(f"Missing build tool: {tool}")

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / "pepper_os.tar.lzma"
    fetch_runtime.fetch(archive)
    with tempfile.TemporaryDirectory(dir=output_dir) as temporary:
        work = Path(temporary)
        stage = work / "package"
        stage.mkdir()
        library = work / "libnaoqi_driver.so"
        build_driver.build(archive, library)
        with open_archive(archive, work) as sdk:
            print("Collecting the onboard runtime and driver dependencies", flush=True)
            pack(SDK(sdk), stage / "runtime", library, work / "naoqi_driver_node")
        return make_package(stage, output_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path, nargs="?", default=SOURCE.parent / "build",
                        help="directory for the cached SDK and finished package (default: build/)")
    args = parser.parse_args()
    try:
        print(f"Built {build(args.output_dir)}")
    except (OSError, ValueError, KeyError, EOFError, tarfile.TarError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Build failed: {exc}\n")
