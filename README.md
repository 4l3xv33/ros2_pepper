# ROS 2 Humble on Pepper

Run a native ROS 2 Humble node on Pepper’s 32-bit Atom processor. The driver connects to the robot’s local NAOqi 2.5 service on port 9559. Other ROS 2 computers discover the node over DDS. Pepper can keep running the driver after the workstation disconnects.

## Upstream credits

- **Esteve Fernandez** created the original `ros2_pepper` project and its early onboard ROS 2 build. This fork focuses on ROS 2 Humble. The original ROS 1 and experimental ROS 2 build scripts and instructions are available at commit `d9108bb`. [Esteve’s project](https://github.com/esteve/ros2_pepper) · [Historical build and instructions](https://github.com/4l3xv33/ros2_pepper/tree/d9108bb957ca431a306e3422bb552e14e25ec0e1)
- **RoboBreizh** built the 32-bit Gentoo environment for running ROS 2 Humble on Pepper 2.5. Our build uses their published environment, including its compiler and Humble libraries, to rebuild the onboard driver. [RoboBreizh’s Pepper Humble environment](https://github.com/RoboBreizh-RoboCup-Home/pepper_os_humble)
- **ROS-NAOqi** developed the ROS 2 driver that connects to NAOqi. It already implemented the camera streams, sensor feedback, speech and motion interfaces exercised on this robot. [ROS-NAOqi driver](https://github.com/ros-naoqi/naoqi_driver2)

## What this branch adds

We packaged the Humble driver and its runtime dependencies into a 65 MiB bundle that installs over SSH under the robot’s `nao` account. The build checks the upstream archive’s digest and requires no ROS 1 installation. We corrected the head-touch button IDs, made IMU reporting reflect the measurements available on each robot, and fixed driver shutdown and restart. We also added a workstation tool that checks successive sensor readings and pairs camera frames with their calibration messages. [Driver patches](patches/) · [Sensor verifier](scripts/verify_pepper.py)

Two optional controls let you start ROS automatically at boot and turn Pepper’s social behaviors off or back on. [Installation and factory-reset recovery](#install-or-restore-after-a-factory-reset)

## Tested on a physical Pepper

On December 9, 2026, we ran the driver onboard a **Pepper 1.8A with NAOqi 2.5.10.7**. A Humble workstation received calibrated 320×240 front, bottom, depth and infrared streams over Wi-Fi, along with four-channel 48 kHz audio buffers, 20 joint positions, odometry, transforms, base IMU readings, laser, both sonars and diagnostics.

We observed press and release events from the head, hand and bumper, confirmed a speech command completed, and exercised the configuration and language services. A head-yaw command produced measured movement. The base turned 5.2° and returned within 0.3° of its starting heading. A zero velocity command brought it to rest. The onboard driver then shut down cleanly and published all 12 available sensor and transform streams after restart. [Hardware test record and scope](HARDWARE_TEST.md)

In a later chest-button power cycle, the ROS driver started automatically about **49 seconds into the new boot**. The workstation discovered `/naoqi_driver`, received successive samples from all 12 sensor and transform groups (including 20 joints and all four camera streams with calibration), and received `English` from the language service. At 90 and 106 seconds, all five social abilities were disabled and stopped, automatic activity launches were off, and base collision protection was active. NAOqi briefly started and stopped face tracking about 0.06 seconds apart during startup.

## Install or restore after a factory reset

Complete Pepper’s initial setup, reconnect it to the lab network, and confirm you can SSH in as `nao`. Run the commands below from the **repository root on a Linux workstation**. Set `robot` to the current SSH destination. The tested robot runs NAOqi 2.5 and uses the factory user systemd manager. All files are installed under the `nao` account.

**1. Restore the driver bundle.** Set the destination in your shell. The example installs a saved `pepper-humble.tar.gz` from the directory containing your checkout.

```bash
robot=nao@192.168.0.92
./install.sh "$robot" ../pepper-humble.tar.gz
```

If you only have the repository, run `./build_ros2.sh` and then `./install.sh "$robot"` to install the newly built archive. The installer checks the CPU, NAOqi version, available space and transfer checksum, then activates the versioned release through `~/.pepper-ros2/current`. [Build requirements](#rebuild-the-bundle)

**2. Install the boot service and the background behavior helper.** Use the same workstation shell. This sets up the tested combination of automatic ROS startup and manual control of social behavior. If an existing driver is running in a terminal or under `nohup`, stop that instance before starting the service. NAOqi accepts one driver registration at a time.

```bash
ssh "$robot" 'mkdir -p ~/.pepper-ros2/setup' &&
scp scripts/pepper-autonomy systemd/pepper-ros2.service "$robot:.pepper-ros2/setup/" &&
ssh "$robot" 'set -eu
  mkdir -p ~/.config/systemd/user
  install -m 700 ~/.pepper-ros2/setup/pepper-autonomy ~/.pepper-ros2/pepper-autonomy
  install -m 600 ~/.pepper-ros2/setup/pepper-ros2.service ~/.config/systemd/user/pepper-ros2.service
  ~/.pepper-ros2/pepper-autonomy off
  systemctl --user daemon-reload
  systemctl --user enable pepper-ros2.service
  systemctl --user start pepper-ros2.service'
```

Run this after Pepper finishes starting up. The two features are independent. For ROS autostart with Pepper’s usual social behavior, omit the `pepper-autonomy off` line. To use manual social control alone, install the helper and run `off`. The boot service uses ROS domain `67`, LAN discovery and `wlan0`. For wired use, change both occurrences of `wlan0` in the unit to `eth0` before copying it. [ROS startup unit](systemd/pepper-ros2.service) · [Behavior helper](scripts/pepper-autonomy)

### Operate the ROS startup service

Pepper starts the driver when the network interface has an IPv4 address and NAOqi’s motion and camera services respond. It retries during startup. Run these commands on **Pepper over SSH**.

| Task | Command |
| --- | --- |
| Check this boot and see recent driver logs | `systemctl --user status --no-pager -l pepper-ros2.service` |
| Check whether it starts on future boots | `systemctl --user is-enabled pepper-ros2.service` |
| Stop it for this session | `systemctl --user stop pepper-ros2.service` |
| Start it now | `systemctl --user start pepper-ros2.service` |
| Keep it stopped across boots | `systemctl --user stop pepper-ros2.service && systemctl --user disable pepper-ros2.service` |
| Restore autostart and start it now | `systemctl --user enable pepper-ros2.service && systemctl --user start pepper-ros2.service` |

For a foreground troubleshooting session, stop the service first, then run the following on Pepper. Ctrl-C stops the foreground driver. Use the service’s start command to switch back.

```bash
export ROS_DOMAIN_ID=67 ROS_LOCALHOST_ONLY=0
~/.pepper-ros2/current/pepper-driver --ros-args -p nao_ip:=127.0.0.1 -p network_interface:=wlan0
```

### Turn Pepper’s background behavior off or on

From the workstation, choose one command.

| Task | Command |
| --- | --- |
| Check the current settings | `ssh "$robot" '~/.pepper-ros2/pepper-autonomy status'` |
| Keep background behaviors off across boots | `ssh "$robot" '~/.pepper-ros2/pepper-autonomy off'` |
| Restore the robot’s saved settings | `ssh "$robot" '~/.pepper-ros2/pepper-autonomy on'` |

The first `off` saves this robot’s original settings and enables `pepper-manual.service`. It turns off face tracking, idle movement, eye blinking, listening and speaking gestures, and automatic activity launches. It also stops idle dialog. The service reapplies the settings when NAOqi is ready and checks them while Pepper runs. ROS commands, such as an explicit head turn or speech request, remain available.

In manual mode, `status` should show `enabled=False running=False` for all five abilities and `Automatic activity monitoring: False`. The `on` command disables the manual profile and restores the saved settings. For example, listening gestures were already off on the tested Pepper. Its protective reflexes are managed separately.

## Use it from a ROS 2 workstation

After a normal shutdown and startup, check the ROS service and behavior profile using the status commands above. On a workstation with ROS 2 Humble on the same network, verify discovery and live joint data. The full verifier also validates image payloads against their calibration and requires successive timestamps. A Pepper 1.8A has a three-axis base IMU. The driver detects which inertial measurements the firmware actually provides.

```bash
source ./setup_workstation.bash
export ROS_DOMAIN_ID=67 ROS_LOCALHOST_ONLY=0
ros2 node list --no-daemon --spin-time 4
ros2 topic echo --no-daemon --once --qos-reliability best_effort \
  /joint_states sensor_msgs/msg/JointState --field name
python3 scripts/verify_pepper.py --timeout 60
```

Expect `/naoqi_driver` in the node list and fresh joint names from Pepper. `setup_workstation.bash` selects available local build artifacts. On a new workstation, install `ros-humble-naoqi-bridge-msgs` to inspect Pepper-specific audio, touch, joint-command and service interfaces. Standard images, laser, odometry, transforms and joint feedback use the standard ROS 2 message packages.

To hear an explicit speech command from Pepper, run this on the workstation.

```bash
ros2 topic pub --once /speech std_msgs/msg/String "{data: 'Hello from ROS two'}"
```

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

A workstation can also run the driver while Pepper provides NAOqi over Wi-Fi. For this mode, stop the onboard instance first with `systemctl --user stop pepper-ros2.service` on Pepper. On an Ubuntu 22.04 Humble development workstation, install `ros-humble-naoqi-driver`, then build the included 2.5 compatibility patch. It supports the legacy touch callback interface on this firmware.

```bash
source /opt/ros/humble/setup.bash
./build_host_driver.sh
source .pepper-build/host_driver_ws/install/local_setup.bash
export ROS_DOMAIN_ID=67
ros2 launch naoqi_driver naoqi_driver.launch.py nao_ip:=192.168.0.92
```
