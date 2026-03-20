"""Vimeo video processing tool for summarization."""

import logging
import re
from typing import Literal

import httpx
from langchain_core.tools import tool

logger = logging.getLogger(__name__)


def extract_vimeo_id(url: str) -> str | None:
    """Extract Vimeo video ID from various URL formats."""
    patterns = [
        r'vimeo\.com/(\d+)',
        r'vimeo\.com/video/(\d+)',
        r'player\.vimeo\.com/video/(\d+)',
        r'vimeo\.com/channels/[\w-]+/(\d+)',
        r'vimeo\.com/groups/[\w-]+/videos/(\d+)',
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


async def get_vimeo_transcript(video_id: str) -> tuple[str, dict] | None:
    """Fetch transcript/captions from Vimeo video."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Get video config to find text tracks
        config_url = f"https://player.vimeo.com/video/{video_id}/config"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Referer': f'https://vimeo.com/{video_id}',
        }

        try:
            response = await client.get(config_url, headers=headers)
            response.raise_for_status()
            config = response.json()

            # Extract video metadata
            video_data = config.get('video', {})
            metadata = {
                'title': video_data.get('title', 'Unknown'),
                'duration': video_data.get('duration', 0),
                'owner': video_data.get('owner', {}).get('name', 'Unknown'),
            }

            # Look for text tracks (captions/subtitles)
            text_tracks = config.get('request', {}).get('text_tracks', [])

            if text_tracks:
                # Prefer English captions
                track = None
                for t in text_tracks:
                    if t.get('lang') == 'en':
                        track = t
                        break
                if not track:
                    track = text_tracks[0]

                # Fetch the caption file
                track_url = track.get('url')
                if track_url:
                    if not track_url.startswith('http'):
                        track_url = f"https://vimeo.com{track_url}"

                    caption_response = await client.get(track_url, headers=headers)
                    caption_response.raise_for_status()

                    # Parse WebVTT or similar format
                    caption_text = caption_response.text
                    # Clean up timestamps and formatting
                    lines = []
                    for line in caption_text.split('\n'):
                        line = line.strip()
                        # Skip timestamps, WEBVTT header, and empty lines
                        if not line or line.startswith('WEBVTT') or '-->' in line or line.isdigit():
                            continue
                        # Skip NOTE lines
                        if line.startswith('NOTE'):
                            continue
                        lines.append(line)

                    transcript = ' '.join(lines)
                    return transcript, metadata

            # No captions available - return metadata only
            return None, metadata

        except httpx.HTTPStatusError as e:
            logger.error(f"[TOOL] Vimeo API error: {e}")
            return None, {}
        except Exception as e:
            logger.error(f"[TOOL] Error fetching Vimeo data: {e}")
            return None, {}


@tool
async def summarize_vimeo_video(
    url: str,
    summary_length: Literal["brief", "medium", "detailed"] = "medium"
) -> dict:
    """Summarize a Vimeo video by extracting its transcript/captions.

    Args:
        url: Vimeo video URL (e.g., https://vimeo.com/123456789)
        summary_length: Level of detail - 'brief', 'medium', or 'detailed'

    Returns:
        Video transcript and metadata for summarization
    """
    logger.info(f"[TOOL] summarize_vimeo_video called: url={url}, length={summary_length}")

    try:
        # Extract video ID
        video_id = extract_vimeo_id(url)
        if not video_id:
            return {"error": "Invalid Vimeo URL. Please provide a valid Vimeo video URL."}

        logger.info(f"[TOOL] Extracted Vimeo video ID: {video_id}")

        # Get transcript
        result = await get_vimeo_transcript(video_id)

        if result is None:
            return {"error": "Could not access Vimeo video. It may be private or restricted."}

        transcript, metadata = result

        if transcript:
            word_count = len(transcript.split())
            logger.info(f"[TOOL] Extracted {word_count} words from Vimeo transcript")

            return {
                "video_id": video_id,
                "url": url,
                "title": metadata.get('title', 'Unknown'),
                "creator": metadata.get('owner', 'Unknown'),
                "duration_seconds": metadata.get('duration', 0),
                "transcript": transcript,
                "word_count": word_count,
                "summary_length": summary_length,
                "has_captions": True
            }
        else:
            # No transcript available
            return {
                "video_id": video_id,
                "url": url,
                "title": metadata.get('title', 'Unknown'),
                "creator": metadata.get('owner', 'Unknown'),
                "duration_seconds": metadata.get('duration', 0),
                "transcript": None,
                "summary_length": summary_length,
                "has_captions": False,
                "note": "This Vimeo video does not have captions/subtitles available. To summarize, download the video and use the video transcription tool."
            }

    except Exception as e:
        logger.exception("[TOOL] Vimeo processing error")
        return {"error": f"Failed to process Vimeo video: {str(e)}"}
