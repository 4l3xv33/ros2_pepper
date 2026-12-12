# ROS 2 Humble on Pepper

Run a native ROS 2 Humble driver on Pepper’s 32-bit Atom processor. The driver connects to NAOqi on the robot and exposes cameras, sensors, speech and motion over Wi-Fi on ROS domain `67`. The package starts the driver automatically and leaves Pepper’s Autonomous Life settings under your control.

Tested on a physical Pepper 1.8A running NAOqi 2.5.10.7. The package installed and uninstalled as `nao` without `sudo`. After a reboot the workstation received 20 joint positions and a reply from the language service.

## Install

SSH into Pepper as `nao`, then download and install the package.

```bash
curl -fL 'https://github.com/4l3xv33/ros2_pepper/releases/download/v0.1.0/pepper-ros2-0.1.0.pkg' -o "$HOME/pepper-ros2.pkg" && qicli call PackageManager.install "$HOME/pepper-ros2.pkg"
```

A successful install returns `true`. NAOqi starts the driver once `wlan0` has an IPv4 address and the motion and camera services are ready. If you previously enabled the legacy `pepper-ros2.service`, run `systemctl --user stop pepper-ros2.service && systemctl --user disable pepper-ros2.service` before installing. The packaged launcher checks for that service to avoid starting two drivers.

If Pepper cannot download from GitHub, download the `.pkg` on your computer and copy it over SSH. Replace `PEPPER_IP` with your robot’s IP address. [Download v0.1.0](https://github.com/4l3xv33/ros2_pepper/releases/tag/v0.1.0)

```bash
scp pepper-ros2-0.1.0.pkg nao@PEPPER_IP:pepper-ros2.pkg
ssh nao@PEPPER_IP 'qicli call PackageManager.install "$HOME/pepper-ros2.pkg"'
```

## Use it from a workstation

In a ROS 2 Humble shell on the same network, discover the driver and read one joint-state message.

```bash
export ROS_DOMAIN_ID=67 ROS_LOCALHOST_ONLY=0
ros2 node list --no-daemon --spin-time 5
ros2 topic echo /joint_states sensor_msgs/msg/JointState --once --qos-reliability best_effort
```

Look for `/naoqi_driver` in the node list. Publish a single message on `/speech` to hear Pepper speak.

```bash
ros2 topic pub --once /speech std_msgs/msg/String "{data: 'Hello from Pepper'}"
```

| Function | ROS interfaces |
| --- | --- |
| Cameras | `/camera/{front,bottom,depth,ir}/image_raw` and matching `camera_info` |
| Motion feedback | `/joint_states`, `/odom`, `/tf`, `/imu/base` |
| Range and status | `/laser`, `/sonar/front`, `/sonar/back`, `/diagnostics` |
| Microphones and contact | `/audio`, `/head_touch`, `/hand_touch`, `/bumper` |
| Commands | `/speech`, `/joint_angles`, `/cmd_vel`, `/move_base_simple/goal` |
| Services | `/naoqi_driver/get_robot_config`, `/naoqi_driver/get_language`, `/naoqi_driver/set_language` |

Run `ros2 topic list -t` and `ros2 service list -t` for the interfaces on your robot. Install `ros-humble-naoqi-bridge-msgs` on the workstation for the Pepper-specific message and service types.

## Uninstall

Run these commands in Pepper’s SSH shell to remove the package and check its registration.

```bash
qicli call PackageManager.removePkg pepper-ros2
qicli call PackageManager.hasPackage pepper-ros2
```

The second command should return `false`. Package removal also removes the driver's autostart registration.

## Build the package

Build on x86-64 Linux with i686 executable support, Python 3.9+ with venv support, GNU tar, xz-utils, binutils, patch, util-linux and working unprivileged Bubblewrap namespaces. Allow about 2 GB for the downloaded SDK and 16 GiB of scratch space. Run the build from the repository root.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'qibuild==3.18'
./source/build.py
```

The build verifies the pinned RoboBreizh SDK, applies the onboard driver patches, compiles the driver, collects its runtime libraries and validates `build/pepper-ros2-0.1.0.pkg`. The source and NAOqi service manifest are in [source/](source/).

## Credits

Esteve Fernandez created the original onboard project. RoboBreizh built the 32-bit Gentoo and ROS 2 Humble environment. ROS-NAOqi developed the driver. This fork includes Pepper 2.5 sensor and driver lifecycle fixes. [Esteve’s project](https://github.com/esteve/ros2_pepper) · [RoboBreizh environment](https://github.com/RoboBreizh-RoboCup-Home/pepper_os_humble) · [ROS-NAOqi driver](https://github.com/ros-naoqi/naoqi_driver2)
