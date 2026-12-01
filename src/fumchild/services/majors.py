from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.db.models import Major, Student


class MajorError(Exception):
    """Base error for academic major management."""


class InvalidMajorNameError(MajorError):
    """Raised when a major name is empty or outside length bounds."""


class DuplicateMajorError(MajorError):
    """Raised when a major with the same name already exists."""


class MajorNotFoundError(MajorError):
    """Raised when the target major ID does not exist."""


class MajorInUseError(MajorError):
    """Raised when attempting to hard-delete a major assigned to existing students."""


@dataclass(frozen=True, slots=True)
class MajorSummary:
    """Major ORM record paired with its current student count."""

    major: Major
    student_count: int


def normalize_major_name(raw: str) -> str:
    """Trim and collapse internal whitespace in a major name."""
    return " ".join(raw.strip().split())


def _validate_major_name(raw: str) -> str:
    cleaned = normalize_major_name(raw)
    if not (2 <= len(cleaned) <= 100):
        raise InvalidMajorNameError("Major name must be between 2 and 100 characters.")
    return cleaned


async def list_active_majors(session: AsyncSession) -> list[Major]:
    """Return active majors sorted alphabetically by name."""
    rows = (
        await session.scalars(
            select(Major)
            .where(Major.is_active.is_(True))
            .order_by(Major.name.asc(), Major.id.asc())
        )
    ).all()
    return list(rows)


async def list_majors_with_counts(session: AsyncSession) -> list[MajorSummary]:
    """Return all majors with their assigned student counts."""
    student_counts_sq = (
        select(
            Student.major_id.label("major_id"),
            func.count(Student.id).label("student_count"),
        )
        .group_by(Student.major_id)
        .subquery()
    )
    count_col = func.coalesce(student_counts_sq.c.student_count, 0)
    rows = (
        await session.execute(
            select(Major, count_col.label("student_count"))
            .outerjoin(student_counts_sq, Major.id == student_counts_sq.c.major_id)
            .order_by(Major.is_active.desc(), Major.name.asc(), Major.id.asc())
        )
    ).all()
    return [MajorSummary(major=major, student_count=count) for major, count in rows]


async def get_major_by_id(session: AsyncSession, major_id: int) -> Major | None:
    """Fetch a single major by ID."""
    return await session.get(Major, major_id)


async def get_major_summary(session: AsyncSession, major_id: int) -> MajorSummary | None:
    """Fetch a single major together with its assigned student count."""
    major = await session.get(Major, major_id)
    if major is None:
        return None
    student_count = (
        await session.scalar(select(func.count(Student.id)).where(Student.major_id == major.id))
    ) or 0
    return MajorSummary(major=major, student_count=student_count)


async def create_major(session: AsyncSession, *, name: str) -> Major:
    """Create a new active major after validating uniqueness."""
    cleaned = _validate_major_name(name)
    existing = await session.scalar(
        select(Major.id).where(func.lower(Major.name) == cleaned.lower())
    )
    if existing is not None:
        raise DuplicateMajorError(f"Major {cleaned!r} already exists.")

    major = Major(name=cleaned, is_active=True)
    session.add(major)
    await session.commit()
    await session.refresh(major)
    return major


async def rename_major(session: AsyncSession, *, major_id: int, new_name: str) -> Major:
    """Rename an existing major."""
    cleaned = _validate_major_name(new_name)
    major = await session.get(Major, major_id)
    if major is None:
        raise MajorNotFoundError(f"Major {major_id} not found.")

    conflict = await session.scalar(
        select(Major.id).where(
            func.lower(Major.name) == cleaned.lower(),
            Major.id != major_id,
        )
    )
    if conflict is not None:
        raise DuplicateMajorError(f"Major {cleaned!r} already exists.")

    major.name = cleaned
    await session.commit()
    await session.refresh(major)
    return major


async def toggle_major_active(session: AsyncSession, *, major_id: int) -> Major:
    """Flip the active flag on a major."""
    major = await session.get(Major, major_id)
    if major is None:
        raise MajorNotFoundError(f"Major {major_id} not found.")

    major.is_active = not major.is_active
    await session.commit()
    await session.refresh(major)
    return major


async def delete_major(session: AsyncSession, *, major_id: int) -> None:
    """Delete an unused major; refuse if students are already linked to it."""
    summary = await get_major_summary(session, major_id)
    if summary is None:
        raise MajorNotFoundError(f"Major {major_id} not found.")
    if summary.student_count > 0:
        raise MajorInUseError(
            f"Major {major_id} has {summary.student_count} students and cannot be deleted."
        )

    await session.delete(summary.major)
    await session.commit()
