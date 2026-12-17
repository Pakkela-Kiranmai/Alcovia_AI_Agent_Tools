
class PermissionDenied(Exception):
    """Raised when a caller is not allowed to access a resource."""

    pass


def get_accessible_student_ids(data: dict, caller_id: str, role: str) -> set:
    """
    Return the student IDs accessible to a caller.

    Supported roles:
    - teen: only their own student record
    - parent: students linked to their parent account
    - coach: students assigned to their coach account

    Raises PermissionDenied for invalid identities or roles.
    """

    if not isinstance(caller_id, str) or not caller_id.strip():
        raise PermissionDenied("Invalid caller identity.")

    if not isinstance(role, str):
        raise PermissionDenied("Invalid caller role.")

    caller_id = caller_id.strip()
    role = role.strip().lower()

    if role == "teen":
        students = data.get("students", [])

        # A teen's caller ID must match an existing student ID.
        student = next(
            (
                item for item in students
                if item.get("student_id") == caller_id
            ),
            None,
        )

        if student is None:
            raise PermissionDenied("Invalid caller identity.")

        return {student["student_id"]}

    if role == "parent":
        parents = data.get("parents", [])

        parent = next(
            (
                item for item in parents
                if item.get("parent_id") == caller_id
            ),
            None,
        )

        if parent is None:
            raise PermissionDenied("Invalid caller identity.")

        return set(parent.get("student_ids", []))

    if role == "coach":
        coaches = data.get("coaches", [])

        coach = next(
            (
                item for item in coaches
                if item.get("coach_id") == caller_id
            ),
            None,
        )

        if coach is None:
            raise PermissionDenied("Invalid caller identity.")

        return set(coach.get("student_ids", []))

    raise PermissionDenied("Unsupported caller role.")


def can_access_student(
    data: dict,
    caller_id: str,
    role: str,
    student_id: str,
) -> bool:
    """Check whether a caller can access a particular student."""

    if not isinstance(student_id, str) or not student_id.strip():
        return False

    accessible_ids = get_accessible_student_ids(
        data=data,
        caller_id=caller_id,
        role=role,
    )

    return student_id.strip() in accessible_ids


def require_student_access(
    data: dict,
    caller_id: str,
    role: str,
    student_id: str,
) -> dict:
    """
    Verify access and return the requested student record.

    Raises PermissionDenied when access is not allowed.
    """

    if not can_access_student(data, caller_id, role, student_id):
        raise PermissionDenied("You are not allowed to access this student.")

    student = next(
        (
            item for item in data.get("students", [])
            if item.get("student_id") == student_id.strip()
        ),
        None,
    )

    if student is None:
        raise PermissionDenied("You are not allowed to access this student.")

    return student
