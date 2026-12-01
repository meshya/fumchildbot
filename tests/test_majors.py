import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.db.models import Gender
from fumchild.services.majors import (
    DuplicateMajorError,
    InvalidMajorNameError,
    MajorInUseError,
    create_major,
    delete_major,
    list_active_majors,
    list_majors_with_counts,
    rename_major,
    toggle_major_active,
)
from fumchild.services.registration import InvalidMajorError, submit_registration


async def test_major_crud_and_constraints(session: AsyncSession) -> None:
    cs = await create_major(session, name="  مهندسی   کامپیوتر ")
    ee = await create_major(session, name="مهندسی برق")
    assert cs.name == "مهندسی کامپیوتر"
    assert cs.is_active is True

    with pytest.raises(DuplicateMajorError):
        await create_major(session, name="مهندسی کامپیوتر")

    with pytest.raises(InvalidMajorNameError):
        await create_major(session, name=" ")

    renamed = await rename_major(session, major_id=ee.id, new_name="مهندسی برق و الکترونیک")
    assert renamed.name == "مهندسی برق و الکترونیک"

    with pytest.raises(DuplicateMajorError):
        await rename_major(session, major_id=ee.id, new_name="مهندسی کامپیوتر")

    # Unused major can be deleted
    await delete_major(session, major_id=ee.id)
    summaries = await list_majors_with_counts(session)
    assert [s.major.id for s in summaries] == [cs.id]

    # Once a student belongs to cs, delete is blocked; deactivate instead
    await submit_registration(
        session,
        telegram_id=501,
        telegram_username="stu501",
        raw_student_number="40212345",
        full_name="Student One",
        major_id=cs.id,
        gender=Gender.MALE,
        card_photo_file_id="card_501",
    )

    with pytest.raises(MajorInUseError):
        await delete_major(session, major_id=cs.id)

    toggled = await toggle_major_active(session, major_id=cs.id)
    assert toggled.is_active is False
    assert await list_active_majors(session) == []

    # New registration into inactive major is rejected
    with pytest.raises(InvalidMajorError):
        await submit_registration(
            session,
            telegram_id=502,
            telegram_username="stu502",
            raw_student_number="40312345",
            full_name="Student Two",
            major_id=cs.id,
            gender=Gender.FEMALE,
            card_photo_file_id="card_502",
        )
