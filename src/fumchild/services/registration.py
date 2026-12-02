import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from fumchild.db.models import Gender, Major, ParentChildLink, Student, StudentStatus
from fumchild.services.matching import (
    MatchAssignment,
    ParentRequestResult,
    ParentRequestStatus,
    assign_parent_for_student,
    match_waiting_children_for_new_parent,
)
from fumchild.services.student_id import parse_student_number


class RegistrationError(Exception):
    """Base error for registration submission issues."""


class AlreadyRegisteredError(RegistrationError):
    """Raised when the Telegram account already has a pending or approved profile."""

    def __init__(self, status: StudentStatus) -> None:
        self.status = status
        super().__init__(f"User already registered with status {status.value}")


class DuplicateStudentNumberError(RegistrationError):
    """Raised when the student number is already claimed by another active student."""


class InvalidMajorError(RegistrationError):
    """Raised when the chosen major does not exist or is inactive."""


class ReviewOutcome(StrEnum):
    """Outcome of an admin review decision."""

    APPROVED = "approved"
    REJECTED = "rejected"
    NOT_FOUND = "not_found"
    ALREADY_REVIEWED = "already_reviewed"


@dataclass(frozen=True, slots=True)
class ApprovalResult:
    """Outcome of approving a student registration."""

    outcome: ReviewOutcome
    student: Student | None = None
    parent_assignment: MatchAssignment | None = None
    parent_request_status: ParentRequestStatus | None = None
    child_assignments: list[MatchAssignment] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class RejectionResult:
    """Outcome of rejecting a student registration."""

    outcome: ReviewOutcome
    student: Student | None = None


@dataclass(frozen=True, slots=True)
class AdminStats:
    """Aggregate summary counters for the admin panel."""

    total_students: int
    pending_students: int
    approved_students: int
    rejected_students: int
    approved_without_parents: int
    total_links: int
    total_majors: int
    active_majors: int


@dataclass(frozen=True, slots=True)
class StudentFamily:
    """Student together with their assigned parents, siblings, and children."""

    student: Student
    parents: list[Student]
    siblings: list[Student]
    children: list[Student]


_MUTATION_LOCK = asyncio.Lock()


def _student_relations_options():
    return (
        selectinload(Student.major),
        selectinload(Student.parent_links)
        .selectinload(ParentChildLink.parent)
        .selectinload(Student.major),
        selectinload(Student.child_links)
        .selectinload(ParentChildLink.child)
        .selectinload(Student.major),
    )


async def get_student_by_telegram_id(
    session: AsyncSession,
    telegram_id: int,
    *,
    with_relations: bool = False,
) -> Student | None:
    """Fetch a student by Telegram user ID."""
    stmt = select(Student).where(Student.telegram_id == telegram_id)
    if with_relations:
        stmt = stmt.options(*_student_relations_options())
    return await session.scalar(stmt)


async def get_student_family(
    session: AsyncSession,
    telegram_id: int,
) -> StudentFamily | None:
    """Fetch a student along with their parents, children, and deduplicated siblings."""
    student = await get_student_by_telegram_id(session, telegram_id, with_relations=True)
    if student is None:
        return None

    parents = [link.parent for link in student.parent_links]
    children = [link.child for link in student.child_links]

    parent_ids = [link.parent_id for link in student.parent_links]
    siblings: list[Student] = []
    if parent_ids and student.status == StudentStatus.APPROVED:
        sibling_links = (
            await session.scalars(
                select(ParentChildLink)
                .options(selectinload(ParentChildLink.child).selectinload(Student.major))
                .join(Student, ParentChildLink.child_id == Student.id)
                .where(
                    ParentChildLink.parent_id.in_(parent_ids),
                    ParentChildLink.child_id != student.id,
                    Student.status == StudentStatus.APPROVED,
                )
                .order_by(ParentChildLink.parent_id.asc(), ParentChildLink.child_slot.asc())
            )
        ).all()
        seen_ids: set[int] = set()
        for link in sibling_links:
            if link.child_id not in seen_ids:
                seen_ids.add(link.child_id)
                siblings.append(link.child)

    return StudentFamily(
        student=student,
        parents=parents,
        siblings=siblings,
        children=children,
    )


async def get_student_by_student_number(
    session: AsyncSession,
    student_number: str,
    *,
    with_relations: bool = True,
) -> Student | None:
    """Fetch an active (non-rejected) or latest student matching ``student_number``."""
    stmt = (
        select(Student)
        .where(Student.student_number == student_number)
        .order_by(Student.id.desc())
    )
    if with_relations:
        stmt = stmt.options(*_student_relations_options())
    return await session.scalar(stmt)


async def is_student_number_taken(
    session: AsyncSession,
    student_number: str,
    *,
    exclude_telegram_id: int | None = None,
) -> bool:
    """Check if ``student_number`` belongs to any pending or approved student."""
    stmt = select(Student.id).where(
        Student.student_number == student_number,
        Student.status != StudentStatus.REJECTED,
    )
    if exclude_telegram_id is not None:
        stmt = stmt.where(Student.telegram_id != exclude_telegram_id)
    return (await session.scalar(stmt)) is not None


async def sync_telegram_username(
    session: AsyncSession,
    *,
    telegram_id: int,
    username: str | None,
) -> None:
    """Keep stored Telegram username up to date when the user interacts with the bot."""
    student = await session.scalar(select(Student).where(Student.telegram_id == telegram_id))
    if student is not None and student.telegram_username != username:
        student.telegram_username = username
        await session.commit()


async def submit_registration(
    session: AsyncSession,
    *,
    telegram_id: int,
    telegram_username: str | None,
    raw_student_number: str,
    full_name: str,
    major_id: int,
    gender: Gender,
    card_photo_file_id: str,
    min_student_id_length: int = 6,
    max_student_id_length: int = 15,
) -> Student:
    """Create or re-submit a student registration for admin verification."""
    parsed = parse_student_number(
        raw_student_number,
        min_length=min_student_id_length,
        max_length=max_student_id_length,
    )
    cleaned_name = " ".join(full_name.strip().split())

    async with _MUTATION_LOCK:
        major = await session.get(Major, major_id)
        if major is None or not major.is_active:
            raise InvalidMajorError(f"Major {major_id} is not active or does not exist.")

        if await is_student_number_taken(
            session,
            parsed.student_number,
            exclude_telegram_id=telegram_id,
        ):
            raise DuplicateStudentNumberError(
                f"Student number {parsed.student_number} is already registered."
            )

        existing = await get_student_by_telegram_id(session, telegram_id)
        if existing is not None:
            if existing.status != StudentStatus.REJECTED:
                raise AlreadyRegisteredError(existing.status)

            existing.telegram_username = telegram_username
            existing.student_number = parsed.student_number
            existing.entry_year = parsed.entry_year
            existing.last_two_digits = parsed.last_two_digits
            existing.full_name = cleaned_name
            existing.major_id = major.id
            existing.gender = gender
            existing.card_photo_file_id = card_photo_file_id
            existing.status = StudentStatus.PENDING
            existing.reviewed_by_telegram_id = None
            existing.reviewed_at = None
            existing.rejection_reason = None
            await session.commit()
            await session.refresh(existing)
            return existing

        student = Student(
            telegram_id=telegram_id,
            telegram_username=telegram_username,
            student_number=parsed.student_number,
            entry_year=parsed.entry_year,
            last_two_digits=parsed.last_two_digits,
            full_name=cleaned_name,
            major_id=major.id,
            gender=gender,
            card_photo_file_id=card_photo_file_id,
            status=StudentStatus.PENDING,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        return student


async def approve_student(
    session: AsyncSession,
    *,
    student_id: int,
    admin_telegram_id: int,
    max_parents: int = 3,
    max_children: int = 3,
) -> ApprovalResult:
    """Approve a pending student, assign their first parent, and match waiting children."""
    async with _MUTATION_LOCK:
        student = await session.get(Student, student_id)
        if student is None:
            return ApprovalResult(outcome=ReviewOutcome.NOT_FOUND)
        if student.status != StudentStatus.PENDING:
            return ApprovalResult(
                outcome=ReviewOutcome.ALREADY_REVIEWED,
                student=student,
            )

        student.status = StudentStatus.APPROVED
        student.reviewed_by_telegram_id = admin_telegram_id
        student.reviewed_at = datetime.now(UTC)
        student.rejection_reason = None
        await session.flush()

        parent_res = await assign_parent_for_student(
            session,
            student_id=student.id,
            max_parents=max_parents,
            max_children=max_children,
        )
        child_assignments = await match_waiting_children_for_new_parent(
            session,
            parent_id=student.id,
            max_children=max_children,
        )
        await session.commit()

        return ApprovalResult(
            outcome=ReviewOutcome.APPROVED,
            student=student,
            parent_assignment=parent_res.assignment,
            parent_request_status=parent_res.status,
            child_assignments=child_assignments,
        )


async def reject_student(
    session: AsyncSession,
    *,
    student_id: int,
    admin_telegram_id: int,
    reason: str | None = None,
) -> RejectionResult:
    """Reject a pending student registration so they can re-submit corrected details."""
    async with _MUTATION_LOCK:
        student = await session.get(Student, student_id)
        if student is None:
            return RejectionResult(outcome=ReviewOutcome.NOT_FOUND)
        if student.status != StudentStatus.PENDING:
            return RejectionResult(
                outcome=ReviewOutcome.ALREADY_REVIEWED,
                student=student,
            )

        student.status = StudentStatus.REJECTED
        student.reviewed_by_telegram_id = admin_telegram_id
        student.reviewed_at = datetime.now(UTC)
        student.rejection_reason = reason
        await session.commit()
        return RejectionResult(
            outcome=ReviewOutcome.REJECTED,
            student=student,
        )


async def request_additional_parent(
    session: AsyncSession,
    *,
    telegram_id: int,
    max_parents: int = 3,
    max_children: int = 3,
) -> ParentRequestResult:
    """Attempt to assign one additional parent to an approved student."""
    async with _MUTATION_LOCK:
        student = await get_student_by_telegram_id(session, telegram_id)
        if student is None:
            return ParentRequestResult(status=ParentRequestStatus.STUDENT_NOT_FOUND)

        result = await assign_parent_for_student(
            session,
            student_id=student.id,
            max_parents=max_parents,
            max_children=max_children,
        )
        if result.status == ParentRequestStatus.ASSIGNED:
            await session.commit()
        return result


async def get_pending_students(
    session: AsyncSession,
    *,
    offset: int = 0,
    limit: int = 1,
) -> tuple[list[Student], int]:
    """Return pending registrations ordered oldest-first along with total pending count."""
    total = (
        await session.scalar(
            select(func.count(Student.id)).where(Student.status == StudentStatus.PENDING)
        )
    ) or 0
    items = (
        await session.scalars(
            select(Student)
            .where(Student.status == StudentStatus.PENDING)
            .order_by(Student.created_at.asc(), Student.id.asc())
            .offset(offset)
            .limit(limit)
        )
    ).all()
    return list(items), total


async def get_admin_stats(session: AsyncSession) -> AdminStats:
    """Compute overall bot statistics for admins."""
    total_students = (await session.scalar(select(func.count(Student.id)))) or 0
    pending_students = (
        await session.scalar(
            select(func.count(Student.id)).where(Student.status == StudentStatus.PENDING)
        )
    ) or 0
    approved_students = (
        await session.scalar(
            select(func.count(Student.id)).where(Student.status == StudentStatus.APPROVED)
        )
    ) or 0
    rejected_students = (
        await session.scalar(
            select(func.count(Student.id)).where(Student.status == StudentStatus.REJECTED)
        )
    ) or 0
    has_parent = exists(
        select(ParentChildLink.id).where(ParentChildLink.child_id == Student.id)
    )
    approved_without_parents = (
        await session.scalar(
            select(func.count(Student.id)).where(
                Student.status == StudentStatus.APPROVED,
                ~has_parent,
            )
        )
    ) or 0
    total_links = (await session.scalar(select(func.count(ParentChildLink.id)))) or 0
    total_majors = (await session.scalar(select(func.count(Major.id)))) or 0
    active_majors = (
        await session.scalar(select(func.count(Major.id)).where(Major.is_active.is_(True)))
    ) or 0

    return AdminStats(
        total_students=total_students,
        pending_students=pending_students,
        approved_students=approved_students,
        rejected_students=rejected_students,
        approved_without_parents=approved_without_parents,
        total_links=total_links,
        total_majors=total_majors,
        active_majors=active_majors,
    )
