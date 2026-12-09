#!/usr/bin/env python3
"""Verify two advancing samples from each Pepper stream, without commanding the robot."""

import argparse
from functools import partial
import math
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from message_filters import Subscriber, TimeSynchronizer
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from rclpy.utilities import remove_ros_args
from sensor_msgs.msg import CameraInfo, Image, Imu, JointState, LaserScan, Range
from tf2_msgs.msg import TFMessage


def require(condition, message):
    if not condition:
        raise ValueError(message)


def xyz(vector):
    return (vector.x, vector.y, vector.z)


def check_rotation(rotation):
    norm = math.hypot(*xyz(rotation), rotation.w)
    require(math.isclose(norm, 1.0, abs_tol=0.01), "invalid quaternion")


def joints(msg):
    require({"HeadYaw", "HeadPitch", "HipRoll"} <= set(msg.name), "missing Pepper joints")
    require(len(msg.name) == len(set(msg.name)) == len(msg.position), "inconsistent joint array")
    require(all(map(math.isfinite, msg.position)), "invalid joint position")
    return msg.header, f"{len(msg.name)} joints"


def tf(msg):
    for transform in msg.transforms:
        if transform.header.frame_id == "odom" and transform.child_frame_id == "base_link":
            require(all(map(math.isfinite, xyz(transform.transform.translation))), "invalid translation")
            check_rotation(transform.transform.rotation)
            return transform.header, "odom -> base_link"
    raise ValueError("waiting for odom -> base_link")


def odom(msg):
    require(msg.header.frame_id and msg.child_frame_id, "missing odometry frame")
    values = xyz(msg.pose.pose.position) + xyz(msg.twist.twist.linear) + xyz(msg.twist.twist.angular)
    require(all(map(math.isfinite, values)), "invalid pose or velocity")
    check_rotation(msg.pose.pose.orientation)
    return msg.header, f"{msg.header.frame_id} -> {msg.child_frame_id}"


def imu(msg):
    require(msg.header.frame_id, "missing IMU frame")
    channels = []
    if msg.orientation_covariance[0] != -1:
        check_rotation(msg.orientation)
        channels.append("orientation")
    for name in ("angular_velocity", "linear_acceleration"):
        if getattr(msg, name + "_covariance")[0] != -1:
            require(all(map(math.isfinite, xyz(getattr(msg, name)))), "invalid " + name)
            channels.append(name)
    require(channels, "all three IMU channels marked unavailable")
    return msg.header, msg.header.frame_id + " (" + ", ".join(channels) + ")"


def laser(msg):
    require(msg.header.frame_id and 0 <= msg.range_min < msg.range_max, "invalid laser range limits or frame")
    require(msg.angle_min < msg.angle_max and msg.angle_increment > 0, "invalid laser angles")
    require(len(msg.ranges) > 1 and any(r > 0 for r in msg.ranges), "no usable laser scan")
    hits = sum(msg.range_min <= r <= msg.range_max for r in msg.ranges)
    return msg.header, f"{len(msg.ranges)} beams, {hits} in range"


def sonar(msg):
    require(msg.header.frame_id and msg.radiation_type == Range.ULTRASOUND, "invalid sonar frame or type")
    require(0 < msg.min_range < msg.max_range and msg.field_of_view > 0, "invalid sonar geometry")
    require(not math.isnan(msg.range) and (msg.range >= 0 or msg.range == -math.inf), "invalid sonar reading")
    in_range = msg.min_range <= msg.range <= msg.max_range
    return msg.header, f"{msg.range:.2f} m" + ("" if in_range else " (outside measuring range)")


def diagnostics(msg):
    require(any(s.name.startswith("naoqi_driver") for s in msg.status), "missing Pepper diagnostic status")
    return msg.header, f"{len(msg.status)} status entries"


def camera(name, image, info):
    require(image.header.frame_id and image.header.frame_id == info.header.frame_id, "camera frame mismatch")
    require((image.width, image.height) == (info.width, info.height), "camera dimensions mismatch")
    require(info.k[0] > 0 and info.k[4] > 0 and all(map(math.isfinite, info.k)), "invalid camera intrinsics")
    encodings = {"rgb8": 3, "bgr8": 3}
    if name == "depth":
        encodings = {"16UC1": 2, "32FC1": 4}
    elif name == "ir":
        encodings = {"16UC1": 2, "mono16": 2}
    require(image.encoding in encodings, f"unexpected camera encoding {image.encoding!r}")
    require(image.width > 0 and image.height > 0 and image.step >= image.width * encodings[image.encoding],
            "invalid image dimensions or stride")
    require(len(image.data) == image.height * image.step, "incomplete image payload")
    return image.header, f"{image.width}x{image.height} {image.encoding}, {len(image.data)} bytes + calibration"


# The upstream driver always publishes /joint_states, /diagnostics and /tf globally.
STREAMS = {
    "/joint_states": (JointState, joints),
    "/tf": (TFMessage, tf),
    "/diagnostics": (DiagnosticArray, diagnostics),
    "odom": (Odometry, odom),
    "imu/torso": (Imu, imu),
    "imu/base": (Imu, imu),
    "laser": (LaserScan, laser),
    "sonar/front": (Range, sonar),
    "sonar/back": (Range, sonar),
}
CAMERAS = ["camera/front", "camera/bottom", "camera/depth", "camera/ir"]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog="For custom topics, use ROS remappings such as --ros-args -r laser:=scan.")
    parser.add_argument("--namespace", default="/", help="namespace of relative driver topics")
    parser.add_argument("--timeout", type=float, default=30, help="wall-clock deadline in seconds")
    parser.add_argument("--only", choices=[*STREAMS, *CAMERAS], nargs="+", help="check selected streams")
    args = parser.parse_args(remove_ros_args(sys.argv)[1:])
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be finite and positive")
    selected = dict.fromkeys(args.only or [*STREAMS, *CAMERAS])
    pending = {name: "no samples received" for name in selected}
    # Driver capability detection can omit the torso IMU or Xtion infrared camera.
    # Explicit --only always requires the requested stream, even if no publisher appears.
    optional = set() if args.only else {"imu/torso", "camera/ir"}
    advertised = set()
    first_stamp = {}
    subscriptions = {}
    rclpy.init()
    node = rclpy.create_node("verify_pepper", namespace=args.namespace)

    def receive(name, check, *messages):
        if name not in pending:
            return
        advertised.add(name)
        try:
            header, summary = check(*messages)
            stamp = (header.stamp.sec, header.stamp.nanosec)
            require(stamp > (0, 0), "zero or negative timestamp")
            if name not in first_stamp:
                first_stamp[name] = stamp
            require(stamp > first_stamp[name], "waiting for a second advancing timestamp")
        except ValueError as exc:
            pending[name] = str(exc)
            return
        print(f"PASS {node.resolve_topic_name(name)}  {summary}", flush=True)
        del pending[name]

    try:
        for name in selected:
            if name in STREAMS:
                msg_type, check = STREAMS[name]
                sub = node.create_subscription(msg_type, name, partial(receive, name, check), qos_profile_sensor_data)
                subscriptions[name] = [sub]
            else:
                image = Subscriber(node, Image, name + "/image_raw", qos_profile=qos_profile_sensor_data)
                info = Subscriber(node, CameraInfo, name + "/camera_info", qos_profile=qos_profile_sensor_data)
                pairs = TimeSynchronizer([image, info], queue_size=5)
                pairs.registerCallback(partial(receive, name, partial(camera, name.split("/")[1])))
                subscriptions[name] = [image.sub, info.sub]
                pending[name] = "no image and calibration pair with matching stamps"

        deadline = time.monotonic() + args.timeout
        next_graph_check = 0.0
        while pending and rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=max(0.0, min(0.2, deadline - time.monotonic())))
            if time.monotonic() >= next_graph_check:
                for name in (optional & pending.keys()) - advertised:
                    if any(node.count_publishers(sub.topic_name) for sub in subscriptions[name]):
                        advertised.add(name)
                next_graph_check = time.monotonic() + 0.25
            for name in subscriptions.keys() - pending.keys():
                for sub in subscriptions.pop(name):
                    node.destroy_subscription(sub)
        if not (pending.keys() - optional):
            for name in sorted((pending.keys() & optional) - advertised):
                if not any(node.count_publishers(sub.topic_name) for sub in subscriptions[name]):
                    print(f"SKIP {node.resolve_topic_name(name)}  no publisher discovered before deadline")
                    del pending[name]
        for name, reason in pending.items():
            print(f"FAIL {node.resolve_topic_name(name)}  {reason}", file=sys.stderr)
        return int(bool(pending))
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    sys.exit(main())
