import pytest
from ntcore import NetworkTableInstance
from wpimath import Rotation3d

from pykit.logtable import LogTable
from pykit.mechanism.LoggedMechanismObject2d import LoggedMechanismObject2d
from pykit.mechanism.LoggedMechanismRoot2d import LoggedMechanismRoot2d


class FakeMechanismObject2d(LoggedMechanismObject2d):
    """Minimal LoggedMechanismObject2d double used to observe root behavior in isolation."""

    def __init__(self, name, angle = 0.0, obj_range = 1.0):
        super().__init__(name)
        self._angle = angle
        self._range = obj_range
        self.update_entries_calls = []

    def update_entries(self, table):
        self.update_entries_calls.append(table)

    def get_object2d_range(self):
        return self._range

    def get_angle(self):
        return self._angle


@pytest.fixture
def nt_instance():
    inst = NetworkTableInstance.create()
    yield inst
    NetworkTableInstance.destroy(inst)


def test_root_get_name_returns_constructor_name():
    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    assert root.get_name() == "Base"


def test_root_append_returns_the_appended_object():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    child = FakeMechanismObject2d("Arm")
    assert root.append(child) is child


def test_root_append_raises_on_duplicate_child_name():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    root.append(FakeMechanismObject2d("Arm"))
    with pytest.raises(ValueError):
        root.append(FakeMechanismObject2d("Arm"))


def test_root_append_before_update_does_not_synchronize_child():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    child = FakeMechanismObject2d("Arm")
    root.append(child)
    assert child.update_entries_calls == []


def test_root_append_after_update_immediately_synchronizes_child(nt_instance):
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    table = nt_instance.get_table("Mechanism")
    root.update(table)

    child = FakeMechanismObject2d("Arm")
    root.append(child)

    assert len(child.update_entries_calls) == 1


def test_root_update_publishes_initial_position(nt_instance):
    root = LoggedMechanismRoot2d("Base", 3.0, 4.0)
    table = nt_instance.get_table("Mechanism")
    root.update(table)

    assert table.get_entry("x").get_double(-1) == 3.0
    assert table.get_entry("y").get_double(-1) == 4.0


def test_root_update_synchronizes_existing_children(nt_instance):
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    child = FakeMechanismObject2d("Arm")
    root.append(child)

    table = nt_instance.get_table("Mechanism")
    root.update(table)

    assert len(child.update_entries_calls) == 1


def test_root_set_position_updates_published_coordinates(nt_instance):
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    table = nt_instance.get_table("Mechanism")
    root.update(table)

    root.set_position(5.5, -2.5)

    assert table.get_entry("x").get_double(-1) == 5.5
    assert table.get_entry("y").get_double(-1) == -2.5


def test_root_set_position_before_update_does_not_raise():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    root.set_position(1.0, 1.0)


def test_root_flush_before_update_does_not_raise():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    root.flush()


def test_root_update_called_again_republishes_current_position(nt_instance):
    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    first_table = nt_instance.get_table("Mechanism")
    root.update(first_table)

    second_table = nt_instance.get_table("MechanismTwo")
    root.update(second_table)

    assert second_table.get_entry("x").get_double(-1) == 1.0
    assert second_table.get_entry("y").get_double(-1) == 2.0


def test_root_log_output_records_x_and_y():
    root = LoggedMechanismRoot2d("Base", 7.0, 8.0)
    table = LogTable(1000)
    root.log_output(table)

    assert table.data["/x"].value == 7.0
    assert table.data["/y"].value == 8.0


def test_root_log_output_recurses_into_children():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    child = FakeMechanismObject2d("Arm")
    root.append(child)

    table = LogTable(1000)
    root.log_output(table)

    assert table.data["/x"].value == 0.0


def test_root_generate3d_mechanism_with_no_children_returns_empty_list():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    assert root.generate3d_mechanism() == []


def test_root_generate3d_mechanism_places_first_pose_at_root_position():
    root = LoggedMechanismRoot2d("Base", 2.0, 3.0)
    root.append(FakeMechanismObject2d("Arm", angle=0.0, obj_range=1.0))

    poses = root.generate3d_mechanism()

    assert len(poses) == 1
    translation = poses[0].translation()
    assert translation.x == pytest.approx(2.0)
    assert translation.z == pytest.approx(3.0)
    assert translation.y == pytest.approx(0.0)


def test_root_generate3d_mechanism_inverts_2d_angle_for_3d_pitch():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    root.append(FakeMechanismObject2d("Arm", angle=90.0, obj_range=1.0))

    poses = root.generate3d_mechanism()

    expected_rotation = Rotation3d(0, -1 * (3.14159265358979 / 2), 0)
    assert poses[0].rotation().y == pytest.approx(expected_rotation.y, abs=1e-6)


def test_root_generate3d_mechanism_preserves_child_append_order():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    root.append(FakeMechanismObject2d("First", angle=0.0, obj_range=1.0))
    root.append(FakeMechanismObject2d("Second", angle=45.0, obj_range=2.0))

    poses = root.generate3d_mechanism()

    assert len(poses) == 2
    assert poses[0].rotation().y == pytest.approx(0.0)
    assert poses[1].rotation().y != pytest.approx(0.0)


def test_root_close_does_not_raise_when_never_updated():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    root.close()


def test_root_close_does_not_raise_after_update(nt_instance):
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    table = nt_instance.get_table("Mechanism")
    root.update(table)
    root.close()


def test_root_append_after_close_allows_reusing_previous_child_name():
    root = LoggedMechanismRoot2d("Base", 0.0, 0.0)
    root.append(FakeMechanismObject2d("Arm"))
    root.close()

    root.append(FakeMechanismObject2d("Arm"))


def test_root_is_an_object2d_with_zero_range_and_angle():
    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    assert isinstance(root, LoggedMechanismObject2d)
    assert root.get_object2d_range() == 0.0
    assert root.get_angle() == 0.0


def test_root_position_getters_and_translation2d_overload():
    from wpimath import Translation2d

    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    assert root.get_position() == [1.0, 2.0]
    root.set_position(Translation2d(3.0, 4.0))
    assert (root.get_x(), root.get_y()) == (3.0, 4.0)
    root.get_position()[0] = 99.0
    assert root.get_x() == 3.0


def test_root_set_position_requires_y_without_translation():
    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    with pytest.raises(TypeError):
        root.set_position(1.0)


def test_root_log_output_matches_akit_position_key_and_keeps_xy():
    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    root.append(FakeMechanismObject2d("Arm"))
    table = LogTable(0)
    root.log_output(table)
    assert table.get_double_array("position", []) == [1.0, 2.0]
    assert table.get_double("x", -1) == 1.0
    assert table.get_double("y", -1) == 2.0


def test_root_log_to_emits_position_and_children():
    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    child = root.append(FakeMechanismObject2d("Arm"))

    class Rec:
        def __init__(self):
            self.calls = []

        def log(self, name, obj):
            self.calls.append((name, obj))

    rec = Rec()
    root.log_to(rec)
    assert rec.calls == [("position", [1.0, 2.0]), ("Arm", child)]


def test_root_generate3d_with_explicit_seed():
    from wpimath import Pose3d

    root = LoggedMechanismRoot2d("Base", 1.0, 2.0)
    root.append(FakeMechanismObject2d("Arm"))
    poses = root.generate3d_mechanism(Pose3d(5.0, 0.0, 6.0, Rotation3d()))
    assert poses[0].x == 5.0
    assert poses[0].z == 6.0
