
import pytest

from edns_analyzer.network_scenarios import (
    PRESETS,
    get_preset,
    create_custom,
)


def test_preset_count():
    assert len(PRESETS) == 6


@pytest.mark.parametrize(
    "name,rtt,loss",
    [
        ("normal", 0, 0),
        ("delay_50", 50, 0),
        ("delay_100", 100, 0),
        ("loss_1", 0, 1),
        ("loss_3", 0, 3),
        ("combined_100ms_3pct", 100, 3),
    ],
)
def test_preset_values(name, rtt, loss):
    scenario = get_preset(name)

    assert scenario.added_rtt_ms == rtt
    assert scenario.loss_pct == loss


@pytest.mark.parametrize(
    "rtt,loss",
    [
        (0, 0),
        (75, 2.5),
        (300, 10),
    ],
)
def test_valid_custom(rtt, loss):
    scenario = create_custom(rtt, loss)

    assert scenario.name == "custom"
    assert scenario.added_rtt_ms == rtt
    assert scenario.loss_pct == loss


@pytest.mark.parametrize(
    "rtt,loss",
    [
        (-10, 2),
        (301, 2),
        (50, -1),
        (50, 11),
        (float("nan"), 2),
        (float("inf"), 2),
        (50, float("nan")),
        (50, float("inf")),
    ],
)
def test_invalid_custom(rtt, loss):
    with pytest.raises(ValueError):
        create_custom(rtt, loss)


def test_unknown_preset():
    with pytest.raises(ValueError):
        get_preset("unknown")


def test_metadata():
    scenario = create_custom(75, 2.5)

    assert scenario.to_metadata() == {
        "added_rtt_ms": 75,
        "configured_per_direction_loss_pct": 2.5,
    }
