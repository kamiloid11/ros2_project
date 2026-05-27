import math


TURTLE_POSITIONS = {
    'turtle_A': (2.0, 2.0),
    'turtle_B': (5.0, 5.0),
    'turtle_C': (8.0, 8.0),
}

TRANSFER_DISTANCE = 0.5

DELIVERY_CHAIN = ['turtle_A', 'turtle_B', 'turtle_C']


def euclidean_distance(x1, y1, x2, y2):
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)


def angle_to_target(x1, y1, x2, y2):
    return math.atan2(y2 - y1, x2 - x1)


def normalize_angle(angle):
    while angle > math.pi:
        angle -= 2.0 * math.pi
    while angle < -math.pi:
        angle += 2.0 * math.pi
    return angle


def is_close_enough(x1, y1, x2, y2, threshold=TRANSFER_DISTANCE):
    return euclidean_distance(x1, y1, x2, y2) < threshold
