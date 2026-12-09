#!/usr/bin/env bash
# Build the ROS 2 Humble workstation driver for Pepper running NAOqi 2.5.
set -e -o pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
workspace="${1:-$repo_dir/.pepper-build/host_driver_ws}"
mkdir -p "$workspace/src"
workspace="$(cd "$workspace" && pwd)"
driver="$workspace/src/naoqi_driver"
revision="10c4ca969642ff8298495f8116ab880890624acd"
patch="$repo_dir/patches/naoqi-driver-2.1.2-pepper25.patch"

if [[ "${ROS_DISTRO:-}" != humble ]]; then
    source /opt/ros/humble/setup.bash
fi
if [[ ! -d "$driver/.git" ]]; then
    git clone https://github.com/ros-naoqi/naoqi_driver2.git "$driver"
    git -C "$driver" checkout --detach "$revision"
fi
if [[ "$(git -C "$driver" rev-parse HEAD)" != "$revision" ]]; then
    echo "Expected naoqi_driver $revision in $driver. Choose a fresh workspace." >&2
    exit 1
fi
if ! git -C "$driver" apply --reverse --check "$patch" 2>/dev/null; then
    git -C "$driver" apply --check "$patch"
    git -C "$driver" apply "$patch"
fi

# Limit memory use when compiling the driver's large template implementations.
export MAKEFLAGS="${MAKEFLAGS:--j2}"
colcon --log-base "$workspace/log" build --base-paths "$driver" \
    --build-base "$workspace/build" --install-base "$workspace/install" \
    --cmake-args -DCMAKE_BUILD_TYPE=Release
printf 'Source the workstation overlay with\n  source %q\n' "$workspace/install/local_setup.bash"
