"""Explicit live polling. Only the configured chat can subscribe."""

import os

from telenotify import Telenotify


class CustomNotify(Telenotify):
    def get_update(self):
        return "woof!!"


if __name__ == "__main__":
    CustomNotify(
        os.environ["TELEGRAM_BOT_TOKEN"],
        period=60,
        allowed_chat_ids={int(os.environ["TELEGRAM_CHAT_ID"])},
    )
