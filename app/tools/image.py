"""Image processing tools for summarization."""

import base64
import io
import logging
import os
from typing import Literal

from langchain_core.tools import tool

from app.utils.file_handler import decode_base64_file, get_file_extension

logger = logging.getLogger(__name__)

SUPPORTED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
MIME_TYPE_JPEG = 'image/jpeg'

# Max dimensions for Groq vision model (to stay within token limits)
MAX_IMAGE_SIZE = (1024, 1024)


def resize_image(image_bytes: bytes, max_size: tuple = MAX_IMAGE_SIZE) -> bytes:
    """Resize image to fit within max dimensions while maintaining aspect ratio."""
    from PIL import Image

    img = Image.open(io.BytesIO(image_bytes))

    # Convert RGBA to RGB if needed (for JPEG output)
    if img.mode in ('RGBA', 'P'):
        img = img.convert('RGB')

    # Only resize if larger than max
    if img.width > max_size[0] or img.height > max_size[1]:
        img.thumbnail(max_size, Image.Resampling.LANCZOS)
        logger.info(f"[TOOL] Resized image to {img.width}x{img.height}")

    # Save to bytes with compression
    output = io.BytesIO()
    img.save(output, format='JPEG', quality=85, optimize=True)
    output.seek(0)
    return output.read()


def get_vision_llm():
    """Get a vision-capable LLM for image analysis."""
    if os.environ.get("GROQ_API_KEY"):
        from litellm import completion
        return lambda messages: completion(
            model="groq/llama-3.2-11b-vision-preview",
            messages=messages
        )
    elif os.environ.get("ANTHROPIC_API_KEY"):
        from litellm import completion
        return lambda messages: completion(
            model="anthropic/claude-sonnet-4-20250514",
            messages=messages
        )
    elif os.environ.get("OPENAI_API_KEY"):
        from litellm import completion
        return lambda messages: completion(
            model="openai/gpt-4o-mini",
            messages=messages
        )
    else:
        raise ValueError("No vision-capable API key found. Set GROQ_API_KEY, ANTHROPIC_API_KEY, or OPENAI_API_KEY.")


def analyze_image_with_vision(image_base64: str, summary_length: str) -> str:
    """Use vision model to analyze and describe an image."""

    # Build prompt based on summary length
    length_prompts = {
        "brief": "Provide a brief 2-3 sentence description of what you see in this image.",
        "medium": "Provide a detailed description of this image including main subjects, colors, composition, and any text visible. Use 2-3 paragraphs.",
        "detailed": "Provide a comprehensive analysis of this image including: main subjects and their positions, colors and lighting, mood/atmosphere, any text or symbols, background details, and potential context or purpose. Be thorough."
    }

    prompt = length_prompts.get(summary_length, length_prompts["medium"])

    vision_llm = get_vision_llm()

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{MIME_TYPE_JPEG};base64,{image_base64}"
                    }
                },
                {
                    "type": "text",
                    "text": prompt
                }
            ]
        }
    ]

    response = vision_llm(messages)
    return response.choices[0].message.content


@tool
async def summarize_image(
    file_content: str,
    file_name: str,
    summary_length: Literal["brief", "medium", "detailed"] = "medium"
) -> dict:
    """Summarize/describe an uploaded image (JPEG, PNG, GIF, WebP).

    Args:
        file_content: Base64-encoded image content
        file_name: Original filename with extension (e.g., 'photo.jpg')
        summary_length: Level of detail - 'brief' (2-3 sentences), 'medium' (2-3 paragraphs), or 'detailed' (comprehensive)

    Returns:
        Image description and analysis for summarization
    """
    logger.info(f"[TOOL] summarize_image called: file={file_name}, length={summary_length}")

    try:
        # Validate file extension
        extension = get_file_extension(file_name).lower()
        if extension not in SUPPORTED_IMAGE_EXTENSIONS:
            return {
                "error": f"Unsupported image type: {extension}. Supported: JPEG, PNG, GIF, WebP"
            }

        # Decode to validate it's proper base64
        file_bytes = decode_base64_file(file_content)
        original_size = len(file_bytes)
        logger.info(f"[TOOL] Decoded image: {original_size} bytes")

        # Resize/compress image to fit within API limits
        file_bytes = resize_image(file_bytes)
        logger.info(f"[TOOL] Compressed image: {len(file_bytes)} bytes")

        # Encode for the vision API
        image_base64 = base64.b64encode(file_bytes).decode('utf-8')

        # Analyze with vision model
        logger.info("[TOOL] Sending image to vision model for analysis")
        description = analyze_image_with_vision(image_base64, summary_length)

        logger.info(f"[TOOL] Image analysis complete: {len(description)} characters")

        return {
            "file_name": file_name,
            "file_type": extension,
            "image_description": description,
            "summary_length": summary_length,
            "metadata": {
                "original_size_bytes": original_size,
                "processed_size_bytes": len(file_bytes)
            }
        }

    except ValueError as e:
        logger.error(f"[TOOL] Validation error: {e}")
        return {"error": str(e)}
    except Exception as e:
        logger.exception("[TOOL] Image processing error")
        return {"error": f"Failed to process image: {str(e)}"}
