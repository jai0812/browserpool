"""Which days and seeds may be used for what."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any, Self

import yaml
from pydantic import model_validator

from browserpool.config import Config, NonNegative

Days = tuple[NonNegative, NonNegative]


class Splits(Config):
    """Which days and seeds may be used for what."""

    train_days: Days
    validation_days: Days
    calibration_days: Days
    test_days: Days
    purge_s: NonNegative
    development_seeds: tuple[int, ...]
    validation_seeds: tuple[int, ...]
    test_seeds: tuple[int, ...]
    unseen_family_seeds: tuple[int, ...]

    @model_validator(mode="after")
    def _separate(self) -> Self:
        spans = (self.train_days, self.validation_days, self.calibration_days, self.test_days)
        edges = [edge for span in spans for edge in span]
        if edges != sorted(edges):
            raise ValueError("splits must be in time order and must not overlap")
        groups = (
            self.development_seeds,
            self.validation_seeds,
            self.test_seeds,
            self.unseen_family_seeds,
        )
        seeds = [seed for group in groups for seed in group]
        if len(set(seeds)) != len(seeds):
            raise ValueError("a seed may belong to only one group")
        return self

    def refuse_held_out(self, seeds: Sequence[int], days: Days) -> None:
        locked = set(self.test_seeds) | set(self.unseen_family_seeds)
        if locked & set(seeds):
            raise ValueError(f"seeds {sorted(locked & set(seeds))} are held out")
        if days[1] > self.test_days[0]:
            raise ValueError(f"days from {self.test_days[0]:g} onwards are held out")


def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text())
