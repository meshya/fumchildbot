from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.methods import (
    AnswerCallbackQuery,
    AnswerInlineQuery,
    EditMessageCaption,
    EditMessageReplyMarkup,
    EditMessageText,
    GetMyDescription,
    GetMyName,
    GetMyShortDescription,
    SendMessage,
    SendPhoto,
    SetMyCommands,
    SetMyDescription,
    SetMyName,
    SetMyShortDescription,
    TelegramMethod,
)
from aiogram.types import (
    BotDescription,
    BotName,
    BotShortDescription,
    CallbackQuery,
    Chat,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
    PhotoSize,
    Update,
    User,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from fumchild.bot.app import configure_bot_metadata, create_dispatcher
from fumchild.bot.callbacks import (
    AdminMajorCallback,
    AdminReviewCallback,
    ConfirmRegistrationCallback,
    GenderCallback,
    MajorSelectCallback,
)
from fumchild.bot.keyboards import BTN_REQUEST_PARENT
from fumchild.config import Settings
from fumchild.db.models import Gender, ParentChildLink, StudentStatus
from fumchild.services.majors import create_major, list_majors_with_counts
from fumchild.services.registration import get_student_by_telegram_id, submit_registration


class RecordingSession(BaseSession):
    """In-memory aiogram session that records outgoing Bot API calls without network."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []
        self._msg_id = 100
        self.bot_name = ""
        self.bot_short_description = ""
        self.bot_description = ""

    async def close(self) -> None:
        return None

    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod[Any],
        timeout: int | None = None,  # noqa: ASYNC109
    ) -> Any:
        self.calls.append(method)
        self._msg_id += 1
        if isinstance(method, GetMyName):
            return BotName(name=self.bot_name)
        if isinstance(method, GetMyShortDescription):
            return BotShortDescription(short_description=self.bot_short_description)
        if isinstance(method, GetMyDescription):
            return BotDescription(description=self.bot_description)
        if isinstance(method, SetMyName):
            self.bot_name = method.name or ""
            return True
        if isinstance(method, SetMyShortDescription):
            self.bot_short_description = method.short_description or ""
            return True
        if isinstance(method, SetMyDescription):
            self.bot_description = method.description or ""
            return True
        if isinstance(method, (SendMessage, SendPhoto)):
            return Message(
                message_id=self._msg_id,
                date=datetime.now(UTC),
                chat=Chat(id=method.chat_id, type="private"),
                text=getattr(method, "text", None),
                caption=getattr(method, "caption", None),
            )
        if isinstance(
            method,
            (
                AnswerCallbackQuery,
                AnswerInlineQuery,
                EditMessageCaption,
                EditMessageReplyMarkup,
                EditMessageText,
            ),
        ):
            return True
        return True

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,  # noqa: ASYNC109
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes, None]:
        if False:
            yield b""


def _user(user_id: int, first_name: str = "User", username: str | None = None) -> User:
    return User(id=user_id, is_bot=False, first_name=first_name, username=username)


def _private_chat(chat_id: int) -> Chat:
    return Chat(id=chat_id, type="private")


def _message_update(
    update_id: int,
    *,
    user: User,
    text: str | None = None,
    photo: list[PhotoSize] | None = None,
) -> Update:
    return Update(
        update_id=update_id,
        message=Message(
            message_id=update_id,
            date=datetime.now(UTC),
            chat=_private_chat(user.id),
            from_user=user,
            text=text,
            photo=photo,
        ),
    )


def _callback_update(
    update_id: int,
    *,
    user: User,
    data: str,
    is_photo_msg: bool = False,
) -> Update:
    msg_kwargs: dict[str, Any] = {
        "message_id": update_id + 1000,
        "date": datetime.now(UTC),
        "chat": _private_chat(user.id),
    }
    if is_photo_msg:
        msg_kwargs["photo"] = [
            PhotoSize(file_id="card_1", file_unique_id="u_card_1", width=800, height=600)
        ]
        msg_kwargs["caption"] = "preview"
    else:
        msg_kwargs["text"] = "prompt"

    return Update(
        update_id=update_id,
        callback_query=CallbackQuery(
            id=f"cb_{update_id}",
            from_user=user,
            chat_instance=str(user.id),
            message=Message(**msg_kwargs),
            data=data,
        ),
    )


async def test_admin_can_manage_majors_via_commands_and_callbacks(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_id = 90001
    non_admin_id = 50002
    settings = Settings(bot_token="123456:TESTTOKEN", admin_telegram_id=[admin_id])

    mock_session = RecordingSession()
    bot = Bot(
        token=settings.bot_token,
        session=mock_session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = create_dispatcher(settings=settings, session_factory=session_factory)
    admin_user = _user(admin_id, first_name="Admin")
    other_user = _user(non_admin_id, first_name="Student")

    # Non-admin cannot add major
    await dp.feed_update(bot, _message_update(1, user=other_user, text="/add_major Hacker"))
    async with session_factory() as check_session:
        assert await list_majors_with_counts(check_session) == []

    # Admin adds major via /add_major command
    await dp.feed_update(
        bot, _message_update(2, user=admin_user, text="/add_major مهندسی کامپیوتر")
    )
    # Admin adds major via interactive /majors -> add -> text input
    await dp.feed_update(
        bot,
        _callback_update(3, user=admin_user, data=AdminMajorCallback(action="add").pack()),
    )
    await dp.feed_update(bot, _message_update(4, user=admin_user, text="مهندسی برق"))

    async with session_factory() as check_session:
        summaries = await list_majors_with_counts(check_session)
        assert {s.major.name for s in summaries} == {"مهندسی کامپیوتر", "مهندسی برق"}
        ee_id = next(s.major.id for s in summaries if s.major.name == "مهندسی برق")

    # Admin renames and toggles major via callbacks
    await dp.feed_update(
        bot,
        _callback_update(
            5, user=admin_user, data=AdminMajorCallback(action="rename", major_id=ee_id).pack()
        ),
    )
    await dp.feed_update(bot, _message_update(6, user=admin_user, text="مهندسی برق قدرت"))
    await dp.feed_update(
        bot,
        _callback_update(
            7, user=admin_user, data=AdminMajorCallback(action="toggle", major_id=ee_id).pack()
        ),
    )

    async with session_factory() as check_session:
        summaries = await list_majors_with_counts(check_session)
        ee_summary = next(s for s in summaries if s.major.id == ee_id)
        assert ee_summary.major.name == "مهندسی برق قدرت"
        assert ee_summary.major.is_active is False


async def test_end_to_end_signup_same_major_approve_and_request_parent(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_id = 90001
    student_tg_id = 50001
    settings = Settings(bot_token="123456:TESTTOKEN", admin_telegram_id=str(admin_id))

    async with session_factory() as seed_session:
        cs = await create_major(seed_session, name="مهندسی کامپیوتر")
        ee = await create_major(seed_session, name="مهندسی برق")

        # Distance-0 senior in DIFFERENT major (EE) must never match CS student
        ee_senior = await submit_registration(
            seed_session,
            telegram_id=70000,
            telegram_username="ee_senior",
            raw_student_number="40112399",
            full_name="EE Senior",
            major_id=ee.id,
            gender=Gender.MALE,
            card_photo_file_id="p_ee",
        )
        p1 = await submit_registration(
            seed_session,
            telegram_id=70001,
            telegram_username="senior_zero",
            raw_student_number="40112300",
            full_name="Senior Zero",
            major_id=cs.id,
            gender=Gender.MALE,
            card_photo_file_id="p_zero",
        )
        p2 = await submit_registration(
            seed_session,
            telegram_id=70002,
            telegram_username="senior_five",
            raw_student_number="40112305",
            full_name="Senior Five",
            major_id=cs.id,
            gender=Gender.FEMALE,
            card_photo_file_id="p_five",
        )
        ee_senior.status = StudentStatus.APPROVED
        p1.status = StudentStatus.APPROVED
        p2.status = StudentStatus.APPROVED
        await seed_session.commit()
        cs_id = cs.id

    mock_session = RecordingSession()
    bot = Bot(
        token=settings.bot_token,
        session=mock_session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = create_dispatcher(settings=settings, session_factory=session_factory)
    stu_user = _user(student_tg_id, first_name="Sara", username="sara_fum")
    admin_user = _user(admin_id, first_name="Admin")

    # 1. /start -> student number -> name (HTML escaped) -> major -> gender -> photo -> submit
    await dp.feed_update(bot, _message_update(1, user=stu_user, text="/start"))
    await dp.feed_update(bot, _message_update(2, user=stu_user, text="۴۰۳۱۲۳۹۹"))
    await dp.feed_update(bot, _message_update(3, user=stu_user, text="سارا <تست>"))
    await dp.feed_update(
        bot,
        _callback_update(4, user=stu_user, data=MajorSelectCallback(major_id=cs_id).pack()),
    )
    await dp.feed_update(
        bot,
        _callback_update(
            5,
            user=stu_user,
            data=GenderCallback(value=Gender.FEMALE.value).pack(),
        ),
    )
    await dp.feed_update(
        bot,
        _message_update(
            6,
            user=stu_user,
            photo=[
                PhotoSize(file_id="sara_card", file_unique_id="u_sara", width=640, height=480)
            ],
        ),
    )
    await dp.feed_update(
        bot,
        _callback_update(
            7,
            user=stu_user,
            data=ConfirmRegistrationCallback(action="submit").pack(),
            is_photo_msg=True,
        ),
    )

    async with session_factory() as check_session:
        pending_student = await get_student_by_telegram_id(check_session, student_tg_id)
        assert pending_student is not None
        assert pending_student.status == StudentStatus.PENDING
        assert pending_student.major_id == cs_id
        assert pending_student.student_number == "40312399"
        student_db_id = pending_student.id

    admin_photos = [
        call
        for call in mock_session.calls
        if isinstance(call, SendPhoto) and call.chat_id == admin_id
    ]
    assert len(admin_photos) == 1
    assert "مهندسی کامپیوتر" in (admin_photos[0].caption or "")
    assert "سارا &lt;تست&gt;" in (admin_photos[0].caption or "")

    # 2. Non-admin cannot approve
    mock_session.calls.clear()
    await dp.feed_update(
        bot,
        _callback_update(
            8,
            user=stu_user,
            data=AdminReviewCallback(action="approve", student_id=student_db_id).pack(),
            is_photo_msg=True,
        ),
    )
    async with session_factory() as check_session:
        still_pending = await get_student_by_telegram_id(check_session, student_tg_id)
        assert still_pending is not None and still_pending.status == StudentStatus.PENDING

    # 3. Admin approves -> assigns Senior Zero (CS, dist 1), NOT EE Senior (EE, dist 0)
    mock_session.calls.clear()
    await dp.feed_update(
        bot,
        _callback_update(
            9,
            user=admin_user,
            data=AdminReviewCallback(action="approve", student_id=student_db_id).pack(),
            is_photo_msg=True,
        ),
    )

    async with session_factory() as check_session:
        approved = await get_student_by_telegram_id(
            check_session, student_tg_id, with_relations=True
        )
        assert approved is not None
        assert approved.status == StudentStatus.APPROVED
        assert len(approved.parent_links) == 1
        assert approved.parent_links[0].parent.telegram_id == 70001
        assert approved.parent_links[0].circular_distance == 1

    sent_msgs = [call for call in mock_session.calls if isinstance(call, SendMessage)]
    assert any(m.chat_id == student_tg_id and "Senior Zero" in m.text for m in sent_msgs)
    assert any(m.chat_id == 70001 and "سارا &lt;تست&gt;" in m.text for m in sent_msgs)
    assert any(isinstance(call, EditMessageCaption) for call in mock_session.calls)

    # 4. Student taps "request parent" -> gets Senior Five (CS), then 3rd request finds none
    mock_session.calls.clear()
    await dp.feed_update(bot, _message_update(10, user=stu_user, text=BTN_REQUEST_PARENT))
    await dp.feed_update(bot, _message_update(11, user=stu_user, text=BTN_REQUEST_PARENT))

    async with session_factory() as check_session:
        updated = await get_student_by_telegram_id(
            check_session, student_tg_id, with_relations=True
        )
        assert updated is not None
        assert [link.parent.telegram_id for link in updated.parent_links] == [70001, 70002]

    sent_after_req = [call for call in mock_session.calls if isinstance(call, SendMessage)]
    assert any(m.chat_id == student_tg_id and "Senior Five" in m.text for m in sent_after_req)
    assert any(m.chat_id == 70002 for m in sent_after_req)


async def test_configure_bot_metadata_syncs_profile_idempotently() -> None:
    admin_id = 90001
    settings = Settings(
        _env_file=None,
        bot_token="123456:TESTTOKEN",
        admin_telegram_id=[admin_id],
        bot_name="ربات تست",
        bot_short_description="توضیح کوتاه تست",
        bot_description="توضیح کامل تست",
    )
    mock_session = RecordingSession()
    bot = Bot(
        token=settings.bot_token,
        session=mock_session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # First startup sets name, short description, description, and commands
    await configure_bot_metadata(bot, settings)
    assert any(isinstance(c, SetMyName) and c.name == "ربات تست" for c in mock_session.calls)
    assert any(
        isinstance(c, SetMyShortDescription) and c.short_description == "توضیح کوتاه تست"
        for c in mock_session.calls
    )
    assert any(
        isinstance(c, SetMyDescription) and c.description == "توضیح کامل تست"
        for c in mock_session.calls
    )
    cmd_calls = [c for c in mock_session.calls if isinstance(c, SetMyCommands)]
    assert len(cmd_calls) == 2

    # Second startup sees matching metadata and skips SetMyName/Description calls
    mock_session.calls.clear()
    await configure_bot_metadata(bot, settings)
    assert not any(
        isinstance(c, (SetMyName, SetMyShortDescription, SetMyDescription))
        for c in mock_session.calls
    )
    assert len([c for c in mock_session.calls if isinstance(c, SetMyCommands)]) == 2


def _inline_query_update(update_id: int, *, user: User, query: str = "") -> Update:
    return Update(
        update_id=update_id,
        inline_query=InlineQuery(
            id=f"iq_{update_id}",
            from_user=user,
            query=query,
            offset="",
        ),
    )


async def test_inline_query_returns_single_family_result_and_handles_unapproved(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    settings = Settings(_env_file=None, bot_token="123456:TESTTOKEN", admin_telegram_id=[90001])

    async with session_factory() as seed_session:
        cs = await create_major(seed_session, name="مهندسی کامپیوتر")
        parent = await submit_registration(
            seed_session,
            telegram_id=81001,
            telegram_username="senior_ali",
            raw_student_number="40110001",
            full_name="Ali Parent",
            major_id=cs.id,
            gender=Gender.MALE,
            card_photo_file_id="p_ali",
        )
        me = await submit_registration(
            seed_session,
            telegram_id=82001,
            telegram_username="me_reza",
            raw_student_number="40210001",
            full_name="Reza Me",
            major_id=cs.id,
            gender=Gender.MALE,
            card_photo_file_id="p_reza",
        )
        sister = await submit_registration(
            seed_session,
            telegram_id=82002,
            telegram_username="sis_neda",
            raw_student_number="40210002",
            full_name="Neda Sister",
            major_id=cs.id,
            gender=Gender.FEMALE,
            card_photo_file_id="p_neda",
        )
        brother = await submit_registration(
            seed_session,
            telegram_id=82003,
            telegram_username="bro_sina",
            raw_student_number="40210003",
            full_name="Sina Brother",
            major_id=cs.id,
            gender=Gender.MALE,
            card_photo_file_id="p_sina",
        )
        child = await submit_registration(
            seed_session,
            telegram_id=83001,
            telegram_username="ch_mina",
            raw_student_number="40310001",
            full_name="Mina Child",
            major_id=cs.id,
            gender=Gender.FEMALE,
            card_photo_file_id="p_mina",
        )
        pending_user = await submit_registration(
            seed_session,
            telegram_id=84001,
            telegram_username="pending_u",
            raw_student_number="40410001",
            full_name="Pending User",
            major_id=cs.id,
            gender=Gender.MALE,
            card_photo_file_id="p_pend",
        )
        for st in (parent, me, sister, brother, child):
            st.status = StudentStatus.APPROVED
        pending_user.status = StudentStatus.PENDING
        await seed_session.flush()
        seed_session.add_all(
            [
                ParentChildLink(
                    parent_id=parent.id,
                    child_id=me.id,
                    parent_slot=1,
                    child_slot=1,
                    circular_distance=0,
                ),
                ParentChildLink(
                    parent_id=parent.id,
                    child_id=sister.id,
                    parent_slot=1,
                    child_slot=2,
                    circular_distance=1,
                ),
                ParentChildLink(
                    parent_id=parent.id,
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
        await seed_session.commit()

    mock_session = RecordingSession()
    bot = Bot(
        token=settings.bot_token,
        session=mock_session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = create_dispatcher(settings=settings, session_factory=session_factory)
    assert "inline_query" in dp.resolve_used_update_types()

    # 1. Unregistered user gets 0 results + register button
    await dp.feed_update(
        bot, _inline_query_update(1, user=_user(99999, first_name="Anon"), query="")
    )
    ans_unreg = [c for c in mock_session.calls if isinstance(c, AnswerInlineQuery)][-1]
    assert ans_unreg.results == []
    assert ans_unreg.is_personal is True
    assert ans_unreg.button is not None and ans_unreg.button.start_parameter == "start"

    # 2. Pending user gets 0 results + pending button
    mock_session.calls.clear()
    await dp.feed_update(
        bot, _inline_query_update(2, user=_user(84001, first_name="Pending"), query="family")
    )
    ans_pend = [c for c in mock_session.calls if isinstance(c, AnswerInlineQuery)][-1]
    assert ans_pend.results == []
    assert ans_pend.is_personal is True
    assert ans_pend.button is not None

    # 3. Approved user gets single InlineQueryResultArticle text message
    mock_session.calls.clear()
    await dp.feed_update(
        bot, _inline_query_update(3, user=_user(82001, first_name="Reza", username="me_reza"))
    )
    ans_ok = [c for c in mock_session.calls if isinstance(c, AnswerInlineQuery)][-1]
    assert ans_ok.is_personal is True
    assert ans_ok.cache_time == 0
    assert len(ans_ok.results) == 1

    article = ans_ok.results[0]
    assert isinstance(article, InlineQueryResultArticle)
    content = article.input_message_content
    assert isinstance(content, InputTextMessageContent)
    assert content.parse_mode == ParseMode.HTML
    assert "Ali Parent" in content.message_text
    assert "Neda Sister" in content.message_text
    assert "خواهر:" in content.message_text
    assert "Sina Brother" in content.message_text
    assert "برادر:" in content.message_text
    assert "Mina Child" in content.message_text
