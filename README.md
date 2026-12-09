# ROS 2 Humble on Pepper

Run a native ROS 2 Humble node on Pepper’s 32-bit Atom processor. The driver connects to the robot’s local NAOqi 2.5 service on port 9559. Other ROS 2 computers discover the node over DDS. Pepper can keep running the driver after the workstation disconnects.

## Upstream credits

- **Esteve Fernandez** created the original `ros2_pepper` project and its early onboard ROS 2 build. This fork focuses on ROS 2 Humble. The original ROS 1 and experimental ROS 2 build scripts and instructions are available at commit `d9108bb`. [Esteve’s project](https://github.com/esteve/ros2_pepper) · [Historical build and instructions](https://github.com/4l3xv33/ros2_pepper/tree/d9108bb957ca431a306e3422bb552e14e25ec0e1)
- **RoboBreizh** built the 32-bit Gentoo environment for running ROS 2 Humble on Pepper 2.5. Our build uses their published environment, including its compiler and Humble libraries, to rebuild the onboard driver. [RoboBreizh’s Pepper Humble environment](https://github.com/RoboBreizh-RoboCup-Home/pepper_os_humble)
- **ROS-NAOqi** developed the ROS 2 driver that connects to NAOqi. It already implemented the camera streams, sensor feedback, speech and motion interfaces exercised on this robot. [ROS-NAOqi driver](https://github.com/ros-naoqi/naoqi_driver2)

## What this branch adds

We packaged the Humble driver and its runtime dependencies into a 65 MiB bundle that installs over SSH under the robot’s `nao` account. The build checks the upstream archive’s digest and requires no ROS 1 installation. We corrected the head-touch button IDs, made IMU reporting reflect the measurements available on each robot, and fixed driver shutdown and restart. We also added a workstation tool that checks successive sensor readings and pairs camera frames with their calibration messages. [Driver patches](patches/) · [Sensor verifier](scripts/verify_pepper.py)

## Tested on a physical Pepper

On December 9, 2026, we ran the driver onboard a **Pepper 1.8A with NAOqi 2.5.10.7**. A Humble workstation received calibrated 320×240 front, bottom, depth and infrared streams over Wi-Fi, along with four-channel 48 kHz audio buffers, 20 joint positions, odometry, transforms, base IMU readings, laser, both sonars and diagnostics.

We observed press and release events from the head, hand and bumper, confirmed a speech command completed, and exercised the configuration and language services. A head-yaw command produced measured movement. The base turned 5.2° and returned within 0.3° of its starting heading. A zero velocity command brought it to rest. The onboard driver then shut down cleanly and published all 12 available sensor and transform streams after restart. [Hardware test record and scope](HARDWARE_TEST.md)

## Install the onboard driver

If you already have `pepper-humble.tar.gz`, install it from a Linux workstation as shown below. To build it from this checkout, follow [Rebuild the bundle](#rebuild-the-bundle). Substitute your Pepper’s SSH destination as needed. SSH handles authentication.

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

The build checks the immutable registry layer and inner archive hashes, applies the Pepper hardware and lifecycle patches, recompiles the node and `libnaoqi_driver.so` with the archived i686 compiler and assembles `.pepper-build/pepper-humble.tar.gz`. The bundle contains the native driver, Fast DDS, message type support, runtime loader, URDF and image transport plugins.

## Optional workstation driver

A workstation can also run the driver while Pepper provides NAOqi over Wi-Fi. For this mode, stop the onboard instance first. On an Ubuntu 22.04 Humble development workstation, install `ros-humble-naoqi-driver`, then build the included 2.5 compatibility patch. It supports the legacy touch callback interface on this firmware.

```bash
source /opt/ros/humble/setup.bash
./build_host_driver.sh
source .pepper-build/host_driver_ws/install/local_setup.bash
export ROS_DOMAIN_ID=67
ros2 launch naoqi_driver naoqi_driver.launch.py nao_ip:=192.168.0.92
```
