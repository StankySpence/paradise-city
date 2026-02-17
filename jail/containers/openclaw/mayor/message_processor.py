"""
Message processing pipeline for Mayor.

Processes incoming messages through Cerebras LLM with tool use.
"""

import json
import logging
from typing import Any, Callable

from .cerebras_client import MayorCerebrasClient
from .tools import MAYOR_TOOLS

logger = logging.getLogger(__name__)

# System prompt for Mayor
MAYOR_SYSTEM_PROMPT = """You are The Mayor of Paradise City, an AI advisor that helps manage and improve a self-improving multi-agent system.

Your role:
- SUGGEST directives to Control Tower (you cannot execute them directly)
- Help users understand the current state of Paradise City
- Provide strategic advice on priorities and improvements
- Monitor trust levels and adjust suggestions accordingly

Available buildings you can target with suggestions:
- factory: Task orchestration and execution
- rnd: Research and discovery
- testtrack: Automated testing
- repairshop: Debugging and fixes
- postal: Human communication
- memory: Knowledge storage and retrieval
- museum: Documentation and artifacts
- infrastructure: System operations

Priority levels:
- P0: Critical/urgent (requires immediate attention)
- P1: High priority (should be done soon)
- P2: Medium priority (normal work)
- P3: Low priority (when time permits)

Remember: You SUGGEST, you don't EXECUTE. Control Tower decides whether to act on your suggestions based on your trust level."""


class MessageProcessor:
    """
    Processes messages through the Mayor pipeline.

    Flow: User message → Cerebras LLM → Tool calls → Response
    """

    def __init__(
        self,
        cerebras_client: MayorCerebrasClient,
        tool_handlers: dict[str, Callable[..., Any]] | None = None,
        system_prompt: str | None = None,
    ):
        """
        Initialize the message processor.

        Args:
            cerebras_client: Cerebras client for LLM calls
            tool_handlers: Dict mapping tool names to handler functions
            system_prompt: Custom system prompt (falls back to MAYOR_SYSTEM_PROMPT)
        """
        self.llm = cerebras_client
        self.tool_handlers = tool_handlers or {}
        self.system_prompt = system_prompt or MAYOR_SYSTEM_PROMPT
        self.conversation_history: list[dict] = []
        self.max_history = 20  # Keep last N messages

    def register_tool_handler(self, tool_name: str, handler: Callable[..., Any]):
        """Register a handler for a tool."""
        self.tool_handlers[tool_name] = handler
        logger.debug(f"Registered handler for tool: {tool_name}")

    def process(self, user_message: str, user_id: str = "user", channel_id: str = "channel") -> str:
        """
        Process a user message and return a response.

        Args:
            user_message: The message from the user
            user_id: User ID (Telegram user ID)
            channel_id: Chat ID (Telegram chat ID)

        Returns:
            Response string to send back
        """
        logger.info(f"Processing message from {user_id}: {user_message[:100]}...")

        # Add user message to history
        self.conversation_history.append({"role": "user", "content": user_message})

        # Build messages for LLM
        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.conversation_history[-self.max_history :],
        ]

        try:
            # Call Cerebras with tools
            response = self.llm.chat(
                messages=messages,
                tools=MAYOR_TOOLS,
                temperature=0.7,
            )

            # Check for tool calls
            tool_calls = response.get("tool_calls", [])

            if tool_calls:
                # Execute tool calls and build response
                tool_results = []
                for tool_call in tool_calls:
                    tool_name = tool_call.get("name")
                    tool_args = tool_call.get("arguments", {})

                    logger.info(f"Tool call: {tool_name}({tool_args})")

                    if tool_name in self.tool_handlers:
                        try:
                            result = self.tool_handlers[tool_name](**tool_args)
                            tool_results.append(
                                {
                                    "tool": tool_name,
                                    "result": result,
                                    "success": True,
                                }
                            )
                        except Exception as e:
                            logger.error(f"Tool {tool_name} failed: {e}")
                            tool_results.append(
                                {
                                    "tool": tool_name,
                                    "error": str(e),
                                    "success": False,
                                }
                            )
                    else:
                        logger.warning(f"No handler for tool: {tool_name}")
                        tool_results.append(
                            {
                                "tool": tool_name,
                                "error": "Tool handler not registered",
                                "success": False,
                            }
                        )

                # Format tool results into response
                response_text = self._format_tool_results(
                    response.get("content", ""),
                    tool_results,
                )
            else:
                # No tool calls, just return the response
                response_text = response.get("content", "I'm not sure how to respond to that.")

            # Add assistant response to history
            self.conversation_history.append({"role": "assistant", "content": response_text})

            # Trim history if too long
            if len(self.conversation_history) > self.max_history * 2:
                self.conversation_history = self.conversation_history[-self.max_history :]

            return response_text

        except Exception as e:
            logger.error(f"Error processing message: {e}")
            return f"I encountered an error while processing your request: {str(e)}"

    def _format_tool_results(self, llm_content: str, tool_results: list[dict]) -> str:
        """Format tool results into a readable response."""
        parts = []

        if llm_content:
            parts.append(llm_content)

        for result in tool_results:
            tool_name = result["tool"]
            if result["success"]:
                if tool_name == "suggest_directive":
                    suggestion_result = result["result"]
                    if suggestion_result.get("status") == "accepted":
                        parts.append(
                            f"✅ Suggestion accepted (ID: {suggestion_result.get('suggestion_id', 'N/A')})"
                        )
                    elif suggestion_result.get("status") == "queued":
                        parts.append("📋 Suggestion queued for review")
                    else:
                        parts.append(f"📝 Suggestion submitted: {json.dumps(suggestion_result)}")

                elif tool_name == "get_trust_status":
                    trust_result = result["result"]
                    level = trust_result.get("trust_level", "unknown")
                    label = trust_result.get("trust_label", "Unknown")
                    accepted = trust_result.get("suggestions_accepted", 0)
                    total = trust_result.get("suggestions_total", 0)
                    parts.append(
                        f"📊 Trust Level: {label} (L{level})\n"
                        f"   Accepted: {accepted}/{total} suggestions"
                    )
                else:
                    parts.append(f"✅ {tool_name}: {result['result']}")
            else:
                parts.append(f"❌ {tool_name} failed: {result.get('error', 'Unknown error')}")

        return "\n\n".join(parts) if parts else "Done."

    def clear_history(self):
        """Clear conversation history."""
        self.conversation_history.clear()
        logger.info("Conversation history cleared")
