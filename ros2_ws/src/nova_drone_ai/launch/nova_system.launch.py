"""Start the flight gate, vision node and (optionally) Foxglove Bridge."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = Path(get_package_share_directory('nova_drone_ai'))
    config = str(share / 'config' / 'nova.yaml')
    return LaunchDescription([
        DeclareLaunchArgument('source', default_value='mock',
                              description='mock or gazebo'),
        DeclareLaunchArgument('foxglove', default_value='true'),
        Node(package='nova_drone_ai', executable='flight_gate',
             parameters=[config], output='screen'),
        Node(package='nova_drone_ai', executable='vision',
             parameters=[config, {'source': LaunchConfiguration('source')}],
             output='screen'),
        # Only NOVA topics are bridged, which keeps Foxglove light. No services
        # match '^$': PX4's VehicleCommand type is not built here.
        Node(package='foxglove_bridge', executable='foxglove_bridge',
             parameters=[{'port': 8765, 'address': '0.0.0.0',
                          'topic_whitelist': ['/ai/.*', '/drone/.*'],
                          'service_whitelist': ['^$']}],
             condition=IfCondition(LaunchConfiguration('foxglove')),
             output='log'),
    ])
