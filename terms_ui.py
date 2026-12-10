"""Private Telegram presentation and ownership checks for Terms acceptance."""

from bot_locale import tr


def terms_prompt(terms, locale=None):
    document = terms.current()
    if document is None:
        return {
            "text": tr(locale,
                        "Owner chưa cấu hình Terms. Mua hàng đang bị khóa cho đến khi nội dung được thêm.",
                        "The owner has not configured Terms. Purchases remain disabled until it is added."),
            "reply_markup": None,
        }
    intro = tr(locale,
               "Đọc điều khoản sau. Chấp thuận phiên bản này trước khi mua hàng:",
               "Read the Terms below. Accept this version before purchasing:")
    keyboard = {"inline_keyboard": [[{
        "text": tr(locale, "Tôi đã đọc và đồng ý", "I have read and agree"),
        "callback_data": f"terms:accept:{document['version']}",
    }]]}
    return {"text": f"{intro}\n\n{document['body']}", "reply_markup": keyboard}


def accept_terms_callback(terms, callback):
    """Accept only a current Terms keyboard in the same user's private chat."""
    if not isinstance(callback, dict):
        return False
    user_id = callback.get("from", {}).get("id")
    message_chat = callback.get("message", {}).get("chat", {})
    data = callback.get("data", "")
    if (type(user_id) is not int or message_chat.get("type") != "private"
            or message_chat.get("id") != user_id or not isinstance(data, str)
            or not data.startswith("terms:accept:")):
        return False
    try:
        return terms.accept(user_id, data[len("terms:accept:"):])
    except ValueError:
        return False
