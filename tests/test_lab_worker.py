import pytest
from edns_analyzer.lab_worker import normalize_request, ALLOWED_COUNTS


def test_worker_rejects_unapproved_commands_and_counts():
    good = {"experiment": "network", "count": 10, "id": "abcd1234"}
    assert normalize_request(good) == good
    for bad in (
        {**good, "experiment": "shell"},
        {**good, "count": 0},
        {**good, "count": "10"},
        {**good, "count": 999},
        {**good, "id": "../unsafe"},
    ):
        with pytest.raises(ValueError):
            normalize_request(bad)


def test_worker_count_choices_are_small_and_bounded():
    assert min(ALLOWED_COUNTS) > 0
    assert max(ALLOWED_COUNTS) <= 30


BASE_REQUEST = {
    "experiment": "network",
    "count": 10,
    "id": "abcd1234",
}


def test_full_mode():
    request = {
        **BASE_REQUEST,
        "mode": "full",
    }

    assert normalize_request(request) == request


@pytest.mark.parametrize(
    "name",
    [
        "normal",
        "delay_50",
        "delay_100",
        "loss_1",
        "loss_3",
        "combined_100ms_3pct",
    ],
)
def test_preset_mode(name):
    request = {
        **BASE_REQUEST,
        "mode": "preset",
        "scenario": name,
    }

    assert normalize_request(request) == request


@pytest.mark.parametrize(
    "rtt,loss",
    [
        (0, 0),
        (75, 2.5),
        (300, 10),
    ],
)
def test_custom_mode(rtt, loss):
    request = {
        **BASE_REQUEST,
        "mode": "custom",
        "added_rtt_ms": rtt,
        "loss_pct": loss,
    }

    assert normalize_request(request) == request


@pytest.mark.parametrize(
    "rtt,loss",
    [
        (-10, 2),
        (301, 2),
        (50, -1),
        (50, 11),
        ("75", 2),
        (75, "2.5"),
        (True, 2),
        (75, False),
        (None, 2),
        (75, None),
        (float("nan"), 2),
        (75, float("inf")),
    ],
)
def test_invalid_custom_mode(rtt, loss):
    request = {
        **BASE_REQUEST,
        "mode": "custom",
        "added_rtt_ms": rtt,
        "loss_pct": loss,
    }

    with pytest.raises(ValueError):
        normalize_request(request)


def test_invalid_mode():
    request = {
        **BASE_REQUEST,
        "mode": "unknown",
    }

    with pytest.raises(ValueError):
        normalize_request(request)


def test_invalid_preset():
    request = {
        **BASE_REQUEST,
        "mode": "preset",
        "scenario": "unknown",
    }

    with pytest.raises(ValueError):
        normalize_request(request)


def test_missing_preset():
    request = {
        **BASE_REQUEST,
        "mode": "preset",
    }

    with pytest.raises(ValueError):
        normalize_request(request)
