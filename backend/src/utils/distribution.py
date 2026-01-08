from typing import Optional

from src.utils.tools import get_interval
from src.utils.randomizer import Randomizer

r = Randomizer()



class UniformDistribution:

    def __init__(self, m, l):
        self.m, self.l = m, l

    def sample(self):
        return r.random.uniform(self.m - self.l / 2, self.m + self.l / 2)

    def avg(self) -> int:
        return self.m


class ConstantDistribution:

    def __init__(self, c):
        self.c = c

    def sample(self):
        return self.c

    def avg(self) -> int:
        return self.c


class ExponentialDistribution:

    def __init__(self, p):
        self.p = p

    def sample(self):
        return r.random.expovariate(1 / self.p)

    def avg(self) -> int:
        return self.p


def get_distribution(
    typ: str, unit: str, *args, multiplier=1
) -> UniformDistribution | ConstantDistribution | ExponentialDistribution:
    arr = [multiplier * get_interval(a, unit) for a in args if a is not None]
    if typ == "uniform":
        return UniformDistribution(*arr)
    elif typ == "constant":
        return ConstantDistribution(*arr)
    else:
        return ExponentialDistribution(*arr)
