from aiogram.filters.callback_data import CallbackData


class MajorSelectCallback(CallbackData, prefix="major"):
    """Callback payload for choosing an academic major during registration."""

    major_id: int


class GenderCallback(CallbackData, prefix="gender"):
    """Callback payload for selecting gender during registration."""

    value: str


class ConfirmRegistrationCallback(CallbackData, prefix="reg_confirm"):
    """Callback payload for confirming or restarting registration."""

    action: str


class StartRegistrationCallback(CallbackData, prefix="reg_start"):
    """Callback payload for initiating or retrying registration."""

    action: str


class StudentMenuCallback(CallbackData, prefix="stu"):
    """Callback payload for student dashboard inline actions."""

    action: str


class AdminReviewCallback(CallbackData, prefix="adm_rev"):
    """Callback payload for approving or rejecting a pending student."""

    action: str
    student_id: int


class AdminPanelCallback(CallbackData, prefix="adm_panel"):
    """Callback payload for navigating the admin control panel."""

    action: str
    offset: int = 0


class AdminMajorCallback(CallbackData, prefix="adm_maj"):
    """Callback payload for managing academic majors in the admin panel."""

    action: str
    major_id: int = 0
