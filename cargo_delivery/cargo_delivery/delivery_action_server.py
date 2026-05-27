import time

import rclpy
from rclpy.node import Node
from rclpy.action import ActionServer, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from geometry_msgs.msg import Twist
from turtlesim.msg import Pose
from cargo_delivery_interfaces.action import DeliverCargo
from cargo_delivery.utils import (
    euclidean_distance, angle_to_target, normalize_angle, TRANSFER_DISTANCE,
)


class DeliveryActionServer(Node):

    def __init__(self):
        super().__init__('delivery_action_server')
        self.poses = {}
        self.cmd_pubs = {}
        self._executing = False

        self.cb_group = ReentrantCallbackGroup()

        turtle_names = ['turtle_A', 'turtle_B', 'turtle_C']
        for name in turtle_names:
            self.create_subscription(
                Pose, f'/{name}/pose', self._make_pose_cb(name), 10,
                callback_group=self.cb_group)
            self.cmd_pubs[name] = self.create_publisher(
                Twist, f'/{name}/cmd_vel', 10)

        self._action_server = ActionServer(
            self, DeliverCargo, 'deliver_cargo',
            self.execute_callback,
            goal_callback=self.goal_callback,
            callback_group=self.cb_group)

        self.get_logger().info('Delivery action server ready.')

    def _make_pose_cb(self, name):
        def cb(msg):
            self.poses[name] = msg
        return cb

    def goal_callback(self, goal_request):
        if self._executing:
            self.get_logger().warn('Rejecting goal: already executing')
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def execute_callback(self, goal_handle):
        self._executing = True
        try:
            return self._do_execute(goal_handle)
        finally:
            self._executing = False

    def _do_execute(self, goal_handle):
        from_turtle = goal_handle.request.from_turtle
        to_turtle = goal_handle.request.to_turtle

        feedback = DeliverCargo.Feedback()
        result = DeliverCargo.Result()

        if not self._wait_for_poses([from_turtle, to_turtle], timeout=5.0):
            result.success = False
            result.message = 'Timeout waiting for pose data'
            goal_handle.abort(result)
            return result

        from_pose = self.poses[from_turtle]
        to_pose = self.poses[to_turtle]
        initial_dist = euclidean_distance(
            from_pose.x, from_pose.y, to_pose.x, to_pose.y)
        self.get_logger().info(
            f'Goal: {from_turtle}({from_pose.x:.1f},{from_pose.y:.1f}) -> '
            f'{to_turtle}({to_pose.x:.1f},{to_pose.y:.1f}), '
            f'dist={initial_dist:.3f}')

        feedback.current_phase = 'approaching'
        timeout_t = time.time() + 60.0
        while time.time() < timeout_t:
            if goal_handle.is_cancel_requested:
                self._stop_turtle(from_turtle)
                result.success = False
                result.message = 'Cancelled'
                goal_handle.canceled(result)
                return result

            from_pose = self.poses.get(from_turtle)
            to_pose = self.poses.get(to_turtle)
            if from_pose is None or to_pose is None:
                time.sleep(0.1)
                continue

            dist = euclidean_distance(
                from_pose.x, from_pose.y, to_pose.x, to_pose.y)
            feedback.distance_remaining = dist
            feedback.current_phase = 'approaching'
            goal_handle.publish_feedback(feedback)

            if dist < TRANSFER_DISTANCE:
                self._stop_turtle(from_turtle)
                break

            self._move_toward(from_turtle, from_pose, to_pose)
            time.sleep(0.05)
        else:
            self._stop_turtle(from_turtle)
            result.success = False
            result.message = 'Timeout moving turtle'
            goal_handle.abort(result)
            return result

        result.success = True
        result.message = f'{from_turtle} arrived at {to_turtle}'
        self.get_logger().info(
            f'{from_turtle} reached {to_turtle} (dist={dist:.3f})')
        goal_handle.succeed(result)
        return result

    def _move_toward(self, turtle_name, from_pose, to_pose):
        target_angle = angle_to_target(
            from_pose.x, from_pose.y, to_pose.x, to_pose.y)
        angle_diff = normalize_angle(target_angle - from_pose.theta)

        twist = Twist()
        if abs(angle_diff) > 0.1:
            twist.angular.z = 4.0 * angle_diff
            twist.linear.x = 0.5
        else:
            twist.linear.x = 2.0
            twist.angular.z = 2.0 * angle_diff
        self.cmd_pubs[turtle_name].publish(twist)

    def _stop_turtle(self, turtle_name):
        twist = Twist()
        self.cmd_pubs[turtle_name].publish(twist)

    def _wait_for_poses(self, names, timeout=5.0):
        start = time.time()
        while time.time() - start < timeout:
            if all(n in self.poses for n in names):
                return True
            time.sleep(0.1)
        return False


def main(args=None):
    rclpy.init(args=args)
    node = DeliveryActionServer()
    executor = rclpy.executors.MultiThreadedExecutor()
    executor.add_node(node)
    executor.spin()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
