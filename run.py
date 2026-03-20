#!/usr/bin/env python
"""Simple runner for the Content Summarizer Agent with Gradio UI."""

import os
import sys

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Load .env file if exists
from dotenv import load_dotenv
load_dotenv()

# No API key check needed - will use Ollama by default

from app.gradio_ui import demo

if __name__ == "__main__":
    print("Starting Content Summarizer Agent...")
    if os.environ.get("ANTHROPIC_API_KEY"):
        print("Using: Anthropic Claude")
    elif os.environ.get("OPENAI_API_KEY"):
        print("Using: OpenAI")
    else:
        print("Using: Ollama (local) - make sure 'ollama serve' is running")
    print("Open http://localhost:7860 in your browser")
    demo.launch(server_name="0.0.0.0", server_port=7860, share=False)
