import math
from .noise.SimplexNoise import SimplexNoise


class SimpleGenerator:
    DIM_OVERWORLD = 0
    DIM_NETHER = 1
    DIM_END = 2

    BIOME_PLAINS = 1
    BIOME_DESERT = 2
    BIOME_FOREST = 4
    BIOME_SNOW = 12


    def __init__(self, seed=0, dimension=0):
        self.seed = seed
        self.dimension = dimension
        self.noise = SimplexNoise(seed)
        self.cave_noise = SimplexNoise(seed + 1)
        self.biome_noise = SimplexNoise(seed + 2)
        self.tree_noise = SimplexNoise(seed + 3)
        self._height_cache = {}
        self._biome_cache = {}

    def get_height(self, x, z):
        key = (x, z)
        if key in self._height_cache:
            return self._height_cache[key]

        if self.dimension == self.DIM_NETHER:
            h = 40 + int(self.noise.fbm(x / 32.0, z / 32.0, 3) * 10)
        elif self.dimension == self.DIM_END:
            h = 64
        else:
            cont = self.biome_noise.fbm((x - 1200) / 450.0, (z + 1200) / 450.0, octaves=3)
            weirdness = self.tree_noise.fbm((x + 4000) / 220.0, (z - 4000) / 220.0, octaves=3)
            detail = self.noise.fbm(x / 75.0, z / 75.0, octaves=4)

            if cont < -0.15:
                h = int(50 + cont * 35 + detail * 4)
            else:
                # 1. Считаем шум реки заранее (широкая долина 0.18 + русло 0.055)
                river = abs(self.cave_noise.fbm(x / 360.0, z / 360.0, octaves=2))

                # Коэффициент долины: 0.0 в центре реки, 1.0 далеко от реки (плавный переход на ~65 блоков)
                valley = min(1.0, max(0.0, (river - 0.04) / 0.14))
                valley = valley * valley * (3.0 - 2.0 * valley)  # smoothstep без резких обрывов

                # Горы (weirdness) подавляются вблизи реки (умножаем на valley), чтобы река не резала скалы каньоном
                mountain = max(0.0, weirdness - 0.15) * 42.0 * valley
                land_height = 63.5 + (cont + 0.15) * 10.0 * valley + detail * (2.5 + mountain * 0.35) + mountain

                # Само русло реки под водой (Y = 57..61)
                if river < 0.065:
                    bed_t = min(1.0, max(0.0, (0.065 - river) / 0.035))
                    bed_t = bed_t * bed_t * (3.0 - 2.0 * bed_t)
                    river_bed = 57.5 + detail * 1.5
                    land_height = land_height * (1.0 - bed_t) + river_bed * bed_t

                h = min(94, int(land_height))

        self._height_cache[key] = h
        return h

    SEA_LEVEL = 62

    def get_biome(self, x, z):
        key = (x, z)
        if key in self._biome_cache:
            return self._biome_cache[key]

        if self.dimension == self.DIM_NETHER:
            b = 8
        elif self.dimension == self.DIM_END:
            b = 9
        else:
            # Климатическая волна с периодом ~4000 блоков + шум для извилистых границ
            # Снег и пустыня разделены поясом лесов и равнин шириной > 800 блоков!
            climate = math.sin(x / 700.0) * 0.55 + self.biome_noise.fbm(x / 600.0, z / 600.0, octaves=2) * 0.55
            humidity = self.tree_noise.fbm((x - 5000) / 500.0, (z + 5000) / 500.0, octaves=2)

            if climate < -0.45:
                b = self.BIOME_SNOW      # Снежный биом
            elif climate > 0.45 and humidity < 0.05:
                b = self.BIOME_DESERT    # Пустыня
            elif humidity > 0.0:
                b = self.BIOME_FOREST    # Лес
            else:
                b = self.BIOME_PLAINS    # Равнина

        self._biome_cache[key] = b
        return b

    def is_cave(self, x, y, z):
        if self.dimension != self.DIM_OVERWORLD or y < 10 or y >= self.get_height(x, z) - 4:
            return False
        n = self.cave_noise.noise2d(x / 24.0 + y / 12.0, z / 24.0 - y / 12.0)
        return abs(n) < 0.06

    def is_tree(self, x, z):
        if self.dimension != self.DIM_OVERWORLD:
            return False
        biome = self.get_biome(x, z)
        if biome not in (self.BIOME_FOREST, self.BIOME_PLAINS):
            return False
        n = self.tree_noise.noise2d(x / 8.0, z / 8.0)
        return n > 0.55

    def get_block(self, x, y, z):
        height = self.get_height(x, z)

        if self.dimension == self.DIM_NETHER:
            if y > height:
                return 0
            if y == 0:
                return 11  # lava
            return 87  # netherrack

        if self.dimension == self.DIM_END:
            if y > height:
                return 0
            return 121  # end stone

        # Overworld
        if y > height:
            return 0
        if self.is_cave(x, y, z):
            return 0

        biome = self.get_biome(x, z)
        if y == height:
            if biome == self.BIOME_DESERT:
                return 12  # sand
            if biome == self.BIOME_SNOW:
                return 80  # snow
            return 2  # grass

        if y > height - 4:
            if biome == self.BIOME_DESERT:
                return 12
            return 3  # dirt

        if y < 40:
            ore = self.cave_noise.noise2d(x / 8.0 + y, z / 8.0)
            if ore > 0.7:
                return 15  # coal
            if ore < -0.75:
                return 14  # iron

        return 1  # stone