#!/usr/bin/env python3
"""Pack the i686 Humble driver and its runtime closure from the RoboBreizh archive."""

import argparse
from collections import defaultdict, deque
from contextlib import contextmanager
import gzip
import lzma
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile


DRIVER = "catkin_ros2/install/naoqi_driver"
DEMO = "ros2_humble/install/demo_nodes_cpp"


@contextmanager
def open_archive(path, temp):
    try:
        archive = tarfile.open(path, "r:")
    except tarfile.ReadError:
        # The currently published SDK uses LZMA-alone. Some source builds use XZ.
        # Seekable tar storage lets us follow absolute colcon links without 600k extractions.
        print("Decompressing the SDK to temporary storage", flush=True)
        with lzma.open(path) as reader, (temp / "sdk.tar").open("wb") as writer:
            shutil.copyfileobj(reader, writer, 1024 * 1024)
        archive = tarfile.open(temp / "sdk.tar", "r:")
    with archive:
        yield archive


class SDK:
    def __init__(self, archive):
        self.archive = archive
        self.members = {}
        self.libraries = defaultdict(list)
        self.shares = {}
        for entry in archive:
            archive.members.clear()
            name = entry.name.removeprefix("./").rstrip("/")
            if entry.isdir():
                continue
            if name.startswith("/") or ".." in name.split("/"):
                raise ValueError(f"Unexpected SDK member path {name!r}")
            self.members[name] = entry
            basename = posixpath.basename(name)
            if name.startswith(("catkin_ros2/install/", "ros2_humble/install/")):
                fields = name.split("/", 3)
                if len(fields) == 4 and fields[3].startswith("share/"):
                    # Overlay metadata takes precedence over the same underlay entry.
                    self.shares.setdefault(fields[3], name)
                    if name.startswith("catkin_ros2/"):
                        self.shares[fields[3]] = name
            if ".so" in basename:
                if name.startswith("catkin_ros2/install/"):
                    priority = 0
                elif name.startswith("ros2_humble/install/"):
                    priority = 1
                elif posixpath.dirname(name) in {"gentoo/lib", "gentoo/usr/lib"}:
                    priority = 2
                elif name.startswith("gentoo/usr/lib/gcc/"):
                    priority = 3
                else:
                    continue
                self.libraries[basename].append((priority, name))

    def resolve(self, name):
        seen = set()
        while name not in seen:
            seen.add(name)
            member = self.members.get(name)
            if member is None:
                # Colcon may symlink a whole directory rather than its files.
                parent = posixpath.dirname(name)
                while parent and parent not in self.members:
                    parent = posixpath.dirname(parent)
                if not parent:
                    raise ValueError(f"Archive has no file for {name}")
                name = posixpath.join(self.link_target(parent, self.members[parent]), name[len(parent) + 1:])
                continue
            if member.isreg():
                return member
            name = self.link_target(name, member)
        raise ValueError(f"Archive link cycle at {name}")

    @staticmethod
    def link_target(path, member):
        target = member.linkname
        if member.islnk():
            return posixpath.normpath(target)
        if not member.issym():
            raise ValueError(f"Unexpected SDK file type at {path}")
        for prefix, replacement in (("/tmp/gentoo/", "gentoo/"), ("/data/home/nao/", ""), ("/home/nao/", "")):
            if target.startswith(prefix):
                return posixpath.normpath(replacement + target[len(prefix):])
        return posixpath.normpath(posixpath.join(posixpath.dirname(path), target))

    def copy(self, source, destination):
        member = self.resolve(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self.archive.extractfile(member) as reader, destination.open("wb") as writer:
            shutil.copyfileobj(reader, writer, 1024 * 1024)
        destination.chmod(0o755 if member.mode & 0o111 else 0o644)


def pack(sdk, root, driver_library, driver_node):
    queue = deque()
    owners = {"naoqi_driver", "demo_nodes_cpp", "image_transport", "rmw_fastrtps_cpp", "urdf_parser_plugin"}
    replacements = {"libnaoqi_driver.so": driver_library, "naoqi_driver_node": driver_node}

    def copy_elf(source, dest):
        replacement = replacements.get(dest.name)
        if replacement is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(replacement, dest)
        else:
            sdk.copy(source, dest)
        with dest.open("rb") as stream:
            ident = stream.read(20)
        if ident[:6] != b"\x7fELF\x01\x01" or ident[18:20] != b"\x03\x00":
            raise ValueError(f"Expected a little-endian i386 ELF at {source}")
        deps = subprocess.check_output(["readelf", "-d", str(dest)], text=True, env={"LC_ALL": "C"})
        queue.extend(re.findall(r"\(NEEDED\).*?\[([^]]+)\]", deps))
        subprocess.run(["strip", "--strip-unneeded", str(dest)], check=True)
        dest.chmod(0o755)

    for prefix, package, program in ((DRIVER, "naoqi_driver", "naoqi_driver_node"),
                                     (DEMO, "demo_nodes_cpp", "talker"), (DEMO, "demo_nodes_cpp", "listener")):
        copy_elf(f"{prefix}/lib/{package}/{program}", root / "bin" / program)

    # dlopen dependencies of rmw_implementation, rcl_logging, image_transport and glibc.
    queue.extend(("ld-linux.so.2", "librmw_fastrtps_cpp.so", "libimage_transport_plugins.so", "libtopics_library.so",
                  "liburdf_xml_parser.so",
                  "librcl_logging_spdlog.so", "libnss_files.so.2", "libnss_dns.so.2"))
    copied = {}
    while queue:
        library = queue.popleft()
        if "/" in library:
            raise ValueError(f"Cannot relocate dependency {library}")
        dest = root / "lib" / library
        if dest.exists():
            continue
        candidates = sdk.libraries.get(library)
        if not candidates:
            raise ValueError(f"Missing required library {library}")
        source = min(candidates)[1]
        if "/install/" in source:
            owners.add(source.split("/")[2])
        real_path = sdk.resolve(source).name
        if real_path in copied:
            dest.symlink_to(copied[real_path])
            continue
        copy_elf(source, dest)
        copied[real_path] = library
        # rosidl_typesupport dispatch selects the Fast DDS implementation at runtime.
        for lang in ("c", "cpp"):
            suffix = "__rosidl_typesupport_" + lang + ".so"
            if library.endswith(suffix):
                queue.append(library[:-len(suffix)] + "__rosidl_typesupport_fastrtps_" + lang + ".so")

    marker_root = "share/ament_index/resource_index"
    for pkg in sorted(owners):
        for relative in (f"{marker_root}/packages/{pkg}", f"share/{pkg}/package.xml"):
            if relative in sdk.shares:
                sdk.copy(sdk.shares[relative], root / relative)
    plugin_files = {
        "share/image_transport/default_plugins.xml",
        "share/urdf/urdf_parser_description.xml",
        f"{marker_root}/image_transport__pluginlib__plugin/image_transport",
        f"{marker_root}/urdf_parser_plugin__pluginlib__plugin/urdf",
    }
    for relative, source in sdk.shares.items():
        if (relative.startswith("share/naoqi_driver/share/")
                or relative in plugin_files
                or (relative.split("/")[1] in owners
                    and posixpath.basename(relative).lower().startswith(("license", "copying", "notice")))):
            sdk.copy(source, root / relative)

    expected = ("share/naoqi_driver/share/boot_config.json", "share/naoqi_driver/share/urdf/pepper.urdf",
                f"{marker_root}/packages/urdf_parser_plugin", *plugin_files)
    for name in expected:
        if not (root / name).is_file():
            raise ValueError(f"Missing required runtime resource {name}")
    shutil.copyfile(Path(__file__).with_name("pepper-driver"), root / "pepper-driver")
    (root / "pepper-driver").chmod(0o755)


def metadata(entry):
    entry.uid = entry.gid = entry.mtime = 0
    entry.uname = entry.gname = ""
    return entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="SDK archive from fetch_runtime.py, compressed or plain tar")
    parser.add_argument("output", type=Path, help="destination .tar.gz")
    parser.add_argument("--driver-library", type=Path, help="use this rebuilt i686 libnaoqi_driver.so")
    parser.add_argument("--driver-node", type=Path, help="use this rebuilt i686 naoqi_driver_node executable")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tempdir:
        temp = Path(tempdir)
        root = temp / "runtime"
        with open_archive(args.archive, temp) as archive:
            print("Indexing SDK and collecting driver dependencies", flush=True)
            pack(SDK(archive), root, args.driver_library, args.driver_node)
        with (temp / "compact.tar.gz").open("wb") as out:
            with gzip.GzipFile(filename="", fileobj=out, mode="wb", compresslevel=6, mtime=0) as gz:
                with tarfile.open(fileobj=gz, mode="w|") as bundle:
                    for entry in sorted(root.iterdir()):
                        bundle.add(entry, arcname=entry.name, filter=metadata)
        (temp / "compact.tar.gz").replace(args.output)
    print(f"Created {args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, lzma.LZMAError, tarfile.TarError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
