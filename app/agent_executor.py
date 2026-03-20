"""A2A Request Handler for the Content Summarizer Agent."""

import base64
import logging

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import FilePart, InternalError, Part, TaskState, TextPart, UnsupportedOperationError
from a2a.utils import new_agent_text_message, new_task
from a2a.utils.errors import ServerError

from app.agent import ContentSummarizerAgent

logger = logging.getLogger(__name__)


def extract_files_from_message(context: RequestContext) -> list[dict]:
    """Extract file data from message parts."""
    files = []
    if not context.message or not context.message.parts:
        return files

    for part in context.message.parts:
        if isinstance(part.root, FilePart):
            file_part = part.root
            file_data = file_part.file
            if hasattr(file_data, 'bytes') and file_data.bytes:
                files.append({
                    "name": file_data.name or "unnamed_file",
                    "mime_type": file_data.mime_type or "application/octet-stream",
                    "content": base64.b64encode(file_data.bytes).decode('utf-8')
                })
            elif hasattr(file_data, 'uri') and file_data.uri:
                files.append({
                    "name": file_data.name or "unnamed_file",
                    "mime_type": file_data.mime_type or "application/octet-stream",
                    "uri": file_data.uri
                })
    return files


class AgentExecutor(AgentExecutor):
    def __init__(self):
        logger.info("[EXECUTOR] Initializing AgentExecutor")
        self.agent = ContentSummarizerAgent()
        logger.info("[EXECUTOR] AgentExecutor initialized successfully")

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        logger.info("[EXECUTOR] execute() called")

        # Get text input
        query = context.get_user_input()
        logger.info(f"[EXECUTOR] User input: {query[:100]}{'...' if len(query) > 100 else ''}")

        # Extract any uploaded files
        files = extract_files_from_message(context)
        if files:
            logger.info(f"[EXECUTOR] Found {len(files)} uploaded file(s)")
            # Append file info to query for the agent
            for f in files:
                file_info = f"\n\n[Uploaded file: {f['name']}, type: {f['mime_type']}]"
                if 'content' in f:
                    file_info += f"\n[File content (base64): {f['content'][:100]}...]"
                query += file_info
                logger.info(f"[EXECUTOR] Added file to query: {f['name']}")

        task = context.current_task
        if not task:
            logger.info("[EXECUTOR] Creating new task")
            task = new_task(context.message)
            await event_queue.enqueue_event(task)
            logger.info(f"[EXECUTOR] New task created: task_id={task.id}, context_id={task.context_id}")
        else:
            logger.info(f"[EXECUTOR] Using existing task: task_id={task.id}, context_id={task.context_id}")

        updater = TaskUpdater(event_queue, task.id, task.context_id)
        logger.info("[EXECUTOR] Starting agent stream")

        try:
            iteration = 0
            async for item in self.agent.stream(query, task.context_id):
                iteration += 1
                is_complete = item.get("is_task_complete", False)
                requires_input = item.get("require_user_input", False)
                content_preview = item.get("content", "")[:50]

                logger.info(f"[EXECUTOR] Stream iteration {iteration}: complete={is_complete}, requires_input={requires_input}")
                logger.debug(f"[EXECUTOR] Content preview: {content_preview}...")

                if not is_complete and not requires_input:
                    logger.info("[EXECUTOR] Updating task status to 'working'")
                    await updater.update_status(
                        TaskState.working,
                        new_agent_text_message(item["content"], task.context_id, task.id),
                    )
                elif requires_input:
                    logger.info("[EXECUTOR] Updating task status to 'input_required'")
                    await updater.update_status(
                        TaskState.input_required,
                        new_agent_text_message(item["content"], task.context_id, task.id),
                        final=True,
                    )
                    break
                else:
                    logger.info("[EXECUTOR] Task complete, adding artifact")
                    await updater.add_artifact([Part(root=TextPart(text=item["content"]))], name="summary_result")
                    await updater.complete()
                    logger.info("[EXECUTOR] Task completed successfully")
                    break

        except Exception as e:
            logger.exception("[EXECUTOR] Agent execution error")
            raise ServerError(error=InternalError()) from e

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        logger.info("[EXECUTOR] cancel() called - operation not supported")
        raise ServerError(error=UnsupportedOperationError())
