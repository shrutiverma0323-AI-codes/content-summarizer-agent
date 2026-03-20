"""Gradio UI for Content Summarizer Agent - Local Testing."""

import logging
import os
import uuid
import base64
import asyncio

import gradio as gr

from app.agent import ContentSummarizerAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize agent
agent = None


def get_agent():
    global agent
    if agent is None:
        agent = ContentSummarizerAgent()
    return agent


async def process_message(message: str, history: list, file=None) -> str:
    """Process a user message and return the agent's response."""
    try:
        # Handle file upload
        if file is not None:
            file_path = file.name if hasattr(file, 'name') else file
            filename = os.path.basename(file_path)

            with open(file_path, "rb") as f:
                file_content = base64.b64encode(f.read()).decode("utf-8")

            # Append file info to message
            message = f"{message}\n\nFilename: {filename}\nFile content (base64): {file_content}"

        context_id = str(uuid.uuid4())
        response_text = ""

        async for item in get_agent().stream(message, context_id):
            if item.get("is_task_complete", False):
                response_text = item.get("content", "")
                break
            elif not item.get("require_user_input", False):
                # Intermediate status update
                pass

        return response_text
    except Exception as e:
        logger.exception("Error processing message")
        return f"Error: {str(e)}"


def chat(message: str, history: list, file=None) -> str:
    """Synchronous wrapper for the async process_message function."""
    return asyncio.run(process_message(message, history, file))


# Create Gradio interface
with gr.Blocks(title="Content Summarizer Agent", theme=gr.themes.Soft()) as demo:
    gr.Markdown("""
    # Content Summarizer Agent

    Summarize content from various sources:
    - **YouTube Videos**: Paste a YouTube URL
    - **Web Pages**: Paste any web page URL
    - **Documents**: Upload PDF, Word, Excel, PowerPoint files
    - **Video/Audio**: Upload MP4, MP3, WAV files

    ### Examples:
    - `Summarize this YouTube video: https://youtube.com/watch?v=...`
    - `Give me a brief summary of https://example.com/article`
    - Upload a PDF and ask: `Summarize this document`
    """)

    chatbot = gr.Chatbot(height=400, label="Chat")

    with gr.Row():
        with gr.Column(scale=4):
            msg = gr.Textbox(
                placeholder="Enter a URL to summarize or ask about an uploaded file...",
                label="Message",
                lines=2
            )
        with gr.Column(scale=1):
            file_upload = gr.File(
                label="Upload File (optional)",
                file_types=[".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".md", ".html",
                           ".mp4", ".webm", ".mov", ".mp3", ".wav"]
            )

    with gr.Row():
        submit_btn = gr.Button("Send", variant="primary")
        clear_btn = gr.Button("Clear")

    def respond(message, chat_history, file):
        if not message.strip() and file is None:
            return "", chat_history, None

        bot_message = chat(message, chat_history, file)
        chat_history.append({"role": "user", "content": message})
        chat_history.append({"role": "assistant", "content": bot_message})
        return "", chat_history, None

    def clear():
        return "", [], None

    submit_btn.click(
        respond,
        inputs=[msg, chatbot, file_upload],
        outputs=[msg, chatbot, file_upload]
    )

    msg.submit(
        respond,
        inputs=[msg, chatbot, file_upload],
        outputs=[msg, chatbot, file_upload]
    )

    clear_btn.click(clear, outputs=[msg, chatbot, file_upload])

if __name__ == "__main__":
    print("\n" + "="*50)
    print("Starting Content Summarizer Agent UI")
    print("="*50)
    print("\nMake sure ANTHROPIC_API_KEY is set:")
    print("  export ANTHROPIC_API_KEY='your-api-key'")
    print("="*50 + "\n")

    demo.launch(server_name="0.0.0.0", server_port=7860, share=False)
