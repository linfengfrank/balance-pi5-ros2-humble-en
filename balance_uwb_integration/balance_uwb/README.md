# balance_uwb: UWB localization without SLAM/AMCL

Prototype integration for the uploaded `balance-pi5-ros2-humble-en` codebase.

**Important:** `nlink_parser2` must be installed in the *same ROS 2 environment* as this package (e.g. Raspberry Pi ROS 2 Humble Docker). The supplied `uwb_nav_bringup.launch.py` does not start the serial driver: launch `nlink_parser2` separately. Do not run AMCL or SLAM simultaneously, because they would compete to publish `map -> odom_combined`.

## Installation

Copy `balance_uwb` into `/home/ros2_ws/src/` inside the Humble container, alongside the existing packages. Clone and build `nlink_parser2` in the same workspace (including submodules). Then:

```bash
source /opt/ros/humble/setup.bash
cd /home/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select nlink_parser2 balance_uwb
source install/setup.bash
```

Edit `balance_uwb/config/uwb_params.yaml` to set UWB-to-map calibration and tag offset, then rebuild (`colcon build --packages-select balance_uwb --symlink-install`) so installed config is updated.

## Start (safe first tests)

1. Verify P-AS2 reports **valid changing coordinates**; fixed `[1,1,1]`, EOP `[2.55,...]`, `nodes: []` should be investigated before use.
2. Ensure STM32 base node publishes `/odom` with `header.frame_id=odom_combined` and `child_frame_id=base_footprint`.
3. Start the robot base and serial UWB driver (check the Nooploop launch arguments on your checked-out version).
4. Start `ros2 launch balance_uwb uwb_localization.launch.py`.
5. Verify `ros2 run tf2_ros tf2_echo map base_footprint`, `ros2 topic echo /uwb/pose_map` and `ros2 topic hz /nlink_linktrack_nodeframe2`.
6. Only after validation, run `ros2 launch balance_uwb uwb_nav_bringup.launch.py`. This launch includes the base and LiDAR and must not be used if they are already running.

## Map and obstacle sensing

Your original `nav2_core_params.yaml` has a **static_layer** in the global costmap and **obstacle_layer** using `/scan` in both costmaps. To keep the static layer, run `nav2_map_server` and its lifecycle manager for your saved map, but **not AMCL**. Alternatively remove the static layer and configure a rolling global costmap for mapless navigation. Keep the LiDAR for obstacles or provide an alternative obstacle sensor; UWB alone cannot detect obstacles.

## Limits and safety

- This prototype publishes `map -> odom_combined` with **translation only**, using odometry heading. It cannot correct accumulated yaw drift; it is NOT a full Kalman filter. For sustained navigation add heading correction from IMU/magnetometer or multiple spatially separated UWB tags, and use `robot_localization` or a suitable filter.
- Calibrate UWB anchor XY to your `map` XY and compensate for antenna offset before navigation. The example assumes axes have been aligned; if map yaw offset is nonzero, robot yaw must be transformed consistently, which the simple node does not do. Use this prototype only when axes are aligned (map_yaw_offset=0), or extend the transform computation.
- EOP threshold is provisional. Validate its semantics for your firmware. Dropout pauses TF publishing; Nav2 must be stopped safely on localization loss, rather than relying on TF timeout alone.
- Run wheels lifted / emergency stop accessible for early tests. Keep STM32 balance controller unchanged.
