from .Item import Item


class ItemStack(Item):
    def __init__(self, item_id=0, damage=0, count=1, nbt=b""):
        super().__init__(item_id, damage, count)
        self.nbt = nbt