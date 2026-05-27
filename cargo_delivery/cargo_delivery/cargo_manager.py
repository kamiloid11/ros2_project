import rclpy
from rclpy.node import Node
from turtlesim.msg import Pose
from cargo_delivery_interfaces.msg import CargoStatus
from cargo_delivery_interfaces.srv import TransferCargo
from cargo_delivery.utils import is_close_enough


class CargoManagerNode(Node):

    def __init__(self):
        super().__init__('cargo_manager')
        self.cargo_carrier = 'turtle_A'
        self.delivery_cycle = 0
        self.in_transit = False
        self.poses = {}
        self._transfer_call_count = 0

        self.status_pub = self.create_publisher(CargoStatus, 'cargo_status', 10)

        self.transfer_srv = self.create_service(
            TransferCargo, 'transfer_cargo', self.handle_transfer)

        turtle_names = ['turtle_A', 'turtle_B', 'turtle_C']
        for name in turtle_names:
            self.create_subscription(
                Pose, f'/{name}/pose', self._make_pose_cb(name), 10)

        self.timer = self.create_timer(0.5, self.publish_status)
        self.get_logger().info('Cargo manager started. Cargo is on turtle_A.')

    def _make_pose_cb(self, name):
        def cb(msg):
            self.poses[name] = msg
        return cb

    def publish_status(self):
        msg = CargoStatus()
        msg.carrier_name = self.cargo_carrier
        pose = self.poses.get(self.cargo_carrier)
        if pose:
            msg.carrier_x = pose.x
            msg.carrier_y = pose.y
        msg.in_transit = self.in_transit
        msg.delivery_cycle = self.delivery_cycle
        self.status_pub.publish(msg)

    def handle_transfer(self, request, response):
        self._transfer_call_count += 1
        from_name = request.from_turtle
        to_name = request.to_turtle
        self.get_logger().info(
            f'[call #{self._transfer_call_count}] Transfer request: '
            f'{from_name} -> {to_name}, carrier={self.cargo_carrier}')

        if self.cargo_carrier == to_name:
            response.success = True
            response.message = f'Cargo already on {to_name}'
            self.get_logger().info(f'Idempotent: cargo already on {to_name}')
            return response

        if self.cargo_carrier != from_name:
            response.success = False
            response.message = (
                f'Cargo is on {self.cargo_carrier}, not {from_name}')
            return response

        from_pose = self.poses.get(from_name)
        to_pose = self.poses.get(to_name)
        if from_pose is None or to_pose is None:
            response.success = False
            response.message = 'Pose data not available yet'
            return response

        if not is_close_enough(from_pose.x, from_pose.y,
                               to_pose.x, to_pose.y):
            response.success = False
            response.message = 'Turtles are too far apart'
            return response

        self.cargo_carrier = to_name
        if to_name == 'turtle_C':
            self.delivery_cycle += 1
        self.get_logger().info(
            f'Cargo transferred: {from_name} -> {to_name} '
            f'(cycle {self.delivery_cycle})')
        response.success = True
        response.message = f'Cargo transferred to {to_name}'
        return response


def main(args=None):
    rclpy.init(args=args)
    node = CargoManagerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
