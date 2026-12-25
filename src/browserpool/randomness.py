"""Independent random streams derived from one seed.

Each purpose has its own stream, so adding draws for one purpose never shifts another.
"""

import hashlib

import numpy as np
from numpy.typing import NDArray

from browserpool.config import Distribution

BLOCK_SIZE = 4096


def stream(seed: int, *purpose: str | int) -> np.random.Generator:
    """Return the generator for a named purpose under a seed."""
    digest = hashlib.sha256("/".join(map(str, purpose)).encode()).digest()
    words = [int.from_bytes(digest[i : i + 4], "little") for i in range(0, 16, 4)]
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, *words])))


class LaunchDraws:
    """Boot time, failure and teardown draws, indexed by a profile's launch ordinal.

    The n-th launch of a profile gets the same draws under every policy. Policies may still
    launch at different times or in different numbers, so this reduces comparison noise but
    does not make their boot histories identical.
    """

    def __init__(self, seed: int, profile: str, boot: Distribution, teardown: Distribution) -> None:
        self._key = (seed, profile)
        self._boot = boot
        self._teardown = teardown
        self._boots: list[int] = []
        self._teardowns: list[int] = []
        self._failures: list[float] = []

    def get(self, ordinal: int) -> tuple[int, float, int]:
        """Return (boot microseconds, failure draw in [0, 1), teardown microseconds)."""
        while ordinal >= len(self._boots):
            self._extend()
        return self._boots[ordinal], self._failures[ordinal], self._teardowns[ordinal]

    def _extend(self) -> None:
        seed, profile = self._key
        block = len(self._boots) // BLOCK_SIZE

        def rng(purpose: str) -> np.random.Generator:
            return stream(seed, purpose, profile, block)

        self._boots += self._boot.sample_us(rng("boot"), BLOCK_SIZE).tolist()
        self._teardowns += self._teardown.sample_us(rng("teardown"), BLOCK_SIZE).tolist()
        failures: NDArray[np.float64] = rng("boot-failure").random(BLOCK_SIZE)
        self._failures += failures.tolist()
