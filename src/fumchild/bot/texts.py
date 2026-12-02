"""Centralized Persian UI texts, button labels, bot profile metadata, and formatters.

Edit this single file to customize any button text, prompt, error message, command
description, or message template across the entire bot.
"""

from aiogram import html

from fumchild.db.models import Gender, ParentChildLink, Student, StudentStatus
from fumchild.services.majors import MajorSummary
from fumchild.services.matching import MatchAssignment
from fumchild.services.registration import AdminStats, StudentFamily

# ============================================================================
# 1. Bot Profile Metadata (synced on startup unless overridden in .env)
# ============================================================================

DEFAULT_BOT_NAME = "فرزند یابی فردوسی"
DEFAULT_BOT_SHORT_DESCRIPTION = (
    "والدیابی فردوسی، به سرپرستی گرفتن ورودی های جدید "
    "بر اساس دو رقم آخر شماره دانشجویی"
)
DEFAULT_BOT_DESCRIPTION = (
    "ربات والد و فرزند یابی دانشجویی 🎓\n\n"
    "• ثبت‌نام و تایید هویت با کارت دانشجویی\n"
    "• اتصال خودکار به نزدیک‌ترین دانشجوی سال بالایی هم‌رشته "
    "• امکان داشتن تا ۳ والد و سرپرستی تا ۳ فرزند"
)

# ============================================================================
# 2. Bot Command Menu Descriptions
# ============================================================================

USER_COMMAND_SPECS: tuple[tuple[str, str], ...] = (
    ("start", "شروع / منوی اصلی"),
    ("parents", "مشاهده والدهای من"),
    ("children", "مشاهده فرزندان من"),
    ("request_parent", "درخواست والد جدید"),
    ("profile", "پروفایل من"),
    ("help", "راهنما"),
    ("cancel", "لغو عملیات فعلی"),
)

ADMIN_COMMAND_SPECS: tuple[tuple[str, str], ...] = (
    ("admin", "پنل مدیریت"),
    ("majors", "مدیریت رشته‌های تحصیلی"),
    ("add_major", "افزودن رشته جدید"),
)

# ============================================================================
# 3. Reply & Inline Button Labels / Patterns
# ============================================================================

BTN_MY_PARENTS = "👨‍👧 والدهای من"
BTN_MY_CHILDREN = "👶 فرزندان من"
BTN_REQUEST_PARENT = "😭 یکی من رو به سرپرستی بگیره "
BTN_MY_PROFILE = "👤 پروفایل من"
BTN_ADMIN_PANEL = "🛠 پنل ادمین"
BTN_CANCEL = "❌ انصراف"

BTN_GENDER_MALE = "👨 پسر (آقا)"
BTN_GENDER_FEMALE = "👩 دختر (خانم)"

BTN_CONFIRM_SUBMIT = "✅ تایید و ارسال برای ادمین"
BTN_CONFIRM_RESTART = "🔄 ویرایش / شروع مجدد"
BTN_CONFIRM_CANCEL = "❌ انصراف"
BTN_REAPPLY = "🔄 ثبت‌نام مجدد"

BTN_ADMIN_APPROVE = "✅ تایید هویت"
BTN_ADMIN_REJECT = "❌ رد درخواست"
BTN_ADMIN_PENDING_PATTERN = "📋 صف انتظار تایید ({pending_count})"
BTN_ADMIN_MAJORS_PATTERN = "📚 مدیریت رشته‌ها ({major_count})"
BTN_ADMIN_LOOKUP = "🔍 جستجو با شماره دانشجویی"
BTN_ADMIN_REFRESH = "🔄 بروزرسانی آمار"

BTN_ADMIN_MAJOR_ITEM_PATTERN = "{icon} {name} ({student_count})"
BTN_ADMIN_MAJOR_ADD = "➕ افزودن رشته جدید"
BTN_ADMIN_BACK_TO_PANEL = "⬅️ بازگشت به پنل ادمین"
BTN_ADMIN_MAJOR_RENAME = "✏️ تغییر نام رشته"
BTN_ADMIN_MAJOR_DEACTIVATE = "⛔️ غیرفعال کردن"
BTN_ADMIN_MAJOR_ACTIVATE = "✅ فعال کردن"
BTN_ADMIN_MAJOR_DELETE = "🗑 حذف رشته"
BTN_ADMIN_BACK_TO_MAJORS = "⬅️ بازگشت به لیست رشته‌ها"

BTN_NAV_PREV = "⬅️ قبلی"
BTN_NAV_NEXT = "بعدی ➡️"

# ============================================================================
# 4. Labels & General Messages
# ============================================================================

GENDER_LABEL_MALE = "پسر (آقا)"
GENDER_LABEL_FEMALE = "دختر (خانم)"

STATUS_LABEL_APPROVED = "✅ تایید شده"
STATUS_LABEL_PENDING = "⏳ در انتظار تایید ادمین"
STATUS_LABEL_REJECTED = "❌ رد شده"

MAJOR_STATUS_ACTIVE_ICON = "✅"
MAJOR_STATUS_INACTIVE_ICON = "⛔️"
MAJOR_STATUS_ACTIVE_TEXT = "✅ فعال"
MAJOR_STATUS_INACTIVE_TEXT = "⛔️ غیرفعال"
MAJOR_STATUS_ACTIVE_DETAIL = "✅ فعال (قابل انتخاب در ثبت‌نام)"
MAJOR_STATUS_INACTIVE_DETAIL = "⛔️ غیرفعال"

ROLE_LABEL_PARENT = "والد"
ROLE_LABEL_NEW_PARENT = "والد جدید"
ROLE_LABEL_FIRST_PARENT = "اولین والد شما"
ROLE_LABEL_CHILD = "فرزند"
EMPTY_LIST_DASH = "  — ندارد"

WELCOME_TEXT = (
    "🎓 <b>سلام! به ربات والد و فرزند دانشجویی خوش آمدید.</b>\n\n"
    "در این ربات هر دانشجو با دانشجویان سال بالایی <b>هم‌رشته</b> خود هم‌مسیر می‌شود:\n"
    "• هر دانشجو می‌تواند تا <b>۳ والد</b> داشته باشد و برای دانشجویان ورودی جدیدتر "
    "تا <b>۳ فرزند</b> بپذیرد.\n"
    "• انتخاب والد فقط بین دانشجویان <b>هم‌رشته</b> و بر اساس نزدیک‌ترین "
    "<b>دو رقم آخر شماره دانشجویی</b> به صورت دایره‌ای "
    "(مثلاً <code>99</code> به <code>00</code> نزدیک‌تر از <code>97</code> است) انجام می‌شود.\n\n"
    "برای شروع ثبت‌نام، لطفاً <b>شماره دانشجویی</b> خود را ارسال کنید:"
)

HELP_TEXT = (
    "ℹ️ <b>راهنمای ربات والد و فرزند</b>\n\n"
    "۱. هنگام ثبت‌نام باید شماره دانشجویی، نام و نام خانوادگی، رشته تحصیلی، جنسیت و "
    "عکس کارت دانشجویی خود را ارسال کنید.\n"
    "۲. پس از تایید هویت توسط ادمین، در صورت وجود دانشجوی سال بالایی هم‌رشته با ظرفیت خالی، "
    "اولین <b>والد</b> به صورت خودکار به شما معرفی می‌شود.\n"
    "۳. اگر هنوز والدی برایتان یافت نشد یا مایل به داشتن والدهای بیشتر هستید، می‌توانید از دکمه "
    "«➕ درخواست والد جدید» استفاده کنید (سقف: ۳ والد).\n"
    "۴. شما نیز می‌توانید سرپرست حداکثر ۳ دانشجوی ورودی جدیدتر هم‌رشته (فرزند) باشید.\n\n"
    "دستورهای مفید:\n"
    "• /start — شروع یا منوی اصلی\n"
    "• /parents — مشاهده والدهای من\n"
    "• /children — مشاهده فرزندان من\n"
    "• /request_parent — درخواست والد جدید\n"
    "• /profile — پروفایل من\n"
    "• /cancel — لغو عملیات فعلی"
)

MSG_CANCELLED = "عملیات لغو شد."
MSG_NOTHING_TO_CANCEL = "در حال حاضر عملیات فعالی برای لغو وجود ندارد."
MSG_NO_MAJORS_ADMIN = (
    "👋 سلام ادمین گرامی!\n\n"
    "هنوز هیچ رشته‌ای در ربات تعریف نشده است.\n"
    "ابتدا از دستور /majors یا /admin رشته‌های تحصیلی را اضافه کنید."
)
MSG_NO_MAJORS_USER = (
    "⏳ هنوز لیست رشته‌های تحصیلی توسط ادمین تنظیم نشده است.\n"
    "لطفاً کمی بعد دوباره دستور /start را ارسال کنید."
)
MSG_QUICK_ACTIONS = "دسترسی سریع:"
MSG_GREETING_DASHBOARD_PATTERN = "سلام {full_name}! 👋\n\n{profile_text}"
MSG_FALLBACK_UNREGISTERED = "برای ثبت‌نام و شروع کار با ربات، دستور /start را ارسال کنید."
MSG_FALLBACK_PENDING = "⏳ ثبت‌نام شما در حال بررسی توسط ادمین است."
MSG_FALLBACK_REJECTED = "❌ درخواست قبلی شما رد شده است. برای ثبت‌نام مجدد /start را ارسال کنید."
MSG_FALLBACK_APPROVED_PATTERN = (
    "سلام {full_name}! لطفاً از دکمه‌های منو یا دستور /help استفاده کنید."
)

# ============================================================================
# 5. Registration Flow Texts & Patterns
# ============================================================================

MSG_REG_ALREADY_ACTIVE_OR_PENDING = "حساب شما در حال حاضر فعال یا در انتظار بررسی است."
MSG_REG_NO_ACTIVE_MAJORS = (
    "⏳ در حال حاضر هیچ رشته فعالی در سیستم ثبت نشده است. لطفاً بعداً تلاش کنید."
)
MSG_REG_REAPPLY_PROMPT = (
    "🔄 <b>ثبت‌نام مجدد</b>\n\nلطفاً <b>شماره دانشجویی</b> خود را ارسال کنید:"
)
MSG_REG_PENDING_SUMMARY_PATTERN = (
    "⏳ <b>ثبت‌نام شما قبلاً ارسال شده و در انتظار تایید ادمین است.</b>\n\n"
    "{summary}\n\n"
    "به محض تایید هویت توسط ادمین، از همین طریق به شما اطلاع داده می‌شود."
)
MSG_REG_REJECTED_SUMMARY = (
    "❌ <b>درخواست قبلی شما توسط ادمین رد شده است.</b>\n\n"
    "برای ارسال مجدد اطلاعات و تصویر کارت دانشجویی روی دکمه زیر بزنید:"
)
MSG_REG_REJECTION_REASON_PATTERN = "\n\n📝 <b>توضیح ادمین:</b> {reason}"

MSG_REG_ERR_NOT_DIGITS = (
    "❌ شماره دانشجویی فقط باید شامل ارقام باشد.\n"
    "لطفاً شماره دانشجویی معتبر وارد کنید:"
)
MSG_REG_ERR_LENGTH_PATTERN = (
    "❌ طول شماره دانشجویی باید بین {min_len} تا {max_len} رقم باشد.\n"
    "لطفاً دوباره شماره دانشجویی خود را وارد کنید:"
)
MSG_REG_ERR_DUPLICATE_ID = (
    "⚠️ این شماره دانشجویی قبلاً در ربات ثبت شده است.\n"
    "اگر مطمئن هستید اشتباهی رخ داده، با ادمین تماس بگیرید یا شماره صحیح خود را وارد کنید:"
)
MSG_REG_STUDENT_ID_ACCEPTED_PATTERN = (
    "✅ شماره دانشجویی <code>{student_number}</code> ثبت شد "
    "(ورودی: <b>{entry_year}</b>).\n\n"
    "حالا لطفاً <b>نام و نام خانوادگی</b> خود را ارسال کنید:"
)
MSG_REG_ERR_STUDENT_ID_TYPE = "لطفاً شماره دانشجویی را به صورت متن ارسال کنید:"
MSG_REG_ERR_NAME_LENGTH = (
    "❌ نام و نام خانوادگی باید بین ۲ تا ۱۰۰ کاراکتر باشد. لطفاً دوباره ارسال کنید:"
)
MSG_REG_ERR_NAME_TYPE = "لطفاً نام و نام خانوادگی را به صورت متن ارسال کنید:"
MSG_REG_ASK_MAJOR = "لطفاً <b>رشته تحصیلی</b> خود را از لیست زیر انتخاب کنید:"
MSG_REG_ERR_MAJOR_INACTIVE_ALERT = "این رشته در حال حاضر غیرفعال است."
MSG_REG_ASK_ACTIVE_MAJOR_AGAIN = "لطفاً یکی از رشته‌های فعال زیر را انتخاب کنید:"
MSG_REG_NO_ACTIVE_MAJORS_SHORT = "⏳ هیچ رشته فعالی در سیستم نیست."
MSG_REG_MAJOR_FALLBACK = "لطفاً رشته تحصیلی خود را از دکمه‌های زیر انتخاب کنید:"
MSG_REG_ASK_GENDER = "لطفاً <b>جنسیت</b> خود را انتخاب کنید:"
MSG_REG_ERR_INVALID_OPTION_ALERT = "گزینه نامعتبر است."
MSG_REG_GENDER_FALLBACK = "لطفاً جنسیت خود را از دکمه‌های زیر انتخاب کنید:"
MSG_REG_ASK_CARD_PHOTO = (
    "📸 لطفاً <b>تصویر کارت دانشجویی</b> خود را ارسال کنید.\n"
    "<i>(حتماً به صورت عکس / Photo ارسال شود تا برای ادمین قابل بررسی باشد)</i>"
)
MSG_REG_ERR_PHOTO_AS_DOCUMENT = (
    "⚠️ لطفاً تصویر کارت دانشجویی را به صورت <b>عکس (Photo)</b> ارسال کنید، "
    "نه به صورت فایل (File/Document)."
)
MSG_REG_ERR_PHOTO_INVALID = "❌ لطفاً تصویر کارت دانشجویی را به صورت عکس ارسال کنید:"
MSG_REG_CONFIRM_PREVIEW_PATTERN = (
    "📋 <b>پیش‌نمایش اطلاعات ثبت‌نام</b>\n\n"
    "{summary}\n\n"
    "اگر اطلاعات صحیح است، دکمه «✅ تایید و ارسال برای ادمین» را بزنید:"
)
MSG_REG_RESTART_PROMPT = "🔄 لطفاً دوباره <b>شماره دانشجویی</b> خود را ارسال کنید:"
MSG_REG_CANCELLED_ALERT = "لغو شد."
MSG_REG_CANCELLED_TEXT = "ثبت‌نام لغو شد. هر زمان خواستید با /start می‌توانید دوباره شروع کنید."
MSG_REG_INCOMPLETE_ALERT = "اطلاعات ثبت‌نام ناقص است. لطفاً دوباره شروع کنید."
MSG_REG_SUBMIT_MAJOR_INACTIVE_ALERT = "رشته انتخاب‌شده دیگر فعال نیست."
MSG_REG_SUBMIT_DUPLICATE_ALERT = "این شماره دانشجویی قبلاً ثبت شده است."
MSG_REG_SUBMIT_DUPLICATE_TEXT = (
    "⚠️ این شماره دانشجویی هم‌اکنون توسط کاربر دیگری ثبت شده است.\n"
    "لطفاً شماره دانشجویی صحیح خود را ارسال کنید:"
)
MSG_REG_SUBMIT_ALREADY_ALERT = "شما قبلاً ثبت‌نام کرده‌اید."
MSG_REG_SUBMIT_SUCCESS_ALERT = "ثبت شد!"
MSG_REG_SUBMIT_SUCCESS_TEXT = (
    "✅ <b>درخواست ثبت‌نام شما با موفقیت ثبت شد!</b>\n\n"
    "مدارک شما برای ادمین ارسال گردید. پس از تایید هویت، نتیجه به شما اطلاع داده شده "
    "و اولین والد هم‌رشته برایتان انتخاب می‌شود."
)
MSG_REG_CONFIRM_FALLBACK = (
    "لطفاً یکی از دکمه‌های زیر پیش‌نمایش (تایید، ویرایش یا انصراف) را انتخاب کنید."
)

# ============================================================================
# 6. Student Dashboard & Matching Messages
# ============================================================================

MSG_STU_NOT_REGISTERED = "شما هنوز ثبت‌نام نکرده‌اید. برای شروع دستور /start را ارسال کنید."
MSG_STU_PENDING = "⏳ حساب شما هنوز در انتظار تایید ادمین است."
MSG_STU_REJECTED = "❌ درخواست ثبت‌نام قبلی شما رد شده است. برای ثبت‌نام مجدد اقدام کنید."
MSG_STU_REQ_NOT_REGISTERED = "شما هنوز ثبت‌نام نکرده‌اید. برای شروع /start را بزنید."
MSG_STU_REQ_NOT_APPROVED = "⏳ برای درخواست والد، ابتدا باید هویت شما توسط ادمین تایید شود."
MSG_STU_REQ_MAX_PARENTS_PATTERN = (
    "✅ شما به حداکثر تعداد مجاز والد ({max_parents} والد) رسیده‌اید."
)
MSG_STU_REQ_NO_ELIGIBLE_PARENT = (
    "😔 در حال حاضر دانشجوی سال بالایی هم‌رشته با ظرفیت خالی برای شما یافت نشد.\n"
    "به محض ثبت‌نام دانشجویان سال بالایی بیشتر در رشته شما، دوباره می‌توانید درخواست دهید."
)
MSG_STU_REQ_ASSIGNED_PATTERN = (
    "🎉 <b>والد جدید به شما اختصاص یافت!</b> ({current_count} از {max_parents})\n\n"
    "{parent_block}\n\n"
    "می‌توانید از طریق لینک بالا با ایشان ارتباط بگیرید."
)

MSG_NOTIFY_CHILD_NEW_PARENT_TITLE = "🎉 یک والد جدید به شما اختصاص یافت!"
MSG_NOTIFY_PARENT_NEW_CHILD_TITLE = "👶 یک فرزند جدید به شما اختصاص یافت!"
MSG_NOTIFY_CHILD_FIRST_PARENT_TITLE = "🎉 اولین والد شما اختصاص یافت!"
MSG_NOTIFY_PARENT_WAITING_CHILD_TITLE = "👶 یک فرزند جدید (دانشجوی در انتظار) به شما اختصاص یافت!"

MSG_NOTIFY_CHILD_MESSAGE_PATTERN = (
    "<b>{title}</b>\n\n"
    "{peer_block}\n\n"
    "می‌توانید از طریق لینک بالا به ایشان پیام دهید."
)
MSG_NOTIFY_PARENT_MESSAGE_PATTERN = (
    "<b>{title}</b>\n\n"
    "{peer_block}\n\n"
    "می‌توانید از طریق لینک بالا به ایشان خوش‌آمد بگویید."
)
MSG_NOTIFY_REJECTED_STUDENT = (
    "❌ <b>متاسفانه درخواست ثبت‌نام شما توسط ادمین تایید نشد.</b>\n\n"
    "لطفاً از خوانا بودن تصویر کارت دانشجویی و صحت شماره دانشجویی اطمینان حاصل کرده و "
    "دوباره ثبت‌نام کنید."
)

# ============================================================================
# 7. Admin Panel, Verification & Major Management Texts
# ============================================================================

MSG_ADM_STATS_REFRESHED_ALERT = "آمار بروزرسانی شد."
MSG_ADM_ADD_MAJOR_PROMPT = "📚 لطفاً <b>نام رشته جدید</b> را ارسال کنید:"
MSG_ADM_ADD_MAJOR_BTN_PROMPT = "➕ لطفاً <b>نام رشته جدید</b> را ارسال کنید:"
MSG_ADM_ERR_MAJOR_NAME_LENGTH = "❌ نام رشته باید بین ۲ تا ۱۰۰ کاراکتر باشد."
MSG_ADM_ERR_MAJOR_NAME_LENGTH_RETRY = (
    "❌ نام رشته باید بین ۲ تا ۱۰۰ کاراکتر باشد. دوباره ارسال کنید:"
)
MSG_ADM_ERR_MAJOR_DUPLICATE = "⚠️ رشته‌ای با این نام قبلاً ثبت شده است."
MSG_ADM_ERR_MAJOR_DUPLICATE_RETRY = (
    "⚠️ این رشته قبلاً ثبت شده است. نام دیگری وارد کنید یا /cancel بزنید:"
)
MSG_ADM_ERR_MAJOR_RENAME_DUPLICATE = (
    "⚠️ رشته دیگری با این نام وجود دارد. نام جدید را وارد کنید:"
)
MSG_ADM_MAJOR_ADDED_CMD_PATTERN = "✅ رشته <b>{major_name}</b> با موفقیت اضافه شد.\n\n{majors_list}"
MSG_ADM_MAJOR_ADDED_PATTERN = "✅ رشته <b>{major_name}</b> اضافه شد."
MSG_ADM_MAJOR_NOT_FOUND_ALERT = "این رشته یافت نشد."
MSG_ADM_MAJOR_RENAME_PROMPT_PATTERN = (
    "✏️ نام فعلی: <b>{major_name}</b>\nلطفاً <b>نام جدید رشته</b> را ارسال کنید:"
)
MSG_ADM_MAJOR_RENAME_STATE_LOST = "اطلاعات رشته یافت نشد. لطفاً دوباره از /majors تلاش کنید."
MSG_ADM_MAJOR_DELETED_NO_LONGER_EXISTS = "این رشته دیگر وجود ندارد."
MSG_ADM_MAJOR_RENAMED = "✅ نام رشته با موفقیت ویرایش شد."
MSG_ADM_MAJOR_ACTIVATED_ALERT = "رشته فعال شد."
MSG_ADM_MAJOR_DEACTIVATED_ALERT = "رشته غیرفعال شد."
MSG_ADM_MAJOR_IN_USE_ALERT = (
    "دانشجویانی در این رشته ثبت‌نام کرده‌اند؛ به جای حذف می‌توانید آن را غیرفعال کنید."
)
MSG_ADM_MAJOR_DELETED_ALERT = "🗑 رشته حذف شد."

MSG_ADM_NO_PENDING_ALERT = "درخواست در حال انتظاری وجود ندارد."
MSG_ADM_PENDING_ITEM_CAPTION_PATTERN = "{card_caption}\n\n📄 مورد <b>{index}</b> از <b>{total}</b>"
MSG_ADM_LOOKUP_PROMPT = "🔍 لطفاً <b>شماره دانشجویی</b> مورد نظر را ارسال کنید:"
MSG_ADM_LOOKUP_INVALID_ID = "❌ فرمت شماره دانشجویی معتبر نیست. دوباره وارد کنید یا /cancel بزنید:"
MSG_ADM_LOOKUP_NOT_FOUND_PATTERN = "دانشجویی با شماره <code>{student_number}</code> یافت نشد."

MSG_ADM_STUDENT_NOT_FOUND_ALERT = "این دانشجو یافت نشد."
MSG_ADM_ALREADY_REVIEWED_ALERT = "این درخواست قبلاً توسط ادمین دیگری بررسی شده است."
MSG_ADM_CARD_ALREADY_REVIEWED_PATTERN = "{card_caption}\n\nℹ️ قبلاً بررسی شده است."
MSG_ADM_MATCH_NOTE_WAITING = "بدون والد (در انتظار سال بالایی هم‌رشته)"
MSG_ADM_MATCH_NOTE_ASSIGNED_PATTERN = "والد تخصیص‌یافته: {parent_name} (فاصله {distance})"
MSG_ADM_MATCH_NOTE_WAITING_CHILDREN_PATTERN = "\n👶 تعداد فرزندان منتظر متصل‌شده: {count}"
MSG_ADM_APPROVED_ALERT = "✅ دانشجو تایید شد."
MSG_ADM_CARD_APPROVED_PATTERN = (
    "{card_caption}\n\n✅ <b>تایید شد توسط:</b> {admin_label}\n🔗 {note}"
)
MSG_ADM_REJECTED_ALERT = "❌ درخواست رد شد."
MSG_ADM_CARD_REJECTED_PATTERN = "{card_caption}\n\n❌ <b>رد شد توسط:</b> {admin_label}"

MSG_ADM_APPROVED_STUDENT_HEADER = "✅ <b>هویت شما توسط ادمین تایید شد!</b>\n\n"
MSG_ADM_APPROVED_WITH_PARENT_PATTERN = (
    "🎉 اولین والد هم‌رشته به شما اختصاص یافت:\n\n{parent_block}\n\n"
    "از منوی زیر می‌توانید والدها و فرزندان خود را ببینید یا تا سقف ۳ والد جدید درخواست دهید."
)
MSG_ADM_APPROVED_NO_PARENT = (
    "در حال حاضر دانشجوی سال بالایی هم‌رشته با ظرفیت خالی در سیستم وجود ندارد؛ "
    "به محض عضویت دانشجوی سال بالایی جدید به صورت خودکار اولین والد برایتان ثبت می‌شود "
    "و همچنین هر زمان می‌توانید از دکمه «➕ درخواست والد جدید» استفاده کنید."
)

# ============================================================================
# 8. Inline Query Texts & Patterns
# ============================================================================

INLINE_FAMILY_RESULT_ID = "family_summary"
INLINE_BTN_REGISTER = "🎓 ثبت‌نام در ربات"
INLINE_BTN_PENDING = "⏳ در انتظار تایید ادمین — مشاهده وضعیت"
INLINE_BTN_REJECTED = "🔄 ثبت‌نام مجدد در ربات"

INLINE_FAMILY_TITLE_PATTERN = "🌳 خانواده دانشگاهی {full_name}"
INLINE_FAMILY_DESCRIPTION_PATTERN = (
    "والدها: {parents_count} | خواهر و برادرها: {siblings_count} | فرزندان: {children_count}"
)
INLINE_FAMILY_HEADER_PATTERN = (
    "🌳 <b>خانواده دانشگاهی {student_link}</b>\n"
    "📚 رشته: <b>{major_name}</b> | ورودی: <b>{entry_year}</b>"
)
INLINE_FAMILY_PARENTS_TITLE = "👨‍👧 <b>والدها:</b>"
INLINE_FAMILY_SIBLINGS_TITLE = "👫 <b>خواهر و برادرها:</b>"
INLINE_FAMILY_CHILDREN_TITLE = "👶 <b>فرزندان:</b>"
INLINE_FAMILY_PEER_LINE_PATTERN = "  {idx}. {role_label}: {contact} (ورودی {entry_year})"
INLINE_FAMILY_NONE = "  — ندارد"
SIBLING_LABEL_BROTHER = "برادر"
SIBLING_LABEL_SISTER = "خواهر"

# ============================================================================
# 9. Formatting Helpers
# ============================================================================


def format_gender(gender: Gender) -> str:
    """Return Persian label for a student gender."""
    return GENDER_LABEL_MALE if gender == Gender.MALE else GENDER_LABEL_FEMALE


def format_status(status: StudentStatus) -> str:
    """Return Persian label for verification status."""
    if status == StudentStatus.APPROVED:
        return STATUS_LABEL_APPROVED
    if status == StudentStatus.PENDING:
        return STATUS_LABEL_PENDING
    return STATUS_LABEL_REJECTED


def format_telegram_contact(student: Student) -> str:
    """Format clickable Telegram link and optional @username safely in HTML."""
    name_link = f'<a href="tg://user?id={student.telegram_id}">{html.quote(student.full_name)}</a>'
    if student.telegram_username:
        return f"{name_link} (@{html.quote(student.telegram_username)})"
    return f"{name_link} (آیدی: <code>{student.telegram_id}</code>)"


def format_peer_block(student: Student, *, distance: int, slot: int, role_label: str) -> str:
    """Format details of an assigned parent or child for display in Telegram."""
    major_name = html.quote(student.major.name)
    return (
        f"{slot}. <b>{role_label}:</b> {format_telegram_contact(student)}\n"
        f"   • رشته: <b>{major_name}</b> | ورودی: <b>{student.entry_year}</b>\n"
        f"   • جنسیت: {format_gender(student.gender)} | دو رقم آخر: "
        f"<code>{student.last_two_digits:02d}</code> (فاصله دایره‌ای: {distance})"
    )


def format_student_summary_block(
    *,
    full_name: str,
    student_number: str,
    entry_year: int,
    last_two_digits: int,
    major_name: str,
    gender: Gender,
) -> str:
    """Format student fields for confirmation preview."""
    return (
        f"👤 <b>نام و نام خانوادگی:</b> {html.quote(full_name)}\n"
        f"🎓 <b>شماره دانشجویی:</b> <code>{html.quote(student_number)}</code>\n"
        f"📚 <b>رشته تحصیلی:</b> <b>{html.quote(major_name)}</b>\n"
        f"📅 <b>سال ورود (برآورد از ۳ رقم اول):</b> <b>{entry_year}</b>\n"
        f"🔢 <b>دو رقم آخر:</b> <code>{last_two_digits:02d}</code>\n"
        f"⚧ <b>جنسیت:</b> {format_gender(gender)}"
    )


def format_student_model_summary(student: Student) -> str:
    """Format persisted student summary block."""
    return format_student_summary_block(
        full_name=student.full_name,
        student_number=student.student_number,
        entry_year=student.entry_year,
        last_two_digits=student.last_two_digits,
        major_name=student.major.name,
        gender=student.gender,
    )


def format_admin_card_caption(student: Student) -> str:
    """Format verification photo caption sent to admins."""
    return (
        "🪪 <b>درخواست تایید هویت دانشجو</b>\n\n"
        f"{format_student_model_summary(student)}\n"
        f"📱 <b>تلگرام:</b> {format_telegram_contact(student)}\n"
        f"📌 <b>وضعیت:</b> {format_status(student.status)}"
    )


def format_profile_message(
    student: Student,
    *,
    max_parents: int,
    max_children: int,
) -> str:
    """Format the student's personal profile summary."""
    return (
        "👤 <b>پروفایل دانشجویی شما</b>\n\n"
        f"{format_student_model_summary(student)}\n"
        f"📌 <b>وضعیت حساب:</b> {format_status(student.status)}\n"
        f"👨‍👧 <b>تعداد والدها:</b> {len(student.parent_links)} از {max_parents}\n"
        f"👶 <b>تعداد فرزندان:</b> {len(student.child_links)} از {max_children}"
    )


def format_parents_list_message(student: Student, *, max_parents: int) -> str:
    """Format list of assigned parents for a student."""
    links: list[ParentChildLink] = student.parent_links
    if not links:
        return (
            "👨‍👧 <b>والدهای من</b>\n\n"
            "شما هنوز والدی دریافت نکرده‌اید.\n"
            "اگر دانشجوی سال بالایی هم‌رشته با ظرفیت خالی در سیستم باشد، "
            "با دکمه «درخواست والد جدید» می‌توانید والد دریافت کنید."
        )

    lines = [
        f"👨‍👧 <b>والدهای من ({len(links)} از {max_parents})</b>\n",
        *[
            format_peer_block(
                link.parent,
                distance=link.circular_distance,
                slot=idx,
                role_label=ROLE_LABEL_PARENT,
            )
            for idx, link in enumerate(links, start=1)
        ],
    ]
    if len(links) < max_parents:
        lines.append(
            f"\nمی‌توانید تا {max_parents - len(links)} والد دیگر هم درخواست دهید."
        )
    return "\n\n".join(lines)


def format_children_list_message(student: Student, *, max_children: int) -> str:
    """Format list of assigned children for a student."""
    links: list[ParentChildLink] = student.child_links
    if not links:
        return (
            "👶 <b>فرزندان من</b>\n\n"
            "هنوز فرزندی به شما اختصاص داده نشده است.\n"
            f"ظرفیت فعلی شما: <b>۰ از {max_children}</b> فرزند."
        )

    lines = [
        f"👶 <b>فرزندان من ({len(links)} از {max_children})</b>\n",
        *[
            format_peer_block(
                link.child,
                distance=link.circular_distance,
                slot=idx,
                role_label=ROLE_LABEL_CHILD,
            )
            for idx, link in enumerate(links, start=1)
        ],
    ]
    return "\n\n".join(lines)


def format_admin_stats_message(stats: AdminStats) -> str:
    """Format admin dashboard statistics message."""
    return (
        "🛠 <b>پنل مدیریت ربات</b>\n\n"
        f"👥 کل ثبت‌نام‌ها: <b>{stats.total_students}</b>\n"
        f"⏳ در انتظار تایید: <b>{stats.pending_students}</b>\n"
        f"✅ تایید شده: <b>{stats.approved_students}</b>\n"
        f"❌ رد شده: <b>{stats.rejected_students}</b>\n"
        f"🕊 تاییدشده بدون والد: <b>{stats.approved_without_parents}</b>\n"
        f"🔗 کل پیوندهای والد-فرزند: <b>{stats.total_links}</b>\n"
        f"📚 رشته‌های فعال / کل: <b>{stats.active_majors} / {stats.total_majors}</b>"
    )


def format_majors_list_message(summaries: list[MajorSummary]) -> str:
    """Format major management overview message for admins."""
    if not summaries:
        return (
            "📚 <b>مدیریت رشته‌های تحصیلی</b>\n\n"
            "هنوز هیچ رشته‌ای ثبت نشده است.\n"
            "برای تعریف اولین رشته، دکمه «➕ افزودن رشته جدید» را بزنید "
            "یا از دستور <code>/add_major نام رشته</code> استفاده کنید."
        )

    lines = [
        "📚 <b>مدیریت رشته‌های تحصیلی</b>",
        "برای ویرایش، تغییر وضعیت یا حذف هر رشته روی آن کلیک کنید:\n",
    ]
    for idx, summary in enumerate(summaries, start=1):
        status_label = (
            MAJOR_STATUS_ACTIVE_TEXT if summary.major.is_active else MAJOR_STATUS_INACTIVE_TEXT
        )
        lines.append(
            f"{idx}. <b>{html.quote(summary.major.name)}</b> — "
            f"{status_label} ({summary.student_count} دانشجو)"
        )
    return "\n".join(lines)


def format_major_detail_message(summary: MajorSummary) -> str:
    """Format single major detail card for admin actions."""
    status_text = (
        MAJOR_STATUS_ACTIVE_DETAIL if summary.major.is_active else MAJOR_STATUS_INACTIVE_DETAIL
    )
    return (
        "📚 <b>جزئیات رشته تحصیلی</b>\n\n"
        f"• <b>نام رشته:</b> {html.quote(summary.major.name)}\n"
        f"• <b>وضعیت:</b> {status_text}\n"
        f"• <b>تعداد دانشجویان ثبت‌شده:</b> {summary.student_count}"
    )


def format_admin_lookup_message(
    student: Student,
    *,
    max_parents: int,
    max_children: int,
) -> str:
    """Format detailed student report for admin lookup."""
    parents_str = (
        "\n".join(
            f"  • {html.quote(link.parent.full_name)} "
            f"(<code>{html.quote(link.parent.student_number)}</code>, "
            f"فاصله {link.circular_distance})"
            for link in student.parent_links
        )
        or EMPTY_LIST_DASH
    )
    children_str = (
        "\n".join(
            f"  • {html.quote(link.child.full_name)} "
            f"(<code>{html.quote(link.child.student_number)}</code>, "
            f"فاصله {link.circular_distance})"
            for link in student.child_links
        )
        or EMPTY_LIST_DASH
    )
    return (
        "🔎 <b>نتیجه جستجوی دانشجو</b>\n\n"
        f"{format_student_model_summary(student)}\n"
        f"📱 <b>تلگرام:</b> {format_telegram_contact(student)}\n"
        f"📌 <b>وضعیت:</b> {format_status(student.status)}\n\n"
        f"👨‍👧 <b>والدها ({len(student.parent_links)}/{max_parents}):</b>\n{parents_str}\n\n"
        f"👶 <b>فرزندان ({len(student.child_links)}/{max_children}):</b>\n{children_str}"
    )


def format_child_assignment_notification(assignment: MatchAssignment, *, title: str) -> str:
    """Format notification sent to a child when a parent is assigned."""
    parent_block = format_peer_block(
        assignment.parent,
        distance=assignment.circular_distance,
        slot=assignment.parent_slot,
        role_label=ROLE_LABEL_PARENT,
    )
    return MSG_NOTIFY_CHILD_MESSAGE_PATTERN.format(title=title, peer_block=parent_block)


def format_parent_assignment_notification(assignment: MatchAssignment, *, title: str) -> str:
    """Format notification sent to a parent when a child is assigned."""
    child_block = format_peer_block(
        assignment.child,
        distance=assignment.circular_distance,
        slot=assignment.child_slot,
        role_label=ROLE_LABEL_CHILD,
    )
    return MSG_NOTIFY_PARENT_MESSAGE_PATTERN.format(title=title, peer_block=child_block)


def format_rejection_notification(student: Student) -> str:
    """Format notification sent to a rejected student."""
    text = MSG_NOTIFY_REJECTED_STUDENT
    if student.rejection_reason:
        text += MSG_REG_REJECTION_REASON_PATTERN.format(
            reason=html.quote(student.rejection_reason)
        )
    return text


def format_inline_family_title(family: StudentFamily) -> str:
    """Format inline query article title."""
    return INLINE_FAMILY_TITLE_PATTERN.format(full_name=family.student.full_name)


def format_inline_family_description(family: StudentFamily) -> str:
    """Format inline query article short preview description."""
    return INLINE_FAMILY_DESCRIPTION_PATTERN.format(
        parents_count=len(family.parents),
        siblings_count=len(family.siblings),
        children_count=len(family.children),
    )


def _format_inline_family_section(
    title: str,
    peers: list[Student],
    *,
    role_fn,
) -> str:
    if not peers:
        return f"{title}\n{INLINE_FAMILY_NONE}"
    lines = [
        INLINE_FAMILY_PEER_LINE_PATTERN.format(
            idx=idx,
            role_label=role_fn(peer),
            contact=format_telegram_contact(peer),
            entry_year=peer.entry_year,
        )
        for idx, peer in enumerate(peers, start=1)
    ]
    return "\n".join([title, *lines])


def format_inline_family_message(family: StudentFamily) -> str:
    """Format single inline text message listing parents, sisters/brothers, and children."""
    student = family.student
    header = INLINE_FAMILY_HEADER_PATTERN.format(
        student_link=format_telegram_contact(student),
        major_name=html.quote(student.major.name),
        entry_year=student.entry_year,
    )
    parents_section = _format_inline_family_section(
        INLINE_FAMILY_PARENTS_TITLE,
        family.parents,
        role_fn=lambda _p: ROLE_LABEL_PARENT,
    )
    siblings_section = _format_inline_family_section(
        INLINE_FAMILY_SIBLINGS_TITLE,
        family.siblings,
        role_fn=lambda s: (
            SIBLING_LABEL_BROTHER if s.gender == Gender.MALE else SIBLING_LABEL_SISTER
        ),
    )
    children_section = _format_inline_family_section(
        INLINE_FAMILY_CHILDREN_TITLE,
        family.children,
        role_fn=lambda _c: ROLE_LABEL_CHILD,
    )
    return "\n\n".join([header, parents_section, siblings_section, children_section])
