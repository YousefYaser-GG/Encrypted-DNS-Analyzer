
"""Central definitions for controlled network scenarios."""

from dataclasses import dataclass
import math

MAX_RTT_MS = 300
MAX_LOSS_PCT = 10


@dataclass(frozen=True)
class NetworkScenario:
    name: str
    added_rtt_ms: float
    loss_pct: float

    def __post_init__(self):
        if not math.isfinite(self.added_rtt_ms):
            raise ValueError("RTT must be finite")

        if not math.isfinite(self.loss_pct):
            raise ValueError("Packet loss must be finite")

        if not 0 <= self.added_rtt_ms <= MAX_RTT_MS:
            raise ValueError(
                f"RTT must be between 0 and {MAX_RTT_MS} ms"
            )

        if not 0 <= self.loss_pct <= MAX_LOSS_PCT:
            raise ValueError(
                f"Packet loss must be between 0 and {MAX_LOSS_PCT}%"
            )

    def to_metadata(self) -> dict:
        return {
            "added_rtt_ms": self.added_rtt_ms,
            "configured_per_direction_loss_pct": self.loss_pct,
        }


PRESETS = {
    "normal": NetworkScenario("normal", 0, 0),
    "delay_50": NetworkScenario("delay_50", 50, 0),
    "delay_100": NetworkScenario("delay_100", 100, 0),
    "loss_1": NetworkScenario("loss_1", 0, 1),
    "loss_3": NetworkScenario("loss_3", 0, 3),
    "combined_100ms_3pct": NetworkScenario(
        "combined_100ms_3pct", 100, 3
    ),
}


def get_preset(name: str) -> NetworkScenario:
    if name not in PRESETS:
        raise ValueError(f"Unknown network scenario: {name}")

    return PRESETS[name]


def create_custom(
    added_rtt_ms: float,
    loss_pct: float,
) -> NetworkScenario:
    return NetworkScenario(
        name="custom",
        added_rtt_ms=added_rtt_ms,
        loss_pct=loss_pct,
    )



def resolve_scenarios(
    mode: str = "full",
    scenario: str | None = None,
    added_rtt_ms: float | None = None,
    loss_pct: float | None = None,
) -> tuple[NetworkScenario, ...]:
    """Resolve an experiment mode into validated network scenarios."""

    if mode == "full":
        return tuple(PRESETS.values())

    if mode == "preset":
        if not isinstance(scenario, str):
            raise ValueError("A preset scenario is required")

        return (get_preset(scenario),)

    if mode == "custom":
        if type(added_rtt_ms) not in (int, float):
            raise ValueError("RTT must be numeric")

        if type(loss_pct) not in (int, float):
            raise ValueError("Packet loss must be numeric")

        return (
            create_custom(added_rtt_ms, loss_pct),
        )

    raise ValueError(f"Unknown network mode: {mode}")
