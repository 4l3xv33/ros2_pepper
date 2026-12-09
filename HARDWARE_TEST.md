# Pepper hardware verification

Tested on December 9, 2026 with a physical Pepper 1.8A, NAOqi 2.5.10.7, i686 Gentoo and a ROS 2 Humble workstation. The onboard node connected to NAOqi on loopback. The workstation received its ROS 2 traffic over Wi-Fi on domain 67.

| Check | Observed result |
| --- | --- |
| Front and bottom cameras | Each delivered successive 320×240 `rgb8` frames, 230,400 bytes per frame, with matching calibration timestamps. |
| Depth and infrared | Each delivered 320×240 `16UC1` frames, 153,600 bytes per frame, with matching calibration. |
| Motion feedback | 20 joint positions, odometry, the `odom` to `base_link` transform and three-axis base IMU data arrived. |
| Range and diagnostics | 61 laser bins, front and rear sonar distances, and 21 diagnostic status entries arrived. |
| Microphones | Four-channel, 48 kHz audio buffers arrived. Only the format and sample count were inspected. |
| Contact sensors | A person triggered the front head sensor, right-hand back sensor and a bumper. ROS delivered both press and release for each. The front head sensor reported button 1. |
| Speech and services | A ROS speech command advanced the robot’s speech task to `done`. The robot configuration service returned `julietteY20` and two arms. Reading and setting the current language returned English and success. |
| Head joint | A low-speed yaw command moved the measured head angle by 0.123 rad. The return command ended within 0.030 rad of the starting reading. |
| Relative base goal | A 0.090 rad rotation measured 0.091 rad. After the return goal the residual was 0.005 rad. |
| Velocity command | A brief 0.09 rad/s command produced a measured 0.073 rad/s and the zero command brought it to rest. |
| Untethered ROS 2 | Native C++ talker and listener processes on Pepper exchanged numbered messages on a separate, loopback-only DDS domain. |
| Shutdown and restart | The final onboard node exited with status 0 on SIGTERM. After restart, the workstation received all 12 available sensor and transform streams and successfully called the configuration and language services. The optional workstation driver also exited cleanly on SIGINT after connecting to Pepper. |

The installed bundle is 67,997,484 bytes. Its SHA-256 is `12eb1ab0bc2ad70a7720d2c63ea3a80efd004b356578802fe4d2486cc3ca6e4d`. A clean build from the pinned SDK reproduced both the i686 driver library and node executable byte for byte.

Pepper’s base provides a full IMU. Its torso firmware exposes only two tilt values, so the driver omits the three-axis torso IMU topic on this unit. Head tracking and background movement were temporarily suspended for the joint test and their original enabled states were restored. This run exercised the interfaces above. Long-duration operation, power cycling, other Pepper revisions, autonomous navigation and speech recognition were outside the hardware test.
