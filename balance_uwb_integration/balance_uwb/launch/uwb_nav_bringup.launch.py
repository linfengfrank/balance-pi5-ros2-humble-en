"""Use existing base, LiDAR obstacle sensing and Nav2, but NO SLAM or AMCL.
For static global map, start an existing map_server separately and configure it with your map.
"""
import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription,TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory

def include(pkg,file):
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(get_package_share_directory(pkg),'launch',file)))
def generate_launch_description():
    return LaunchDescription([
        include('balance_robot_base','balance_robot_base.launch.py'),
        TimerAction(period=2.0,actions=[include('lslidar_driver_n10p','lslidar_launch.py')]),
        TimerAction(period=4.0,actions=[include('balance_uwb','uwb_localization.launch.py')]),
        TimerAction(period=8.0,actions=[include('balance_navigation','balance_nav2_core.launch.py')]),
    ])
