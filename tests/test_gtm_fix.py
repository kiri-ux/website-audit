"""Fix in GTM shows once, only for a container on the Account Map."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ui_consent import consent_html  # noqa: E402


def page(ids, cmps=()):
    s = {"ok": True, "mode": "full", "scanned_at": "2027-01-02 15:16", "cmps": list(cmps), "banner_visible": bool(cmps),
         "consent_mode_default": False, "pre_consent": [{"vendor": "Meta Pixel", "severity": "high", "url": "x"}],
         "post_consent": [], "post_reject": [], "gpc_fires": [], "state_checks": [], "products": [], "pages": [],
         "gtm": {"found": True, "container_ids": ids}}
    return consent_html({"id": "t", "target_url": "https://www.710bc.com/", "client_name": "710"},
                        {"scan": s, "pages": [], "requested": {}})


class GtmFix(unittest.TestCase):
    def test_mapped_container_gets_one_button(self):
        h = page(["GTM-K37Z3VH"])
        self.assertEqual(h.count("Fix in GTM</button>"), 1)
        self.assertIn("data-b='0'", h)  # no banner: tracking stays on
        self.assertIn("id='gchk'", h)

    def test_client_container_gets_none(self):
        h = page(["GTM-NOTOURS1"])
        self.assertNotIn("Fix in GTM", h)
        self.assertNotIn("gchk", h)


if __name__ == "__main__":
    unittest.main()
