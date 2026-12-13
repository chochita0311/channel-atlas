"""저장 가능한 형태만 내보낸다. 자막 URL과 임시 음성 경로는 남기지 않는다."""

import json
import math
import re
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from sources import video_file, watch


def save_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as tmp:
        try:
            tmp.write(content)
            tmp.close()
            Path(tmp.name).replace(path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def clock(seconds):
    if seconds is None:
        return "—"
    minutes, sec = divmod(int(seconds), 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours}:{minute:02}:{sec:02}" if hours else f"{minute}:{sec:02}"


def markdown(text):
    return re.sub(r"([\\\x60*_\[\]<>#!|])", r"\\\1", " ".join(text.split()))


def render_row(row, number, folder, topics):
    video_id = row["id"]
    url = watch(video_id)
    title = row["title"]
    ko = topics.get(video_id, "")
    status = row.get("status", "미수집")
    video = video_file(folder / "media", video_id)
    media_link = ""
    if video:
        media_link = f'<small><a href="media/{video.name}">저장된 영상</a></small>'
    elif row.get("video_status"):
        reason = row["video_status"]
        if reason == "영상 저장 완료":
            reason = "파일 없음"
        media_link = f'<small>영상 · {escape(reason)}</small>'
    body = row.get("paragraphs", [])
    details = ""
    if body:
        note = f"notes/{video_id}.md"
        date = re.sub(r"^(\d{4})(\d\d)(\d\d)$", r"\1-\2-\3", row.get("date") or "")
        meta = " · ".join(filter(None, (row["channel"], date, status)))
        lines = [f"# {markdown(title)}", ""]
        if ko:
            lines.extend([markdown(ko), ""])
        lines.extend([f"[YouTube]({url}) · {markdown(meta)}", ""])
        blocks = []
        for second, text in body:
            timestamp = clock(second)
            link = f"{url}&t={int(second)}s"
            lines.extend([f"[{timestamp}]({link}) {markdown(text)}", ""])
            blocks.append(f'<p><a href="{escape(link)}">{timestamp}</a><span>{escape(text)}</span></p>')
        save_text(folder / note, "\n".join(lines))
        details = f"""<details>
        <summary>본문 읽기</summary>
        <div class="copy"><a download href="{note}">Markdown 저장</a> · {escape(meta)}</div>
        {''.join(blocks)}</details>"""
    headline = f'<a class="title" href="{url}">{escape(ko or title)}</a>'
    subtitle = f'<div class="original" lang="en">{escape(title)}</div>' if ko else ""
    return f"""<li>
    <div class="no">{number:02}</div>
    <div>{headline}{subtitle}{details}</div>
    <div class="timing">{clock(row['duration'])}<small>{escape(status)}</small>{media_link}</div>
    </li>"""


def export(book, folder):
    rows = book["entries"]
    topics_file = folder / "topics-ko.json"
    topics = json.loads(topics_file.read_text(encoding="utf-8")) if topics_file.exists() else {}
    links = [watch(row["id"]) for row in rows]
    size = math.ceil(len(links) / math.ceil(len(links) / 50))
    batches = []
    for start in range(0, len(links), size):
        part = links[start : start + size]
        name = f"urls-{start // size + 1:02}.txt"
        save_text(folder / name, "\n".join(part) + "\n")
        batches.append(f'<a href="{name}">주소 {start + 1}–{start + len(part)}</a>')

    template = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    duration = clock(sum(row.get("duration") or 0 for row in rows))
    ready = sum(bool(row.get("paragraphs")) for row in rows)
    values = {
        "title": escape(book["title"]),
        "url": escape(book["url"]),
        "count": str(len(rows)),
        "ready": str(ready),
        "duration": duration if all(row.get("duration") for row in rows) else f"{duration} 이상",
        "batches": " ".join(batches),
        "rows": "\n".join(render_row(row, i, folder, topics) for i, row in enumerate(rows, 1)),
        "hint": "한국어 제목은 원제를 바탕으로 정리한 주제입니다. "
        if any(row["id"] in topics for row in rows) else "",
    }
    html = re.sub(r"{{(\w+)}}", lambda m: values[m[1]], template)
    save_text(folder / "index.html", html)
