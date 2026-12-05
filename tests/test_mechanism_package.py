import pykit.mechanism as mechanism
from pykit.mechanism import (
    LoggedMechanism2d,
    LoggedMechanismLigament2d,
    LoggedMechanismObject2d,
    LoggedMechanismRoot2d,
)

NAMES = [
    "LoggedMechanism2d",
    "LoggedMechanismLigament2d",
    "LoggedMechanismObject2d",
    "LoggedMechanismRoot2d",
]


def test_all_lists_every_mechanism_class():
    assert sorted(mechanism.__all__) == sorted(NAMES)


def test_exports_resolve_to_classes():
    for name in NAMES:
        assert isinstance(getattr(mechanism, name), type)


def test_ligament_is_object2d_subclass_and_root_is_creatable():
    assert issubclass(LoggedMechanismLigament2d, LoggedMechanismObject2d)
    assert LoggedMechanism2d(1.0, 1.0).get_root("r", 0.0, 0.0).get_name() == "r"
