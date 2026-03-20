"""Utility functions for handling file operations."""

import base64
import tempfile
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def decode_base64_file(content_b64: str) -> bytes:
    """Decode base64-encoded file content.

    Args:
        content_b64: Base64-encoded file content

    Returns:
        Decoded file bytes

    Raises:
        ValueError: If content is not valid base64
    """
    try:
        return base64.b64decode(content_b64)
    except Exception as e:
        logger.error(f"Failed to decode base64 content: {e}")
        raise ValueError(f"Invalid base64 content: {e}")


def save_temp_file(content: bytes, suffix: str = "", prefix: str = "summarizer_") -> str:
    """Save content to a temporary file.

    Args:
        content: File content as bytes
        suffix: File suffix/extension (e.g., '.pdf')
        prefix: File prefix

    Returns:
        Path to the temporary file
    """
    fd, path = tempfile.mkstemp(suffix=suffix, prefix=prefix)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content)
        logger.debug(f"Saved temp file: {path}")
        return path
    except Exception as e:
        os.close(fd)
        os.unlink(path)
        raise


def cleanup_temp_file(path: str) -> None:
    """Remove a temporary file.

    Args:
        path: Path to the file to remove
    """
    try:
        if os.path.exists(path):
            os.unlink(path)
            logger.debug(f"Cleaned up temp file: {path}")
    except Exception as e:
        logger.warning(f"Failed to cleanup temp file {path}: {e}")


def get_file_extension(filename: str) -> str:
    """Extract file extension from filename.

    Args:
        filename: Original filename

    Returns:
        File extension including dot (e.g., '.pdf')
    """
    _, ext = os.path.splitext(filename)
    return ext.lower()


def get_mime_type_from_extension(extension: str) -> Optional[str]:
    """Get MIME type from file extension.

    Args:
        extension: File extension (with or without dot)

    Returns:
        MIME type string or None if unknown
    """
    ext = extension.lower().lstrip('.')
    mime_types = {
        # Documents
        'pdf': 'application/pdf',
        'doc': 'application/msword',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'xls': 'application/vnd.ms-excel',
        'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'ppt': 'application/vnd.ms-powerpoint',
        'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'txt': 'text/plain',
        'md': 'text/markdown',
        'html': 'text/html',
        'htm': 'text/html',
        # Video
        'mp4': 'video/mp4',
        'webm': 'video/webm',
        'mov': 'video/quicktime',
        'avi': 'video/x-msvideo',
        'mkv': 'video/x-matroska',
        # Audio
        'mp3': 'audio/mpeg',
        'wav': 'audio/wav',
        'm4a': 'audio/mp4',
    }
    return mime_types.get(ext)
