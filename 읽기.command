#!/bin/zsh
set -eu
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd -- "${0:A:h}"

if (( $# == 0 )); then
  print 'Channel Atlas'
  if [[ -s library/default-url.txt ]]; then
    print -r -- "빈칸으로 두면 다음 주소를 사용합니다. $(<library/default-url.txt)"
  fi
  read -r 'source_url?유튜브 주소  › '
  if [[ -z "$source_url" && ! -s library/default-url.txt ]]; then
    print -u2 '채널, 재생목록 또는 영상의 유튜브 주소를 입력하세요.'
    exit 2
  fi
  print '
  1  서재 열기 (처음이면 목록 조회)
  2  미완료 영상 한 편의 자막 받기
  3  미완료 전체의 자막 받기
  4  미완료 전체의 자막 받기 + 자막이 없으면 음성 인식
  5  동영상 목록 새로고침
  6  낮은 해상도 영상 전체 저장 (360p 이하, 별도 작업)

  YouTube 자동 접근과 자료 이용이 허용된 범위에서 실행하세요.
  4번은 음성 인식용 모델을 처음 한 번 설치할 수 있습니다.'
  read -r 'action?선택 [1]  › '
  case "$action" in
    ""|1) set -- --view ;;
    2) set -- --limit 1 ;;
    3) set -- --all ;;
    4) set -- --all --speech ;;
    5) set -- --index ;;
    6) set -- --all --video ;;
    *) print -u2 '1부터 6까지 중 하나를 선택하세요.'; exit 2 ;;
  esac
  set -- "$@" --open
  if [[ -n "$source_url" ]]; then set -- "$@" -- "$source_url"; fi
fi

if [[ ! -x .venv/bin/python ]]; then
  uv sync --locked --python 3.11
fi
if (( ${@[(Ie)--speech]} )) && ! .venv/bin/python -B -c 'import importlib.util, sys; sys.exit(importlib.util.find_spec("faster_whisper") is None)'; then
  uv sync --locked --extra speech
fi
exec .venv/bin/python -B reader.py "$@"
