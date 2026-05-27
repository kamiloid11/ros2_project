import pytest
from unittest.mock import MagicMock
from cargo_delivery.utils import TURTLE_POSITIONS, DELIVERY_CHAIN


class FakePose:
    def __init__(self, x, y, theta=0.0):
        self.x = x
        self.y = y
        self.theta = theta


class CargoState:
    """Mirrors CargoManagerNode logic for testability."""

    def __init__(self):
        self.cargo_carrier = 'turtle_A'
        self.delivery_cycle = 0
        self.poses = {}

    def try_transfer(self, from_turtle, to_turtle):
        if self.cargo_carrier != from_turtle:
            return False, f'Cargo is on {self.cargo_carrier}, not {from_turtle}'

        from_pose = self.poses.get(from_turtle)
        to_pose = self.poses.get(to_turtle)
        if from_pose is None or to_pose is None:
            return False, 'Pose data not available'

        from cargo_delivery.utils import is_close_enough
        if not is_close_enough(from_pose.x, from_pose.y,
                               to_pose.x, to_pose.y):
            return False, 'Turtles too far apart'

        self.cargo_carrier = to_turtle
        if to_turtle == 'turtle_C':
            self.delivery_cycle += 1
        return True, f'Cargo transferred to {to_turtle}'


class TestCargoState:

    def setup_method(self):
        self.state = CargoState()

    def test_initial_carrier_is_a(self):
        assert self.state.cargo_carrier == 'turtle_A'

    def test_initial_cycle_is_zero(self):
        assert self.state.delivery_cycle == 0

    def test_transfer_wrong_carrier(self):
        self.state.poses['turtle_B'] = FakePose(5, 5)
        self.state.poses['turtle_C'] = FakePose(5.1, 5.1)
        success, msg = self.state.try_transfer('turtle_B', 'turtle_C')
        assert success is False
        assert 'turtle_A' in msg

    def test_transfer_no_pose(self):
        success, msg = self.state.try_transfer('turtle_A', 'turtle_B')
        assert success is False
        assert 'Pose' in msg

    def test_transfer_too_far(self):
        self.state.poses['turtle_A'] = FakePose(2, 2)
        self.state.poses['turtle_B'] = FakePose(5, 5)
        success, msg = self.state.try_transfer('turtle_A', 'turtle_B')
        assert success is False
        assert 'far' in msg

    def test_transfer_success(self):
        self.state.poses['turtle_A'] = FakePose(2, 2)
        self.state.poses['turtle_B'] = FakePose(2.1, 2.1)
        success, msg = self.state.try_transfer('turtle_A', 'turtle_B')
        assert success is True
        assert self.state.cargo_carrier == 'turtle_B'

    def test_cycle_increments_on_c(self):
        self.state.poses['turtle_A'] = FakePose(2, 2)
        self.state.poses['turtle_B'] = FakePose(2.1, 2.1)
        self.state.poses['turtle_C'] = FakePose(2.2, 2.2)

        self.state.try_transfer('turtle_A', 'turtle_B')
        assert self.state.delivery_cycle == 0

        self.state.try_transfer('turtle_B', 'turtle_C')
        assert self.state.delivery_cycle == 1

    def test_full_chain_transfer(self):
        self.state.poses['turtle_A'] = FakePose(1, 1)
        self.state.poses['turtle_B'] = FakePose(1.1, 1.1)
        self.state.poses['turtle_C'] = FakePose(1.2, 1.2)

        s1, _ = self.state.try_transfer('turtle_A', 'turtle_B')
        s2, _ = self.state.try_transfer('turtle_B', 'turtle_C')
        assert s1 and s2
        assert self.state.cargo_carrier == 'turtle_C'
        assert self.state.delivery_cycle == 1

    def test_cycle_restart(self):
        self.state.poses['turtle_A'] = FakePose(1, 1)
        self.state.poses['turtle_B'] = FakePose(1.1, 1.1)
        self.state.poses['turtle_C'] = FakePose(1.2, 1.2)

        self.state.try_transfer('turtle_A', 'turtle_B')
        self.state.try_transfer('turtle_B', 'turtle_C')

        self.state.poses['turtle_C'] = FakePose(1.05, 1.05)
        s, _ = self.state.try_transfer('turtle_C', 'turtle_A')
        assert s is True
        assert self.state.cargo_carrier == 'turtle_A'


class TestDeliveryChain:

    def test_chain_order(self):
        assert DELIVERY_CHAIN == ['turtle_A', 'turtle_B', 'turtle_C']

    def test_positions_defined(self):
        for name in DELIVERY_CHAIN:
            assert name in TURTLE_POSITIONS

    def test_positions_are_tuples(self):
        for name, pos in TURTLE_POSITIONS.items():
            assert len(pos) == 2
            assert isinstance(pos[0], float)
            assert isinstance(pos[1], float)
