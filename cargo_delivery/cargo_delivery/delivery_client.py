import math
import time

import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from geometry_msgs.msg import Twist
from turtlesim.msg import Pose
from turtlesim.srv import Spawn, Kill
from cargo_delivery_interfaces.action import DeliverCargo
from cargo_delivery_interfaces.srv import TransferCargo
from cargo_delivery_interfaces.msg import CargoStatus
from cargo_delivery.utils import (
    TURTLE_POSITIONS, euclidean_distance, angle_to_target,
    normalize_angle, TRANSFER_DISTANCE,
)


class DeliveryClientNode(Node):

    def __init__(self):
        super().__init__('delivery_client')

        self.spawn_client = self.create_client(Spawn, '/spawn')
        self.kill_client = self.create_client(Kill, '/kill')
        self.transfer_client = self.create_client(
            TransferCargo, 'transfer_cargo')

        self.action_client = ActionClient(
            self, DeliverCargo, 'deliver_cargo')

        self.cmd_pubs = {}
        self.poses = {}

        self.cargo_status = None
        self.create_subscription(
            CargoStatus, 'cargo_status', self._cargo_status_cb, 10)

        self.get_logger().info('Delivery client node started.')

    def _cargo_status_cb(self, msg):
        self.cargo_status = msg

    def _pose_cb_for(self, name):
        def cb(msg):
            self.poses[name] = msg
        return cb

    def _spin_for(self, future, timeout=10.0):
        rclpy.spin_until_future_complete(self, future, timeout_sec=timeout)
        return future.done()

    def setup_turtles(self):
        self.get_logger().info('Setting up turtles...')

        if self.kill_client.wait_for_service(timeout_sec=5.0):
            req = Kill.Request()
            req.name = 'turtle1'
            future = self.kill_client.call_async(req)
            self._spin_for(future, 5.0)

        if not self.spawn_client.wait_for_service(timeout_sec=5.0):
            self.get_logger().error('Spawn service not available')
            return False

        for name, (x, y) in TURTLE_POSITIONS.items():
            req = Spawn.Request()
            req.x = x
            req.y = y
            req.theta = 0.0
            req.name = name
            future = self.spawn_client.call_async(req)
            self._spin_for(future, 5.0)
            if future.done() and future.result() is not None:
                self.get_logger().info(f'Spawned {name} at ({x}, {y})')
            else:
                self.get_logger().warn(f'Could not spawn {name}')

            self.create_subscription(
                Pose, f'/{name}/pose', self._pose_cb_for(name), 10)
            self.cmd_pubs[name] = self.create_publisher(
                Twist, f'/{name}/cmd_vel', 10)

        for _ in range(20):
            rclpy.spin_once(self, timeout_sec=0.05)
        return True

    def send_delivery_goal(self, from_turtle, to_turtle):
        self.get_logger().info(
            f'Moving {from_turtle} toward {to_turtle}...')

        if not self.action_client.wait_for_server(timeout_sec=10.0):
            self.get_logger().error('Action server not available')
            return False

        goal = DeliverCargo.Goal()
        goal.from_turtle = from_turtle
        goal.to_turtle = to_turtle

        send_future = self.action_client.send_goal_async(
            goal, feedback_callback=self._feedback_cb)
        if not self._spin_for(send_future, 10.0):
            self.get_logger().error('Timeout sending goal')
            return False

        goal_handle = send_future.result()
        if not goal_handle.accepted:
            self.get_logger().error('Goal rejected')
            return False

        self.get_logger().info('Goal accepted, waiting for arrival...')
        result_future = goal_handle.get_result_async()
        if not self._spin_for(result_future, 120.0):
            self.get_logger().error('Timeout waiting for result')
            return False

        action_result = result_future.result().result
        if not action_result.success:
            self.get_logger().error(f'Move failed: {action_result.message}')
            return False

        self.get_logger().info(
            f'{from_turtle} arrived at {to_turtle}. Transferring cargo...')
        return self._call_transfer(from_turtle, to_turtle)

    def _call_transfer(self, from_turtle, to_turtle):
        if not self.transfer_client.wait_for_service(timeout_sec=5.0):
            self.get_logger().error('Transfer service not available')
            return False

        req = TransferCargo.Request()
        req.from_turtle = from_turtle
        req.to_turtle = to_turtle
        future = self.transfer_client.call_async(req)
        if not self._spin_for(future, 10.0):
            self.get_logger().error('Transfer service timeout')
            return False

        srv_result = future.result()
        if srv_result is None:
            self.get_logger().error('Transfer returned None')
            return False

        if not srv_result.success:
            if f'on {to_turtle}' in srv_result.message:
                self.get_logger().info(
                    f'Cargo already on {to_turtle} (confirmed)')
                return True
            self.get_logger().error(f'Transfer failed: {srv_result.message}')
            return False

        self.get_logger().info(f'Cargo transferred: {srv_result.message}')
        return True

    def _feedback_cb(self, feedback_msg):
        fb = feedback_msg.feedback
        self.get_logger().info(
            f'  [{fb.current_phase}] distance={fb.distance_remaining:.3f}')

    def circle_back_to_a(self, turtle_name='turtle_C'):
        self.get_logger().info(
            f'{turtle_name} circling back to turtle_A...')

        cmd_pub = self.cmd_pubs[turtle_name]

        angular_speed = 1.5
        arc_time = math.pi * 2.0 / angular_speed * 0.75

        twist = Twist()
        twist.linear.x = 3.0 * angular_speed
        twist.angular.z = angular_speed
        start = time.time()
        while time.time() - start < arc_time:
            cmd_pub.publish(twist)
            rclpy.spin_once(self, timeout_sec=0.05)

        twist = Twist()
        cmd_pub.publish(twist)
        for _ in range(6):
            rclpy.spin_once(self, timeout_sec=0.05)

        timeout = time.time() + 30.0
        while time.time() < timeout:
            rclpy.spin_once(self, timeout_sec=0.05)
            pose = self.poses.get(turtle_name)
            target_pose = self.poses.get('turtle_A')
            if pose is None or target_pose is None:
                continue

            dist = euclidean_distance(
                pose.x, pose.y, target_pose.x, target_pose.y)
            if dist < TRANSFER_DISTANCE:
                twist = Twist()
                cmd_pub.publish(twist)
                self.get_logger().info(
                    f'{turtle_name} reached turtle_A (dist={dist:.3f})')
                return True

            target_angle = angle_to_target(
                pose.x, pose.y, target_pose.x, target_pose.y)
            angle_diff = normalize_angle(target_angle - pose.theta)

            twist = Twist()
            if abs(angle_diff) > 0.1:
                twist.angular.z = 4.0 * angle_diff
                twist.linear.x = 0.5
            else:
                twist.linear.x = 2.0
                twist.angular.z = 2.0 * angle_diff
            cmd_pub.publish(twist)

        self.get_logger().warn('Timeout circling back')
        return False

    def run_delivery_cycle(self):
        chain = [
            ('turtle_A', 'turtle_B'),
            ('turtle_B', 'turtle_C'),
        ]
        for from_t, to_t in chain:
            success = self.send_delivery_goal(from_t, to_t)
            if not success:
                self.get_logger().error(
                    f'Delivery failed: {from_t} -> {to_t}')
                return False
            time.sleep(0.5)

        self.get_logger().info('C received cargo. Circling back to A...')
        self.circle_back_to_a('turtle_C')

        self._call_transfer('turtle_C', 'turtle_A')
        time.sleep(0.5)
        return True


def main(args=None):
    rclpy.init(args=args)
    node = DeliveryClientNode()

    if not node.setup_turtles():
        node.get_logger().error('Failed to setup turtles')
        node.destroy_node()
        rclpy.shutdown()
        return

    for _ in range(40):
        rclpy.spin_once(node, timeout_sec=0.05)

    max_cycles = 3
    for cycle in range(max_cycles):
        node.get_logger().info(f'=== Starting delivery cycle {cycle + 1} ===')
        success = node.run_delivery_cycle()
        if not success:
            node.get_logger().error(f'Cycle {cycle + 1} failed')
            break
        node.get_logger().info(f'=== Cycle {cycle + 1} complete ===')
        time.sleep(1.0)

    node.get_logger().info('All delivery cycles complete.')
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
