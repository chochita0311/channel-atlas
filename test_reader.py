import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from yt_dlp.utils import DownloadError

import reader
import sources

SAMPLE_URL = "https://www.youtube.com/@example/videos"


def sample(n):
    return {"id": f"v{n:010d}", "title": f"UI <{n}>", "duration": 61, "channel": "샘플"}


class InputTests(unittest.TestCase):
    def test_scope_and_host(self):
        self.assertEqual(sources.target(SAMPLE_URL + "?si=token")[1], "example-videos")
        for ending in ("", "/videos", "/shorts", "/streams"):
            url = f"https://www.youtube.com/@한글{ending}"
            self.assertEqual(sources.target(url)[0], url)
        for url in ("https://youtu.be/12345678901?list=PL", "https://youtube.com/watch?v=12345678901&list=PL"):
            self.assertEqual(sources.target(url)[0], sources.watch("12345678901"))
        self.assertEqual(sources.target("https://youtube.com/playlist?list=PL123")[1], "playlist-PL123")
        for bad in ("https://youtube.com.example/@abc", "https://youtube.com/@..", "https://youtube.com/@a/../"):
            with self.assertRaises(ValueError):
                sources.target(bad)

    def test_optional_local_url_and_explicit_override(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(reader, "ROOT", Path(tmp)))
        self.enterContext(patch.object(sys, "argv", ["reader.py", "--view"]))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        run = self.enterContext(patch.object(reader, "run", return_value=0))
        default = Path(tmp) / "default-url.txt"
        for content in (None, "", SAMPLE_URL + "\n" + SAMPLE_URL):
            if content is not None:
                default.write_text(content, encoding="utf-8")
            with self.assertRaises(SystemExit) as error:
                reader.main()
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()

        default.write_text(SAMPLE_URL + "\n", encoding="utf-8")
        self.assertEqual(reader.main(), 0)
        self.assertEqual(run.call_args.args[0].url, SAMPLE_URL)
        explicit = sources.watch(sample(0)["id"])
        sys.argv.append(explicit)
        self.assertEqual(reader.main(), 0)
        self.assertEqual(run.call_args.args[0].url, explicit)

    def test_flatten_and_deduplicate(self):
        data = {"entries": [{"entries": [sample(0), sample(1)]}, None, {"entries": [sample(1), sample(2)]}]}
        with patch.object(sources.yt_dlp.YoutubeDL, "extract_info", return_value=data) as fetch:
            book = sources.catalog(SAMPLE_URL)
        fetch.assert_called_once_with(SAMPLE_URL, download=False)
        self.assertEqual([r["id"] for r in book["entries"]], [sample(n)["id"] for n in range(3)])

    def test_language_and_translation(self):
        def track(url):
            return [{"ext": "json3", "url": url}]

        info = {"language": "en-US",
                "subtitles": {"live_chat": track("chat"), "ko": track("manual-ko")},
                "automatic_captions": {"en": track("x?tlang=en"), "en-orig": track("english")}}
        self.assertEqual(sources.caption_track(info, None), ("자동 자막 · en", "english"))
        self.assertEqual(sources.caption_track(info, "ko"), ("제공 자막 · ko", "manual-ko"))
        info["subtitles"]["en"] = track("manual-en")
        self.assertEqual(sources.caption_track(info, "en")[1], "manual-en")
        self.assertIsNone(sources.caption_track({"automatic_captions": {"ko": track("a?tlang=ko")}}, None))

    def test_timestamps(self):
        raw = {"events": [
            {"tStartMs": 0},
            {"tStartMs": 1000, "segs": [{"utf8": "안녕"}, {"utf8": "하세요"}]},
            {"tStartMs": 3000, "segs": [{"utf8": "\n"}]},
            {"tStartMs": 31000, "segs": [{"utf8": "두 번째"}]},
        ]}
        self.assertEqual(sources.json3(json.dumps(raw)), [[1, "안녕하세요"], [31, "두 번째"]])
        self.assertEqual(sources.pasted_text("0:14\n첫 줄\n1:12:01 다음 줄"), [[14, "첫 줄"], [4321, "다음 줄"]])
        with self.assertRaises(ValueError):
            sources.json3('{"events": []}')

    def test_no_audio_without_opt_in_or_on_subtitle_error(self):
        with patch.object(sources.yt_dlp, "YoutubeDL") as client:
            session = client.return_value.__enter__.return_value
            session.extract_info.return_value = {}
            self.assertFalse(sources.from_youtube(sample(0), None, False)[1])
            session.extract_info.return_value = {
                "automatic_captions": {"en": [{"ext": "json3", "url": "track"}]}}
            session.urlopen.side_effect = DownloadError("HTTP Error 429")
            with self.assertRaises(DownloadError):
                sources.from_youtube(sample(0), None, True)
            session.process_info.assert_not_called()


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name).resolve()
        self.rows = [sample(n) for n in range(3)]
        self.book = {"url": SAMPLE_URL, "title": "<script>unsafe</script>", "entries": self.rows}
        reader.save_json(self.out / "catalog.json", self.book)
        self.enterContext(patch.object(reader.time, "sleep"))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))

    def cli(self, *args):
        with patch.object(sys, "argv", ["reader.py", "--out", str(self.out), *args, SAMPLE_URL]):
            return reader.main()

    def test_topics_are_specific_to_the_library(self):
        reader.save_json(self.out / "topics-ko.json", {self.rows[0]["id"]: "개인 주제"})
        self.assertEqual(self.cli("--view"), 0)
        self.assertIn("개인 주제", (self.out / "index.html").read_text())
        other = self.out / "other"
        reader.export(self.book, other)
        self.assertNotIn("개인 주제", (other / "index.html").read_text())

    def test_stop_save_resume(self):
        result = ("자동 자막 · en", [[3, "test <img src=x>"]])
        with patch.object(sources, "from_youtube", side_effect=[result, DownloadError("429 Too Many Requests")]) as get:
            self.assertEqual(self.cli("--all"), 1)
            self.assertEqual(get.call_count, 2)
        html = (self.out / "index.html").read_text()
        self.assertIn("Channel Atlas", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;img src=x&gt;", html)
        self.assertIn("&amp;t=3s", html)
        self.assertIn(reader.RATE_LIMIT, html)
        with patch.object(sources, "from_youtube", return_value=result) as get:
            self.assertEqual(self.cli("--all"), 0)
            self.assertEqual([c.args[0]["id"] for c in get.call_args_list], [r["id"] for r in self.rows[1:]])
            self.assertEqual(self.cli("--all"), 0)
            self.assertEqual(get.call_count, 2)
        self.assertEqual(len(list((self.out / "notes").glob("*.md"))), 3)

    def test_import_file_no_network_and_video_independence(self):
        video_id = self.rows[0]["id"]
        (self.out / f"{video_id}.txt").write_text("0:10\n본문", encoding="utf-8")
        with patch.object(sources, "catalog", side_effect=AssertionError), \
                patch.object(sources, "from_youtube", side_effect=AssertionError):
            self.assertEqual(self.cli("--files", str(self.out)), 0)
        with patch.object(sources, "save_video") as save:
            self.assertEqual(self.cli("--video", "--limit", "1"), 0)
            save.assert_called_once_with(video_id, self.out / "media")
        note = (self.out / "notes" / f"{video_id}.md").read_text()
        self.assertIn("본문", note)
        self.assertIn("&t=10s", note)

    def test_index_only_and_batches(self):
        self.book["entries"] = [sample(n) for n in range(51)]
        with patch.object(sources, "catalog", return_value=self.book), \
                patch.object(sources, "from_youtube", side_effect=AssertionError):
            self.assertEqual(self.cli("--index"), 0)
        urls = [p.read_text().splitlines() for p in sorted(self.out.glob("urls-*.txt"))]
        self.assertEqual([len(lines) for lines in urls], [26, 25])
        self.assertEqual(urls[0] + urls[1], [sources.watch(r["id"]) for r in self.book["entries"]])

    def test_inaccessible_skipped_and_failure_isolated(self):
        self.rows[0]["live_status"] = "is_live"
        self.rows[1]["availability"] = "private"
        reader.save_json(self.out / "catalog.json", self.book)
        with patch.object(sources, "from_youtube", return_value=("자동 자막", [[0, "성공"]])) as get:
            self.assertEqual(self.cli("--all"), 1)
            self.assertEqual(get.call_count, 1)
        self.assertIn("성공", (self.out / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()
