class StructureGenerator:
    def __init__(self, seed=0):
        self.seed = seed

    def _region_seed(self, region_x, region_z, salt):
        # Простой хеш на основе координат региона и seed
        h = (region_x * 73856093) ^ (region_z * 19349663) ^ (self.seed * 83492791) ^ salt
        return h & 0x7FFFFFFF

    def get_structure_position(self, region_x, region_z, spacing, separation, salt):
        """Возвращает (x, z) структуры в регионе или None."""
        h = self._region_seed(region_x, region_z, salt)
        max_offset = spacing - separation
        if max_offset <= 0:
            return None
        ox = h % max_offset
        oz = (h >> 16) % max_offset
        return region_x * spacing + ox + separation // 2, region_z * spacing + oz + separation // 2

    def is_fossil_region(self, x, z, biome):
        """Проверяет, может ли здесь быть Fossil (пустыня/болото)."""
        return biome in (2, 6)  # Desert=2, Swamp=6
    
    def is_outpost_region(self, x, z, biome):
        return biome in (1, 2, 3)  # Plains, Desert, Forest