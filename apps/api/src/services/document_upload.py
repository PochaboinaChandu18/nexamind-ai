"""
Document upload validation for NexaMind-AI.

Provides file-type validation, size limits, secure filename handling,
and content extraction support for PDF, DOCX, and TXT files.

All validation is pure Python / stdlib where possible; no external
dependencies required for basic checks. Content extraction uses
python-magic-like filename identification only (no pip installs).
"""

import hashlib
import os
import re
from dataclasses import dataclass, field

# Allowed file types and their MIME categories
ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}

# Maximum file sizes (in bytes)
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_PDF_SIZE = 15 * 1024 * 1024  # 15MB for PDFs
MAX_DOCX_SIZE = 10 * 1024 * 1024  # 10MB for DOCX
MAX_TXT_SIZE = 5 * 1024 * 1024  # 5MB for TXT

# Allowed MIME types per extension
ALLOWED_MIME_BY_EXT = {
    ".pdf": ["application/pdf"],
    ".docx": [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    ],
    ".txt": ["text/plain", "text/markdown"],
}

# Maximum content length to extract/preview
MAX_PREVIEW_CHARS = 10000
MAX_PREVIEW_LINES = 100

# Suspicious filename patterns
SUSPICIOUS_PATTERNS = [
    r"\.\./",  # path traversal
    r"[<>&|;`]",  # shell metacharacters
    r"\x00",  # null bytes
]

# Allowed characters in sanitized filenames
SAFE_FILENAME_CHAR_RE = re.compile(r"[^a-zA-Z0-9._-]")


@dataclass
class UploadValidationError:
    """Represents a single validation error during upload."""

    code: str
    message: str
    field: str | None = None

    def to_dict(self) -> dict:
        """Convert to dict for JSON responses."""
        result = {"code": self.code, "message": self.message}
        if self.field:
            result["field"] = self.field
        return result


@dataclass
class UploadValidationResult:
    """Result of document upload validation."""

    valid: bool = True
    errors: list[UploadValidationError] = field(default_factory=list)
    file_hash: str | None = None
    file_size: int | None = None
    mime_type: str | None = None
    suggested_filename: str | None = None
    content_preview: str | None = None
    extracted_text: str | None = None

    def add_error(self, code: str, message: str, field: str | None = None) -> None:
        """Add a validation error."""
        self.errors.append(UploadValidationError(code=code, message=message, field=field))
        self.valid = False

    def set_success(
        self,
        file_hash: str,
        file_size: int,
        mime_type: str,
        suggested_filename: str,
        content_preview: str | None = None,
        extracted_text: str | None = None,
    ) -> None:
        """Mark validation as successful with computed values."""
        self.valid = True
        self.file_hash = file_hash
        self.file_size = file_size
        self.mime_type = mime_type
        self.suggested_filename = suggested_filename
        self.content_preview = content_preview
        self.extracted_text = extracted_text


class DocumentUploadValidator:
    """
    Validator for document uploads.

    Handles:
    - File extension and MIME type validation
    - Size limits per file type
    - Secure filename sanitization
    - Content hash computation
    - Text preview extraction
    """

    def __init__(self, max_size: int = MAX_FILE_SIZE):
        self.max_size = max_size

    def sanitize_filename(self, filename: str) -> str:
        """
        Sanitize a filename for safe storage.

        Removes path traversal patterns and restricts to safe characters.
        Preserves the original extension.
        """
        if not filename:
            return "unknown_file"

        # Check for path traversal
        for pattern in SUSPICIOUS_PATTERNS:
            if re.search(pattern, filename):
                raise ValueError(f"Suspicious filename pattern detected: {filename}")

        # Split into base and extension
        base, ext = os.path.splitext(filename)
        ext = ext.lower()

        # Sanitize the base part - keep alphanumeric, dots, underscores, hyphens
        safe_base = SAFE_FILENAME_CHAR_RE.sub("_", base)

        # Ensure we have a valid extension; default to .unknown if missing
        if ext and ext in ALLOWED_EXTENSIONS:
            safe_ext = ext
        else:
            safe_ext = ".unknown"

        # Reconstruct: if base was empty after sanitization, just use extension
        if not safe_base:
            # Generate a short hash-based name
            return f"file_{hashlib.sha256(filename.encode()).hexdigest()[:8]}{safe_ext}"

        return f"{safe_base}{safe_ext}"

    def validate_extension(self, filename: str) -> tuple[bool, str | None]:
        """
        Validate that the file extension is allowed.

        Returns:
            (is_allowed, mime_type) tuple
        """
        if not filename:
            return False, None

        _, ext = os.path.splitext(filename)
        ext = ext.lower()

        if ext in ALLOWED_EXTENSIONS:
            mime = ALLOWED_MIME_BY_EXT.get(ext, [])[0] if ALLOWED_MIME_BY_EXT.get(ext) else None
            return True, mime

        return False, None

    def validate_size(self, file_size: int, filename: str = "") -> bool:
        """
        Validate that the file size is within allowed limits.

        Uses type-specific limits when extension is known.
        """
        _, ext = os.path.splitext(filename)
        ext = ext.lower()

        if ext == ".pdf":
            return file_size <= MAX_PDF_SIZE
        elif ext == ".docx":
            return file_size <= MAX_DOCX_SIZE
        elif ext == ".txt":
            return file_size <= MAX_TXT_SIZE
        else:
            return file_size <= self.max_size

    def compute_file_hash(self, file_path: str | bytes) -> str:
        """
        Compute SHA-256 hash of a file.

        Used for deduplication and integrity checking.
        """
        sha256 = hashlib.sha256()
        if isinstance(file_path, bytes):
            sha256.update(file_path)
        else:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    sha256.update(chunk)
        return sha256.hexdigest()

    def extract_content_preview(self, file_path: str | bytes) -> tuple[str | None, str | None]:
        """
        Extract a text preview from a document file.

        Returns (preview_text, encoding) or (None, None) if extraction fails.
        Only handles plain text files directly; other types need external tools.
        """
        if isinstance(file_path, bytes):
            data = file_path
        else:
            with open(file_path, "rb") as f:
                data = f.read()

        if not data:
            return None, None

        # Try to decode as text
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text = data.decode("latin-1")
            except Exception:
                return None, None

        # For TXT files, return first N lines
        if file_path.endswith(".txt") if isinstance(file_path, str) else False:
            lines = text.split("\n")[:MAX_PREVIEW_LINES]
            preview = "\n".join(lines)
            return preview[:MAX_PREVIEW_CHARS], "utf-8"

        # For other types, return first N characters
        preview = text[:MAX_PREVIEW_CHARS]
        return preview, "utf-8"

    def validate_upload(
        self,
        filename: str,
        file_size: int,
        content: bytes | None = None,
    ) -> UploadValidationResult:
        """
        Full validation of a document upload.

        Args:
            filename: Original filename from user upload
            file_size: Size of the uploaded file in bytes
            content: Optional file content bytes (for hash and preview extraction)

        Returns:
            UploadValidationResult with valid flag and any errors
        """
        result = UploadValidationResult()

        # Sanitize filename
        try:
            safe_name = self.sanitize_filename(filename)
        except ValueError as e:
            result.add_error("invalid_filename", str(e))
            return result

        # Validate extension
        is_allowed, mime_type = self.validate_extension(filename)
        if not is_allowed:
            result.add_error(
                "invalid_extension",
                f"File type '{filename.split('.')[-1] if '.' in filename else 'unknown'}' is not supported",
                "filename",
            )
            result.suggested_filename = safe_name
            return result

        # Validate size
        if not self.validate_size(file_size, filename):
            max_allowed = (
                MAX_PDF_SIZE
                if self._is_pdf(filename)
                else (
                    MAX_DOCX_SIZE
                    if self._is_docx(filename)
                    else (MAX_TXT_SIZE if self._is_txt(filename) else self.max_size)
                )
            )
            result.add_error(
                "file_too_large",
                f"File size ({file_size / 1024 / 1024:.1f}MB) exceeds maximum allowed "
                f"({max_allowed / 1024 / 1024:.1f}MB)",
                "filename",
            )
            result.suggested_filename = safe_name
            return result

        # Compute file hash if content provided
        if content is not None:
            file_hash = self.compute_file_hash(content)
            assert mime_type is not None
            result.set_success(
                file_hash=file_hash,
                file_size=file_size,
                mime_type=mime_type,
                suggested_filename=safe_name,
            )

            # Extract content preview
            if mime_type == "text/plain" or filename.endswith(".txt"):
                preview, encoding = self.extract_content_preview(content)
                if preview is not None:
                    result.content_preview = preview

        else:
            assert mime_type is not None
            result.set_success(
                file_hash="",
                file_size=file_size,
                mime_type=mime_type,
                suggested_filename=safe_name,
            )

        return result

    def _is_pdf(self, filename: str) -> bool:
        """Check if filename has .pdf extension."""
        return filename.lower().endswith(".pdf")

    def _is_docx(self, filename: str) -> bool:
        """Check if filename has .docx extension."""
        return filename.lower().endswith(".docx")

    def _is_txt(self, filename: str) -> bool:
        """Check if filename has .txt extension."""
        return filename.lower().endswith(".txt")


# Convenience function for quick validation
def quick_validate_upload(
    filename: str,
    file_size: int,
) -> UploadValidationResult:
    """
    Quick validation without content extraction.

    Useful for initial upload checks before content is available.
    """
    validator = DocumentUploadValidator()
    return validator.validate_upload(filename, file_size)


# Example usage patterns (commented out)
#
# validator = DocumentUploadValidator()
# result = validator.validate_upload(
#     filename="report.pdf",
#     file_size=2048000,
#     content=b"%PDF-1.4..."  # first 2KB as example
# )
# if result.valid:
#     print(f"Valid: {result.suggested_filename}, hash={result.file_hash}")
#     print(f"Preview: {result.content_preview[:200]!r}")
