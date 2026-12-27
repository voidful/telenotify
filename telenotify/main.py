"""Scheduled updates using python-telegram-bot 22."""

import asyncio
import inspect
import logging
import math
from threading import Event

logger = logging.getLogger(__name__)


def _period_seconds(minutes):
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)):
        raise ValueError("period must be a positive number of minutes")
    seconds = minutes * 60
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("period must be a positive number of minutes")
    return seconds


class TaskScheduler:
    """Standalone periodic callback, with its own stop signal."""

    def __init__(self, task, period):
        self.task = task
        self.period = period
        self.seconds = _period_seconds(period)
        self._stopped = Event()

    def stop(self):
        self._stopped.set()

    def run(self):
        while not self._stopped.wait(self.seconds):
            self.task()


class TelegramBot:
    """Build a bot locally. Polling starts only when run_polling is called."""

    def __init__(self, token, start_command_handler):
        from telegram.ext import Application, CommandHandler

        self.application = Application.builder().token(token).build()
        self.application.add_handler(CommandHandler("start", start_command_handler))

    async def send_message(self, chat_id, text):
        await self.application.bot.send_message(chat_id=chat_id, text=text)


class Telenotify:
    """Subclass get_update to publish periodic text to subscribed chats."""

    def __init__(self, token, period=30, *, autostart=True, allowed_chat_ids=None):
        self.chat_list = {}
        self._token = token
        self._seconds = _period_seconds(period)
        if isinstance(allowed_chat_ids, (str, bytes)):
            raise TypeError("Use a set of numeric chat IDs, for example {123}.")
        self._allowed = None if allowed_chat_ids is None else frozenset(allowed_chat_ids)
        if self._allowed is not None and any(type(value) is not int for value in self._allowed):
            raise TypeError("Each allowed chat ID must be an integer.")
        self.telegram_bot = None
        if autostart:
            self.run()

    def build_application(self):
        """Construct handlers and one timer without making any requests."""
        if self.telegram_bot is None:
            from telegram.ext import CommandHandler

            bot = TelegramBot(self._token, self.start)
            app = bot.application
            if app.job_queue is None:
                raise RuntimeError("Install python-telegram-bot with the job-queue extra.")
            app.add_handler(CommandHandler("stop", self.stop))
            app.job_queue.run_repeating(self._fetch, interval=self._seconds)
            self.telegram_bot = bot
        return self.telegram_bot.application

    def run(self):
        self.build_application().run_polling()

    async def start(self, update, context):
        chat_id = update.effective_chat.id
        if self._allowed is not None and chat_id not in self._allowed:
            await update.effective_message.reply_text("This chat is not authorized.")
            return
        if chat_id in self.chat_list:
            await update.effective_message.reply_text("Already subscribed. Use /stop to unsubscribe.")
            return
        self.chat_list[chat_id] = True
        await update.effective_message.reply_text("Subscribed. Use /stop to unsubscribe.")
        # Only the new subscriber receives the immediate update.
        await self._fetch(context, only=chat_id)

    async def stop(self, update, context):
        self.chat_list.pop(update.effective_chat.id, None)
        await update.effective_message.reply_text("Unsubscribed.")

    async def send_result(self, res, *, only=None):
        if not res:
            return
        if not isinstance(res, str) or len(res) > 4096:
            raise ValueError("get_update must return text up to 4096 characters")
        recipients = list(self.chat_list) if only is None else [only]
        for chat_id in recipients:
            if chat_id not in self.chat_list:
                continue
            try:
                await self.telegram_bot.send_message(chat_id, text=res)
            except Exception as exc:
                logger.warning("Skipped one delivery (%s).", type(exc).__name__)

    async def _fetch(self, context, *, only=None):
        if not self.chat_list:
            return
        try:
            if inspect.iscoroutinefunction(self.get_update):
                result = await self.get_update()
            else:
                result = await asyncio.to_thread(self.get_update)
            await self.send_result(result, only=only)
        except Exception as exc:
            logger.warning("Skipped one update (%s).", type(exc).__name__)

    def get_update(self):
        return "update"
