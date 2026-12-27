"""One-shot notifications. A local preview never imports Telegram."""

import asyncio
import os
import warnings
from contextlib import contextmanager


class DeliveryError(RuntimeError):
    """A notification failed after a successful job."""


async def _deliver(token, chat_id, text):
    from telegram import Bot

    async with Bot(token) as bot:
        await bot.send_message(chat_id=chat_id, text=text)


def _notify(text, send, token, chat_id):
    if not send:
        print(text)
        return
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        raise DeliveryError("Use notify_job in a synchronous worker for live delivery.")
    try:
        asyncio.run(_deliver(token, chat_id, text))
    except Exception:
        # Transport exceptions can include the URL, which contains the bot token.
        raise DeliveryError("Could not deliver the Telegram notification.") from None


@contextmanager
def notify_job(name, *, send=False, token=None, chat_id=None):
    """Print the outcome, or explicitly deliver to a single Telegram chat.

    The exception message and traceback stay local. A delivery failure must
    never mask a job exception. Successful jobs raise DeliveryError on a
    failed send, allowing the caller to handle delivery separately.
    """
    if not isinstance(name, str) or not name.strip() or len(name) > 256:
        raise ValueError("Use a nonempty public job name of at most 256 characters.")
    if not isinstance(send, bool):
        raise TypeError("send must be True or False")
    if send:
        token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
        if chat_id is None:
            chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        if not token or not str(token).strip() or chat_id is None or not str(chat_id).strip():
            raise ValueError("Live delivery needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.")
    try:
        yield
    except Exception as exc:
        try:
            _notify(f"{name} failed ({type(exc).__name__})", send, token, chat_id)
        except Exception:
            try:
                warnings.warn("Job failed and its notification could not be delivered.", stacklevel=2)
            except Warning:
                pass  # Preserve the original job failure even with -W error.
        raise
    else:
        _notify(f"{name} succeeded", send, token, chat_id)
