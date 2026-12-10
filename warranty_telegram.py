"""Bounded Telegram Bot API ingress for customer-submitted warranty evidence."""
from mimetypes import guess_type
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from warranty_attachments import WarrantyAttachments


class _TelegramOnlyRedirects(HTTPRedirectHandler):
    """Do not forward the Bot API token URL to an arbitrary redirect host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        if parsed.scheme != "https" or parsed.hostname != "api.telegram.org" or parsed.port:
            raise URLError("Rejected Telegram file redirect.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_telegram_file(token, file_path, *, opener=None):
    """Download a Bot API file without exposing its token-bearing URL to callers."""
    if (not isinstance(token, str) or not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token)
            or not isinstance(file_path, str) or not file_path or file_path.startswith("/")
            or ".." in file_path.split("/") or "\\" in file_path
            or any(ord(char) < 32 for char in file_path)):
        raise ValueError("Telegram file reference is invalid.")
    url = "https://api.telegram.org/file/bot" + token + "/" + quote(file_path, safe="/")
    opener = opener or build_opener(_TelegramOnlyRedirects()).open
    try:
        with opener(Request(url), timeout=20) as response:
            data = response.read(WarrantyAttachments.MAX_BYTES + 1)
    except (HTTPError, URLError, OSError):
        raise OSError("Telegram file download failed.") from None
    if len(data) > WarrantyAttachments.MAX_BYTES:
        raise ValueError("Warranty attachment exceeds the 5 MiB limit.")
    return data


def _media(message):
    photos = message.get("photo")
    if isinstance(photos, list) and photos:
        photo = photos[-1]
        if not isinstance(photo, dict) or not isinstance(photo.get("file_id"), str):
            raise ValueError("Telegram photo metadata is invalid.")
        size = photo.get("file_size")
        if size is not None and (type(size) is not int or size < 1
                                 or size > WarrantyAttachments.MAX_BYTES):
            raise ValueError("Tệp ảnh cần có kích thước từ 1 byte đến 5 MiB.")
        return photo["file_id"], "warranty-photo.jpg", "image/jpeg", size
    document = message.get("document")
    if isinstance(document, dict):
        file_id = document.get("file_id")
        filename = document.get("file_name")
        mime = document.get("mime_type")
        size = document.get("file_size")
        if (not isinstance(file_id, str) or not isinstance(filename, str)
                or not isinstance(mime, str)):
            raise ValueError("Thiếu tên tệp hoặc loại tệp.")
        if size is not None and (type(size) is not int or size < 1
                                 or size > WarrantyAttachments.MAX_BYTES):
            raise ValueError("Tệp cần có kích thước từ 1 byte đến 5 MiB.")
        if guess_type(filename)[0] != mime:
            raise ValueError("Tên tệp và loại tệp không khớp.")
        return file_id, filename, mime, size
    raise ValueError("Hãy gửi ảnh JPEG hoặc tài liệu PDF/ảnh được hỗ trợ.")


def ingest_warranty_message(attachments, owner, message, *, lookup_file, download_file):
    """Handle only an explicit `/warranty_attach <ticket>` media caption."""
    caption = message.get("caption")
    if not isinstance(caption, str) or not caption.startswith("/warranty_attach"):
        return None
    parts = caption.split()
    if len(parts) != 2 or parts[0].split("@", 1)[0] != "/warranty_attach":
        return "Dùng chú thích ảnh: /warranty_attach <mã ticket>."
    try:
        ticket_id = int(parts[1])
        if ticket_id <= 0 or str(ticket_id) != parts[1]:
            raise ValueError("Mã ticket không hợp lệ.")
        if attachments is None:
            return "Nhận tệp bảo hành hiện chưa được cấu hình. Vui lòng liên hệ hỗ trợ."
        file_id, filename, mime_type, declared_size = _media(message)
        metadata = lookup_file(file_id)
        if not isinstance(metadata, dict):
            raise ValueError("Telegram không trả thông tin tệp hợp lệ.")
        remote_size = metadata.get("file_size")
        if remote_size is not None and (type(remote_size) is not int or remote_size < 1
                                        or remote_size > WarrantyAttachments.MAX_BYTES):
            raise ValueError("Tệp cần có kích thước từ 1 byte đến 5 MiB.")
        if declared_size is not None and remote_size is not None and declared_size != remote_size:
            raise ValueError("Kích thước tệp Telegram không nhất quán.")
        data = download_file(metadata.get("file_path"))
        attachment_id = attachments.add(owner, ticket_id, filename, mime_type, data, actor=owner)
        return f"Đã lưu bằng chứng bảo hành #{attachment_id} vào ticket #{ticket_id}."
    except (ValueError, OSError):
        return "Không thể lưu tệp. Kiểm tra ticket, định dạng và giới hạn 5 MiB rồi thử lại."
