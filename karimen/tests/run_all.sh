#!/bin/bash
# 見本づくり・比べ用の試験を全部流す（2026-10-08 リファクタリングPR1）。使い方: run_all.sh コードのフォルダ 出力のまとめフォルダ
# 中身：通しの試験（e2e.py：見張りから結果・台帳・記録まで。AIは控えだけで送信0件）→ 照合の試験（qtest.py：正解269人×3向き・本番の紙・鬼テスト・わざと壊す）
# どちらも guard.sh を通す（本番の見張りの画面が読んでいる間・空きメモリが足りない間は譲る）。重いので1本ずつ流す。
# ほかの重い試験と重ならないよう、heavy.sh と同じ順番待ちの鍵（heavy.lock）を取ってから流す
# （heavy.sh そのものは通さない：スレッド数を4に絞る設定が入り、本番と違う条件になって結果が変わりうるため）
# 軽い試験：run_all.sh --quick コードのフォルダ 出力のまとめフォルダ
#   正解269人×3向きの照合だけを流し（約5分）、見本の出力（test_config.json の「見本の出力のまとめ」）の同じ部分と1文字ずつ比べる。
#   直している途中の確かめ用。PRを出す前は、必ず全部の試験を流して golden.py で直す前の版の出力と比べる
# 出力のまとめフォルダに前の試験の出力（e2e・qtest）が残っているときは、消さずに理由を出して止める（2026-10-10。前は前の照合の出力を消していた。
# 試験の出力は消さない決まり）。別の出力のまとめフォルダを渡す
set -e
QUICK=0; if [ "$1" = "--quick" ]; then QUICK=1; shift; fi
HERE=$(cd "$(dirname "$0")" && pwd); CODE=$(cd "$1" && pwd); ROOT=$2
if [ $QUICK = 1 ]; then OLD="qtest"; else OLD="e2e qtest"; fi
for o in $OLD; do
  if [ -e "$ROOT/$o" ]; then echo "出力のまとめフォルダに前の試験の出力がある: $ROOT/$o。消さないので止めた（何も流していない）。対処: 別の出力のまとめフォルダを渡す" >&2; exit 1; fi
done
# 部品の python（loguru の入った python）の場所だけは、test_config.json から grep で読む（testcfg.py は loguru で値を出すので、
# loguru の入っていないシステムの python3 では動かない。2026-10-10）。残りの項目は、その python で testcfg.py から読む
PY=$(grep -oP '"部品のpython"\s*:\s*"\K[^"]+' "${KARIMEN_TEST_CONFIG:-$HERE/test_config.json}")
if [ ! -x "$PY" ]; then echo "test_config.json の「部品のpython」が動かせない: '$PY'" >&2; exit 1; fi
if [ $QUICK = 1 ]; then
  G=$("$PY" "$HERE/testcfg.py" 見本の出力のまとめ)
  mkdir -p "$ROOT"; echo "$CODE" > "$ROOT/code.txt"
  GUARD_OUT="$ROOT/qtest" flock /home/aokei/ocr_test/heavy.lock "$HERE/guard.sh" bash -c "source '$("$PY" "$HERE/testcfg.py" 部品の環境)'; PYTHONWARNINGS=ignore '$PY' '$HERE/qtest.py' '$CODE' '$ROOT/qtest' rescore > '$ROOT/qtest.console.txt' 2>&1" \
    || { rc=$?; echo "照合の試験が失敗した（終了コード $rc）。見本とは比べない: $ROOT/qtest.console.txt" >&2; exit $rc; }
  "$PY" "$HERE/golden.py" "$G/qtest/rescore" "$ROOT/qtest/rescore" --code-a="$(cat "$G/code.txt")" --code-b="$CODE"
  exit $?
fi
mkdir -p "$ROOT"; echo "$CODE" > "$ROOT/code.txt"
echo "$(date +%T) 通しの試験を始める"
# guard.sh には出力のフォルダを GUARD_OUT で渡す（本番に譲ってやり直すとき、途中の出力を消さずに別の名前へ移すため）。
# 試験が失敗したら、理由を出して止める（2026-10-15。前は guard.sh が失敗でも0を返し、次の試験へ進んで「全部終わり」と出た）
GUARD_OUT="$ROOT/e2e" flock /home/aokei/ocr_test/heavy.lock "$HERE/guard.sh" "$PY" "$HERE/e2e.py" "$CODE" "$ROOT/e2e" \
  || { rc=$?; echo "$(date +%T) 通しの試験が失敗した（終了コード $rc）。照合の試験は流さない" >&2; exit $rc; }
echo "$(date +%T) 照合の試験を始める"
GUARD_OUT="$ROOT/qtest" flock /home/aokei/ocr_test/heavy.lock "$HERE/guard.sh" bash -c "source '$("$PY" "$HERE/testcfg.py" 部品の環境)'; PYTHONWARNINGS=ignore '$PY' '$HERE/qtest.py' '$CODE' '$ROOT/qtest' > '$ROOT/qtest.console.txt' 2>&1" \
  || { rc=$?; echo "$(date +%T) 照合の試験が失敗した（終了コード $rc）: $ROOT/qtest.console.txt" >&2; exit $rc; }
echo "$(date +%T) 全部終わり → $ROOT"
