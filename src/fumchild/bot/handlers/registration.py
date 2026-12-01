import contextlib

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from fumchild.bot.callbacks import (
    ConfirmRegistrationCallback,
    GenderCallback,
    MajorSelectCallback,
    StartRegistrationCallback,
)
from fumchild.bot.keyboards import (
    cancel_keyboard,
    confirm_registration_keyboard,
    gender_inline_keyboard,
    major_selection_inline_keyboard,
)
from fumchild.bot.states import RegistrationStates
from fumchild.bot.texts import (
    format_student_summary_block,
    send_admin_verification_cards,
)
from fumchild.config import Settings
from fumchild.db.models import Gender, StudentStatus
from fumchild.services.majors import get_major_by_id, list_active_majors
from fumchild.services.registration import (
    AlreadyRegisteredError,
    DuplicateStudentNumberError,
    InvalidMajorError,
    get_student_by_telegram_id,
    is_student_number_taken,
    submit_registration,
)
from fumchild.services.student_id import InvalidStudentNumberError, parse_student_number


async def handle_reapply_callback(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Restart registration flow for a user whose previous application was rejected."""
    await callback.answer()
    existing = await get_student_by_telegram_id(session, callback.from_user.id)
    if existing is not None and existing.status != StudentStatus.REJECTED:
        if isinstance(callback.message, Message):
            await callback.message.answer("حساب شما در حال حاضر فعال یا در انتظار بررسی است.")
        return

    active_majors = await list_active_majors(session)
    if not active_majors:
        if isinstance(callback.message, Message):
            await callback.message.answer(
                "⏳ در حال حاضر هیچ رشته فعالی در سیستم ثبت نشده است. لطفاً بعداً تلاش کنید."
            )
        return

    await state.clear()
    await state.set_state(RegistrationStates.student_number)
    if isinstance(callback.message, Message):
        await callback.message.answer(
            "🔄 <b>ثبت‌نام مجدد</b>\n\nلطفاً <b>شماره دانشجویی</b> خود را ارسال کنید:",
            reply_markup=cancel_keyboard(),
        )


async def process_student_number(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Validate student number format and availability, then ask for full name."""
    if message.from_user is None or message.text is None:
        return

    try:
        parsed = parse_student_number(
            message.text,
            min_length=settings.min_student_id_length,
            max_length=settings.max_student_id_length,
        )
    except InvalidStudentNumberError as exc:
        if exc.code == "not_digits":
            await message.answer(
                "❌ شماره دانشجویی فقط باید شامل ارقام باشد.\n"
                "لطفاً شماره دانشجویی معتبر وارد کنید:"
            )
        else:
            await message.answer(
                f"❌ طول شماره دانشجویی باید بین {settings.min_student_id_length} تا "
                f"{settings.max_student_id_length} رقم باشد.\n"
                "لطفاً دوباره شماره دانشجویی خود را وارد کنید:"
            )
        return

    if await is_student_number_taken(
        session,
        parsed.student_number,
        exclude_telegram_id=message.from_user.id,
    ):
        await message.answer(
            "⚠️ این شماره دانشجویی قبلاً در ربات ثبت شده است.\n"
            "اگر مطمئن هستید اشتباهی رخ داده، با ادمین تماس بگیرید یا شماره صحیح خود را وارد کنید:"
        )
        return

    await state.update_data(
        student_number=parsed.student_number,
        entry_year=parsed.entry_year,
        last_two_digits=parsed.last_two_digits,
    )
    await state.set_state(RegistrationStates.full_name)
    await message.answer(
        f"✅ شماره دانشجویی <code>{parsed.student_number}</code> ثبت شد "
        f"(ورودی: <b>{parsed.entry_year}</b>).\n\n"
        "حالا لطفاً <b>نام و نام خانوادگی</b> خود را ارسال کنید:",
        reply_markup=cancel_keyboard(),
    )


async def process_student_number_invalid_type(message: Message) -> None:
    """Prompt user to enter student number as plain text."""
    await message.answer("لطفاً شماره دانشجویی را به صورت متن ارسال کنید:")


async def process_full_name(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Validate and save student's full name, then prompt for major selection."""
    if message.text is None:
        return
    cleaned = " ".join(message.text.strip().split())
    if not (2 <= len(cleaned) <= 100):
        await message.answer(
            "❌ نام و نام خانوادگی باید بین ۲ تا ۱۰۰ کاراکتر باشد. لطفاً دوباره ارسال کنید:"
        )
        return

    active_majors = await list_active_majors(session)
    if not active_majors:
        await state.clear()
        await message.answer(
            "⏳ در حال حاضر هیچ رشته فعالی در سیستم وجود ندارد. لطفاً بعداً تلاش کنید.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    await state.update_data(full_name=cleaned)
    await state.set_state(RegistrationStates.major)
    await message.answer(
        "لطفاً <b>رشته تحصیلی</b> خود را از لیست زیر انتخاب کنید:",
        reply_markup=major_selection_inline_keyboard(active_majors),
    )


async def process_full_name_invalid_type(message: Message) -> None:
    """Prompt user to send full name as text."""
    await message.answer("لطفاً نام و نام خانوادگی را به صورت متن ارسال کنید:")


async def process_major(
    callback: CallbackQuery,
    callback_data: MajorSelectCallback,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Store selected major and prompt for gender."""
    major = await get_major_by_id(session, callback_data.major_id)
    if major is None or not major.is_active:
        active_majors = await list_active_majors(session)
        await callback.answer("این رشته در حال حاضر غیرفعال است.", show_alert=True)
        if isinstance(callback.message, Message):
            if active_majors:
                await callback.message.answer(
                    "لطفاً یکی از رشته‌های فعال زیر را انتخاب کنید:",
                    reply_markup=major_selection_inline_keyboard(active_majors),
                )
            else:
                await state.clear()
                await callback.message.answer(
                    "⏳ هیچ رشته فعالی در سیستم نیست.",
                    reply_markup=ReplyKeyboardRemove(),
                )
        return

    await state.update_data(major_id=major.id, major_name=major.name)
    await state.set_state(RegistrationStates.gender)
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(
            "لطفاً <b>جنسیت</b> خود را انتخاب کنید:",
            reply_markup=gender_inline_keyboard(),
        )


async def process_major_fallback(message: Message, session: AsyncSession) -> None:
    """Remind user to select major using the inline buttons."""
    active_majors = await list_active_majors(session)
    if not active_majors:
        await message.answer("⏳ در حال حاضر هیچ رشته فعالی در سیستم وجود ندارد.")
        return
    await message.answer(
        "لطفاً رشته تحصیلی خود را از دکمه‌های زیر انتخاب کنید:",
        reply_markup=major_selection_inline_keyboard(active_majors),
    )


async def process_gender(
    callback: CallbackQuery,
    callback_data: GenderCallback,
    state: FSMContext,
) -> None:
    """Store selected gender and prompt for student card photo."""
    try:
        gender = Gender(callback_data.value)
    except ValueError:
        await callback.answer("گزینه نامعتبر است.", show_alert=True)
        return

    await state.update_data(gender=gender.value)
    await state.set_state(RegistrationStates.card_photo)
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(
            "📸 لطفاً <b>تصویر کارت دانشجویی</b> خود را ارسال کنید.\n"
            "<i>(حتماً به صورت عکس / Photo ارسال شود تا برای ادمین قابل بررسی باشد)</i>",
            reply_markup=cancel_keyboard(),
        )


async def process_gender_fallback(message: Message) -> None:
    """Remind user to select gender using the inline buttons."""
    await message.answer(
        "لطفاً جنسیت خود را از دکمه‌های زیر انتخاب کنید:",
        reply_markup=gender_inline_keyboard(),
    )


async def process_card_photo(message: Message, state: FSMContext) -> None:
    """Save student card photo file_id and show confirmation preview."""
    if not message.photo:
        return
    file_id = message.photo[-1].file_id
    await state.update_data(card_photo_file_id=file_id)
    data = await state.get_data()

    summary = format_student_summary_block(
        full_name=data["full_name"],
        student_number=data["student_number"],
        entry_year=data["entry_year"],
        last_two_digits=data["last_two_digits"],
        major_name=data["major_name"],
        gender=Gender(data["gender"]),
    )
    await state.set_state(RegistrationStates.confirm)
    await message.answer_photo(
        photo=file_id,
        caption=(
            "📋 <b>پیش‌نمایش اطلاعات ثبت‌نام</b>\n\n"
            f"{summary}\n\n"
            "اگر اطلاعات صحیح است، دکمه «✅ تایید و ارسال برای ادمین» را بزنید:"
        ),
        reply_markup=confirm_registration_keyboard(),
    )


async def process_card_photo_as_document(message: Message) -> None:
    """Explain that student card must be sent as a Telegram photo, not a file."""
    await message.answer(
        "⚠️ لطفاً تصویر کارت دانشجویی را به صورت <b>عکس (Photo)</b> ارسال کنید، "
        "نه به صورت فایل (File/Document)."
    )


async def process_card_photo_invalid(message: Message) -> None:
    """Prompt user to send a valid student card photo."""
    await message.answer("❌ لطفاً تصویر کارت دانشجویی را به صورت عکس ارسال کنید:")


async def handle_confirm_restart(callback: CallbackQuery, state: FSMContext) -> None:
    """Restart registration from step 1."""
    await callback.answer()
    await state.clear()
    await state.set_state(RegistrationStates.student_number)
    if isinstance(callback.message, Message):
        await callback.message.answer(
            "🔄 لطفاً دوباره <b>شماره دانشجویی</b> خود را ارسال کنید:",
            reply_markup=cancel_keyboard(),
        )


async def handle_confirm_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    """Cancel registration from the confirmation step."""
    await callback.answer("لغو شد.")
    await state.clear()
    if isinstance(callback.message, Message):
        await callback.message.answer(
            "ثبت‌نام لغو شد. هر زمان خواستید با /start می‌توانید دوباره شروع کنید.",
            reply_markup=ReplyKeyboardRemove(),
        )


async def handle_confirm_submit(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    """Persist pending student registration and notify admins for identity review."""
    data = await state.get_data()
    required_keys = {"student_number", "full_name", "major_id", "gender", "card_photo_file_id"}
    if not required_keys.issubset(data):
        await callback.answer("اطلاعات ثبت‌نام ناقص است. لطفاً دوباره شروع کنید.", show_alert=True)
        await state.clear()
        return

    try:
        student = await submit_registration(
            session,
            telegram_id=callback.from_user.id,
            telegram_username=callback.from_user.username,
            raw_student_number=data["student_number"],
            full_name=data["full_name"],
            major_id=data["major_id"],
            gender=Gender(data["gender"]),
            card_photo_file_id=data["card_photo_file_id"],
            min_student_id_length=settings.min_student_id_length,
            max_student_id_length=settings.max_student_id_length,
        )
    except InvalidMajorError:
        await callback.answer("رشته انتخاب‌شده دیگر فعال نیست.", show_alert=True)
        active_majors = await list_active_majors(session)
        if active_majors and isinstance(callback.message, Message):
            await state.set_state(RegistrationStates.major)
            await callback.message.answer(
                "لطفاً یک رشته فعال از لیست زیر انتخاب کنید:",
                reply_markup=major_selection_inline_keyboard(active_majors),
            )
        else:
            await state.clear()
        return
    except DuplicateStudentNumberError:
        await callback.answer("این شماره دانشجویی قبلاً ثبت شده است.", show_alert=True)
        await state.set_state(RegistrationStates.student_number)
        if isinstance(callback.message, Message):
            await callback.message.answer(
                "⚠️ این شماره دانشجویی هم‌اکنون توسط کاربر دیگری ثبت شده است.\n"
                "لطفاً شماره دانشجویی صحیح خود را ارسال کنید:",
                reply_markup=cancel_keyboard(),
            )
        return
    except AlreadyRegisteredError:
        await callback.answer("شما قبلاً ثبت‌نام کرده‌اید.", show_alert=True)
        await state.clear()
        return

    await state.clear()
    await callback.answer("ثبت شد!")

    if isinstance(callback.message, Message):
        with contextlib.suppress(TelegramAPIError):
            await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(
            "✅ <b>درخواست ثبت‌نام شما با موفقیت ثبت شد!</b>\n\n"
            "مدارک شما برای ادمین ارسال گردید. پس از تایید هویت، نتیجه به شما اطلاع داده شده "
            "و اولین والد هم‌رشته برایتان انتخاب می‌شود.",
            reply_markup=ReplyKeyboardRemove(),
        )

    if callback.bot is not None:
        await send_admin_verification_cards(callback.bot, settings, student)


async def process_confirm_fallback(message: Message) -> None:
    """Remind user to use confirmation buttons."""
    await message.answer(
        "لطفاً یکی از دکمه‌های زیر پیش‌نمایش (تایید، ویرایش یا انصراف) را انتخاب کنید."
    )


def build_registration_router() -> Router:
    """Create fresh router for the multi-step registration FSM."""
    router = Router(name="registration")
    router.callback_query.register(
        handle_reapply_callback,
        StartRegistrationCallback.filter(F.action == "begin"),
    )
    router.message.register(process_student_number, RegistrationStates.student_number, F.text)
    router.message.register(
        process_student_number_invalid_type, RegistrationStates.student_number
    )
    router.message.register(process_full_name, RegistrationStates.full_name, F.text)
    router.message.register(process_full_name_invalid_type, RegistrationStates.full_name)
    router.callback_query.register(
        process_major, RegistrationStates.major, MajorSelectCallback.filter()
    )
    router.message.register(process_major_fallback, RegistrationStates.major)
    router.callback_query.register(
        process_gender, RegistrationStates.gender, GenderCallback.filter()
    )
    router.message.register(process_gender_fallback, RegistrationStates.gender)
    router.message.register(process_card_photo, RegistrationStates.card_photo, F.photo)
    router.message.register(
        process_card_photo_as_document, RegistrationStates.card_photo, F.document
    )
    router.message.register(process_card_photo_invalid, RegistrationStates.card_photo)
    router.callback_query.register(
        handle_confirm_restart,
        RegistrationStates.confirm,
        ConfirmRegistrationCallback.filter(F.action == "restart"),
    )
    router.callback_query.register(
        handle_confirm_cancel,
        RegistrationStates.confirm,
        ConfirmRegistrationCallback.filter(F.action == "cancel"),
    )
    router.callback_query.register(
        handle_confirm_submit,
        RegistrationStates.confirm,
        ConfirmRegistrationCallback.filter(F.action == "submit"),
    )
    router.message.register(process_confirm_fallback, RegistrationStates.confirm)
    return router
