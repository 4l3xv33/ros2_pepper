# Pepper-ROS2

Native Pepper ROS 2 Humble driver. Subscribe to sensor topics, publish speech and motion commands, and call robot services.

*Functional on Pepper 1.8A running on NAOqi 2.5.10.7. Submit an issue if it doesn't work on your version.*

## Quick Setup

1. **SSH into Pepper.** Tap the chest button for the IP address. Default username and password are `nao`.

```bash
ssh nao@192.168.0.92 # replace with your pepper ip
```

2. **Retrieve the package.** Alternatively you can download separately and SCP the file over.

```bash
curl -fLO https://github.com/4l3xv33/ros2_pepper/releases/latest/download/pepper-ros2.pkg
```

3. **Install the package**. Returns true on successful install.

```bash
qicli call PackageManager.install "pepper-ros2.pkg"
```

## Usage

```bash
# run from a cpu on the same wifi as pepper

# once per shell
export ROS_DOMAIN_ID=67 ROS_LOCALHOST_ONLY=0

# the usual
ros2 node list
ros2 topic list
ros2 service list -t

# example 
ros2 topic pub --once /speech std_msgs/msg/String "{data: 'Hello from Pepper'}"
```

## Interfaces

| Function | ROS interfaces |
| --- | --- |
| Cameras | `/camera/{front,bottom,depth,ir}/image_raw` and matching `camera_info` |
| Motion feedback | `/joint_states`, `/odom`, `/tf`, `/imu/base` |
| Range and status | `/laser`, `/sonar/front`, `/sonar/back`, `/diagnostics` |
| Microphones and contact | `/audio`, `/head_touch`, `/hand_touch`, `/bumper` |
| Commands | `/speech`, `/joint_angles`, `/cmd_vel`, `/move_base_simple/goal` |
| Services | `/naoqi_driver/get_robot_config`, `/naoqi_driver/get_language`, `/naoqi_driver/set_language` |

## Other

**Uninstall:**
```bash
qicli call PackageManager.removePkg pepper-ros2
```

**Build from Source:**

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'qibuild==3.18'
./source/build.py
```

## Credits

- Esteve Fernandez created the original onboard project. - [Esteve’s project](https://github.com/esteve/ros2_pepper)
- RoboBreizh built the 32-bit Gentoo and ROS 2 Humble environment. - [RoboBreizh environment](https://github.com/RoboBreizh-RoboCup-Home/pepper_os_humble)
- ROS-NAOqi developed the driver. This fork includes Pepper 2.5 sensor and driver lifecycle fixes. - [ROS-NAOqi driver](https://github.com/ros-naoqi/naoqi_driver2)
