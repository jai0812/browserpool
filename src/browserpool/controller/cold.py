"""P0: keep no spare browsers and rely on the shared emergency path."""

from collections.abc import Mapping

from browserpool.schemas import Decision, Observation


class ColdStartPolicy:
    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        return {}
