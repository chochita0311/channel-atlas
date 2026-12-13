# Channel Atlas

YouTube 채널의 영상, 음성, 자막을 수집하고 AI 에이전트와 함께 탐색·분석하는 로컬 콘텐츠 아카이브.

채널, 탭, 재생목록 또는 영상 주소를 받아 검색 가능한 HTML 서재와 영상별 Markdown을 만든다. 기본 작업은 자막 읽기다. `--video`로 **소리가 포함된 360p 이하 영상**을 따로 저장할 수 있다. `--speech`로 자막이 없는 영상을 전사할 때는 음성을 임시로만 보관한다.

**[yt-dlp 공식 저장소](https://github.com/yt-dlp/yt-dlp)** · [Python에서 사용하는 방법](https://github.com/yt-dlp/yt-dlp#embedding-yt-dlp)

- **yt-dlp**가 영상 목록과 자막 정보를 조회하고 자막, 음성, 영상 데이터를 가져온다. [sources.py](sources.py)에서 Python 패키지의 `yt_dlp.YoutubeDL`을 호출한다. 원본 저장소를 따로 복제하거나 `yt-dlp`를 전역에 설치할 필요가 없다.
- **Channel Atlas**가 처리할 영상과 자막 언어를 고르고, 완료한 항목을 기록해 다음 실행에서 건너뛴다. 본문을 시간대별로 나누고 원본 영상의 해당 시점으로 연결하는 링크를 붙인다.

## 서재 읽기

1. 실행 후 표시된 `library/<서재 폴더>/index.html`을 브라우저에서 연다. 별도 서버는 필요 없다.
2. 제목과 저장된 본문을 검색한다. **본문 있는 영상만**을 선택하면 글이 있는 영상만 남는다.
3. **본문 읽기**를 펼쳐 읽는다. 각 문단 왼쪽의 시각을 누르면 YouTube에서 해당 시점이 열린다. 자동 자막과 음성 인식은 숫자와 고유명사를 잘못 옮길 수 있다. UI 변화와 시각 자료는 원본에서 확인한다.

Codex 같은 에이전트에는 `catalog.json`으로 전체 목록을, `notes/`의 Markdown으로 수집된 본문을 제공할 수 있다. 화면이나 소리를 확인할 때는 `media/`에서 같은 영상 ID의 파일을 찾는다. 목록에만 있는 영상은 아직 본문이 없을 수 있다.

## 수집하기 전에

[YouTube 한국 적용 약관의 이용 권한과 제한](https://www.youtube.com/static?gl=KR&template=terms)에 따르면 이 도구 같은 자동 접근에는 YouTube의 사전 서면 허가가 필요하다. robots.txt를 따르는 공개 검색엔진 예외는 이 도구에 적용되지 않는다. 콘텐츠 다운로드와 복제 등은 서비스에서 명시적으로 허용하거나 YouTube와 해당되는 경우 권리자가 사전에 서면으로 허용한 범위에서 진행한다. 공개 시청 가능 여부와 재사용 권한은 별개다. [출처 표시만으로 이용 권한이 생기지 않는다](https://support.google.com/youtube/answer/2797449?hl=ko). 원문·화면·음원을 다시 게시하려면 별도로 허락이나 라이선스, 적용 가능한 예외를 확인한다.

- **다른 사람의 공개 영상**은 자막이 있으면 설명에서 [스크립트 표시](https://support.google.com/youtube/answer/15930243?hl=ko)를 눌러 읽고 원하는 시점으로 이동할 수 있다. 일부 영상은 스크립트 검색도 지원한다. 허용된 자료를 직접 받은 경우 아래 파일 가져오기를 쓸 수 있다.
- **본인의 업로드 전체**는 [Google Takeout](https://support.google.com/youtube/answer/56100?hl=ko), 본인 영상의 자막은 [YouTube Studio](https://support.google.com/youtube/answer/2734705?hl=ko)에서 받을 수 있다. 공식 [captions.download API](https://developers.google.com/youtube/data/reference/rest/v3/captions/download)는 해당 영상의 자막 편집 권한이 필요하다.
- **주소로 읽고 질문하기**에는 [NotebookLM의 YouTube 소스](https://support.google.com/notebooklm/answer/16215270?hl=ko)도 쓸 수 있다. 무료 계정의 노트북당 50개 소스 한도에 맞춰 영상 주소를 파일당 최대 50개씩 `urls-*.txt`에 나눠 저장한다. 각 묶음의 개별 영상 URL을 새 노트북의 소스로 추가한다. 주소가 적힌 파일 자체를 올리면 주소 목록만 읽을 수 있다. 이 도구는 외부 노트북에 아무것도 추가하지 않는다.
  - NotebookLM은 직접 올린 자막이나 자동 자막이 있고 음성이 있는 공개 YouTube 영상에서 텍스트만 가져온다. 업로드 후 72시간 이내에는 실패할 수 있다. 잘못된 링크, 안전하지 않은 영상, 미지원 언어, 자막 부재도 실패 원인이 될 수 있다.
  - Google 안내상 소스당 영문 기준 50만 단어, 업로드 파일은 200MB 한도가 있다. 영상이 삭제되거나 비공개로 바뀌면 30일 내에 노트북에서도 해당 소스가 삭제된다. 실제 가져오기는 시험하지 않았다.

## 실행

macOS에서 [uv](https://docs.astral.sh/uv/)를 설치하고, [yt-dlp용 JavaScript 런타임](https://github.com/yt-dlp/yt-dlp/wiki/EJS)으로 Node.js 또는 Deno를 준비한다. 영상과 음성 트랙을 합치려면 [FFmpeg](https://ffmpeg.org/)도 필요하다.

Finder에서 [읽기.command](읽기.command)를 더블클릭하고 유튜브 주소와 메뉴 번호를 입력한다. 처음 실행할 때 가상환경이 없으면 `uv sync --locked --python 3.11`로 [pyproject.toml](pyproject.toml)에 선언한 `yt-dlp[default]` 등을 [uv.lock](uv.lock)에 고정된 버전으로 프로젝트의 `.venv/`에 설치한다. 음성 인식을 선택하면 필요한 경우 `speech` 의존성도 설치한다.

터미널에서는 프로젝트 폴더에서 `./읽기.command`로 메뉴를 열거나, 아래처럼 `CHANNEL`을 실제 채널 핸들로 바꿔 실행한다.

```sh
url='https://www.youtube.com/@CHANNEL/videos'
./읽기.command --index "$url"
./읽기.command --limit 1 "$url"
./읽기.command --view --open "$url"
```

위 순서로 목록을 조회하고 첫 미완료 영상의 자막을 요청한 뒤 서재를 연다. 소리가 포함된 영상 한 편만 먼저 저장하려면 `./읽기.command --limit 1 --video "$url"`을 실행한다.

매번 같은 주소를 쓰려면 `library/default-url.txt`에 주소 한 개를 한 줄로 저장해 둔다. 주소를 생략할 때만 이 파일을 사용한다. 개인 설정과 서재 자료가 담긴 `library/` 전체는 [.gitignore](.gitignore)에 등록되어 있다. `--out`으로 저장 위치를 변경할 때도 개인 자료는 `library/` 아래에 두면 Git에서 제외된다.

| 메뉴 | 명령 | 동작 |
|---|---|---|
| 1 | `./읽기.command --view --open "$url"` | 저장된 서재를 연다. 목록이 없을 때만 조회한다. |
| 2 | `./읽기.command --limit 1 "$url"` | 저장된 글이 없는 첫 한 편에 대해 자막을 시도한다. |
| 3 | `./읽기.command --all "$url"` | 미완료 영상 전체에 대해 자막을 시도한다. |
| 4 | `./읽기.command --all --speech "$url"` | 자막을 우선한다. 사용 가능한 자막 트랙이 없으면 음성만 임시로 받아 로컬에서 전사한 뒤 임시 파일을 지운다. |
| 5 | `./읽기.command --index "$url"` | 목록을 다시 조회한다. 새 업로드를 추가할 때 먼저 실행한다. |
| 6 | `./읽기.command --all --video "$url"` | 해당 목록에서 아직 저장하지 않은 영상 파일을 받는다. 본문과 별도로 관리한다. 높이 360px 이하 형식이 없으면 실패로 남긴다. |

- 주소는 명령 끝에 따옴표로 감싸서 붙인다. 예를 들어 `./읽기.command --index 'https://www.youtube.com/@CHANNEL'`은 제공되는 Shorts·라이브 탭도 포함해 확인한다. [yt-dlp의 채널 처리 방식](https://github.com/yt-dlp/yt-dlp#differences-in-default-behavior)상 특정 탭만 원하면 `/videos`, `/shorts`, `/streams`를 붙인다. 없는 탭은 조회가 실패할 수 있다. 진행 중이거나 예정된 방송, 다시보기 처리 중인 영상은 건너뛴다.
- 재생목록 전체는 `https://www.youtube.com/playlist?list=목록ID` 형식을 쓴다. `watch?v=영상ID&list=목록ID`는 해당 영상 한 편만 처리한다. 다른 사이트에 삽입된 유튜브 영상을 찾는 기능은 없다.
- 이미 목록이 있으면 저장된 목록을 사용한다. 성공한 글은 다시 받지 않는다. 언어를 바꿔 별도 사본을 만들려면 `./읽기.command --lang ko --out library/korean --limit 1 "$url"`처럼 새 폴더를 쓴다. 자막 언어는 지정 언어, 영상의 언어 정보, 영어, 한국어, 그 밖의 언어 순으로 고른다. 같은 언어면 제공 자막을 우선한다. 자동 번역 트랙은 제외한다. `--lang ko`는 한국어 자막이 있으면 우선한다는 뜻이다.
- 자막 본문을 가져오다 오류가 난 경우에는 음성 수집으로 전환하지 않는다. 영상 사이에 5초를 두며 요청 제한(429)이나 봇 확인 메시지를 감지하면 일괄 작업을 멈춘다. 나중에 같은 명령을 실행하면 완료된 항목을 건너뛰고 나머지를 다시 시도한다. 한 편씩 실행할 때 첫 미완료 항목을 계속 처리하게 된다면 허용된 범위에서 `--all`을 쓰거나 보유한 파일을 가져온다. 삭제, 권한 제한, 형식 부재, 사이트 변경 등으로 일부 자료를 얻지 못할 수 있다.
- 결과는 주소별로 `library/` 아래에 저장한다. `catalog.json`은 목록, `items/`는 항목별 처리 결과, `media/`는 선택한 영상 파일이다. `notes/*.md`와 `index.html`, `urls-*.txt`는 실행할 때 다시 만들므로 글을 편집할 때는 별도 파일로 복사한다. 원래 목록에서 빠진 영상의 기존 자료는 자동으로 지우지 않는다.
- 한국어 주제를 직접 붙이려면 해당 서재 폴더의 `topics-ko.json`에 `{"VIDEO_ID": "한국어 주제"}`처럼 영상 ID와 표시할 문구를 적는다. 제목이나 본문은 자동 번역하지 않는다.

## 보유한 파일 가져오기

이미 저장한 목록에 있는 영상과 파일 이름을 맞춘다. `catalog.json`에서 영상의 `id`를 확인하고 파일 이름을 `<영상ID>.txt`처럼 지정한다. 같은 ID에 여러 형식이 있으면 UTF-8 텍스트, YouTube JSON3, 음성·영상 순서로 본다. 텍스트는 `0:35`처럼 시각이 따로 있거나 `0:35 본문`처럼 한 줄에 있어도 된다. 시각이 없으면 첫 시각은 0초다.

```sh
./읽기.command --files "$HOME/Downloads/transcripts" "$url"
./읽기.command --files "$HOME/Downloads/transcripts" --speech "$url"
```

두 번째 명령은 mp3, m4a, wav, aiff, mp4, webm, mkv, mov도 읽는다. 파일 이름의 확장자는 소문자를 쓴다. 이 모드는 YouTube를 조회하지 않는다. 음성 인식 모델이 없다면 처음 한 번 내려받는다. 기존 본문은 덮어쓰지 않는다.

## 도구와 테스트

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)의 다국어 base 모델을 CPU에서 사용한다. 모델은 `models/`에 저장한다. Whisper에 별도 API 키는 필요 없으며 음성을 외부 전사 서비스로 보내지 않는다. YouTube 조회와 최초 설치에는 네트워크가 필요하다.
- 음성 인식까지 미리 설치하려면 `uv sync --locked --python 3.11 --extra speech`를 실행한다. 로컬 테스트는 `.venv/bin/python -B -m unittest -v`로 실행한다.
- [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api)는 개별 영상 ID로 자막을 얻는 대안이지만 문서화되지 않은 인터페이스에 의존한다. Channel Atlas는 자막을 가져올 때도 yt-dlp를 사용하며 `youtube-transcript-api`를 설치하지 않는다.
