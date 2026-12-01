#!/bin/bash
# 本番優先で試験を流す（2026-10-06 決めた決まり）。使い方: guard.sh コマンド...
# 次のどれかのときは試験を子の処理まで強制終了して譲り、本番が空いてから最初からやり直す：
#  ・本番の未分類フォルダにPDFがある（＝見張りの画面が読んでいる間）
#  ・空きメモリが700MB未満
# ほかの重い試験との順番待ちは、呼ぶ側で heavy.lock を取って行う（run_all.sh）
# 終了コードは、最後に最後まで流れた回のコマンドの終了コードをそのまま返す（2026-10-15。前は失敗しても0を返し、run_all.sh が次の試験へ進んだ）
# 環境変数：GUARD_OUT＝コマンドの出力のフォルダ。譲ってやり直す前に、途中まで書いた出力を消さずに「元の名前_譲った_時分秒」へ移す
#   （2026-10-15。前はやり直しが「出力のフォルダがもうある」で必ず止まった）。GUARD_MEMINFO・GUARD_WAIT は試験（tests/test_guard.py）で使う
HERE=$(cd "$(dirname "$0")" && pwd)
# 本番の未分類フォルダは、現場の設定.json（場所は test_config.json の「現場の設定」）から読む（2026-10-08 直書きをやめた）
# 部品の python（loguru の入った python）の場所だけは grep で読む（testcfg.py は loguru で値を出すので、システムの python3 では動かない。2026-10-10）
PY=$(grep -oP '"部品のpython"\s*:\s*"\K[^"]+' "${KARIMEN_TEST_CONFIG:-$HERE/test_config.json}")
IN=$("$PY" "$HERE/testcfg.py" --現場の設定 未分類フォルダ)
if [ -z "$IN" ]; then echo "本番の未分類フォルダが読めない（test_config.json の「部品のpython」「現場の設定」を確かめる）" >&2; exit 1; fi
MEMINFO=${GUARD_MEMINFO:-/proc/meminfo}
mem_mb() { awk '/MemAvailable/{print int($2/1024)}' "$MEMINFO"; }
# 譲る理由があれば WHY に書いて 0 を返す（2026-10-15。前は理由を持たず、空きメモリ不足でも「本番が動いた」と書いた）
busy() {
  # 拡張子の大文字・小文字を問わず1本でもあれば譲る（2026-10-15。前の ls 未分類/*.pdf 未分類/*.PDF は、片方の形が無いと失敗を返すので、
  # 小文字と大文字の PDF が両方そろわない限り譲らなかった）
  if compgen -G "$IN/*.[pP][dD][fF]" >/dev/null; then WHY="本番の未分類フォルダにPDFがある（$IN）"; return 0; fi
  local m; m=$(mem_mb)
  if [ "$m" -lt 700 ]; then WHY="空きメモリが${m}MB（700MB未満）"; return 0; fi
  # 本番が読んでいるかは、未分類フォルダにPDFがあるかだけで判断する（見張りは読み終えるまでPDFを未分類に置いたままにする）。
  # 見張りのCPUで判断する条件は外した（2026-10-06：読んでいないときにも当たる恐れがあったため）
  sleep 1
  return 1
}
# 処理と、その下の処理を孫の代まで全部止める。下から順に止める（2026-10-15。前は子を先に止めたので、孫が親を失って残った）
kill_tree() {
  local c
  for c in $(pgrep -P "$1"); do kill_tree "$c"; done
  kill -9 "$1" 2>/dev/null
}
while :; do
  # GUARD_WAIT 秒（既定30秒）続けて空いていて、空きメモリが START_MB（既定2600MB＝試験の最大1.8GB＋決まりの0.7GB）以上なら始める（止まっては始めるの繰り返しを防ぐ）
  n=0; while [ $n -lt "${GUARD_WAIT:-30}" ]; do if busy || [ "$(mem_mb)" -lt "${START_MB:-2600}" ]; then n=0; else n=$((n+1)); fi; sleep 1; done
  "$@" & P=$!; ok=1
  while kill -0 $P 2>/dev/null; do
    if busy; then kill_tree $P; ok=0; echo "$(date +%T) 試験を終わらせて譲った（理由：$WHY。あとでやり直す）" >&2; break; fi
  done
  wait $P 2>/dev/null; rc=$?
  [ $ok = 1 ] && exit $rc
  if [ -n "$GUARD_OUT" ] && [ -e "$GUARD_OUT" ]; then
    A="${GUARD_OUT}_譲った_$(date +%H%M%S)"
    mv "$GUARD_OUT" "$A" && echo "$(date +%T) 途中まで書いた出力は消さずに移した: $A" >&2
  fi
done
