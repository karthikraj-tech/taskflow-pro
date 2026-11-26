from datetime import datetime, timezone
import re
from flask import request

from app.utils.errors import ApiError

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
BOARD_ROLES = ("owner", "editor", "viewer")
TASK_STATUSES = ("todo", "in_progress", "review", "done")
TASK_PRIORITIES = ("low", "medium", "high", "urgent")


def require_json_body() -> dict:
    """Parse JSON request body and ensure it is a JSON object."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Request body must be a valid JSON object.", 400, "INVALID_JSON")
    return data


def normalize_email(raw_email: str) -> str:
    """Trim whitespace and lowercase an email address."""
    return raw_email.strip().lower()


def validate_email(raw_email) -> str:
    """Validate and normalize an email address."""
    if not isinstance(raw_email, str):
        raise ApiError("Email is required.", 400, "VALIDATION_ERROR")
    email = normalize_email(raw_email)
    if not email or len(email) > 255 or not EMAIL_REGEX.match(email):
        raise ApiError("Please provide a valid email address.", 400, "VALIDATION_ERROR")
    return email


def validate_name(raw_name) -> str:
    """Validate and trim a display name."""
    if not isinstance(raw_name, str):
        raise ApiError("Name is required.", 400, "VALIDATION_ERROR")
    name = raw_name.strip()
    if len(name) < 2 or len(name) > 100:
        raise ApiError("Name must be between 2 and 100 characters.", 400, "VALIDATION_ERROR")
    return name


def validate_password(raw_password) -> str:
    """Enforce minimum password strength rules for registration."""
    if not isinstance(raw_password, str):
        raise ApiError("Password is required.", 400, "VALIDATION_ERROR")
    if len(raw_password) < 8 or len(raw_password) > 128:
        raise ApiError("Password must be between 8 and 128 characters.", 400, "VALIDATION_ERROR")
    has_letter = any(ch.isalpha() for ch in raw_password)
    has_digit = any(ch.isdigit() for ch in raw_password)
    if not (has_letter and has_digit):
        raise ApiError(
            "Password must contain at least one letter and one number.",
            400,
            "VALIDATION_ERROR",
        )
    return raw_password


def validate_board_name(raw_name) -> str:
    """Validate and trim a board title."""
    if not isinstance(raw_name, str):
        raise ApiError("Board name is required.", 400, "VALIDATION_ERROR")
    name = raw_name.strip()
    if not name or len(name) > 120:
        raise ApiError("Board name must be between 1 and 120 characters.", 400, "VALIDATION_ERROR")
    return name


def validate_board_role(raw_role, *, allow_owner: bool = True) -> str:
    """Validate a board membership role."""
    allowed = BOARD_ROLES if allow_owner else ("editor", "viewer")
    if not isinstance(raw_role, str) or raw_role not in allowed:
        raise ApiError(
            f"Role must be one of: {', '.join(allowed)}.",
            400,
            "VALIDATION_ERROR",
        )
    return raw_role


def validate_task_title(raw_title) -> str:
    """Validate and trim a task title."""
    if not isinstance(raw_title, str):
        raise ApiError("Task title is required.", 400, "VALIDATION_ERROR")
    title = raw_title.strip()
    if not title or len(title) > 200:
        raise ApiError("Task title must be between 1 and 200 characters.", 400, "VALIDATION_ERROR")
    return title


def validate_task_description(raw_desc) -> str:
    """Validate an optional task description."""
    if raw_desc is None:
        return ""
    if not isinstance(raw_desc, str):
        raise ApiError("Description must be a string.", 400, "VALIDATION_ERROR")
    if len(raw_desc) > 5000:
        raise ApiError("Description must be 5000 characters or fewer.", 400, "VALIDATION_ERROR")
    return raw_desc


def validate_task_status(raw_status) -> str:
    """Validate a task Kanban status."""
    if not isinstance(raw_status, str) or raw_status not in TASK_STATUSES:
        raise ApiError(
            f"Status must be one of: {', '.join(TASK_STATUSES)}.",
            400,
            "VALIDATION_ERROR",
        )
    return raw_status


def validate_task_priority(raw_priority) -> str:
    """Validate a task priority."""
    if not isinstance(raw_priority, str) or raw_priority not in TASK_PRIORITIES:
        raise ApiError(
            f"Priority must be one of: {', '.join(TASK_PRIORITIES)}.",
            400,
            "VALIDATION_ERROR",
        )
    return raw_priority


def validate_due_date(raw_due_date) -> datetime | None:
    """Parse an optional ISO-8601 datetime string into UTC."""
    if raw_due_date is None or raw_due_date == "":
        return None
    if not isinstance(raw_due_date, str):
        raise ApiError("due_date must be an ISO-8601 datetime string or null.", 400, "VALIDATION_ERROR")
    text = raw_due_date.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ApiError("Invalid due_date format. Use ISO-8601.", 400, "VALIDATION_ERROR")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def validate_tags(raw_tags) -> list[str]:
    """Validate, trim, and deduplicate a list of short task tags."""
    if raw_tags is None:
        return []
    if not isinstance(raw_tags, list):
        raise ApiError("tags must be a list of strings.", 400, "VALIDATION_ERROR")
    if len(raw_tags) > 10:
        raise ApiError("A task can have at most 10 tags.", 400, "VALIDATION_ERROR")

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_tags:
        if not isinstance(item, str):
            raise ApiError("Each tag must be a string.", 400, "VALIDATION_ERROR")
        tag = item.strip()
        if not tag or len(tag) > 30:
            raise ApiError("Each tag must be between 1 and 30 characters.", 400, "VALIDATION_ERROR")
        key = tag.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(tag)
    return cleaned


def validate_positive_int(raw_value, field_name: str, *, min_value: int = 1) -> int:
    """Ensure a field is a real integer (excluding booleans) >= min_value."""
    if isinstance(raw_value, bool) or not isinstance(raw_value, int) or raw_value < min_value:
        raise ApiError(
            f"{field_name} must be an integer >= {min_value}.",
            400,
            "VALIDATION_ERROR",
        )
    return raw_value


def validate_comment_body(raw_body) -> str:
    """Validate and trim a task comment body."""
    if not isinstance(raw_body, str):
        raise ApiError("Comment body is required.", 400, "VALIDATION_ERROR")
    body = raw_body.strip()
    if not body or len(body) > 2000:
        raise ApiError(
            "Comment must be between 1 and 2000 characters.",
            400,
            "VALIDATION_ERROR",
        )
    return body
