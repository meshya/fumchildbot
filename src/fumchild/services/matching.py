from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.db.models import ParentChildLink, Student, StudentStatus
from fumchild.services.student_id import circular_distance


class ParentRequestStatus(StrEnum):
    """Outcome of requesting a parent assignment for a student."""

    ASSIGNED = "assigned"
    STUDENT_NOT_FOUND = "student_not_found"
    NOT_APPROVED = "not_approved"
    MAX_PARENTS_REACHED = "max_parents_reached"
    NO_ELIGIBLE_PARENT = "no_eligible_parent"


@dataclass(frozen=True, slots=True)
class MatchAssignment:
    """Details of a newly created parent-child assignment."""

    link_id: int
    parent: Student
    child: Student
    parent_slot: int
    child_slot: int
    circular_distance: int


@dataclass(frozen=True, slots=True)
class ParentRequestResult:
    """Result returned by parent assignment attempts."""

    status: ParentRequestStatus
    assignment: MatchAssignment | None = None
    current_parent_count: int = 0


def _next_free_slot(used_slots: set[int], limit: int) -> int:
    for slot in range(1, limit + 1):
        if slot not in used_slots:
            return slot
    raise ValueError(f"No free slot remaining under limit {limit}")


async def _create_link(
    session: AsyncSession,
    *,
    parent: Student,
    child: Student,
    parent_slot: int,
    child_slot: int,
    distance: int,
) -> MatchAssignment:
    link = ParentChildLink(
        parent_id=parent.id,
        child_id=child.id,
        parent_slot=parent_slot,
        child_slot=child_slot,
        circular_distance=distance,
    )
    session.add(link)
    await session.flush()
    return MatchAssignment(
        link_id=link.id,
        parent=parent,
        child=child,
        parent_slot=parent_slot,
        child_slot=child_slot,
        circular_distance=distance,
    )


async def assign_parent_for_student(
    session: AsyncSession,
    *,
    student_id: int,
    max_parents: int = 3,
    max_children: int = 3,
) -> ParentRequestResult:
    """Assign the best eligible older parent to ``student_id`` by circular distance.

    Eligibility:
    - Child must be approved and have fewer than ``max_parents`` parents.
    - Parent must be approved, in the same major (``parent.major_id == child.major_id``),
      strictly older (``parent.entry_year < child.entry_year``), not already linked
      to this child, and have fewer than ``max_children`` children.

    Tie-breaking order:
    1. Smallest circular distance on ``last_two_digits`` (0..50).
    2. Fewest existing children (balances mentorship load).
    3. Most recent older cohort (``-parent.entry_year``).
    4. Earliest registered student (``parent.id``).
    """
    student = await session.get(Student, student_id)
    if student is None:
        return ParentRequestResult(status=ParentRequestStatus.STUDENT_NOT_FOUND)
    if student.status != StudentStatus.APPROVED:
        return ParentRequestResult(status=ParentRequestStatus.NOT_APPROVED)

    existing_parent_links = (
        await session.scalars(
            select(ParentChildLink).where(ParentChildLink.child_id == student.id)
        )
    ).all()
    current_parent_count = len(existing_parent_links)
    if current_parent_count >= max_parents:
        return ParentRequestResult(
            status=ParentRequestStatus.MAX_PARENTS_REACHED,
            current_parent_count=current_parent_count,
        )

    already_parent_ids = {link.parent_id for link in existing_parent_links}

    child_counts_sq = (
        select(
            ParentChildLink.parent_id.label("parent_id"),
            func.count(ParentChildLink.id).label("child_count"),
        )
        .group_by(ParentChildLink.parent_id)
        .subquery()
    )
    child_count_col = func.coalesce(child_counts_sq.c.child_count, 0)

    candidates_stmt = (
        select(Student, child_count_col.label("child_count"))
        .outerjoin(child_counts_sq, Student.id == child_counts_sq.c.parent_id)
        .where(
            Student.status == StudentStatus.APPROVED,
            Student.id != student.id,
            Student.major_id == student.major_id,
            Student.entry_year < student.entry_year,
            child_count_col < max_children,
        )
    )
    if already_parent_ids:
        candidates_stmt = candidates_stmt.where(Student.id.not_in(already_parent_ids))

    rows = (await session.execute(candidates_stmt)).all()
    if not rows:
        return ParentRequestResult(
            status=ParentRequestStatus.NO_ELIGIBLE_PARENT,
            current_parent_count=current_parent_count,
        )

    best_parent, _best_child_count = min(
        rows,
        key=lambda row: (
            circular_distance(student.last_two_digits, row[0].last_two_digits),
            row[1],
            -row[0].entry_year,
            row[0].id,
        ),
    )

    used_parent_slots = {link.parent_slot for link in existing_parent_links}
    parent_slot = _next_free_slot(used_parent_slots, max_parents)

    used_child_slots = set(
        (
            await session.scalars(
                select(ParentChildLink.child_slot).where(
                    ParentChildLink.parent_id == best_parent.id
                )
            )
        ).all()
    )
    child_slot = _next_free_slot(used_child_slots, max_children)

    dist = circular_distance(student.last_two_digits, best_parent.last_two_digits)
    assignment = await _create_link(
        session,
        parent=best_parent,
        child=student,
        parent_slot=parent_slot,
        child_slot=child_slot,
        distance=dist,
    )
    return ParentRequestResult(
        status=ParentRequestStatus.ASSIGNED,
        assignment=assignment,
        current_parent_count=current_parent_count + 1,
    )


async def match_waiting_children_for_new_parent(
    session: AsyncSession,
    *,
    parent_id: int,
    max_children: int = 3,
) -> list[MatchAssignment]:
    """Match approved younger students with 0 parents to a newly approved older student.

    Only fills the initial (slot 1) parent for waiting students who currently have no
    parents; additional parents (slots 2 and 3) are requested explicitly by the student.
    """
    parent = await session.get(Student, parent_id)
    if parent is None or parent.status != StudentStatus.APPROVED:
        return []

    used_child_slots = set(
        (
            await session.scalars(
                select(ParentChildLink.child_slot).where(
                    ParentChildLink.parent_id == parent.id
                )
            )
        ).all()
    )
    remaining_capacity = max_children - len(used_child_slots)
    if remaining_capacity <= 0:
        return []

    has_any_parent = exists(
        select(ParentChildLink.id).where(ParentChildLink.child_id == Student.id)
    )
    waiting_children = (
        await session.scalars(
            select(Student).where(
                Student.status == StudentStatus.APPROVED,
                Student.id != parent.id,
                Student.major_id == parent.major_id,
                Student.entry_year > parent.entry_year,
                ~has_any_parent,
            )
        )
    ).all()

    if not waiting_children:
        return []

    ranked_children = sorted(
        waiting_children,
        key=lambda child: (
            circular_distance(child.last_two_digits, parent.last_two_digits),
            child.id,
        ),
    )

    assignments: list[MatchAssignment] = []
    for child in ranked_children[:remaining_capacity]:
        child_slot = _next_free_slot(used_child_slots, max_children)
        used_child_slots.add(child_slot)
        dist = circular_distance(child.last_two_digits, parent.last_two_digits)
        assignment = await _create_link(
            session,
            parent=parent,
            child=child,
            parent_slot=1,
            child_slot=child_slot,
            distance=dist,
        )
        assignments.append(assignment)

    return assignments
