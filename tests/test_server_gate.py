"""演示服务的闸门：设了 token 就拦没带的，超了每 IP 配额就 429。

这个测试不为覆盖率，是为了防止"加了鉴权但只在 happy path 生效"——
闸门写错时最典型的表现是 /api/review 照跑、/health 却声称 auth_required=true。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from app.server import Handler  # noqa: E402


class GateTest(unittest.TestCase):
    def setUp(self):
        self._token, self._rate = config.DEMO_TOKEN, config.DEMO_RATE_PER_MIN
        Handler._hits.clear()

    def tearDown(self):
        config.DEMO_TOKEN, config.DEMO_RATE_PER_MIN = self._token, self._rate
        Handler._hits.clear()

    def _gate(self, path: str, token_header: str = ""):
        h = Handler.__new__(Handler)          # 不跑 socket，只测判定逻辑
        h.path = path
        h.client_address = ("1.2.3.4", 0)
        h.headers = {"X-Demo-Token": token_header}
        return h._allowed()

    def test_open_by_default(self):
        config.DEMO_TOKEN, config.DEMO_RATE_PER_MIN = "", 0
        self.assertEqual(self._gate("/api/review?topic=x")[0], True)

    def test_token_required_when_set(self):
        config.DEMO_TOKEN, config.DEMO_RATE_PER_MIN = "s3cret", 0
        self.assertFalse(self._gate("/api/review?topic=x")[0])
        self.assertFalse(self._gate("/api/review?topic=x&token=wrong")[0])
        self.assertTrue(self._gate("/api/review?topic=x&token=s3cret")[0])
        self.assertTrue(self._gate("/api/review?topic=x", token_header="s3cret")[0])

    def test_rate_limit_per_ip(self):
        config.DEMO_TOKEN, config.DEMO_RATE_PER_MIN = "", 2
        self.assertTrue(self._gate("/api/review?topic=a")[0])
        self.assertTrue(self._gate("/api/review?topic=b")[0])
        ok, reason = self._gate("/api/review?topic=c")
        self.assertFalse(ok)
        self.assertIn("rate limit", reason)


if __name__ == "__main__":
    unittest.main()
