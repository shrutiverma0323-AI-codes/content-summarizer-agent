# CRITICAL: Initialize telemetry BEFORE importing AI frameworks
from application_foundation.aicore import set_aicore_config
from application_foundation.common.telemetry import auto_instrument

set_aicore_config()
auto_instrument()

import logging
import os

import click
import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill

from app.agent_executor import AgentExecutor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "5000"))


@click.command()
@click.option("--host", default=HOST)
@click.option("--port", default=PORT)
def main(host: str, port: int):
    # YouTube video summarization skill
    youtube_skill = AgentSkill(
        id="summarize-youtube",
        name="YouTube Video Summarizer",
        description="Summarize YouTube videos by extracting and analyzing transcripts. Provide a YouTube URL and optional summary length (brief, medium, detailed).",
        tags=["youtube", "video", "summarize", "transcript"],
        examples=[
            "Summarize this YouTube video: https://youtube.com/watch?v=abc123",
            "Give me a brief summary of https://youtu.be/xyz789",
            "What are the key points in this video? https://youtube.com/watch?v=def456",
        ],
    )

    # Vimeo video summarization skill
    vimeo_skill = AgentSkill(
        id="summarize-vimeo",
        name="Vimeo Video Summarizer",
        description="Summarize Vimeo videos by extracting captions/transcripts. Provide a Vimeo URL and optional summary length.",
        tags=["vimeo", "video", "summarize", "transcript"],
        examples=[
            "Summarize this Vimeo video: https://vimeo.com/123456789",
            "What's discussed in https://vimeo.com/video/987654321",
        ],
    )

    # Web page summarization skill
    web_skill = AgentSkill(
        id="summarize-webpage",
        name="Web Page Summarizer",
        description="Summarize content from web pages and articles. Provide a URL to any web page and get a concise summary.",
        tags=["web", "article", "summarize", "url"],
        examples=[
            "Summarize this article: https://example.com/news/article",
            "What's the main point of https://blog.example.com/post",
            "Give me a detailed summary of this page: https://docs.example.com",
        ],
    )

    # Document summarization skill
    document_skill = AgentSkill(
        id="summarize-document",
        name="Document Summarizer",
        description="Summarize uploaded documents including PDF, Word, Excel, PowerPoint, text, markdown, and HTML files. Upload a document (base64 encoded) with its filename.",
        tags=["document", "pdf", "word", "excel", "powerpoint", "summarize"],
        examples=[
            "Summarize this PDF document",
            "What are the key points in this Word document?",
            "Give me a brief overview of this Excel spreadsheet",
            "Summarize the slides in this PowerPoint",
        ],
    )

    # Video file summarization skill
    video_skill = AgentSkill(
        id="summarize-video-file",
        name="Video/Audio File Summarizer",
        description="Transcribe and summarize uploaded video or audio files. Supports MP4, WebM, MOV, AVI, MP3, WAV formats. Upload the file (base64 encoded) with its filename.",
        tags=["video", "audio", "transcribe", "summarize", "mp4", "mp3"],
        examples=[
            "Transcribe and summarize this video recording",
            "What's discussed in this audio file?",
            "Give me a summary of this meeting recording",
        ],
    )

    # Image summarization skill
    image_skill = AgentSkill(
        id="summarize-image",
        name="Image Summarizer",
        description="Analyze and describe uploaded images. Supports JPEG, PNG, GIF, and WebP formats.",
        tags=["image", "jpeg", "png", "analyze", "describe"],
        examples=[
            "What's in this image?",
            "Describe this photo in detail",
            "Summarize the content of this picture",
        ],
    )

    agent_card = AgentCard(
        name="content-summarizer",
        description="An AI agent that summarizes content from various sources including YouTube videos, web pages, documents (PDF, Word, Excel, PowerPoint), images, and video/audio files.",
        url=os.environ.get("AGENT_PUBLIC_URL", f"http://{host}:{port}/"),
        version="1.0.0",
        defaultInputModes=["text", "text/plain", "image/jpeg", "image/png", "image/gif", "image/webp"],
        defaultOutputModes=["text", "text/plain"],
        capabilities=AgentCapabilities(streaming=True, pushNotifications=False),
        skills=[youtube_skill, vimeo_skill, web_skill, document_skill, video_skill, image_skill],
    )

    server = A2AStarletteApplication(
        agent_card=agent_card,
        http_handler=DefaultRequestHandler(
            agent_executor=AgentExecutor(),
            task_store=InMemoryTaskStore(),
        ),
    )

    logger.info(f"Starting Content Summarizer A2A server at http://{host}:{port}")
    uvicorn.run(server.build(), host=host, port=port)


if __name__ == "__main__":
    main()
