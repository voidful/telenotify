import os
import unittest
import warnings
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from telenotify import DeliveryError, Telenotify, notify_job


class JobTests(unittest.TestCase):
    @patch("telenotify.jobs._deliver")
    @patch("builtins.print")
    def test_preview_is_default_even_with_environment(self, output, deliver):
        with patch.dict(os.environ, TELEGRAM_BOT_TOKEN="dummy", TELEGRAM_CHAT_ID="7"):
            with notify_job("報表"):
                pass
            with self.assertRaisesRegex(ValueError, "sensitive"):
                with notify_job("評測"):
                    raise ValueError("sensitive")
        deliver.assert_not_called()
        self.assertEqual([call.args[0] for call in output.call_args_list],
                         ["報表 succeeded", "評測 failed (ValueError)"])

    def test_configuration_before_job(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                with notify_job("check", send=True):
                    self.fail("job must not run with missing configuration")
        with self.assertRaises(TypeError):
            with notify_job("check", send="false"):
                self.fail("truthy strings must not enable sending")

    @patch("telenotify.jobs._deliver")
    def test_exactly_one_outcome_per_job(self, deliver):
        with notify_job("success", send=True, token="test", chat_id=7):
            pass
        deliver.assert_awaited_once_with("test", 7, "success succeeded")
        deliver.reset_mock()
        with self.assertRaises(KeyError):
            with notify_job("retry", send=True, token="test", chat_id=7):
                raise KeyError("private")
        deliver.assert_awaited_once_with("test", 7, "retry failed (KeyError)")

    @patch("telenotify.jobs._deliver", side_effect=OSError("sensitive URL"))
    def test_delivery_failure_does_not_mask_work(self, deliver):
        with self.assertRaises(DeliveryError) as err:
            with notify_job("done", send=True, token="test", chat_id=7):
                pass
        self.assertNotIn("sensitive", str(err.exception))
        original = ValueError("job broke")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with self.assertRaises(ValueError) as caught:
                with notify_job("job", send=True, token="test", chat_id=7):
                    raise original
        self.assertIs(caught.exception, original)
        self.assertEqual(deliver.await_count, 2)


def update(chat_id):
    return SimpleNamespace(
        effective_chat=SimpleNamespace(id=chat_id),
        effective_message=SimpleNamespace(reply_text=AsyncMock()),
    )


class SubscriberTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.service = Telenotify("test", 60, autostart=False, allowed_chat_ids={1, 2})
        self.service.telegram_bot = Mock(send_message=AsyncMock())
        self.sender = self.service.telegram_bot.send_message
        self.service.get_update = Mock(return_value="next")

    async def test_subscription_lifecycle(self):
        one, two, denied = update(1), update(2), update(3)
        await self.service.start(denied, None)
        self.sender.assert_not_awaited()
        await self.service.start(one, None)
        await self.service.start(one, None)
        self.sender.assert_awaited_once_with(1, text="next")
        await self.service.start(two, None)
        self.sender.assert_awaited_with(2, text="next")
        self.assertEqual(self.sender.await_count, 2)
        await self.service.stop(two, None)
        await self.service._fetch(None)
        self.sender.assert_awaited_with(1, text="next")
        await self.service.stop(one, None)
        await self.service._fetch(None)
        self.assertEqual(self.service.get_update.call_count, 3)

    async def test_failure_isolated_between_recipients(self):
        self.service.chat_list = {1: True, 2: True}
        self.service.get_update = AsyncMock(return_value="confidential text")
        self.sender.side_effect = [RuntimeError("private URL"), None]
        with self.assertLogs("telenotify.main", "WARNING") as logs:
            await self.service._fetch(None)
        self.assertEqual(self.sender.await_count, 2)
        self.assertNotIn("private", str(logs.output))
        self.assertNotIn("confidential", str(logs.output))

    async def test_can_retry_and_skip_empty_updates(self):
        self.service.chat_list = {1: True}
        self.service.get_update = AsyncMock(side_effect=[RuntimeError(), None, "", "OK"])
        with self.assertLogs("telenotify.main", "WARNING"):
            for _ in range(4):
                await self.service._fetch(None)
        self.sender.assert_awaited_once_with(1, text="OK")

    def test_allowlist_cannot_split_a_single_chat_id(self):
        for invalid in ("123", [12.3], [True]):
            with self.assertRaises(TypeError):
                Telenotify("test", autostart=False, allowed_chat_ids=invalid)

    def test_invalid_intervals(self):
        for period in (0, -1, True, float("nan"), float("inf")):
            with self.subTest(period=period), self.assertRaises(ValueError):
                Telenotify("test", period, autostart=False)


class ApplicationTests(unittest.TestCase):
    def test_current_telegram_api_without_polling(self):
        service = Telenotify("123:offline-example", 60, autostart=False)
        app = service.build_application()
        self.assertIs(app, service.build_application())
        self.assertEqual([sorted(h.commands) for h in app.handlers[0]], [["start"], ["stop"]])
        jobs = app.job_queue.jobs()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].job.trigger.interval.total_seconds(), 3600)
        self.assertFalse(app.running)
