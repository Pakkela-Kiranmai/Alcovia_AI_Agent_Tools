
from src.data_loader import load_all_data
from src.permissions import (
    PermissionDenied,
    get_accessible_student_ids,
    can_access_student,
    require_student_access,
)


def test_teen_can_access_own_record():
    data = load_all_data()

    assert can_access_student(data, "ST001", "teen", "ST001")
    assert not can_access_student(data, "ST001", "teen", "ST002")


def test_parent_can_access_linked_students():
    data = load_all_data()

    assert can_access_student(data, "P004", "parent", "ST005")
    assert can_access_student(data, "P004", "parent", "ST006")
    assert not can_access_student(data, "P004", "parent", "ST001")


def test_both_parents_can_access_same_student():
    data = load_all_data()

    assert can_access_student(data, "P006", "parent", "ST008")
    assert can_access_student(data, "P007", "parent", "ST008")


def test_coach_can_access_assigned_students():
    data = load_all_data()

    assert can_access_student(data, "C01", "coach", "ST001")
    assert can_access_student(data, "C01", "coach", "ST012")
    assert not can_access_student(data, "C01", "coach", "ST003")


def test_invalid_identity_is_rejected():
    data = load_all_data()

    try:
        get_accessible_student_ids(data, "P999", "parent")
        assert False, "Expected PermissionDenied"
    except PermissionDenied:
        pass


def test_invalid_role_is_rejected():
    data = load_all_data()

    try:
        get_accessible_student_ids(data, "ST001", "admin")
        assert False, "Expected PermissionDenied"
    except PermissionDenied:
        pass


def test_require_student_access_returns_record():
    data = load_all_data()

    student = require_student_access(
        data, "P001", "parent", "ST001"
    )

    assert student["name"].strip() == "Ishaan Verma"


def test_require_student_access_rejects_unauthorized_user():
    data = load_all_data()

    try:
        require_student_access(data, "P001", "parent", "ST002")
        assert False, "Expected PermissionDenied"
    except PermissionDenied:
        pass
