"""Content Summarizer Agent using LangGraph."""

import logging
import os
from dataclasses import dataclass
from typing import AsyncGenerator, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import START, END, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from app.tools.youtube import summarize_youtube_video
from app.tools.documents import summarize_document
from app.tools.video import summarize_video
from app.tools.web import summarize_web_page
from app.tools.image import summarize_image
from app.tools.vimeo import summarize_vimeo_video

logger = logging.getLogger(__name__)


def get_llm():
    """Get the LLM based on environment configuration.

    Priority:
    1. GROQ_API_KEY -> Groq (fast, free tier)
    2. ANTHROPIC_API_KEY -> Anthropic Claude
    3. OPENAI_API_KEY -> OpenAI
    4. Default -> Ollama (local, free)
    """
    if os.environ.get("GROQ_API_KEY"):
        from langchain_litellm import ChatLiteLLM
        logger.info("[AGENT] Using Groq API")
        return ChatLiteLLM(model="groq/llama-3.3-70b-versatile")
    elif os.environ.get("ANTHROPIC_API_KEY"):
        from langchain_anthropic import ChatAnthropic
        logger.info("[AGENT] Using direct Anthropic API")
        return ChatAnthropic(model="claude-sonnet-4-20250514")
    elif os.environ.get("OPENAI_API_KEY"):
        from langchain_litellm import ChatLiteLLM
        logger.info("[AGENT] Using OpenAI")
        return ChatLiteLLM(model="gpt-4o-mini")
    else:
        # Use Ollama (local, free)
        from langchain_litellm import ChatLiteLLM
        logger.info("[AGENT] Using Ollama (local)")
        return ChatLiteLLM(model="ollama/llama3.2")

SYSTEM_PROMPT = """You are a content summarization assistant. Your role is to help users summarize content from various sources including:

1. **YouTube Videos**: Extract and summarize video transcripts
2. **Vimeo Videos**: Extract and summarize video captions/transcripts
3. **Web Pages**: Fetch and summarize web page content
4. **Documents**: Summarize uploaded PDFs, Word docs, Excel files, PowerPoints, and text files
5. **Video/Audio Files**: Transcribe and summarize uploaded video or audio content
6. **Images**: Analyze and describe uploaded images (JPEG, PNG, GIF, WebP)

## How to respond to user requests:

When a user wants to summarize content:
1. Identify the content source from their message (URL or file upload)
2. Use the appropriate tool to extract the content
3. After receiving the extracted content, provide a clear, well-structured summary

## Summary Guidelines by Length:

- **brief**: 1-2 paragraphs covering only the main points
- **medium**: 3-5 paragraphs with key details and supporting information
- **detailed**: Comprehensive coverage including nuances, examples, and full context

## Summary Structure:

For all summaries, include:
- **Overview**: What the content is about (1-2 sentences)
- **Key Points**: Main ideas or takeaways (bullet points)
- **Details**: Supporting information (for medium/detailed)
- **Conclusion**: Final thoughts or recommendations (if applicable)

Always be clear about what type of content you're summarizing and any limitations (e.g., auto-generated transcripts may have errors).
"""


@dataclass
class AgentResponse:
    status: Literal["input_required", "completed", "error"]
    message: str


class ContentSummarizerAgent:
    SUPPORTED_CONTENT_TYPES = [
        "text",
        "text/plain",
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ]

    def __init__(self):
        logger.info("[AGENT] Initializing ContentSummarizerAgent")

        self.tools = [
            summarize_youtube_video,
            summarize_vimeo_video,
            summarize_web_page,
            summarize_document,
            summarize_video,
            summarize_image,
        ]

        logger.info(f"[AGENT] Registered tools: {[t.name for t in self.tools]}")

        self.llm = get_llm().bind_tools(self.tools)
        logger.info("[AGENT] LLM initialized")

        self.graph = self._build_graph()
        logger.info("[AGENT] Agent graph built successfully")

    def _build_graph(self):
        """Build the LangGraph state machine."""
        logger.debug("[AGENT] Building LangGraph state machine")

        tool_node = ToolNode(self.tools)

        async def call_model(state: MessagesState):
            logger.info(f"[GRAPH] call_model: Processing {len(state['messages'])} messages")
            logger.debug(f"[GRAPH] Last message type: {type(state['messages'][-1]).__name__}")

            response = await self.llm.ainvoke(state["messages"])

            logger.info("[GRAPH] call_model: Received response from LLM")
            if hasattr(response, "tool_calls") and response.tool_calls:
                logger.info(f"[GRAPH] LLM requested tool calls: {[tc['name'] for tc in response.tool_calls]}")

            return {"messages": [response]}

        def should_continue(state: MessagesState):
            last_message = state["messages"][-1]
            if hasattr(last_message, "tool_calls") and last_message.tool_calls:
                logger.info("[GRAPH] Routing to 'tools' node")
                return "tools"
            logger.info("[GRAPH] Routing to END")
            return END

        builder = StateGraph(MessagesState)
        builder.add_node("model", call_model)
        builder.add_node("tools", tool_node)
        builder.add_edge(START, "model")
        builder.add_conditional_edges("model", should_continue, {"tools": "tools", END: END})
        builder.add_edge("tools", "model")

        logger.debug("[AGENT] Graph structure: START -> model -> [tools -> model]* -> END")
        return builder.compile()

    async def stream(self, query: str, context_id: str) -> AsyncGenerator[dict, None]:
        """Stream agent responses.

        Args:
            query: User's query
            context_id: Context ID for the conversation

        Yields:
            Response dictionaries with status updates
        """
        logger.info(f"[AGENT] stream() called with context_id={context_id}")
        logger.info(f"[AGENT] Query: {query[:100]}{'...' if len(query) > 100 else ''}")

        yield {"is_task_complete": False, "require_user_input": False, "content": "Processing your request..."}

        try:
            logger.info("[AGENT] Creating message chain with system prompt")
            messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=query)]

            logger.info("[AGENT] Invoking agent graph")
            result = await self.graph.ainvoke({"messages": messages})

            response = result["messages"][-1].content
            logger.info(f"[AGENT] Final response length: {len(response)} characters")
            logger.debug(f"[AGENT] Response preview: {response[:200]}{'...' if len(response) > 200 else ''}")

            yield {"is_task_complete": True, "require_user_input": False, "content": response}
            logger.info("[AGENT] stream() completed successfully")

        except Exception as e:
            logger.exception("[AGENT] Error during stream() execution")
            yield {"is_task_complete": True, "require_user_input": False, "content": f"Error: {e}"}

    def invoke(self, query: str, context_id: str) -> AgentResponse:
        """Synchronous invocation of the agent.

        Args:
            query: User's query
            context_id: Context ID for the conversation

        Returns:
            AgentResponse with status and message
        """
        import asyncio

        logger.info(f"[AGENT] invoke() called with context_id={context_id}")
        logger.info(f"[AGENT] Query: {query[:100]}{'...' if len(query) > 100 else ''}")

        try:
            messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=query)]
            logger.info("[AGENT] Invoking agent graph (sync)")

            result = asyncio.run(self.graph.ainvoke({"messages": messages}))
            response = result["messages"][-1].content

            logger.info(f"[AGENT] invoke() completed, response length: {len(response)}")
            return AgentResponse(status="completed", message=response)

        except Exception as e:
            logger.exception("[AGENT] Error during invoke() execution")
            return AgentResponse(status="error", message=f"Error: {e}")
