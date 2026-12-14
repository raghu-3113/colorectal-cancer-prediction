"""Check that the standalone demo embeds the aggregate reports safely."""

import json
import re
import unittest

from crc.offline import WEB, embedded_data, integrity, render


class OfflineTests(unittest.TestCase):
    def test_inert_data(self):
        example = {"label": "</script><script>unexpected()</script>"}
        markup = embedded_data("fixture", example)
        self.assertEqual(markup.count("</script>"), 1)
        self.assertEqual(json.loads(markup.split(">", 1)[1].split("<", 1)[0]), example)

    def test_only_aggregate_reports_and_pinned_assets(self):
        html = render()
        self.assertNotIn("dataset.csv", html)
        self.assertNotIn("Patient_ID", html)
        self.assertIn("connect-src 'none'", html)
        self.assertNotIn("icons.svg#", html)
        for name in ("report", "trial"):
            report = json.loads((WEB / f"{name}.json").read_text())
            self.assertIn(embedded_data(name, report), html)
        for pattern in (r'<script type="module">(.*?)</script>', r'<style>(.*?)</style>'):
            script = re.search(pattern, html, flags=re.DOTALL)
            self.assertIsNotNone(script)
            self.assertIn(integrity(script.group(1)), html)
