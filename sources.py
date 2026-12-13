"""YouTube 목록과 자막, 사용자가 보유한 파일을 시간별 텍스트로 변환한다."""

import json
import os
import re
import tempfile
from functools import cache
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import yt_dlp

VIDEO_ID = re.compile(r"[\w-]{11}", re.ASCII)
VIDEO_EXTENSIONS = (".mp4", ".webm", ".mkv", ".mov")
WAIT_FOR_REPLAY = ("is_live", "is_upcoming", "post_live")
OPTIONS = {
    "quiet": True,
    "cachedir": False,
    "js_runtimes": {"node": {}, "deno": {}},
    "socket_timeout": 25,
    "retries": 0,
    "fragment_retries": 0,
    "skip_unavailable_fragments": False,
    "extractor_retries": 0,
    "noplaylist": True,
    "ignore_no_formats_error": True,
    "extractor_args": {"youtube": {"skip": ["translated_subs"]}},
}


def watch(video_id):
    return f"https://www.youtube.com/watch?v={video_id}"


def target(url):
    """공유용 쿼리는 버리고, 영상에 붙은 list 값으로 수집 범위를 넓히지 않는다."""
    parsed = urlsplit(url.strip())
    path = unquote(parsed.path).strip("/")
    query = parse_qs(parsed.query)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("https://로 시작하는 유튜브 주소를 입력하세요.")
    if parsed.hostname == "youtu.be":
        video_id = path
    elif parsed.hostname in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        if path == "playlist":
            playlist = query.get("list", [""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]+", playlist):
                raise ValueError("재생목록 주소에 list 값이 필요합니다.")
            return f"https://www.youtube.com/playlist?list={playlist}", f"playlist-{playlist}"
        if re.fullmatch(r"(?:@|(?:channel|c|user)/)[\w-][\w.-]*(?:/(?:videos|shorts|streams))?", path):
            return f"https://www.youtube.com/{path}", path.lstrip("@").replace("/", "-")
        video_id = query.get("v", [""])[0] if path == "watch" else ""
        if path.startswith(("shorts/", "live/", "embed/")):
            video_id = path.split("/", 1)[1]
    else:
        raise ValueError("유튜브 주소만 사용할 수 있습니다.")
    if not VIDEO_ID.fullmatch(video_id):
        raise ValueError("채널, 동영상 탭, 재생목록 또는 영상 주소가 필요합니다.")
    return watch(video_id), f"video-{video_id}"


def videos(info):
    # 채널 전체는 동영상, Shorts, 라이브 탭을 중첩된 목록으로 돌려준다.
    if "entries" in info:
        for entry in info["entries"]:
            if entry:
                yield from videos(entry)
    elif VIDEO_ID.fullmatch(info.get("id") or ""):
        yield info


def catalog(url):
    with yt_dlp.YoutubeDL({**OPTIONS, "extract_flat": "in_playlist"}) as client:
        info = client.extract_info(url, download=False)
    rows = {}
    for entry in videos(info):
        video_id = entry["id"]
        if video_id not in rows:
            rows[video_id] = {
                "id": video_id,
                "title": entry.get("title") or video_id,
                "duration": entry.get("duration"),
                "channel": entry.get("channel") or info.get("channel") or "",
                "live_status": entry.get("live_status"),
                "availability": entry.get("availability"),
            }
    if not rows:
        raise ValueError("공개 영상 목록을 읽지 못했습니다. 기존 목록을 유지합니다.")
    return {"url": url, "title": info.get("title") or url, "entries": list(rows.values())}


def caption_track(info, preferred):
    """자동 번역본, 채팅, 다른 더빙에서 생성한 번역본을 원문으로 오인하지 않는다."""
    original = (info.get("language") or "").split("-")[0]
    order = [lang for lang in (preferred, original, "en", "ko") if lang]
    choices = []
    for key, label in (("subtitles", "제공 자막"), ("automatic_captions", "자동 자막")):
        for tag, formats in (info.get(key) or {}).items():
            if tag == "live_chat":
                continue
            lang = tag.removesuffix("-orig")
            base = lang.split("-")[0]
            rank = order.index(base) if base in order else len(order)
            for fmt in formats:
                if fmt.get("ext") != "json3" or not fmt.get("url"):
                    continue
                if "tlang" in parse_qs(urlsplit(fmt["url"]).query):
                    continue
                score = (rank, key == "automatic_captions", not tag.endswith("-orig"))
                choices.append((score, f"{label} · {lang}", fmt["url"]))
    return min(choices, key=lambda choice: choice[0])[1:] if choices else None


def paragraphs(cues):
    """단어 조각은 그대로 붙이고, 자막 행은 약 30초 단위로 묶는다."""
    result = []
    for second, words in cues:
        line = " ".join(words.split())
        if not line:
            continue
        second = max(0, int(second))
        if not result or second - result[-1][0] >= 30:
            result.append([second, line])
        else:
            result[-1][1] += " " + line
    if not result:
        raise ValueError("빈 자막 또는 음성 인식 결과입니다.")
    return result


def json3(data):
    return paragraphs(
        (event.get("tStartMs", 0) / 1000, "".join(seg.get("utf8", "") for seg in event["segs"]))
        for event in json.loads(data)["events"] if event.get("segs")
    )


def pasted_text(text):
    # '스크립트 표시'에서 복사한 시각 단독 줄과 '01:23 본문'을 모두 허용한다.
    cues = []
    second = 0
    for line in text.splitlines():
        match = re.match(r"^\s*(\d{1,3}:[0-5]\d(?::[0-5]\d)?)(?:\s+|$)", line)
        if match:
            second = 0
            for unit in match[1].split(":"):
                second = second * 60 + int(unit)
            line = line[match.end():]
        cues.append((second, line))
    return paragraphs(cues)


@cache
def speech_model():
    from faster_whisper import WhisperModel

    folder = Path(__file__).parent / "models"
    options = dict(device="cpu", compute_type="int8", download_root=str(folder))
    try:
        return WhisperModel("base", local_files_only=True, **options)
    except FileNotFoundError:
        return WhisperModel("base", **options)


def transcribe(path):
    segments, info = speech_model().transcribe(str(path), vad_filter=True)
    return f"Whisper · {info.language}", paragraphs((s.start, s.text) for s in segments)


def from_file(path):
    if path.suffix == ".txt":
        return "가져온 텍스트", pasted_text(path.read_text(encoding="utf-8-sig"))
    if path.suffix == ".json3":
        return "가져온 자막", json3(path.read_bytes())
    return transcribe(path)


def from_youtube(row, language, speech):
    # 모든 오디오 파일과 중단된 조각은 이 영상의 임시 디렉터리에만 둔다.
    with tempfile.TemporaryDirectory(prefix="channel-atlas-") as folder:
        opts = {
            **OPTIONS,
            "format": "bestaudio[abr<=80]/worstaudio" if speech else "best*",
            "outtmpl": str(Path(folder) / "audio.%(ext)s"),
            "noprogress": True,
        }
        with yt_dlp.YoutubeDL(opts) as client:
            info = client.extract_info(watch(row["id"]), download=False)
            if info.get("live_status") in WAIT_FOR_REPLAY:
                return "방송 중·예정·처리 중", []
            row["channel"] = info.get("channel") or row["channel"]
            row["date"] = info.get("upload_date")
            track = caption_track(info, language)
            if track:
                label, url = track
                with client.urlopen(url) as response:
                    return label, json3(response.read())
            if not speech:
                return "사용 가능한 자막 없음", []
            if info.get("vcodec") != "none" or not info.get("url"):
                return "음성 전용 형식 없음", []
            path = Path(client.prepare_filename(info))
            client.process_info(info)
            return transcribe(path)


def video_file(folder, video_id):
    for ext in VIDEO_EXTENSIONS:
        path = folder / (video_id + ext)
        if path.is_file() and path.stat().st_size:
            return path


def save_video(video_id, folder):
    """별도 선택한 경우에만 360p 이하의 소리 있는 영상 한 편을 저장한다."""
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as stage:
        opts = {
            **OPTIONS,
            "format": "b[height<=360]/bv[height<=360]+ba[abr<=96]/bv[height<=360]+wa",
            "ignore_no_formats_error": False,
            "merge_output_format": "mkv",
            "paths": {"home": stage},
            "outtmpl": "%(id)s.%(ext)s",
            "noprogress": True,
        }
        with yt_dlp.YoutubeDL(opts) as client:
            info = client.extract_info(watch(video_id), download=False)
            if info.get("live_status") in WAIT_FOR_REPLAY:
                raise ValueError("다시보기가 준비되지 않은 방송입니다.")
            client.process_info(info)
        result = video_file(Path(stage), video_id)
        if not result:
            raise OSError("완성된 영상 파일을 찾지 못했습니다. FFmpeg 설치를 확인하세요.")
        os.link(result, folder / result.name)
