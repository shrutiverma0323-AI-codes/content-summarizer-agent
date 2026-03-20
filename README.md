# Content Summarizer Agent

An AI-powered agent that summarizes content from multiple sources including YouTube videos, web pages, documents, images, and video/audio files. Built with LangGraph for orchestration and A2A (Agent-to-Agent) protocol for interoperability.

## 🎯 Problem Statement

Manually extracting insights from diverse content sources (videos, web pages, documents, media files) is time-consuming. This agent automates the process by:
- **Automatically detecting** content type from URLs or file uploads
- **Extracting** relevant text/transcripts using specialized tools
- **Summarizing** content with configurable detail levels (brief/medium/detailed)

## 🚀 What's New (Compared to [text-summarization-langchain](https://github.com/shrutiverma0323-AI-codes/text-summarization-langchain))

This project is an **evolution** of my previous learning project. Here's what's different:

| Feature | Previous (text-summarization-langchain) | This Project (content-summarizer-agent) |
|---------|----------------------------------------|----------------------------------------|
| **Architecture** | Simple Streamlit app | LangGraph agentic workflow + A2A protocol server |
| **Content Sources** | YouTube + Web pages only | YouTube, Vimeo, Web, PDFs, DOCX, XLSX, PPTX, Images, Video/Audio |
| **LLM Integration** | Groq only (hardcoded) | Multi-provider: Groq → Anthropic → OpenAI → Ollama (fallback chain) |
| **Image Support** | ❌ None | ✅ Vision LLM analysis (Claude/GPT-4o/Llama Vision) |
| **Video/Audio** | ❌ None | ✅ Whisper transcription for uploaded media |
| **Document Types** | ❌ None | ✅ PDF, Word, Excel, PowerPoint, HTML, Markdown |
| **Vimeo Support** | ❌ None | ✅ Vimeo transcript extraction |
| **Summary Length** | Fixed ~300 words | Configurable: brief/medium/detailed |
| **Deployment** | Local Streamlit only | Docker, SAP App Foundation, A2A protocol compliant |
| **Enterprise Ready** | ❌ Learning demo | ✅ SAP Joule integration, JWT auth, containerized |
| **Tool Architecture** | Monolithic chains | Modular tools with automatic routing |

### Key Improvements

1. **Agentic Architecture**: Uses LangGraph state machine instead of simple chains - the LLM decides which tool to use based on input

2. **6 Specialized Tools** (vs 2 loaders):
   - `summarize_youtube_video` - YouTube transcript extraction
   - `summarize_vimeo_video` - Vimeo caption extraction
   - `summarize_web_page` - Web scraping with content filtering
   - `summarize_document` - Multi-format document processing
   - `summarize_video_audio` - Whisper-based transcription
   - `analyze_image` - Vision model analysis

3. **Enterprise Integration**: A2A protocol for agent-to-agent communication, SAP App Foundation deployment

4. **Robust Content Extraction**:
   - Multiple YouTube URL format support
   - Language-aware transcript selection
   - HTML content filtering (removes nav, ads, footers)
   - Dual PDF extraction (pypdf + pdfplumber fallback)

![Demo Screenshot](Screenshot%202026-03-16%20at%208.32.36%20PM.png)

## Features

- **YouTube Video Summarization** - Extract and summarize transcripts from YouTube videos
- **Web Page Summarization** - Fetch and summarize content from any web page or article
- **Document Summarization** - Process PDFs, Word docs, Excel files, PowerPoints, text, and HTML
- **Image Analysis** - Analyze and describe images using vision models (JPEG, PNG, GIF, WebP)
- **Video/Audio Transcription** - Transcribe and summarize uploaded media files using Whisper

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         A2A Client                              │
│                    (Web UI / API Client)                        │
└─────────────────────────┬───────────────────────────────────────┘
                          │ HTTP/A2A Protocol
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                      A2A Server Layer                           │
│  ┌─────────────┐  ┌──────────────────┐  ┌──────────────────┐   │
│  │  main.py    │  │ agent_executor.py │  │   Agent Card     │   │
│  │ (Starlette) │  │ (Request Handler) │  │   (Metadata)     │   │
│  └─────────────┘  └──────────────────┘  └──────────────────┘   │
└─────────────────────────┬───────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                     LangGraph Agent                             │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    agent.py                              │   │
│  │  ┌──────────┐    ┌──────────────┐    ┌──────────────┐   │   │
│  │  │   LLM    │───▶│  Tool Router │───▶│   Response   │   │   │
│  │  │ (Groq/   │    │  (Conditional│    │   Generator  │   │   │
│  │  │ Anthropic│    │   Edges)     │    │              │   │   │
│  │  │ /OpenAI) │    └──────────────┘    └──────────────┘   │   │
│  │  └──────────┘                                            │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────┬───────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Tools Layer                                 │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐   │
│  │  YouTube   │ │    Web     │ │  Documents │ │   Image    │   │
│  │  Tool      │ │    Tool    │ │    Tool    │ │   Tool     │   │
│  │            │ │            │ │            │ │            │   │
│  │ transcript │ │ beautifulsoup│ │ pypdf    │ │ PIL +      │   │
│  │ api        │ │ markdownify│ │ python-docx│ │ Vision LLM │   │
│  └────────────┘ └────────────┘ └────────────┘ └────────────┘   │
│  ┌────────────┐                                                 │
│  │   Video    │                                                 │
│  │   Tool     │                                                 │
│  │            │                                                 │
│  │  Whisper   │                                                 │
│  └────────────┘                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Project Structure

```
content-summarizer-agent/
├── app/
│   ├── main.py              # A2A server entry point & agent card definition
│   ├── agent.py             # LangGraph agent with tool binding
│   ├── agent_executor.py    # A2A request handler & file extraction
│   ├── tools/
│   │   ├── youtube.py       # YouTube transcript extraction
│   │   ├── web.py           # Web page fetching & parsing
│   │   ├── documents.py     # Document parsing (PDF, Office, HTML)
│   │   ├── video.py         # Video/audio transcription (Whisper)
│   │   └── image.py         # Image analysis with vision models
│   └── utils/
│       └── file_handler.py  # Base64 encoding/decoding utilities
├── joule/                   # SAP Joule DTA configuration
├── app.yaml                 # SAP App Foundation workload config
├── Dockerfile               # Container build configuration
├── requirements.txt         # Python dependencies
├── .env                     # Environment variables (API keys)
└── .gitignore
```

## Supported Content Types

| Category | Formats |
|----------|---------|
| **YouTube** | youtube.com, youtu.be URLs |
| **Web Pages** | Any HTTP/HTTPS URL |
| **Documents** | PDF, DOCX, XLSX, PPTX, TXT, MD, HTML |
| **Images** | JPEG, PNG, GIF, WebP |
| **Video** | MP4, WebM, MOV, AVI, MKV |
| **Audio** | MP3, WAV, M4A |

## Quick Start

### Prerequisites

- Python 3.12+
- FFmpeg (for audio/video processing)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/shrutiverma0323-AI-codes/content-summarizer-agent.git
   cd content-summarizer-agent
   ```

2. **Create virtual environment**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   pip install Pillow  # For image processing
   ```

4. **Configure environment variables**

   Create a `.env` file in the project root:
   ```bash
   # Choose ONE of the following LLM providers:

   # Option 1: Groq (Recommended - Fast & Free tier available)
   GROQ_API_KEY=your-groq-api-key

   # Option 2: Anthropic Claude
   # ANTHROPIC_API_KEY=your-anthropic-api-key

   # Option 3: OpenAI
   # OPENAI_API_KEY=your-openai-api-key

   # If none are set, falls back to Ollama (local, requires Ollama running)
   ```

5. **Run the agent**
   ```bash
   python app/main.py
   ```

   The server starts at `http://localhost:5000`

### Getting API Keys

| Provider | URL | Free Tier |
|----------|-----|-----------|
| **Groq** | [console.groq.com](https://console.groq.com) | Yes - 30 req/min |
| **Anthropic** | [console.anthropic.com](https://console.anthropic.com) | Requires credits |
| **OpenAI** | [platform.openai.com](https://platform.openai.com) | Requires credits |

## How to Run

### Option 1: Run Locally (Development)

```bash
# Step 1: Navigate to project directory
cd content-summarizer-agent

# Step 2: Activate virtual environment
source .venv/bin/activate  # Linux/Mac
# OR
.venv\Scripts\activate     # Windows

# Step 3: Set your API key (choose one)
export GROQ_API_KEY=your-groq-api-key        # Linux/Mac
# OR
set GROQ_API_KEY=your-groq-api-key           # Windows CMD
# OR
$env:GROQ_API_KEY="your-groq-api-key"        # Windows PowerShell

# Step 4: Run the server
python app/main.py

# Server will start at http://localhost:5000
```

### Option 2: Run with Custom Host/Port

```bash
python app/main.py --host 0.0.0.0 --port 8080
```

### Option 3: Run with Docker

```bash
# Build the image
docker build -t content-summarizer-agent .

# Run the container
docker run -p 5000:5000 -e GROQ_API_KEY=your-key content-summarizer-agent
```

### Option 4: Run with Docker Compose

Create a `docker-compose.yml`:
```yaml
version: '3.8'
services:
  agent:
    build: .
    ports:
      - "5000:5000"
    environment:
      - GROQ_API_KEY=${GROQ_API_KEY}
    restart: unless-stopped
```

Then run:
```bash
docker-compose up -d
```

### Verify the Server is Running

```bash
# Check agent card
curl http://localhost:5000/.well-known/agent.json

# Test with a simple request
curl -X POST http://localhost:5000/ \
  -H "Content-Type: application/json" \
  -d '{"message": {"parts": [{"text": "Hello"}]}}'
```

### Troubleshooting

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` |
| `GROQ_API_KEY not found` | Set the environment variable or add to `.env` file |
| `FFmpeg not found` | Install FFmpeg: `brew install ffmpeg` (Mac) or `apt install ffmpeg` (Linux) |
| `Port 5000 in use` | Use different port: `python app/main.py --port 8080` |

## Usage Examples

### YouTube Video
```
Summarize this YouTube video: https://youtube.com/watch?v=dQw4w9WgXcQ
```

### Web Page
```
Give me a brief summary of https://example.com/article
```

### Document (via A2A client with file upload)
```
Summarize this PDF document
[Attach file]
```

### Image
```
What's in this image?
[Attach image]
```

## API Endpoints

The agent exposes A2A protocol endpoints:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/.well-known/agent.json` | GET | Agent card with capabilities |
| `/` | POST | Send message to agent |
| `/tasks/{task_id}` | GET | Get task status |

### Example API Request

```bash
curl -X POST http://localhost:5000/ \
  -H "Content-Type: application/json" \
  -d '{
    "message": {
      "parts": [
        {
          "text": "Summarize this video: https://youtube.com/watch?v=abc123"
        }
      ]
    }
  }'
```

## LLM Provider Configuration

The agent automatically selects the LLM provider based on environment variables:

| Priority | Environment Variable | Model Used |
|----------|---------------------|------------|
| 1 | `GROQ_API_KEY` | Llama 3.3 70B (text), Llama 3.2 11B Vision (images) |
| 2 | `ANTHROPIC_API_KEY` | Claude Sonnet |
| 3 | `OPENAI_API_KEY` | GPT-4o Mini |
| 4 | (none) | Ollama Llama 3.2 (local) |

## Docker Deployment

### Build
```bash
docker build -t content-summarizer-agent .
```

### Run
```bash
docker run -p 5000:5000 \
  -e GROQ_API_KEY=your-key \
  content-summarizer-agent
```

## Summary Length Options

All summarization tools support three detail levels:

| Level | Description |
|-------|-------------|
| `brief` | 1-2 paragraphs, main points only |
| `medium` | 3-5 paragraphs, key details included |
| `detailed` | Comprehensive coverage with examples |

## Resource Requirements

Due to Whisper transcription for video/audio processing:

| Resource | Request | Limit |
|----------|---------|-------|
| Memory | 1Gi | 4Gi |
| CPU | 500m | 2000m |

## Tech Stack

- **Framework**: LangGraph + A2A SDK
- **LLM Integration**: LiteLLM (multi-provider support)
- **Web Server**: Starlette + Uvicorn
- **Document Processing**: pypdf, python-docx, openpyxl, python-pptx
- **Web Scraping**: BeautifulSoup, markdownify
- **Transcription**: OpenAI Whisper
- **Image Processing**: Pillow + Vision LLMs

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) for details.
