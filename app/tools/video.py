"""Video file processing tool for summarization using Whisper."""

import logging
import tempfile
import os
from typing import Literal
from langchain_core.tools import tool

from app.utils.file_handler import decode_base64_file, get_file_extension

logger = logging.getLogger(__name__)

# Whisper model cache
_whisper_model = None


def get_whisper_model(model_name: str = "base"):
    """Load Whisper model (cached).

    Args:
        model_name: Model size - 'tiny', 'base', 'small', 'medium', 'large'

    Returns:
        Loaded Whisper model
    """
    global _whisper_model

    if _whisper_model is None:
        import whisper
        logger.info(f"[WHISPER] Loading model: {model_name}")
        _whisper_model = whisper.load_model(model_name)
        logger.info("[WHISPER] Model loaded successfully")

    return _whisper_model


def extract_audio_from_video(video_path: str, output_path: str) -> None:
    """Extract audio from video file using pydub.

    Args:
        video_path: Path to video file
        output_path: Path for output audio file (WAV format)
    """
    from pydub import AudioSegment

    logger.info(f"[AUDIO] Extracting audio from: {video_path}")

    # Load video file
    audio = AudioSegment.from_file(video_path)

    # Export as WAV (Whisper works best with WAV)
    audio.export(output_path, format="wav")
    logger.info(f"[AUDIO] Audio extracted: {output_path}")


def transcribe_audio(audio_path: str) -> tuple[str, dict]:
    """Transcribe audio using Whisper.

    Args:
        audio_path: Path to audio file

    Returns:
        Tuple of (transcript_text, metadata)
    """
    model = get_whisper_model()

    logger.info(f"[WHISPER] Transcribing: {audio_path}")
    result = model.transcribe(audio_path)

    metadata = {
        "language": result.get("language", "unknown"),
        "segments": len(result.get("segments", [])),
    }

    return result["text"], metadata


@tool
async def summarize_video(
    file_content: str,
    file_name: str,
    summary_length: Literal["brief", "medium", "detailed"] = "medium"
) -> dict:
    """Summarize an uploaded video file by transcribing its audio content.

    Args:
        file_content: Base64-encoded video file content
        file_name: Original filename with extension (e.g., 'meeting.mp4')
        summary_length: Level of detail - 'brief' (1-2 paragraphs), 'medium' (3-5 paragraphs), or 'detailed' (comprehensive)

    Returns:
        Video transcription with metadata for summarization

    Note:
        Supports common video formats: MP4, WebM, MOV, AVI, MKV
        Maximum recommended file size: 50MB
    """
    logger.info(f"[TOOL] summarize_video called: file={file_name}, length={summary_length}")

    supported_extensions = ['.mp4', '.webm', '.mov', '.avi', '.mkv', '.m4v', '.mp3', '.wav', '.m4a']

    try:
        # Decode the file
        file_bytes = decode_base64_file(file_content)
        extension = get_file_extension(file_name)

        # Check file size (warn if > 50MB)
        file_size_mb = len(file_bytes) / (1024 * 1024)
        logger.info(f"[TOOL] File size: {file_size_mb:.1f} MB, extension: {extension}")

        if file_size_mb > 50:
            logger.warning(f"[TOOL] Large file: {file_size_mb:.1f} MB - processing may be slow")

        if extension not in supported_extensions:
            return {
                "error": f"Unsupported video format: {extension}. Supported formats: {', '.join(supported_extensions)}"
            }

        # Create temporary directory for processing
        with tempfile.TemporaryDirectory(prefix="summarizer_") as tmpdir:
            # Save video to temp file
            video_path = os.path.join(tmpdir, f"video{extension}")
            with open(video_path, 'wb') as f:
                f.write(file_bytes)

            # Check if it's already an audio file
            audio_extensions = ['.mp3', '.wav', '.m4a']
            if extension in audio_extensions:
                audio_path = video_path
            else:
                # Extract audio
                audio_path = os.path.join(tmpdir, "audio.wav")
                extract_audio_from_video(video_path, audio_path)

            # Get audio duration
            from pydub import AudioSegment
            audio = AudioSegment.from_file(audio_path)
            duration_seconds = len(audio) / 1000

            logger.info(f"[TOOL] Audio duration: {duration_seconds:.1f} seconds")

            # Transcribe
            transcript, whisper_meta = transcribe_audio(audio_path)

        if not transcript.strip():
            return {"error": "No speech detected in the video/audio"}

        word_count = len(transcript.split())
        logger.info(f"[TOOL] Transcription complete: {word_count} words")

        return {
            "file_name": file_name,
            "file_type": extension,
            "duration_seconds": int(duration_seconds),
            "transcript": transcript,
            "word_count": word_count,
            "summary_length": summary_length,
            "detected_language": whisper_meta.get("language"),
            "file_size_mb": round(file_size_mb, 1)
        }

    except ValueError as e:
        logger.error(f"[TOOL] Validation error: {e}")
        return {"error": str(e)}
    except Exception as e:
        logger.exception("[TOOL] Video processing error")
        return {"error": f"Failed to process video: {str(e)}"}
