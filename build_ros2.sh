#!/usr/bin/env bash
# Assemble the native i686 ROS 2 Humble driver from the published Pepper build.
set -euo pipefail
repo=$(cd "$(dirname "$0")" && pwd)
build_dir=${1:-"$repo/.pepper-build"}
mkdir -p "$build_dir"
python3 "$repo/scripts/fetch_runtime.py" "$build_dir/pepper_os.tar.lzma"
python3 "$repo/scripts/build_driver.py" "$build_dir/pepper_os.tar.lzma" "$build_dir/libnaoqi_driver.so"
python3 "$repo/scripts/pack_runtime.py" "$build_dir/pepper_os.tar.lzma" \
    "$build_dir/pepper-humble.tar.gz" --driver-library "$build_dir/libnaoqi_driver.so" \
    --driver-node "$build_dir/naoqi_driver_node"
