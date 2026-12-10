"""Encrypted, owner-scoped warranty evidence storage for local ingestion adapters."""
from contextlib import closing
from hashlib import sha256
from pathlib import PurePosixPath, PureWindowsPath
import os
import mimetypes

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from schema import migrate


class WarrantyAttachments:
    MAX_BYTES = 5 * 1024 * 1024
    MAX_PER_TICKET = 5
    ALLOWED = {
        "image/jpeg": {".jpg", ".jpeg"},
        "image/png": {".png"},
        "image/webp": {".webp"},
        "application/pdf": {".pdf"},
    }

    def __init__(self, shop, key):
        if not isinstance(key, bytes) or len(key) != 32:
            raise ValueError("WARRANTY_ATTACHMENT_KEY must be exactly 32 bytes.")
        self.shop = shop
        self._cipher = AESGCM(key)
        migrate(shop.path, "warranty_attachments", ((
            """CREATE TABLE warranty_attachments (
                id INTEGER PRIMARY KEY,
                ticket_id INTEGER NOT NULL REFERENCES warranty_cases(ticket_id),
                owner INTEGER NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL CHECK(mime_type IN
                    ('image/jpeg','image/png','image/webp','application/pdf')),
                size INTEGER NOT NULL CHECK(size BETWEEN 1 AND 5242880),
                digest TEXT NOT NULL CHECK(length(digest)=64),
                nonce BLOB,
                ciphertext BLOB,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                deleted_at TEXT,
                UNIQUE(ticket_id,digest),
                CHECK((deleted_at IS NULL AND nonce IS NOT NULL AND ciphertext IS NOT NULL) OR
                      (deleted_at IS NOT NULL AND nonce IS NULL AND ciphertext IS NULL))
            )""",
            "CREATE INDEX warranty_attachments_ticket ON warranty_attachments(ticket_id,id)",
            """CREATE TABLE warranty_attachment_audit (
                id INTEGER PRIMARY KEY,
                attachment_id INTEGER NOT NULL REFERENCES warranty_attachments(id),
                actor INTEGER NOT NULL,
                action TEXT NOT NULL CHECK(action IN ('ADD','VIEW','DELETE')),
                evidence TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX warranty_attachment_audit_item ON warranty_attachment_audit(attachment_id,id)",
        ),))

    @classmethod
    def validate_file(cls, filename, mime_type, data):
        if (not isinstance(filename, str) or not 1 <= len(filename) <= 160
                or any(ord(char) < 32 for char in filename)
                or PurePosixPath(filename).name != filename or PureWindowsPath(filename).name != filename):
            raise ValueError("Tên tệp không hợp lệ.")
        suffix = PurePosixPath(filename).suffix.lower()
        if (mime_type not in cls.ALLOWED or suffix not in cls.ALLOWED[mime_type]
                or (mimetypes.guess_type(filename)[0] not in (None, mime_type))):
            raise ValueError("Chỉ nhận ảnh JPEG/PNG/WebP hoặc PDF.")
        if not isinstance(data, bytes) or not 1 <= len(data) <= cls.MAX_BYTES:
            raise ValueError("Tệp cần có kích thước từ 1 byte đến 5 MiB.")
        signatures = {
            "image/jpeg": data.startswith(b"\xff\xd8\xff"),
            "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/webp": len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
            "application/pdf": data.startswith(b"%PDF-"),
        }
        if not signatures[mime_type]:
            raise ValueError("Nội dung tệp không khớp loại đã khai báo.")

    @staticmethod
    def _aad(ticket_id, owner, filename, mime_type, digest):
        return f"bwd-warranty-attachment:v1:{ticket_id}:{owner}:{filename}:{mime_type}:{digest}".encode()

    def add(self, owner, ticket_id, filename, mime_type, data, *, actor):
        if type(owner) is not int or owner <= 0 or type(ticket_id) is not int or ticket_id <= 0:
            raise ValueError("Chủ sở hữu hoặc ticket không hợp lệ.")
        if type(actor) is not int or actor < 0:
            raise ValueError("Actor không hợp lệ.")
        self.validate_file(filename, mime_type, data)
        digest = sha256(data).hexdigest()
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            case = db.execute(
                "SELECT 1 FROM warranty_cases WHERE ticket_id=? AND owner=?", (ticket_id, owner),
            ).fetchone()
            if case is None:
                raise ValueError("Không tìm thấy hồ sơ bảo hành thuộc khách hàng.")
            old = db.execute(
                "SELECT id,deleted_at FROM warranty_attachments WHERE ticket_id=? AND digest=?",
                (ticket_id, digest),
            ).fetchone()
            if old:
                if old["deleted_at"] is not None:
                    raise ValueError("Bằng chứng trùng đã bị xóa khỏi hồ sơ.")
                return old["id"]
            count = db.execute(
                "SELECT COUNT(*) FROM warranty_attachments WHERE ticket_id=? AND deleted_at IS NULL",
                (ticket_id,),
            ).fetchone()[0]
            if count >= self.MAX_PER_TICKET:
                raise ValueError("Mỗi hồ sơ bảo hành nhận tối đa 5 tệp.")
            nonce = os.urandom(12)
            encrypted = self._cipher.encrypt(
                nonce, data, self._aad(ticket_id, owner, filename, mime_type, digest),
            )
            attachment_id = db.execute(
                "INSERT INTO warranty_attachments(ticket_id,owner,filename,mime_type,size,digest,nonce,ciphertext) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (ticket_id, owner, filename, mime_type, len(data), digest, nonce, encrypted),
            ).lastrowid
            db.execute(
                "INSERT INTO warranty_attachment_audit(attachment_id,actor,action,evidence) VALUES (?,?,'ADD',?)",
                (attachment_id, actor, "Encrypted evidence added."),
            )
            return attachment_id

    def list_for_owner(self, owner, ticket_id):
        with closing(self.shop.connect()) as db:
            rows = db.execute(
                "SELECT id,filename,mime_type,size,created_at FROM warranty_attachments "
                "WHERE owner=? AND ticket_id=? AND deleted_at IS NULL ORDER BY id",
                (owner, ticket_id),
            ).fetchall()
            return [dict(row) for row in rows]

    def read_admin(self, attachment_id, *, actor, evidence):
        if (type(attachment_id) is not int or attachment_id <= 0 or type(actor) is not int or actor < 0
                or not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 200):
            raise ValueError("Lý do truy cập bằng chứng không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM warranty_attachments WHERE id=? AND deleted_at IS NULL",
                             (attachment_id,)).fetchone()
            if row is None:
                raise ValueError("Không tìm thấy tệp bằng chứng.")
            data = self._cipher.decrypt(
                row["nonce"], row["ciphertext"],
                self._aad(row["ticket_id"], row["owner"], row["filename"], row["mime_type"], row["digest"]),
            )
            if len(data) != row["size"] or sha256(data).hexdigest() != row["digest"]:
                raise ValueError("Tính toàn vẹn của tệp không hợp lệ.")
            db.execute(
                "INSERT INTO warranty_attachment_audit(attachment_id,actor,action,evidence) "
                "VALUES (?,?,'VIEW',?)", (attachment_id, actor, evidence.strip()),
            )
            return {"filename": row["filename"], "mime_type": row["mime_type"], "data": data}

    def delete_admin(self, attachment_id, *, actor, evidence):
        if (type(attachment_id) is not int or attachment_id <= 0 or type(actor) is not int or actor < 0
                or not isinstance(evidence, str) or not 1 <= len(evidence.strip()) <= 200):
            raise ValueError("Lý do xóa bằng chứng không hợp lệ.")
        with closing(self.shop.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute(
                "UPDATE warranty_attachments SET nonce=NULL,ciphertext=NULL,deleted_at=CURRENT_TIMESTAMP "
                "WHERE id=? AND deleted_at IS NULL", (attachment_id,),
            ).rowcount
            if changed:
                db.execute(
                    "INSERT INTO warranty_attachment_audit(attachment_id,actor,action,evidence) "
                    "VALUES (?,?,'DELETE',?)", (attachment_id, actor, evidence.strip()),
                )
            return bool(changed)
