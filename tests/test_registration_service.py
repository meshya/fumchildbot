import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.config import Settings
from fumchild.db.models import Gender, ParentChildLink, StudentStatus
from fumchild.services.majors import create_major, toggle_major_active
from fumchild.services.matching import ParentRequestStatus
from fumchild.services.registration import (
    AlreadyRegisteredError,
    DuplicateStudentNumberError,
    ReviewOutcome,
    approve_student,
    get_admin_stats,
    get_pending_students,
    get_student_family,
    reject_student,
    request_additional_parent,
    submit_registration,
)


def test_settings_parses_admin_telegram_id_and_admin_ids(monkeypatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "tok")
    monkeypatch.setenv("ADMIN_TELEGRAM_ID", "777888")
    monkeypatch.delenv("ADMIN_IDS", raising=False)
    s_single = Settings(_env_file=None)
    assert s_single.admin_ids == [777888]

    monkeypatch.setenv("ADMIN_TELEGRAM_ID", "777, 888")
    monkeypatch.setenv("ADMIN_IDS", "888, 999")
    s_merged = Settings(_env_file=None)
    assert s_merged.admin_ids == [777, 888, 999]

    monkeypatch.delenv("ADMIN_TELEGRAM_ID", raising=False)
    monkeypatch.delenv("ADMIN_IDS", raising=False)
    s_json = Settings(_env_file=None, bot_token="tok", admin_ids="[10, 20]")
    assert s_json.admin_ids == [10, 20]

    s_empty = Settings(_env_file=None, bot_token="tok", admin_ids="")
    assert s_empty.admin_ids == []


async def test_registration_rejection_and_reapply_lifecycle(session: AsyncSession) -> None:
    cs = await create_major(session, name="CS")
    ee = await create_major(session, name="EE")

    s1 = await submit_registration(
        session,
        telegram_id=1001,
        telegram_username="alice",
        raw_student_number="۴۰۲۱۲۳۴۵",
        full_name="  Alice   Ahmadi ",
        major_id=cs.id,
        gender=Gender.FEMALE,
        card_photo_file_id="card_1",
    )
    assert s1.status == StudentStatus.PENDING
    assert s1.student_number == "40212345"
    assert s1.full_name == "Alice Ahmadi"
    assert s1.major.name == "CS"

    with pytest.raises(DuplicateStudentNumberError):
        await submit_registration(
            session,
            telegram_id=1002,
            telegram_username="bob",
            raw_student_number="40212345",
            full_name="Bob",
            major_id=ee.id,
            gender=Gender.MALE,
            card_photo_file_id="card_2",
        )

    with pytest.raises(AlreadyRegisteredError):
        await submit_registration(
            session,
            telegram_id=1001,
            telegram_username="alice",
            raw_student_number="40299999",
            full_name="Alice",
            major_id=cs.id,
            gender=Gender.FEMALE,
            card_photo_file_id="card_1b",
        )

    req_pending = await request_additional_parent(session, telegram_id=1001)
    assert req_pending.status == ParentRequestStatus.NOT_APPROVED

    rej = await reject_student(session, student_id=s1.id, admin_telegram_id=900, reason="Blurry")
    assert rej.outcome == ReviewOutcome.REJECTED
    assert rej.student is not None and rej.student.status == StudentStatus.REJECTED

    rej_again = await approve_student(session, student_id=s1.id, admin_telegram_id=901)
    assert rej_again.outcome == ReviewOutcome.ALREADY_REVIEWED

    other = await submit_registration(
        session,
        telegram_id=1002,
        telegram_username="bob",
        raw_student_number="40212345",
        full_name="Real Owner",
        major_id=cs.id,
        gender=Gender.MALE,
        card_photo_file_id="card_2",
    )
    assert other.status == StudentStatus.PENDING

    reapplied = await submit_registration(
        session,
        telegram_id=1001,
        telegram_username="alice",
        raw_student_number="40312346",
        full_name="Alice Ahmadi",
        major_id=ee.id,
        gender=Gender.FEMALE,
        card_photo_file_id="card_1_clear",
    )
    assert reapplied.id == s1.id
    assert reapplied.major_id == ee.id
    assert reapplied.status == StudentStatus.PENDING
    assert reapplied.rejection_reason is None


async def test_pending_queue_and_admin_stats(session: AsyncSession) -> None:
    cs = await create_major(session, name="CS")
    ee = await create_major(session, name="EE")
    await toggle_major_active(session, major_id=ee.id)

    senior = await submit_registration(
        session,
        telegram_id=10,
        telegram_username=None,
        raw_student_number="40112350",
        full_name="Senior",
        major_id=cs.id,
        gender=Gender.MALE,
        card_photo_file_id="p1",
    )
    junior = await submit_registration(
        session,
        telegram_id=20,
        telegram_username=None,
        raw_student_number="40312351",
        full_name="Junior",
        major_id=cs.id,
        gender=Gender.FEMALE,
        card_photo_file_id="p2",
    )

    items, total = await get_pending_students(session, offset=0, limit=1)
    assert total == 2
    assert items[0].id == senior.id

    await approve_student(session, student_id=senior.id, admin_telegram_id=999)
    await approve_student(session, student_id=junior.id, admin_telegram_id=999)

    stats = await get_admin_stats(session)
    assert stats.total_students == 2
    assert stats.pending_students == 0
    assert stats.approved_students == 2
    assert stats.rejected_students == 0
    assert stats.approved_without_parents == 1
    assert stats.total_links == 1
    assert stats.total_majors == 2
    assert stats.active_majors == 1


async def test_get_student_family_deduplicates_siblings(session: AsyncSession) -> None:
    cs = await create_major(session, name="CS")
    p1 = await submit_registration(
        session,
        telegram_id=101,
        telegram_username="p1",
        raw_student_number="40110001",
        full_name="Parent One",
        major_id=cs.id,
        gender=Gender.MALE,
        card_photo_file_id="p1",
    )
    p2 = await submit_registration(
        session,
        telegram_id=102,
        telegram_username="p2",
        raw_student_number="40110002",
        full_name="Parent Two",
        major_id=cs.id,
        gender=Gender.FEMALE,
        card_photo_file_id="p2",
    )
    me = await submit_registration(
        session,
        telegram_id=201,
        telegram_username="me",
        raw_student_number="40210001",
        full_name="Me Student",
        major_id=cs.id,
        gender=Gender.MALE,
        card_photo_file_id="me",
    )
    sister = await submit_registration(
        session,
        telegram_id=202,
        telegram_username="sis",
        raw_student_number="40210002",
        full_name="Sister Student",
        major_id=cs.id,
        gender=Gender.FEMALE,
        card_photo_file_id="sis",
    )
    brother = await submit_registration(
        session,
        telegram_id=203,
        telegram_username="bro",
        raw_student_number="40210003",
        full_name="Brother Student",
        major_id=cs.id,
        gender=Gender.MALE,
        card_photo_file_id="bro",
    )
    child = await submit_registration(
        session,
        telegram_id=301,
        telegram_username="ch1",
        raw_student_number="40310001",
        full_name="Child One",
        major_id=cs.id,
        gender=Gender.FEMALE,
        card_photo_file_id="ch1",
    )
    for st in (p1, p2, me, sister, brother, child):
        st.status = StudentStatus.APPROVED
    await session.flush()

    session.add_all(
        [
            ParentChildLink(
                parent_id=p1.id, child_id=me.id, parent_slot=1, child_slot=1, circular_distance=0
            ),
            ParentChildLink(
                parent_id=p2.id, child_id=me.id, parent_slot=2, child_slot=1, circular_distance=1
            ),
            ParentChildLink(
                parent_id=p1.id,
                child_id=sister.id,
                parent_slot=1,
                child_slot=2,
                circular_distance=1,
            ),
            ParentChildLink(
                parent_id=p2.id,
                child_id=sister.id,
                parent_slot=2,
                child_slot=2,
                circular_distance=0,
            ),
            ParentChildLink(
                parent_id=p1.id,
                child_id=brother.id,
                parent_slot=1,
                child_slot=3,
                circular_distance=2,
            ),
            ParentChildLink(
                parent_id=me.id,
                child_id=child.id,
                parent_slot=1,
                child_slot=1,
                circular_distance=0,
            ),
        ]
    )
    await session.commit()

    family = await get_student_family(session, me.telegram_id)
    assert family is not None
    assert [p.id for p in family.parents] == [p1.id, p2.id]
    assert [s.id for s in family.siblings] == [sister.id, brother.id]
    assert [c.id for c in family.children] == [child.id]
