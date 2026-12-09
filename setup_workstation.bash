# Source from Bash on a ROS 2 Humble workstation.
source /opt/ros/humble/setup.bash || return
_pepper_build_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.pepper-build"
_pepper_host_prefix="$_pepper_build_dir/workstation"
if [[ -d "$_pepper_host_prefix" ]]; then
    export AMENT_PREFIX_PATH="$_pepper_host_prefix${AMENT_PREFIX_PATH:+:$AMENT_PREFIX_PATH}"
    export LD_LIBRARY_PATH="$_pepper_host_prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export PYTHONPATH="$_pepper_host_prefix/local/lib/python3.10/dist-packages${PYTHONPATH:+:$PYTHONPATH}"
fi
if [[ -f "$_pepper_build_dir/host_driver_ws/install/local_setup.bash" ]]; then
    source "$_pepper_build_dir/host_driver_ws/install/local_setup.bash"
fi
unset _pepper_build_dir _pepper_host_prefix
