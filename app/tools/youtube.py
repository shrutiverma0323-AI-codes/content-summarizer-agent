"""YouTube video processing tool for summarization."""

import logging
import re
from typing import Literal, Optional
from langchain_core.tools import tool

logger = logging.getLogger(__name__)


def extract_video_id(url: str) -> Optional[str]:
    """Extract video ID from various YouTube URL formats.

    Supports:
    - https://www.youtube.com/watch?v=VIDEO_ID
    - https://youtu.be/VIDEO_ID
    - https://www.youtube.com/embed/VIDEO_ID
    - https://www.youtube.com/v/VIDEO_ID
    """
    patterns = [
        r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/v/)([a-zA-Z0-9_-]{11})',
        r'(?:youtube\.com/watch\?.*v=)([a-zA-Z0-9_-]{11})',
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


async def get_transcript(video_id: str) -> tuple[str, dict]:
    """Fetch transcript for a YouTube video.

    Args:
        video_id: YouTube video ID

    Returns:
        Tuple of (transcript_text, metadata)
    """
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled

    try:
        # Create API instance (new API in v1.x)
        ytt_api = YouTubeTranscriptApi()
        transcript_list = ytt_api.list(video_id)

        # Prefer manual transcripts, then auto-generated
        transcript = None
        language = None

        # Try English first
        try:
            transcript = transcript_list.find_transcript(['en', 'en-US', 'en-GB'])
            language = transcript.language_code
        except NoTranscriptFound:
            # Try auto-generated
            try:
                transcript = transcript_list.find_generated_transcript(['en', 'en-US', 'en-GB'])
                language = f"{transcript.language_code} (auto-generated)"
            except NoTranscriptFound:
                # Get any available transcript
                for t in transcript_list:
                    transcript = t
                    language = t.language_code
                    break

        if not transcript:
            raise NoTranscriptFound(video_id, ['en'], None)

        # Fetch the transcript entries
        entries = transcript.fetch()

        # Combine text entries
        full_text = ' '.join([entry.text for entry in entries])

        # Calculate duration from last entry
        if entries:
            last_entry = entries[-1]
            duration_seconds = last_entry.start + last_entry.duration
        else:
            duration_seconds = 0

        metadata = {
            "language": language,
            "duration_seconds": int(duration_seconds),
            "is_auto_generated": transcript.is_generated,
            "entry_count": len(entries)
        }

        return full_text, metadata

    except TranscriptsDisabled:
        raise ValueError("Transcripts are disabled for this video")
    except NoTranscriptFound:
        raise ValueError("No transcript available for this video")


async def get_video_info(video_id: str) -> dict:
    """Get video metadata using yt-dlp (without downloading).

    Args:
        video_id: YouTube video ID

    Returns:
        Video metadata dictionary
    """
    import yt_dlp

    url = f"https://www.youtube.com/watch?v={video_id}"

    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
        'skip_download': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return {
                "title": info.get('title'),
                "channel": info.get('channel') or info.get('uploader'),
                "duration_seconds": info.get('duration'),
                "view_count": info.get('view_count'),
                "upload_date": info.get('upload_date'),
                "description": info.get('description', '')[:500]  # Truncate long descriptions
            }
    except Exception as e:
        logger.warning(f"Could not fetch video info: {e}")
        return {}


@tool
async def summarize_youtube_video(
    url: str,
    summary_length: Literal["brief", "medium", "detailed"] = "medium"
) -> dict:
    """Summarize a YouTube video by extracting and analyzing its transcript.

    Args:
        url: YouTube video URL (supports youtube.com/watch, youtu.be, and embed formats)
        summary_length: Level of detail - 'brief' (1-2 paragraphs), 'medium' (3-5 paragraphs), or 'detailed' (comprehensive)

    Returns:
        Video transcript with metadata for summarization
    """
    logger.info(f"[TOOL] summarize_youtube_video called: url={url}, length={summary_length}")

    try:
        # Extract video ID
        video_id = extract_video_id(url)
        if not video_id:
            return {"error": f"Invalid YouTube URL: {url}. Please provide a valid YouTube video URL."}

        logger.info(f"[TOOL] Extracted video ID: {video_id}")

        # Get video metadata (non-blocking attempt)
        video_info = await get_video_info(video_id)
        logger.info(f"[TOOL] Video info: title='{video_info.get('title', 'N/A')}'")

        # Get transcript
        transcript, transcript_meta = await get_transcript(video_id)
        logger.info(f"[TOOL] Transcript fetched: {len(transcript)} chars, language={transcript_meta.get('language')}")

        word_count = len(transcript.split())

        return {
            "video_id": video_id,
            "url": url,
            "title": video_info.get("title"),
            "channel": video_info.get("channel"),
            "duration_seconds": video_info.get("duration_seconds") or transcript_meta.get("duration_seconds"),
            "transcript": transcript,
            "word_count": word_count,
            "summary_length": summary_length,
            "transcript_language": transcript_meta.get("language"),
            "is_auto_generated": transcript_meta.get("is_auto_generated", False)
        }

    except ValueError as e:
        logger.error(f"[TOOL] Validation error: {e}")
        return {"error": str(e)}
    except Exception as e:
        logger.exception("[TOOL] YouTube processing error")
        return {"error": f"Failed to process YouTube video: {str(e)}"}
