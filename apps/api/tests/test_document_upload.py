"""
Unit tests for document upload validation.
Tests file type validation, size limits, filename sanitization, and content extraction.
"""

import hashlib

import pytest

from src.services.document_upload import (
    ALLOWED_EXTENSIONS,
    MAX_DOCX_SIZE,
    MAX_PDF_SIZE,
    MAX_TXT_SIZE,
    DocumentUploadValidator,
    UploadValidationError,
    UploadValidationResult,
    quick_validate_upload,
)


@pytest.fixture
def validator():
    """Create a document upload validator for testing."""
    return DocumentUploadValidator()


def test_allowed_extensions():
    """Test that allowed extensions are defined."""
    assert ".pdf" in ALLOWED_EXTENSIONS
    assert ".docx" in ALLOWED_EXTENSIONS
    assert ".txt" in ALLOWED_EXTENSIONS
    assert ".exe" not in ALLOWED_EXTENSIONS


def test_sanitize_filename_basic(validator):
    """Test basic filename sanitization."""
    result = validator.sanitize_filename("test.txt")
    assert result == "test.txt"


def test_sanitize_filename_path_traversal(validator):
    """Test that path traversal raises ValueError."""
    with pytest.raises(ValueError):
        validator.sanitize_filename("../etc/passwd.txt")


def test_sanitize_filename_shell_metacharacters(validator):
    """Test that shell metacharacters raise ValueError."""
    with pytest.raises(ValueError):
        validator.sanitize_filename("test;rm.txt")


def test_sanitize_filename_null_byte(validator):
    """Test that null bytes raise ValueError."""
    with pytest.raises(ValueError):
        validator.sanitize_filename("test\x00.txt")


def test_sanitize_filename_unsafe_chars(validator):
    """Test that unsafe characters are replaced."""
    result = validator.sanitize_filename("my file (1).txt")
    assert " " not in result
    assert "(" not in result


def test_sanitize_filename_unknown_extension(validator):
    """Test that unknown extensions get .unknown."""
    result = validator.sanitize_filename("test.exe")
    assert result.endswith(".unknown")


def test_sanitize_filename_empty(validator):
    """Test that empty filename returns unknown_file."""
    result = validator.sanitize_filename("")
    assert result == "unknown_file"


def test_validate_extension_allowed(validator):
    """Test that allowed extensions validate."""
    is_allowed, mime = validator.validate_extension("test.pdf")
    assert is_allowed is True
    assert mime == "application/pdf"

    is_allowed, mime = validator.validate_extension("test.docx")
    assert is_allowed is True

    is_allowed, mime = validator.validate_extension("test.txt")
    assert is_allowed is True
    assert mime == "text/plain"


def test_validate_extension_disallowed(validator):
    """Test that disallowed extensions fail."""
    is_allowed, mime = validator.validate_extension("test.exe")
    assert is_allowed is False
    assert mime is None


def test_validate_size_pdf(validator):
    """Test PDF size validation."""
    assert validator.validate_size(1024, "test.pdf") is True
    assert validator.validate_size(MAX_PDF_SIZE, "test.pdf") is True
    assert validator.validate_size(MAX_PDF_SIZE + 1, "test.pdf") is False


def test_validate_size_txt(validator):
    """Test TXT size validation."""
    assert validator.validate_size(1024, "test.txt") is True
    assert validator.validate_size(MAX_TXT_SIZE, "test.txt") is True
    assert validator.validate_size(MAX_TXT_SIZE + 1, "test.txt") is False


def test_validate_size_docx(validator):
    """Test DOCX size validation."""
    assert validator.validate_size(1024, "test.docx") is True
    assert validator.validate_size(MAX_DOCX_SIZE, "test.docx") is True
    assert validator.validate_size(MAX_DOCX_SIZE + 1, "test.docx") is False


def test_compute_file_hash_bytes(validator):
    """Test computing file hash from bytes."""
    content = b"Hello, World!"
    expected = hashlib.sha256(content).hexdigest()
    result = validator.compute_file_hash(content)
    assert result == expected


def test_extract_content_preview_txt(validator):
    """Test content preview extraction for TXT."""
    content = b"Line 1\nLine 2\nLine 3"
    preview, encoding = validator.extract_content_preview(content)
    assert preview is not None
    assert encoding == "utf-8"
    assert "Line 1" in preview


def test_extract_content_preview_empty(validator):
    """Test content preview for empty content."""
    preview, encoding = validator.extract_content_preview(b"")
    assert preview is None
    assert encoding is None


def test_validate_upload_success_with_content(validator):
    """Test successful upload validation with content."""
    content = b"Hello, World!"
    result = validator.validate_upload("test.txt", len(content), content=content)

    assert result.valid is True
    assert result.file_size == len(content)
    assert result.mime_type == "text/plain"
    assert result.file_hash == hashlib.sha256(content).hexdigest()
    assert result.suggested_filename == "test.txt"
    assert result.content_preview is not None
    assert result.errors == []


def test_validate_upload_success_without_content(validator):
    """Test successful upload validation without content."""
    result = validator.validate_upload("test.txt", 1024)

    assert result.valid is True
    assert result.file_size == 1024
    assert result.mime_type == "text/plain"
    assert result.file_hash == ""
    assert result.suggested_filename == "test.txt"


def test_validate_upload_invalid_extension(validator):
    """Test upload validation rejects invalid extension."""
    result = validator.validate_upload("test.exe", 1024)

    assert result.valid is False
    assert len(result.errors) > 0
    assert result.errors[0].code == "invalid_extension"


def test_validate_upload_file_too_large(validator):
    """Test upload validation rejects oversized files."""
    result = validator.validate_upload("test.txt", MAX_TXT_SIZE + 1000)

    assert result.valid is False
    assert len(result.errors) > 0
    assert result.errors[0].code == "file_too_large"


def test_validate_upload_suspicious_filename(validator):
    """Test upload validation rejects suspicious filenames."""
    result = validator.validate_upload("../evil.txt", 1024)

    assert result.valid is False
    assert len(result.errors) > 0
    assert result.errors[0].code == "invalid_filename"


def test_quick_validate_upload():
    """Test quick validation convenience function."""
    result = quick_validate_upload("test.pdf", 1024)
    assert result.valid is True
    assert result.mime_type == "application/pdf"


def test_upload_validation_result_add_error():
    """Test UploadValidationResult.add_error()."""
    result = UploadValidationResult()
    assert result.valid is True  # default
    result.add_error("test_error", "Test message", "field1")
    assert result.valid is False
    assert len(result.errors) == 1
    assert result.errors[0].code == "test_error"
    assert result.errors[0].message == "Test message"
    assert result.errors[0].field == "field1"


def test_upload_validation_result_set_success():
    """Test UploadValidationResult.set_success()."""
    result = UploadValidationResult()
    result.set_success(
        file_hash="abc123",
        file_size=1024,
        mime_type="text/plain",
        suggested_filename="test.txt",
        content_preview="preview",
        extracted_text="text",
    )
    assert result.valid is True
    assert result.file_hash == "abc123"
    assert result.file_size == 1024
    assert result.mime_type == "text/plain"
    assert result.suggested_filename == "test.txt"
    assert result.content_preview == "preview"
    assert result.extracted_text == "text"


def test_upload_validation_error_to_dict():
    """Test UploadValidationError.to_dict()."""
    error = UploadValidationError(code="test", message="msg", field="f")
    d = error.to_dict()
    assert d["code"] == "test"
    assert d["message"] == "msg"
    assert d["field"] == "f"

    error_no_field = UploadValidationError(code="test2", message="msg2")
    d2 = error_no_field.to_dict()
    assert "field" not in d2


def test_sanitize_filename_preserves_extension(validator):
    """Test that sanitize_filename preserves valid extensions."""
    result = validator.sanitize_filename("report.pdf")
    assert result == "report.pdf"


def test_sanitize_filename_replaces_unsafe(validator):
    """Test that unsafe chars in base name are replaced."""
    result = validator.sanitize_filename("my file@#$.txt")
    assert "@" not in result
    assert "#" not in result
    assert "$" not in result


def test_validate_upload_pdf_mime_type(validator):
    """Test that PDF gets correct MIME type."""
    result = validator.validate_upload("document.pdf", 1024)
    assert result.mime_type == "application/pdf"


def test_validate_upload_docx_mime_type(validator):
    """Test that DOCX gets correct MIME type."""
    result = validator.validate_upload("document.docx", 1024)
    assert (
        result.mime_type
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
