#!/bin/bash
# 再テストの準備（2026-10-05）：同じPDFをもう一度読ませるため、台帳と前の結果を「控え」フォルダへ移す（消さない）。
# 使い方: retest_prep.sh [設定.json]   （省くと今の現場の設定.json。再テストの準備.bat から呼ぶ）
# 触るもの：台帳フォルダの台帳.csv、読取結果フォルダの *.csv（と *.rows.json）。触らないもの：PDF、記録_*.txt、名簿、設定、プログラム。
# 台帳フォルダ・読取結果フォルダ・未分類フォルダの場所は設定.json から読む（2026-10-10。前はフォルダの場所と名前を直書きしていた）
# 戻し方：控えフォルダの中身を元の場所へ戻す
CONF=${1:-${OCR_CONF:-/mnt/c/Users/aokei28/Desktop/仮メンOCR_試作/設定.json}}
if [ ! -f "$CONF" ]; then echo "設定.json が見つからない: $CONF。何も動かしていません。対処: 設定.json の場所を渡す（retest_prep.sh 設定.json）"; exit 1; fi
# 設定.json の1項目（文字の値）を読む。値は場所なので引用符の中に " は入らない
item() { grep -oP "\"$1\"\\s*:\\s*\"\\K[^\"]+" "$CONF" | head -1; }
BOOK=$(item 台帳フォルダ); RES=$(item 読取結果フォルダ); IN=$(item 未分類フォルダ)
if [ -z "$BOOK" ] || [ -z "$RES" ]; then echo "設定.json に「台帳フォルダ」「読取結果フォルダ」が無い: $CONF。何も動かしていません。対処: 設定.json に足す"; exit 1; fi
win() { wslpath -w "$1" 2>/dev/null || echo "$1"; }   # エクスプローラーで探せる Windows の書き方にする
if [ -f "$BOOK/.見張り中.lock" ] && ! flock -n "$BOOK/.見張り中.lock" true; then echo "見張りの画面が動いています。先に見張りの画面を閉じてから、もう一度実行してください。何も動かしていません。"; exit 1; fi   # 見張りが持つ鍵で確かめる
T=$(date +%Y%m%d_%H%M%S); K1="$BOOK/控え_$T"; K2="$RES/控え_$T"
mkdir -p "$K1" "$K2"
n1=0; [ -f "$BOOK/台帳.csv" ] && mv "$BOOK/台帳.csv" "$K1/" && n1=1
n2=$(find "$RES" -maxdepth 1 -type f \( -name '*.csv' -o -name '*.rows.json' \) | wc -l)
find "$RES" -maxdepth 1 -type f \( -name '*.csv' -o -name '*.rows.json' \) -exec mv {} "$K2/" \;
echo "台帳を ${n1} 個、結果を ${n2} 個、控えへ移しました。"
echo "  台帳の控え: $(win "$K1")"
echo "  結果の控え: $(win "$K2")"
echo "これで、前に読んだPDFも、もう一度読みます。起動.bat を起動してから、PDFを $(basename "${IN:-未分類フォルダ}") に入れてください。"
