"""Check the article-card export contract without requiring a browser."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from _sitegen import build


class CardTests(unittest.TestCase):
    def test_request_only_the_missing_approved_title(self):
        note = {"slug": "one", "date": "2025-03-01", "title": "Design & AI",
                "card_emphasis": "AI", "topic": "Systems", "description": "Tools",
                "html": "<p>Body</p>"}
        other = dict(note, slug="two", title="Learning with AI")
        config = {"signup_url": None, "approved_notes": [note, other]}
        with tempfile.TemporaryDirectory() as folder, patch.object(build, "ROOT", Path(folder)):
            images = Path(folder) / "images"
            images.mkdir()
            existing = images / f"share-{build.note_card(other)}.png"
            existing.write_bytes(b"existing")
            with self.assertRaisesRegex(SystemExit, "--cards"):
                build.prepare_cards(config, generate=False)
            with patch.object(build.subprocess, "run") as run:
                build.prepare_cards(config, generate=True)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0], ["node", str(build.SOURCE / "cards.cjs")])
            self.assertEqual(json.loads(run.call_args.kwargs["input"]), [{
                "filename": f"images/share-{build.note_card(note)}.png",
                "title": "Design & AI", "topic": "Systems", "emphasis": "AI",
            }])
            self.assertEqual(existing.read_bytes(), b"existing")

    def test_checked_in_cards_need_no_export(self):
        settings = json.loads((build.SOURCE / "publishing.json").read_text(encoding="utf-8"))
        with patch.object(build.subprocess, "run") as run:
            build.prepare_cards(settings, generate=True)
        run.assert_not_called()
