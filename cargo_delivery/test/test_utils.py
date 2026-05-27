import math
import pytest
from cargo_delivery.utils import (
    euclidean_distance,
    angle_to_target,
    normalize_angle,
    is_close_enough,
    TRANSFER_DISTANCE,
)


class TestEuclideanDistance:

    def test_same_point(self):
        assert euclidean_distance(0, 0, 0, 0) == 0.0

    def test_horizontal(self):
        assert euclidean_distance(0, 0, 3, 0) == 3.0

    def test_vertical(self):
        assert euclidean_distance(0, 0, 0, 4) == 4.0

    def test_diagonal(self):
        assert euclidean_distance(0, 0, 3, 4) == pytest.approx(5.0)

    def test_negative_coords(self):
        assert euclidean_distance(-1, -1, 2, 3) == pytest.approx(5.0)

    def test_symmetric(self):
        d1 = euclidean_distance(1, 2, 5, 5)
        d2 = euclidean_distance(5, 5, 1, 2)
        assert d1 == pytest.approx(d2)


class TestAngleToTarget:

    def test_right(self):
        assert angle_to_target(0, 0, 1, 0) == pytest.approx(0.0)

    def test_up(self):
        assert angle_to_target(0, 0, 0, 1) == pytest.approx(math.pi / 2)

    def test_left(self):
        assert angle_to_target(0, 0, -1, 0) == pytest.approx(math.pi)

    def test_down(self):
        assert angle_to_target(0, 0, 0, -1) == pytest.approx(-math.pi / 2)

    def test_diagonal(self):
        assert angle_to_target(0, 0, 1, 1) == pytest.approx(math.pi / 4)


class TestNormalizeAngle:

    def test_zero(self):
        assert normalize_angle(0.0) == pytest.approx(0.0)

    def test_positive_within_range(self):
        assert normalize_angle(1.0) == pytest.approx(1.0)

    def test_negative_within_range(self):
        assert normalize_angle(-1.0) == pytest.approx(-1.0)

    def test_over_pi(self):
        result = normalize_angle(math.pi + 0.5)
        assert -math.pi <= result <= math.pi

    def test_under_negative_pi(self):
        result = normalize_angle(-math.pi - 0.5)
        assert -math.pi <= result <= math.pi

    def test_two_pi(self):
        assert normalize_angle(2 * math.pi) == pytest.approx(0.0, abs=1e-10)

    def test_large_positive(self):
        result = normalize_angle(10.0)
        assert -math.pi <= result <= math.pi


class TestIsCloseEnough:

    def test_same_point(self):
        assert is_close_enough(0, 0, 0, 0) is True

    def test_within_threshold(self):
        assert is_close_enough(0, 0, 0.3, 0.3) is True

    def test_at_boundary(self):
        d = TRANSFER_DISTANCE + 0.01
        assert is_close_enough(0, 0, d, 0) is False

    def test_far_apart(self):
        assert is_close_enough(0, 0, 10, 10) is False

    def test_custom_threshold(self):
        assert is_close_enough(0, 0, 0.8, 0, threshold=1.0) is True
        assert is_close_enough(0, 0, 1.5, 0, threshold=1.0) is False

    def test_turtle_positions(self):
        assert is_close_enough(2.0, 2.0, 5.0, 5.0) is False
        assert is_close_enough(5.0, 5.0, 5.1, 5.1) is True
