"""채널 하나를 한 서재로 관리한다. 성공한 글은 파일 단위로 이어받는다."""

import argparse
import json
import re
import sys
import time
import webbrowser
from pathlib import Path

from yt_dlp.networking.exceptions import RequestError
from yt_dlp.utils import DownloadError

import sources
from render import export, save_text

ROOT = Path(__file__).resolve().parent / "library"
RATE_LIMIT = "요청 제한 (429)"
MEDIA = (".mp3", ".m4a", ".wav", ".aiff") + sources.VIDEO_EXTENSIONS


def save_json(path, data):
    save_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def load_book(url, folder, refresh, local):
    path = folder / "catalog.json"
    if path.exists():
        book = json.loads(path.read_text(encoding="utf-8"))
        if book["url"] != url:
            raise ValueError("저장된 목록의 주소가 다릅니다. --out으로 다른 폴더를 지정하세요.")
        if not refresh:
            return book
    if local:
        raise ValueError("저장된 목록이 없습니다. 먼저 해당 주소로 --index를 실행하세요.")
    book = sources.catalog(url)
    folder.mkdir(exist_ok=True, parents=True)
    save_json(path, book)
    return book


def error_status(exc):
    msg = str(exc).lower()
    if getattr(exc, "status", None) == 429 or re.search(r"\b429\b|too many requests|rate.limit", msg):
        return RATE_LIMIT
    if "sign in to confirm" in msg or "not a bot" in msg:
        return "로그인 확인 요청"
    if "private video" in msg or "members-only" in msg:
        return "접근 권한 필요"
    return f"처리 실패 ({type(exc).__name__})"


def collect(rows, folder, args):
    count = 0
    errors = 0
    for row in rows:
        if args.limit is not None and count >= args.limit:
            break
        video_id = row["id"]
        if args.video:
            if sources.video_file(folder / "media", video_id):
                continue
        elif row.get("paragraphs"):
            continue
        if args.files:
            extensions = (".txt", ".json3") + (MEDIA if args.speech else ())
            file = next((args.files / (video_id + ext) for ext in extensions
                         if (args.files / (video_id + ext)).is_file()), None)
            if not file:
                continue
        elif count:
            time.sleep(5)

        count += 1
        print(f'{count}. {row["title"]}', flush=True)
        try:
            if args.files:
                status, body = sources.from_file(file)
            elif row.get("live_status") in sources.WAIT_FOR_REPLAY:
                status, body = "방송 중·예정·처리 중", []
            elif row.get("availability") in ("private", "premium_only", "subscriber_only", "needs_auth"):
                status, body = "접근 권한 필요", []
            elif args.video:
                sources.save_video(video_id, folder / "media")
                status, body = "영상 저장 완료", []
            else:
                status, body = sources.from_youtube(row, args.lang, args.speech)
        except (DownloadError, RequestError, OSError, ValueError, RuntimeError, KeyError) as exc:
            status, body = error_status(exc), []
            print(re.sub(r"https?://\S+", "[URL]", str(exc))[:300], file=sys.stderr)

        if args.video:
            row["video_status"] = status
        else:
            row.update(status=status, paragraphs=body)
        save_json(folder / "items" / f"{video_id}.json", row)
        print(f"   {status}", flush=True)
        if not body and status != "영상 저장 완료":
            errors += 1
        if status in (RATE_LIMIT, "로그인 확인 요청"):
            print("추가 요청을 멈췄습니다. 나중에 다시 실행하거나 보유한 파일을 불러오세요.")
            break
    if args.files and not count:
        print("새로 가져올 파일이 없습니다. 파일명은 영상 ID와 일치해야 합니다.")
        return 1
    return int(errors > 0)


def run(args):
    url, slug = sources.target(args.url)
    folder = (args.out or ROOT / slug).resolve()
    book = load_book(url, folder, args.index, args.files)
    rows = book["entries"]
    for row in rows:
        video_id = row["id"]
        if not sources.VIDEO_ID.fullmatch(video_id):
            raise ValueError("저장된 영상 ID가 올바르지 않습니다.")
        path = folder / "items" / f"{video_id}.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            for field in ("status", "paragraphs", "date", "video_status"):
                if field in saved:
                    row[field] = saved[field]
            row["channel"] = saved.get("channel") or row["channel"]
    try:
        return 0 if args.index or args.view else collect(rows, folder, args)
    finally:
        export(book, folder)
        ready = sum(bool(r.get("paragraphs")) for r in rows)
        print(f'전체 {len(rows)}편 · 읽을 수 있는 글 {ready}편\n{folder / "index.html"}')
        if args.open:
            webbrowser.open((folder / "index.html").as_uri())


def main():
    parser = argparse.ArgumentParser(description="Channel Atlas · 유튜브 영상 목록과 시간 링크가 있는 글을 저장합니다.")
    parser.add_argument("url", nargs="?", help="유튜브 주소 (생략하면 library/default-url.txt 사용)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", action="store_true", help="영상 목록만 새로 조회")
    mode.add_argument("--view", action="store_true", help="저장된 목록 보기 (없으면 조회)")
    mode.add_argument("--all", action="store_true", help="미완료 영상 전체 처리")
    mode.add_argument("--limit", type=int, help="미완료 영상 중 처리할 개수 (기본 1)")
    mode.add_argument("--files", type=Path, help="저장된 목록과 영상 ID가 일치하는 보유 파일만 처리")
    parser.add_argument("--speech", action="store_true", help="자막이 없으면 음성도 인식")
    parser.add_argument("--video", action="store_true", help="본문 대신 높이 360px 이하 영상 저장")
    parser.add_argument("--lang", help="우선할 자막 언어 (예: en, ko). 기본값은 영상 언어")
    parser.add_argument("--out", type=Path, help="이 주소 전용 저장 폴더")
    parser.add_argument("--open", action="store_true", help="브라우저에서 열기")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit에는 1 이상을 입력하세요.")
    if args.files and not args.files.is_dir():
        parser.error("--files에는 폴더 경로를 입력하세요.")
    if args.video and (args.files or args.index or args.view or args.speech or args.lang):
        parser.error("--video는 --limit 또는 --all과 함께 사용하세요.")
    if args.limit is None and not args.all and not args.files:
        args.limit = 1
    if args.speech:
        from importlib.util import find_spec
        if not find_spec("faster_whisper"):
            parser.error("음성 인식은 ./읽기.command --speech로 실행하세요.")
    try:
        if args.url is None:
            default_url = ROOT / "default-url.txt"
            if not default_url.is_file():
                parser.error("채널, 재생목록 또는 영상의 유튜브 주소를 입력하세요.")
            args.url = default_url.read_text(encoding="utf-8").strip()
            if len(args.url.splitlines()) != 1:
                parser.error("library/default-url.txt에는 유튜브 주소 한 개를 한 줄로 적어 주세요.")
        return run(args)
    except KeyboardInterrupt:
        print("중단했습니다. 저장된 글은 다음 실행 때 건너뜁니다.", file=sys.stderr)
        return 130
    except (DownloadError, RequestError, OSError, ValueError, RuntimeError) as exc:
        print(f"중단했습니다. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
