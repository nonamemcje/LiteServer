class Item:
    def __init__(self, item_id=0, damage=0, count=0):
        self.id = item_id
        self.damage = damage
        self.count = count

    def get_id(self):
        return self.id

    def get_damage(self):
        return self.damage

    def get_count(self):
        return self.count

    def set_count(self, count):
        self.count = count

    def is_null(self):
        return self.id == 0 or self.count <= 0