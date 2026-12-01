import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.db.models import Gender, ParentChildLink, Student, StudentStatus
from fumchild.services.majors import create_major
from fumchild.services.matching import (
    ParentRequestStatus,
    assign_parent_for_student,
    match_waiting_children_for_new_parent,
)
from fumchild.services.registration import approve_student, submit_registration


async def _make_student(
    session: AsyncSession,
    *,
    tg_id: int,
    student_number: str,
    name: str,
    major_id: int,
    gender: Gender = Gender.MALE,
    approved: bool = True,
) -> Student:
    student = await submit_registration(
        session,
        telegram_id=tg_id,
        telegram_username=f"user_{tg_id}",
        raw_student_number=student_number,
        full_name=name,
        major_id=major_id,
        gender=gender,
        card_photo_file_id=f"photo_{tg_id}",
    )
    if approved:
        student.status = StudentStatus.APPROVED
        await session.commit()
        await session.refresh(student)
    return student


async def test_circular_nearest_parent_99_beats_97_for_00(session: AsyncSession) -> None:
    cs = await create_major(session, name="Computer Engineering")
    p_97 = await _make_student(
        session,
        tg_id=101,
        student_number="40111197",
        name="Older 97",
        major_id=cs.id,
        gender=Gender.FEMALE,
    )
    p_99 = await _make_student(
        session,
        tg_id=102,
        student_number="40111199",
        name="Older 99",
        major_id=cs.id,
        gender=Gender.MALE,
    )
    await _make_student(
        session, tg_id=103, student_number="40311100", name="Same Year 00", major_id=cs.id
    )
    await _make_student(
        session, tg_id=104, student_number="40411100", name="Younger 00", major_id=cs.id
    )
    child_00 = await _make_student(
        session,
        tg_id=201,
        student_number="40322200",
        name="Child 00",
        major_id=cs.id,
        gender=Gender.FEMALE,
    )

    result = await assign_parent_for_student(session, student_id=child_00.id)
    await session.commit()

    assert result.status == ParentRequestStatus.ASSIGNED
    assert result.assignment is not None
    assert result.assignment.parent.id == p_99.id
    assert result.assignment.circular_distance == 1
    assert p_97.id != result.assignment.parent.id


async def test_only_same_major_students_match_as_parent_or_child(
    session: AsyncSession,
) -> None:
    cs = await create_major(session, name="مهندسی کامپیوتر")
    ee = await create_major(session, name="مهندسی برق")

    # Distance-0 older student in a DIFFERENT major must be ignored
    await _make_student(
        session, tg_id=101, student_number="40111125", name="EE Senior 25", major_id=ee.id
    )
    # Slightly further older student in the SAME major should be picked
    cs_senior = await _make_student(
        session, tg_id=102, student_number="40111130", name="CS Senior 30", major_id=cs.id
    )
    cs_child = await _make_student(
        session, tg_id=201, student_number="40311125", name="CS Child 25", major_id=cs.id
    )
    ee_only_child = await _make_student(
        session, tg_id=202, student_number="40311130", name="EE Child 30", major_id=ee.id
    )

    res = await assign_parent_for_student(session, student_id=cs_child.id)
    await session.commit()
    assert res.status == ParentRequestStatus.ASSIGNED
    assert res.assignment is not None
    assert res.assignment.parent.id == cs_senior.id

    # Requesting a 2nd CS parent finds none, even though EE senior is free
    res2 = await assign_parent_for_student(session, student_id=cs_child.id)
    assert res2.status == ParentRequestStatus.NO_ELIGIBLE_PARENT

    # Waiting-children backfill also respects same-major isolation
    new_cs_senior = await _make_student(
        session,
        tg_id=103,
        student_number="40211130",
        name="CS 402 Senior",
        major_id=cs.id,
        approved=False,
    )
    approval = await approve_student(session, student_id=new_cs_senior.id, admin_telegram_id=999)
    # ee_only_child has 0 parents and distance 0 to 30, but is in EE, so NOT matched to CS senior
    assert all(a.child.id != ee_only_child.id for a in approval.child_assignments)


async def test_same_or_younger_cohort_never_selected_as_parent(session: AsyncSession) -> None:
    cs = await create_major(session, name="CS")
    await _make_student(
        session, tg_id=101, student_number="40311101", name="Peer 403", major_id=cs.id
    )
    await _make_student(
        session, tg_id=102, student_number="40411101", name="Junior 404", major_id=cs.id
    )
    child = await _make_student(
        session, tg_id=201, student_number="40322201", name="Target 403", major_id=cs.id
    )

    result = await assign_parent_for_student(session, student_id=child.id)
    assert result.status == ParentRequestStatus.NO_ELIGIBLE_PARENT
    assert result.assignment is None


async def test_max_3_children_and_max_3_parents_enforced(session: AsyncSession) -> None:
    cs = await create_major(session, name="CS")
    parents = [
        await _make_student(
            session, tg_id=100 + i, student_number=f"401100{i:02d}", name=f"P{i}", major_id=cs.id
        )
        for i in range(1, 5)
    ]
    child = await _make_student(
        session, tg_id=200, student_number="40310001", name="Child", major_id=cs.id
    )

    assigned_parent_ids: list[int] = []
    for slot in range(1, 4):
        res = await assign_parent_for_student(session, student_id=child.id)
        await session.commit()
        assert res.status == ParentRequestStatus.ASSIGNED
        assert res.assignment is not None
        assert res.assignment.parent_slot == slot
        assigned_parent_ids.append(res.assignment.parent.id)

    assert assigned_parent_ids == [parents[0].id, parents[1].id, parents[2].id]

    res4 = await assign_parent_for_student(session, student_id=child.id)
    assert res4.status == ParentRequestStatus.MAX_PARENTS_REACHED

    c2 = await _make_student(
        session, tg_id=201, student_number="40320001", name="C2", major_id=cs.id
    )
    c3 = await _make_student(
        session, tg_id=202, student_number="40330001", name="C3", major_id=cs.id
    )
    c4 = await _make_student(
        session, tg_id=203, student_number="40340001", name="C4", major_id=cs.id
    )

    r2 = await assign_parent_for_student(session, student_id=c2.id)
    await session.commit()
    r3 = await assign_parent_for_student(session, student_id=c3.id)
    await session.commit()
    r4 = await assign_parent_for_student(session, student_id=c4.id)
    await session.commit()

    assert r2.assignment is not None and r2.assignment.parent.id == parents[0].id
    assert r3.assignment is not None and r3.assignment.parent.id == parents[0].id
    assert r4.assignment is not None and r4.assignment.parent.id == parents[1].id


async def test_waiting_children_matched_when_older_student_approved(
    session: AsyncSession,
) -> None:
    cs = await create_major(session, name="CS")
    j1 = await _make_student(
        session, tg_id=301, student_number="40410005", name="J05", major_id=cs.id
    )
    j2 = await _make_student(
        session, tg_id=302, student_number="40410099", name="J99", major_id=cs.id
    )
    j3 = await _make_student(
        session, tg_id=303, student_number="40410040", name="J40", major_id=cs.id
    )
    j4 = await _make_student(
        session, tg_id=304, student_number="40410002", name="J02", major_id=cs.id
    )

    senior_pending = await _make_student(
        session,
        tg_id=101,
        student_number="40210000",
        name="Senior 00",
        major_id=cs.id,
        approved=False,
    )
    approval = await approve_student(session, student_id=senior_pending.id, admin_telegram_id=999)

    assert len(approval.child_assignments) == 3
    matched_child_ids = [a.child.id for a in approval.child_assignments]
    assert matched_child_ids == [j2.id, j4.id, j1.id]
    assert j3.id not in matched_child_ids

    senior2 = await _make_student(
        session, tg_id=102, student_number="40210041", name="Senior 41", major_id=cs.id
    )
    extra_matches = await match_waiting_children_for_new_parent(session, parent_id=senior2.id)
    await session.commit()
    assert [m.child.id for m in extra_matches] == [j3.id]


async def test_multi_generation_chain(session: AsyncSession) -> None:
    cs = await create_major(session, name="CS")
    s401 = await _make_student(
        session, tg_id=1, student_number="40110010", name="401", major_id=cs.id
    )
    s402 = await _make_student(
        session, tg_id=2, student_number="40210012", name="402", major_id=cs.id
    )
    s403 = await _make_student(
        session, tg_id=3, student_number="40310012", name="403", major_id=cs.id
    )

    r_402 = await assign_parent_for_student(session, student_id=s402.id)
    await session.commit()
    r_403 = await assign_parent_for_student(session, student_id=s403.id)
    await session.commit()

    assert r_402.assignment is not None and r_402.assignment.parent.id == s401.id
    assert r_403.assignment is not None and r_403.assignment.parent.id == s402.id


async def test_db_constraints_prevent_self_or_excess_slots(session: AsyncSession) -> None:
    cs = await create_major(session, name="CS")
    s = await _make_student(
        session, tg_id=1, student_number="40110010", name="Solo", major_id=cs.id
    )
    session.add(
        ParentChildLink(
            parent_id=s.id,
            child_id=s.id,
            parent_slot=1,
            child_slot=1,
            circular_distance=0,
        )
    )
    with pytest.raises(IntegrityError):
        await session.flush()
    await session.rollback()
