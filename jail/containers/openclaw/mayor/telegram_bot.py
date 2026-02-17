"""
Telegram bot for Mayor - receives messages and sends responses.

Uses python-telegram-bot with long polling for updates.
"""

import asyncio
import logging
import os
import threading
from typing import Callable, Optional

from telegram import Bot, Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

# Parse allowed chat IDs from env var (comma-separated)
_ALLOWED_CHAT_IDS_STR = os.environ.get("ALLOWED_CHAT_IDS", "")
ALLOWED_CHAT_IDS = set()
if _ALLOWED_CHAT_IDS_STR:
    ALLOWED_CHAT_IDS = {chat_id.strip() for chat_id in _ALLOWED_CHAT_IDS_STR.split(",") if chat_id.strip()}

# Telegram message length limit
MAX_MESSAGE_LENGTH = 4096


class MayorTelegramBot:
    """
    Telegram bot that receives messages and routes them to Mayor for processing.

    Uses long polling — no webhooks or external URLs needed.
    """

    def __init__(
        self,
        on_message_callback: Callable[[str, str, str], str],
        bot_token: Optional[str] = None,
    ):
        """
        Initialize the Telegram bot.

        Args:
            on_message_callback: Function(user_id, channel_id, message) -> response
            bot_token: Telegram bot token from @BotFather, defaults to env var
        """
        self.bot_token = bot_token or TELEGRAM_BOT_TOKEN

        if not self.bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN required")

        self.on_message = on_message_callback
        self._application: Optional[Application] = None
        self._thread: Optional[threading.Thread] = None

        logger.info("MayorTelegramBot initialized")

    def _build_application(self) -> Application:
        """Build the telegram Application with handlers."""
        app = Application.builder().token(self.bot_token).build()

        # /start command
        app.add_handler(CommandHandler("start", self._handle_start))

        # /status command — quick trust check
        app.add_handler(CommandHandler("status", self._handle_status))

        # All text messages
        app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_message)
        )

        # Error handler
        app.add_error_handler(self._handle_error)

        return app

    async def _handle_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command."""
        user = update.effective_user
        logger.info(f"/start from {user.id} ({user.first_name})")
        await update.message.reply_text(
            "I'm The Mayor of Paradise City.\n"
            "Send me a message and I'll help manage the city.\n\n"
            "Try: \"what's the trust status?\" or \"suggest improving the factory\""
        )

    async def _handle_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command — shortcut for trust status."""
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)

        logger.info(f"/status from {user_id}")

        try:
            # Wrap LLM inference in thread to avoid blocking event loop
            response = await asyncio.to_thread(
                self.on_message, user_id, chat_id, "what is the current trust status?"
            )
            await self._send_long_message(update, response)
        except Exception as e:
            logger.exception(f"Error handling /status from user {user_id}: {e}")
            await update.message.reply_text("An error occurred while processing your request.")

    async def _handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle incoming text messages."""
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        text = update.message.text

        if not text:
            return

        # Access control check
        if ALLOWED_CHAT_IDS and chat_id not in ALLOWED_CHAT_IDS:
            logger.warning(f"Rejected message from unauthorized chat_id: {chat_id} (user: {user_id})")
            return

        logger.info(f"Message from {user_id} in {chat_id}: {text[:100]}...")

        # Send "typing" indicator
        await update.effective_chat.send_action("typing")

        try:
            # Wrap LLM inference in thread to avoid blocking event loop
            response = await asyncio.to_thread(self.on_message, user_id, chat_id, text)
            # Handle Telegram's 4096 character limit
            await self._send_long_message(update, response)
        except Exception as e:
            logger.exception(f"Error processing message from user {user_id}: {e}")
            await update.message.reply_text("An error occurred while processing your request.")

    async def _handle_error(self, update: object, context: ContextTypes.DEFAULT_TYPE):
        """Log errors."""
        logger.error(f"Telegram error: {context.error}")

    async def _send_long_message(self, update: Update, text: str):
        """
        Send a message, splitting if it exceeds Telegram's length limit.
        Telegram has a 4096 character limit per message.
        """
        if len(text) <= MAX_MESSAGE_LENGTH:
            await update.message.reply_text(text)
            return

        # Split into chunks at word boundaries when possible
        chunks = []
        while text:
            if len(text) <= MAX_MESSAGE_LENGTH:
                chunks.append(text)
                break

            # Try to find a good split point (newline preferred, then space)
            split_point = text.rfind('\n', 0, MAX_MESSAGE_LENGTH)
            if split_point == -1:
                split_point = text.rfind(' ', 0, MAX_MESSAGE_LENGTH)
            if split_point == -1:
                split_point = MAX_MESSAGE_LENGTH

            chunks.append(text[:split_point])
            text = text[split_point:].lstrip()

        # Send chunks
        for i, chunk in enumerate(chunks):
            await update.message.reply_text(chunk)
            # Small delay between messages to avoid rate limiting
            if i < len(chunks) - 1:
                await asyncio.sleep(0.1)

    def start(self, blocking: bool = True):
        """
        Start the Telegram bot.

        Args:
            blocking: If True, blocks the current thread. If False, runs in background thread.
        """
        if blocking:
            logger.info("Starting Telegram bot (blocking)...")
            app = self._build_application()
            app.run_polling(drop_pending_updates=True)
        else:
            logger.info("Starting Telegram bot (background thread)...")
            self._thread = threading.Thread(target=self._run_polling, daemon=True)
            self._thread.start()

    def _run_polling(self):
        """Run polling in a new event loop (for background thread)."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        self._application = self._build_application()
        self._application.run_polling(drop_pending_updates=True)

    def stop(self):
        """Stop the Telegram bot."""
        if self._application:
            logger.info("Stopping Telegram bot...")
            try:
                # Properly stop the application and shutdown
                loop = asyncio.new_event_loop()
                try:
                    loop.run_until_complete(self._application.stop())
                    loop.run_until_complete(self._application.shutdown())
                finally:
                    loop.close()
                logger.info("Telegram bot stopped successfully")
            except Exception as e:
                logger.error(f"Error stopping Telegram bot: {e}")
            finally:
                self._application = None

    def health_check(self) -> bool:
        """Check if bot can connect to Telegram API."""
        try:
            bot = Bot(token=self.bot_token)
            loop = asyncio.new_event_loop()
            try:
                me = loop.run_until_complete(bot.get_me())
                logger.info(f"Telegram connected as @{me.username} ({me.first_name})")
                return True
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"Telegram health check failed: {e}")
            return False
