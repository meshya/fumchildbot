from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from fumchild.db.base import Base


class Gender(StrEnum):
    """Student gender options."""

    MALE = "male"
    FEMALE = "female"


class StudentStatus(StrEnum):
    """Admin verification lifecycle status."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


def _enum_values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]


class Major(Base):
    """Academic major configurable by bot admins."""

    __tablename__ = "majors"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    students: Mapped[list["Student"]] = relationship(back_populates="major")


class Student(Base):
    """Registered university student eligible to be a child and/or parent."""

    __tablename__ = "students"
    __table_args__ = (
        Index(
            "uq_active_student_number",
            "student_number",
            unique=True,
            sqlite_where=text("status != 'rejected'"),
            postgresql_where=text("status != 'rejected'"),
        ),
        CheckConstraint(
            "last_two_digits >= 0 AND last_two_digits <= 99",
            name="last_two_digits_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    telegram_username: Mapped[str | None] = mapped_column(String(64), nullable=True)

    student_number: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    entry_year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    last_two_digits: Mapped[int] = mapped_column(Integer, nullable=False)

    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    major_id: Mapped[int] = mapped_column(
        ForeignKey("majors.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    gender: Mapped[Gender] = mapped_column(
        SAEnum(
            Gender,
            name="gender_enum",
            values_callable=_enum_values,
            native_enum=False,
            create_constraint=False,
            length=16,
        ),
        nullable=False,
    )
    card_photo_file_id: Mapped[str] = mapped_column(String(255), nullable=False)

    status: Mapped[StudentStatus] = mapped_column(
        SAEnum(
            StudentStatus,
            name="student_status_enum",
            values_callable=_enum_values,
            native_enum=False,
            create_constraint=False,
            length=16,
        ),
        default=StudentStatus.PENDING,
        index=True,
        nullable=False,
    )
    reviewed_by_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    major: Mapped[Major] = relationship(back_populates="students", lazy="joined")
    parent_links: Mapped[list["ParentChildLink"]] = relationship(
        back_populates="child",
        foreign_keys="ParentChildLink.child_id",
        order_by="ParentChildLink.parent_slot",
        cascade="all, delete-orphan",
    )
    child_links: Mapped[list["ParentChildLink"]] = relationship(
        back_populates="parent",
        foreign_keys="ParentChildLink.parent_id",
        order_by="ParentChildLink.child_slot",
        cascade="all, delete-orphan",
    )


class ParentChildLink(Base):
    """Directed mentorship relation connecting an older parent to a younger child."""

    __tablename__ = "parent_child_links"
    __table_args__ = (
        UniqueConstraint("parent_id", "child_id", name="uq_parent_child_pair"),
        UniqueConstraint("child_id", "parent_slot", name="uq_child_parent_slot"),
        UniqueConstraint("parent_id", "child_slot", name="uq_parent_child_slot"),
        CheckConstraint("parent_id != child_id", name="no_self_parent"),
        CheckConstraint("parent_slot >= 1 AND parent_slot <= 3", name="parent_slot_range"),
        CheckConstraint("child_slot >= 1 AND child_slot <= 3", name="child_slot_range"),
        CheckConstraint(
            "circular_distance >= 0 AND circular_distance <= 50",
            name="circular_distance_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    child_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    parent_slot: Mapped[int] = mapped_column(Integer, nullable=False)
    child_slot: Mapped[int] = mapped_column(Integer, nullable=False)
    circular_distance: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    parent: Mapped[Student] = relationship(
        back_populates="child_links",
        foreign_keys=[parent_id],
    )
    child: Mapped[Student] = relationship(
        back_populates="parent_links",
        foreign_keys=[child_id],
    )
