# ROS 2 Humble on Pepper

Run a native ROS 2 Humble node on Pepper’s 32-bit Atom processor. The driver connects to the robot’s local NAOqi 2.5 service on port 9559. Other ROS 2 computers discover the node over DDS. Pepper can keep running the driver after the workstation disconnects.

## Install the onboard driver

From this checkout on a Linux workstation, install the supplied `pepper-humble.tar.gz` bundle. Substitute your Pepper’s SSH destination as needed. SSH handles authentication.

```bash
./install.sh nao@192.168.0.92 ../pepper-humble.tar.gz
```

The installer checks the CPU, NAOqi version, available space and transfer checksum. It extracts to a versioned directory under `~/.pepper-ros2/releases` and switches `~/.pepper-ros2/current` after extraction. Installation uses the `nao` account. It can be repeated with the same bundle.

## Run on Pepper

In an SSH session on Pepper, run the following for Wi-Fi. Use `eth0` for a wired robot. Choose the same ROS domain on Pepper and on each workstation that will communicate with it. Domain 67 was used for the hardware test.

```bash
export ROS_DOMAIN_ID=67
~/.pepper-ros2/current/pepper-driver --ros-args -p nao_ip:=127.0.0.1 -p network_interface:=wlan0
```

Ctrl-C stops a foreground driver. To run it independently of the SSH session, start it with `nohup` and redirect its output. Start one instance at a time because NAOqi gives its event callbacks unique names.

```bash
export ROS_DOMAIN_ID=67
nohup ~/.pepper-ros2/current/pepper-driver --ros-args -p nao_ip:=127.0.0.1 -p network_interface:=wlan0 \
  > ~/.pepper-ros2/driver.log 2>&1 < /dev/null &
echo $! > ~/.pepper-ros2/driver.pid
```

To stop that instance, run `kill -TERM "$(cat ~/.pepper-ros2/driver.pid)"` on Pepper. The installer leaves startup under operator control after a reboot.

## Use it from a ROS 2 workstation

On a workstation with ROS 2 Humble, set the domain and enable LAN discovery. The verifier subscribes to each stream, validates image payloads against their calibration, and requires successive timestamps. A Pepper 1.8A has a three-axis base IMU. The driver detects which inertial measurements the firmware actually provides.

```bash
source ./setup_workstation.bash
export ROS_DOMAIN_ID=67 ROS_LOCALHOST_ONLY=0
ros2 node info /naoqi_driver
python3 scripts/verify_pepper.py --timeout 60
ros2 topic pub --once /speech std_msgs/msg/String "{data: 'Hello from ROS two'}"
```

This workstation’s checkout includes the Humble Pepper interfaces and a compiled workstation driver in `.pepper-build/workstation`. `setup_workstation.bash` selects them. On a new workstation, install `ros-humble-naoqi-bridge-msgs` to inspect Pepper-specific audio, touch, joint-command and service interfaces. Standard images, laser, odometry, transforms and joint feedback use the standard ROS 2 message packages.

| Function | ROS 2 interfaces |
| --- | --- |
| Cameras | `/camera/{front,bottom,depth,ir}/image_raw` and matching `camera_info` on the tested Pepper |
| Motion feedback | `/joint_states`, `/odom`, `/tf`, `/imu/base` |
| Range and status | `/laser`, `/sonar/front`, `/sonar/back`, `/diagnostics` |
| Microphones and contact | `/audio`, `/head_touch`, `/hand_touch`, `/bumper` |
| Commands | `/speech`, `/joint_angles`, `/cmd_vel`, `/move_base_simple/goal` |
| Robot and language | `/naoqi_driver/get_robot_config`, `/naoqi_driver/get_language`, `/naoqi_driver/set_language` |

The compact install also includes the native Humble C++ talker and listener. Run `~/.pepper-ros2/current/pepper-driver talker` and `~/.pepper-ros2/current/pepper-driver listener` in separate shells on the same domain to check DDS independently of the hardware driver. Use the workstation for the general `ros2` CLI and development tools.

## Rebuild the bundle

Use an x86-64 Linux build host with support for i686 executables and unprivileged Bubblewrap namespaces. The build uses Python 3.9+, GNU tar, xz-utils, binutils, patch, util-linux and bubblewrap. Allow 16 GiB of free temporary space and about 2 GiB for the downloaded archive. `TMPDIR` selects the scratch location for driver compilation. Packaging uses the chosen build directory for its temporary files.

```bash
./build_ros2.sh
./install.sh nao@192.168.0.92
```

The build checks the immutable registry layer and inner archive hashes, applies the Pepper hardware and lifecycle patches, recompiles the node and `libnaoqi_driver.so` with the archived i686 compiler and assembles `.pepper-build/pepper-humble.tar.gz`. The bundle contains the native driver, Fast DDS, message type support, runtime loader, URDF and image transport plugins. The build uses the RoboBreizh Pepper Humble environment and the ROS-NAOqi driver. [RoboBreizh build](https://github.com/RoboBreizh-RoboCup-Home/pepper_os_humble) · [ROS-NAOqi driver](https://github.com/ros-naoqi/naoqi_driver2)

## Optional workstation driver

A workstation can also run the driver while Pepper provides NAOqi over Wi-Fi. For this mode, stop the onboard instance first. On an Ubuntu 22.04 Humble development workstation, install `ros-humble-naoqi-driver`, then build the included 2.5 compatibility patch. It supports the legacy touch callback interface on this firmware.

```bash
source /opt/ros/humble/setup.bash
./build_host_driver.sh
source .pepper-build/host_driver_ws/install/local_setup.bash
export ROS_DOMAIN_ID=67
ros2 launch naoqi_driver naoqi_driver.launch.py nao_ip:=192.168.0.92
```

For observed values and the scope of the physical checks, see the [hardware test record](HARDWARE_TEST.md).

The original cross-compilation scripts and instructions are in `legacy/`. Run them from that directory if reproducing the historical build.
