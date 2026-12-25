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
