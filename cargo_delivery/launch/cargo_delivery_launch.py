from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='turtlesim',
            executable='turtlesim_node',
            name='turtlesim',
            output='screen',
        ),
        Node(
            package='cargo_delivery',
            executable='cargo_manager',
            name='cargo_manager',
            output='screen',
        ),
        Node(
            package='cargo_delivery',
            executable='delivery_action_server',
            name='delivery_action_server',
            output='screen',
        ),
    ])
