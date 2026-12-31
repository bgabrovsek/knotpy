"""Tests of the global settings."""

import pytest

import knotpy as kp
from knotpy import settings


@pytest.fixture(autouse=True)
def default_settings():
    old_settings = settings.dump()
    settings.load({})
    yield
    settings.load(old_settings)


def test_defaults():
    assert settings.dump() == {
        "allowed_moves": ["R1", "R2", "R3", "R4", "R5"], "trace_moves": False, "r5_only_trivalent": False,
        "flype_crossings_only": True, "pass_crossings_only": False, "use_precomputed_invariants": True,
    }


@pytest.mark.parametrize("moves", ["r3,r1,flype", "R1, R3, Flype,", ["flype", "r3", "R1", "r1"], {"R1", "R3", "FLYPE"}])
def test_allowed_moves(moves):
    settings.allowed_moves = moves
    assert settings.allowed_moves == ["R1", "R3", "FLYPE"]


def test_no_moves_and_default_moves():
    settings.allowed_moves = ""
    assert settings.allowed_moves == []
    settings.allowed_moves = None
    assert settings.allowed_moves == ["R1", "R2", "R3", "R4", "R5"]


def test_add_allowed_move():
    old_moves, old_settings = settings.allowed_moves, settings.dump()
    settings.add_allowed_move("flype")
    settings.add_allowed_move("r1,flype")
    assert settings.allowed_moves == ["R1", "R2", "R3", "R4", "R5", "FLYPE"]  # no duplicates
    assert "FLYPE" not in old_moves  # saved values do not change
    settings.load(old_settings)
    assert "FLYPE" not in settings.allowed_moves


def test_dump_is_a_copy():
    settings.dump()["allowed_moves"].clear()
    assert settings.allowed_moves


def test_update_and_load():
    settings.update({"trace_moves": True, "allowed_moves": "r1"})
    settings.update({"r5_only_trivalent": 1})
    assert settings.trace_moves is True and settings.r5_only_trivalent is True and settings.allowed_moves == ["R1"]
    settings.load({"r5_only_trivalent": True})
    assert settings.r5_only_trivalent and not settings.trace_moves and len(settings.allowed_moves) == 5


def test_invalid_values_change_nothing():
    old_settings = settings.dump()
    with pytest.raises(ValueError):
        settings.allowed_moves = "R1,R6"
    with pytest.raises(ValueError):
        settings.trace_moves = "yes"
    with pytest.raises(ValueError):
        settings.update({"trace_moves": True, "allowed_moves": "R6"})
    with pytest.raises(AttributeError):
        settings.allowed_move = "R1"  # a typing error
    assert settings.dump() == old_settings


def test_moves_use_the_settings():
    k = kp.from_knotpy_notation("a=X(a1 a0 a3 a2)")
    settings.allowed_moves = "r2,r3"
    assert len(kp.simplify(k)) == 1
    settings.add_allowed_move("r1")
    assert kp.simplify(k) == kp.canonical(kp.unknot())
