# Telenotify

Preview Python job outcomes locally, notify one Telegram chat when a job
finishes, or publish periodic updates to subscribers.

[Examples](example) · [Python package](setup.py) · [Dependencies](requirements.txt) · [Tests](tests)

## Preview without a bot

From this checkout with Python 3.10+, run the following command. This path
uses only the standard library, reads no credentials and makes no requests.

```bash
python -m telenotify --preview "Nightly export"
```

```text
Nightly export succeeded
Nightly export failed (RuntimeError)
```

The CLI simulates both outcomes. For an actual Python job, wrap just the
work you want to monitor. This also defaults to printing locally, even
when Telegram credentials are present.

```python
from telenotify import notify_job

with notify_job("Export"):
    rows = [1, 2, 3]

try:
    with notify_job("Import"):
        raise ValueError("local diagnostic")
except ValueError:
    print("The original job exception reached the caller.")
```

## Send one outcome

Install this checkout with `python -m pip install .` in a virtual environment.
Supply `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` through the worker's
environment. Start a private conversation with the bot first. Use a
non-sensitive label. It is included in every notification.

```python
from telenotify import notify_job

# Explicit live delivery to one configured chat.
with notify_job("Daily totals", send=True):
    total = sum(range(1000))
```

This synchronous worker API sends one message on normal completion or a
Python `Exception`. It omits exception details and re-raises the original
job failure. If delivery alone fails after the work succeeds, it raises
`telenotify.DeliveryError`. Avoid blindly retrying a completed job. Missing
credentials are rejected before entering the block. Process termination
and keyboard interrupts are outside the notification guarantee.

## Run a subscription bot

Set the same environment variables and run `python example/alert.py` after
installing. This starts a live, blocking poller. The numeric chat ID in the
example restricts who can subscribe. For a group ID, everyone in that group
can read its updates.

```python
import os
from telenotify import Telenotify

class CustomNotify(Telenotify):
    def get_update(self):
        return "Queue is ready"

bot = CustomNotify(
    os.environ["TELEGRAM_BOT_TOKEN"],
    period=60,                         # minutes
    allowed_chat_ids={int(os.environ["TELEGRAM_CHAT_ID"])},
    autostart=False,
)
bot.run()                              # starts polling until Ctrl+C
```

- `/start` sends the first update to the new subscriber. Repeated starts
  do not trigger another broadcast. `/stop` unsubscribes that chat.
- `period` is in minutes, defaults to 30 and must be positive. The timer
  belongs to the bot. Subscribers are held in memory until restart.
- A synchronous or asynchronous `get_update` returns plain text up to
  [4,096 characters](https://core.telegram.org/bots/api#sendmessage).
  Return `None` or an empty string to skip one interval.
- For compatibility, `CustomNotify(token, 60)` still starts the poller
  immediately and accepts subscriptions from any chat. Set an explicit
  allowlist for private data. An empty set allows no subscriptions.

## Migration and tests

Live mode uses [python-telegram-bot 22](https://docs.python-telegram-bot.org/en/stable/telegram.ext.application.html)
and its [JobQueue](https://docs.python-telegram-bot.org/en/stable/telegram.ext.jobqueue.html).
Custom `start` and `send_result` handlers must now be async. Applications
embedding a poller can call `build_application()` with `autostart=False` and
manage the application lifecycle themselves.

Run `python -m unittest discover -s tests` after installation. The tests
build a local application and use fake recipients. They do not start polling.
