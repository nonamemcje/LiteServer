import math


class Vector3:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    def get_x(self):
        return self.x

    def get_y(self):
        return self.y

    def get_z(self):
        return self.z

    def get_floor_x(self):
        return math.floor(self.x)

    def get_floor_y(self):
        return math.floor(self.y)

    def get_floor_z(self):
        return math.floor(self.z)

    def floor(self):
        return Vector3(math.floor(self.x), math.floor(self.y), math.floor(self.z))

    def add(self, x, y=None, z=None):
        if isinstance(x, Vector3):
            return Vector3(self.x + x.x, self.y + x.y, self.z + x.z)
        return Vector3(self.x + x, self.y + y, self.z + z)

    def subtract(self, x, y=None, z=None):
        if isinstance(x, Vector3):
            return Vector3(self.x - x.x, self.y - x.y, self.z - x.z)
        return Vector3(self.x - x, self.y - y, self.z - z)

    def multiply(self, value):
        return Vector3(self.x * value, self.y * value, self.z * value)

    def divide(self, value):
        return Vector3(self.x / value, self.y / value, self.z / value)

    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def length_squared(self):
        return self.x * self.x + self.y * self.y + self.z * self.z

    def distance(self, pos):
        return math.sqrt(self.distance_squared(pos))

    def distance_squared(self, pos):
        dx = self.x - pos.x
        dy = self.y - pos.y
        dz = self.z - pos.z
        return dx * dx + dy * dy + dz * dz

    def normalize(self):
        length = self.length()
        if length != 0:
            return Vector3(self.x / length, self.y / length, self.z / length)
        return Vector3(0.0, 0.0, 0.0)

    def equals(self, pos):
        return self.x == pos.x and self.y == pos.y and self.z == pos.z

    def __add__(self, other):
        return self.add(other)

    def __sub__(self, other):
        return self.subtract(other)

    def __mul__(self, other):
        return self.multiply(other)

    def __truediv__(self, other):
        return self.divide(other)

    def __eq__(self, other):
        return isinstance(other, Vector3) and self.equals(other)

    def __str__(self):
        return f"Vector3(x={self.x}, y={self.y}, z={self.z})"

    def __repr__(self):
        return f"Vector3({self.x}, {self.y}, {self.z})"