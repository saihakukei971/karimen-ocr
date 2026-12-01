# 01 common（karimen/common/）

このフォルダは、プログラムのどこからでも使う「共通の土台」です。設定.json※1 を読んで確かめる係、PDF1本を読む間だけ物を覚えておく入れ物、文字の形をそろえる小道具、画像の読み書き、書きかけのファイルを置かない書き方、表示（ログ※2）の出し方（2026-10-19 から、見張り以外の入口も見張りと同じ詳しい記録を台帳フォルダに書く）、失敗の受け止め方（2026-10-19 から。try/except の代わりに loguru の logger.catch に任せる共通の形）、の7つが入っています。見張り※3 も一括の入口※4 も名簿づくり※5 も、動き始めるときに必ずここを通ります。

※1 設定.json：端末ごとに変わる場所（名簿.csv・開催場マスタ・Tesseract などの置き場）と、動きの細かい数（間隔・上限など）を書いた、現場側のファイル。プログラムを書き換えずに、このファイルだけで動きを変える。中身の全項目は docs/設定と環境変数.md の「設定.json の全項目」 にある。
※2 表示（ログ）：プログラムが何をしたか・何が起きたかを、時刻つきで画面やファイルに書き残したもの。このプログラムは loguru※6 だけで出し、print（画面に文字を出す Python の命令）は使わない決まり。
※3 見張り：未分類フォルダを一定の間隔で見て、PDF が来たら読むプログラム（karimen/watcher.py から始まる）。本番で動いているのはこれ。
※4 一括の入口：フォルダの中の PDF をまとめて読む入口（karimen/run.py）。開発や試験で使う。
※5 名簿づくり：選手名簿（名簿.csv）を作り直すプログラム（karimen/data/make_roster.py）。見張りが起動時と毎日1回動かす。
※6 loguru：Python で表示と記録を出す部品。logger.info('…') のように1行で書ける。
※7 環境変数：プログラムを動かすときに外から渡せる「名前＝値」の組。親のプログラムが入れた値は、そこから動かした別のプログラム（子の処理）にもそのまま渡る。
※8 OCR：画像に写った文字を読み取って、文字のデータにすること。

［このフォルダのファイル］

| ファイル | 行数 | 何のためか（素人向け1行） |
|--|--:|--|
| __init__.py | 8 | フォルダの説明の文だけ（動く処理は無い） |
| config.py | 198 | 設定.json を読み、足りない項目・形の違う値が無いか確かめ、場所を環境変数※7 にも入れる。見張りの「台帳フォルダ」も、見張り以外の入口が詳しい記録の置き場に使えるよう受け取る（2026-10-19） |
| fileio.py | 13 | ファイルを一時ファイルに書いてから名前を付け替え、書きかけのファイルを置かない |
| image_io.py | 71 | 画像を読む・書く（Windows の日本語の場所でも失敗しない形）。読めなかったときは、どの画像がなぜ読めないかを注意で出し、見張りがページの記録に載せられるよう覚えておく |
| job.py | 44 | PDF1本を読む間だけ覚えておく物（向きをそろえた画像など）の入れ物 |
| logsetup.py | 209 | 表示を loguru で出す用意と、止まるときに理由を出す仕掛け。見張り以外の入口も、見張りと同じ 詳しい記録_日付.log を台帳フォルダに書く用意（add_detail。2026-10-19）。その用意の注意は、画面のふだんの行と別の流れ（標準エラー）に出す（2026-10-19） |
| text.py | 83 | 文字の形をそろえる・古い字を今の字に直す（表は settings/old_kanji.json から読む）・読み取った文字の箱の位置を測る、と紙の決まった書き方（正規表現） |
| catch.py | 52 | 処理の途中の失敗（例外）を受け止める共通の形。前の try/except の代わりに、失敗を受け止めるファイルはどれもこれを使う（2026-10-19） |

コードの中の詳しい説明文（引数・返り値・変える物・例外の理由）と、前に処理の行に付いていた解説のコメントは、コードから docs/関数ごとの説明_common.md に移してあります。この資料の行ごとの解説は、今のコード（版 11871ed に、2026-10-10 の「コード解説を書いて見つかった直す点」の直しを足した物）の処理を読み、その資料と照らして書いたものです。引用と解説の見方は 00_読み方とチートシート.md の (1) にあります。

(5) job.py の節は、2026-10-17 のAIの残高切れの直しの版 e37aae6 に合わせて、足した持ち物 race_logged・ai_probed・ai_stop_noted の行と解説を入れました（上の表の job.py の行数もその版で数え直しました）。

［このフォルダの中の呼び合い］

```text
common/config.py   ← 入口（watcher.py・run.py・assen_ocr.py・data/make_roster.py）が Settings.load を呼ぶ
                   ← 別の処理として動く各段（judge/result.py・ocr/pages.py）と試験の道具が Settings.from_env を呼ぶ
                   ← 設定.json を読まない段・道具（ocr/header_race.py・ocr/pdf/image.py）が book_dir_from_env で台帳フォルダを受け取る（2026-10-19）
common/logsetup.py ← 入口と各段が最初に setup_tool を呼ぶ。止まる所を stop_reasons で囲む
                   ← 見張り以外の入口と各段（run.py・assen_ocr.py・data/make_roster.py・ocr/pages.py・judge/result.py・ocr/header_race.py・ocr/pdf/image.py）が、
                     台帳フォルダを受け取った後に add_detail を呼び、詳しい記録_日付.log を足す（2026-10-19）
common/job.py      ← watch/process_pdf.py が PDF ごとに PdfJob を作り、読み取り・照合・AIの確かめへ渡す
   └→ common/image_io.py（ディスクから画像を読むとき）
common/image_io.py ← watch/process_pdf.py が、PDF を画像にした後と1ページ読むごとに take_not_read で読めなかった画像を取り出し、記録に載せる（2026-10-19）
common/text.py     ← data/names.py・match/・ocr/・judge/・assen_ocr.py が文字の小道具と正規表現を使う
common/fileio.py   ← run.py・data/make_roster.py・ocr/・watch/・judge/ai/ が書きかけを置かない書き方に使う
common/catch.py    ← 失敗を受け止める所（試験を除く25ファイル）が catch を使い、そのうち13ファイルが chained も使う（2026-10-19）。
                     common/logsetup.py は common の読み込みより前に動くので、ファイルの場所で直に読む
```

====

## (1) karimen/common/__init__.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
「このフォルダは共通の部品の置き場」という説明の文だけが書いてあります。Python では、フォルダに __init__.py があると、そのフォルダを「部品のまとまり（パッケージ）」として読み込めます。中の行は、config.py・job.py・text.py・image_io.py・fileio.py・logsetup.py の6つの役目の一覧です（fileio.py と logsetup.py は 2026-10-10 に一覧へ足した。下の「くせ」を見る）。

### 開発者向け：中にある物
・定数・クラス・関数は無し。説明の文（docstring）だけ。読み込んでも何も起きない（副作用なし）。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから8行目までは、このフォルダの説明の文（docstring：三つの「"」で囲んだ説明の文字。動きには使わない）。1行目は「照合・読み取り・見張りが共通で使う物」という、フォルダ全体の説明
"""照合・読み取り・見張りが共通で使う物（2026-10-08 構成の作り直しで分けた）。
# config.py の役目：端末ごとに変わる場所を、現場の設定.json から読む
・config.py：端末ごとに変わる場所を設定.json から読む（Settings）
# job.py の役目：PDF1本を読む間だけ覚えておく物を、1つの入れ物にまとめる
・job.py：PDF1本の間だけ覚える物（PdfJob。向きをそろえた画像・AIの答えなし・Tesseract の失敗を数えた切り抜き）
# text.py の役目：文字の形をそろえる小道具と、読み取った文字の箱の位置を測る小道具
・text.py：文字の正規化と、読み取りの箱の位置の小道具
# image_io.py の役目：画像の読み書き（日本語の場所でも失敗しない形）
・image_io.py：画像の読み書き（日本語を含む場所でも読み書きできる形）
# fileio.py の役目：一時ファイルに書いてから名前を付け替え、書きかけのファイルを置かない
・fileio.py：書きかけを置かない書き方（一時ファイルに書いてから名前を付け替える write_then_replace）
# logsetup.py の役目：見張り以外の入口の表示を loguru で出す用意と、止まるときに理由を出す仕掛け
・logsetup.py：見張り以外の入口の表示を loguru で出す用意（setup_tool）と、止まる理由の出し方（stop・stop_reasons）
# 2026-10-10 に上の2行を足したという印。最後の「"""」で説明の文が終わる（このファイルには説明の文しか無く、動く処理は無い）
（2026-10-10：一覧に fileio.py・logsetup.py を足した）"""
```


### このファイルのくせ・直すべき点

［コード・試験・記録で確かめた］
・場所：説明の文の一覧。
・直した（2026-10-10）：前は config.py・job.py・text.py・image_io.py の4つだけが載っていて、fileio.py と logsetup.py が載っていなかった。一覧に2つの1行ずつを足した（説明の文だけの直しなので、動きは変わらない）。

====

## (2) karimen/common/config.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
設定.json の「ただ1つの受付」です。プログラムのほかの所は設定.json を直接開かず、入口がここで作った Settings（設定の入れ物）を受け取って使います。

ここがすること
・設定.json を開いて読む。無い・読めない（カンマの抜けなど）ときは、理由と直し方を出して止める
・必ず要る5つの場所（名簿ファイル・開催場マスタ・Tesseractの場所・Windowsの一時フォルダ・AIのキーのファイル）が書いてあるかを確かめる。足りなければ全部まとめて1回で知らせて止める
・読み取りの部品の調整の5項目と「名簿_現役とみなす出走日」と「Tesseractの待ち_秒」（2026-10-10 から）の形を確かめる。形が違えば止める
・読んだ場所を環境変数（OCR_ で始まる名前）にも入れる。見張りから別の処理として動かす名簿づくりや、一括の入口が動かす各段にも、同じ値がそのまま渡るようにするため
・別の処理として動いた側は、環境変数から同じ Settings を作り直す（from_env）
・見張りの設定の項目「台帳フォルダ」（記録の置き場）が書いてあれば、それも受け取って環境変数 OCR_BOOK に入れる（2026-10-19 から）。見張り以外の入口（一括の入口・各段・名簿づくり・あっせん表の道具）が、見張りと同じ 詳しい記録_日付.log をそのフォルダに書くため。無くても止めない

※ Tesseract：RapidOCR とは別に作られた文字読みの部品。整理番号を読む3人目の読み手に使う。
※ RapidOCR：画像から文字の場所を探し、文字を読む部品。このプログラムの読み取りの本体。
※ スレッド：1つのプログラムの中で同時に進む処理の筋。数を増やすと速くなるが、CPU とメモリを多く使う。

### 開発者向け：中にある物

定数（どれもファイルを読み込んだときに1回だけ作り、その後は変えない）

| 名前 | 中身 | 使う所 |
|--|--|--|
| NEEDED | 必須の5項目：設定.json の項目の名前 → 環境変数の名前（OCR_ROSTER・OCR_MASTER・OCR_TESS・OCR_WINTMP・OCR_AIKEY） | Settings.load・KEY_OF |
| EXTRA | 予備の1項目：名簿_手元のDB → OCR_WORKDB | Settings.load・KEY_OF |
| SHARED | 見張りの設定の項目で、見張り以外の入口も使う1項目：台帳フォルダ → OCR_BOOK（2026-10-19。無くても動く） | Settings.load・KEY_OF・book_dir_from_env |
| KEY_OF | 環境変数の名前 → 設定.json の項目の名前（NEEDED と EXTRA と SHARED の逆引き） | need の止める文 |
| TESS_TIMEOUT | 10.0（Tesseract の待ちの秒の既定） | Settings の欄の既定・_tess_timeout・from_env |
| ACTIVE_SINCE | '2024/01/01'（現役とみなす出走日の既定） | Settings の欄の既定・_active_since |
| MEDIATION_FILE_NAME | 'あっせん_DB書き出し.tsv'（設定.json に「あっせん_置き場のファイル」が無いときの名前。2026-10-22 あっせんの表で整理番号を照らすため） | mediation_path |
| TUNING | 読み取りの調整の5項目 → 環境変数（OCR_THREADS・OCR_DET・OCR_RECW・OCR_RECW_X・OCR_DET_ENGINE） | _tuning |
| DET_ENGINES | ('openvino', 'onnxruntime')。「場所探しの部品」に書ける値 | _tuning |

クラス

・Settings（dataclass、frozen＝作った後は書き換えられない）
・寿命：起動から終わりまで（入口が1回だけ作り、要る部品へ引数で渡す）
・欄：path・roster_file・venue_master・tesseract・win_tmp・ai_key_file・work_db・tess_timeout・active_since・book_dir（台帳フォルダ。無ければ空。2026-10-19）・mediation_file（あっせんの書き出したファイルの場所。2026-10-22）・raw（設定.json の中身そのもの）

| 関数 | 入力 | 出力 | 副作用（値を返す以外に外に残す変化） | 止まるとき |
|--|--|--|--|--|
| Settings.load(path) | 設定.json の場所 | Settings | 環境変数に、場所の項目（NEEDED・EXTRA・SHARED のうち書いてある物）・調整の項目（まだ入っていない物だけ）・OCR_CONF・OCR_TESS_TIMEOUT を入れる | ファイルが無い・JSON が読めない・必須の項目が無い・調整の項目や出走日や Tesseract の待ちの秒の形が違う（SystemExit に理由の文。JSON が読めないときは、受け止めた ValueError を chained で道筋につなぐ） |
| Settings.from_env() | なし（環境変数を読む） | Settings（active_since と raw は既定の値。book_dir は OCR_BOOK、無ければ空） | なし | 必須の環境変数が無い（need が止める） |
| mediation_path(given, roster_file) | 設定に書かれたあっせんのファイルの場所・名簿ファイルの場所 | あっせんのファイルの場所（書かれていなければ名簿ファイルと同じフォルダの MEDIATION_FILE_NAME。2026-10-22） | なし | 止まらない |
| book_dir_from_env() | なし（環境変数 OCR_BOOK を読む） | 台帳フォルダの場所（無ければ空の文字） | なし | 止まらない |
| _tuning(c, path) | 設定.json の中身・場所 | 環境変数の名前 → 入れる文字 | なし | 調整の項目の形が違う（全部まとめて1回） |
| _active_since(c, path) | 設定.json の中身・場所 | 'YYYY/MM/DD' の文字 | なし | 10字でない・ありえない日付 |
| _tess_timeout(c, path) | 設定.json の中身・場所 | Tesseract の待ちの秒（float） | なし | 数でない・0以下（2026-10-10 から） |
| need(name) | 環境変数の名前 | その値 | なし | 無いか空 |

呼ばれる所（grep で確かめた）
・Settings.load：watcher.py・run.py・assen_ocr.py・data/make_roster.py の4つの入口
・Settings.from_env：ocr/pages.py・judge/result.py（一括の入口が別の処理として動かす段）と、試験の道具
・need：Settings.from_env の中、data/make_roster.py の from_workdb（OCR_WORKDB）、assen_ocr.py の main（OCR_WINTMP・OCR_WORKDB）
・book_dir_from_env：Settings.from_env の中、ocr/header_race.py と ocr/pdf/image.py の「python -m で直に動かしたとき」の入口（設定.json を読まないので、入口が環境変数に入れた台帳フォルダを common/logsetup.py の add_detail へ渡す）
・Settings の book_dir：run.py・assen_ocr.py・data/make_roster.py・ocr/pages.py・judge/result.py が add_detail に渡す（見張りは、自分の設定の台帳フォルダ watch/base/config.py の book_dir を使うので、ここの欄は使わない）

使う物
・common/catch.py の catch と chained（この資料の (8)）：catch は Settings.load で設定.json を読む所と、_active_since で日付を確かめる所の例外の受け止めに使う（2026-10-19。前は try/except で受け止めていた）。chained は Settings.load で設定.json が読めずに止まる所で、受け止めた例外を止まる知らせの道筋につなぐのに使う（2026-10-19）

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから7行目までがファイルの説明の文（docstring）。1行目は「端末ごとに変わる場所を設定.json から読んで確かめる、ただ1つの所」という、このファイルの役目
"""端末ごとに変わる場所を、現場の設定.json から読んで確かめる、ただ1つの所（2026-10-09。2026-10-10 Settings にまとめた）。
# 入口（見張り・名簿づくり・一括の入口・あっせん表の道具）は、Settings.load に設定.json の場所を渡して呼ぶ、という決まり
・入口（見張り watcher.py・名簿づくり data/make_roster.py・一括の入口 run.py・あっせん表の道具 assen_ocr.py）が Settings.load(設定.json の場所) を呼ぶ
# 読んだ場所は環境変数（OCR_ で始まる名前）にも入れる。別の処理として動かす名簿づくり・読み取りの各段にも同じ値が渡るようにするため
・読んだ場所は環境変数（OCR_…）にも入れる。別の処理として動かす名簿づくり・読み取りの各段にも、そのまま渡るようにするため
# 別の処理として動いた側と試験の道具は、Settings.from_env() で環境変数から同じ物を作る、という決まり
・別の処理として動いた側（python -m judge.result など）と試験の道具は、Settings.from_env() で環境変数から同じ物を作る
# プログラムの中に既定の場所（決め打ちの置き場）は持たない。端末が変わったら設定.json を書き換えるだけで動くようにするため
・直書きの既定の場所は持たない（端末が変わったら設定.json を書き換えるだけで動くように）
# 足りない項目があれば、どの項目か・どう直すかを出して止める（黙って違う場所を使わない）
・足りない項目があれば、どの項目か・どう直すかを出して止める（黙って違う場所を使わない）
# 読み取りの部品の細かい調整（スレッド数など）も、設定.json に書けば環境変数に入れて部品へ渡す（2026-10-10 から）。「"""」で説明の文が終わる
・読み取りの部品の調整（スレッド数・場所探しの大きさ・文字読みの最低幅・場所探しの部品）も、設定.json に書けば環境変数に入れて部品へ渡す（2026-10-10）"""

# dataclasses を読み込む。データの入れ物のクラスを短く書ける、Python に最初から入っている部品
import dataclasses
# datetime を読み込む。日付を扱う部品（「名簿_現役とみなす出走日」が正しい日付かを確かめるのに使う）
import datetime
# json を読み込む。JSON（{ "名前": 値 } の形の文字のファイル）を読む部品。設定.json を読むのに使う
import json
# math を読み込む。数の小道具の部品（「Tesseractの待ち_秒」が無限大などでない、ふつうの数かを確かめるのに使う。2026-10-10）
import math
# os を読み込む。ファイルの場所・環境変数を扱う部品
import os
# typing から Any を読み込む。型の注釈で「どんな型でもよい」を表す印
from typing import Any
# common/catch.py から catch（処理の途中の失敗（例外）を受け止める共通の形）と chained（受け止めた後に起きた失敗に、最初の失敗をつなぐ物）を読み込む（2026-10-19。前の try/except の代わり。この資料の (8) を見る）
from common.catch import catch, chained

# 設定.json の項目 → 環境変数。どれも無いと動かない
# NEEDED（必須の項目の表）を作り始める。左が設定.json の項目の名前、右がそれを入れる環境変数の名前。「{」から下の「}」までが1つの辞書（名前と値の組の表）
NEEDED = {
    # 名簿ファイル（名簿.csv の場所）は、環境変数 OCR_ROSTER に入れる
    '名簿ファイル': 'OCR_ROSTER',  # 選手名簿（名簿.csv）
    # 開催場マスタ（開催場マスタ.csv の場所）は、OCR_MASTER に入れる
    '開催場マスタ': 'OCR_MASTER',  # 開催場マスタ.csv
    # Tesseract（整理番号を読むもう1つの部品）の場所は、OCR_TESS に入れる
    'Tesseractの場所': 'OCR_TESS',  # 整理番号の3人目の読み手
    # Windows の一時フォルダ（PDF を Windows の部品で描き直すときの置き場）は、OCR_WINTMP に入れる
    'Windowsの一時フォルダ': 'OCR_WINTMP',  # Windows の部品でPDFを描き直すときの置き場（render.ps1 もここに置く）
    # AI（Gemini）のキーを書いたファイルの場所は、OCR_AIKEY に入れる
    'AIのキーのファイル': 'OCR_AIKEY',  # AI（Gemini）のキーを書いたファイル（Git には入れない）
# NEEDED の辞書の終わり
}
# 開発の予備だけで使う項目（名簿づくりの --workdb・あっせん表の道具）。無くても動く
# EXTRA（無くても動く予備の項目）。名簿_手元のDB は OCR_WORKDB に入れる。名簿づくりの --workdb とあっせん表の道具だけが使う
EXTRA = {'名簿_手元のDB': 'OCR_WORKDB'}
# 見張りの設定の項目で、見張り以外の入口も使う物（2026-10-19 詳しい記録_日付.log を見張りと同じ台帳フォルダに書くため）。無くても動く
# SHARED（見張りの項目を、見張り以外の入口にも渡す表）。台帳フォルダ（見張りの記録の置き場）は OCR_BOOK に入れる。見張り以外の入口が、詳しい記録の置き場に使う
SHARED = {'台帳フォルダ': 'OCR_BOOK'}
# KEY_OF：環境変数の名前 → 設定.json の項目の名前、の逆引きの表。名前の前に星印を2つ付けた NEEDED と EXTRA と SHARED を { } に並べるのは、3つの辞書を1つに合わせる書き方。「{v: k for k, v in …}」は辞書の内包表記（1行で辞書を作る書き方）で、左右を入れ替えている
KEY_OF = {v: k for k, v in {**NEEDED, **EXTRA, **SHARED}.items()}
# Tesseract が1か所を読むのを待つ秒の既定値（10秒）。設定.json の「Tesseractの待ち_秒」が無いときに使う
TESS_TIMEOUT = 10.0
# あっせんの書き出したファイルの、設定.json に書かないときの名前（名簿ファイルと同じフォルダに置く。名簿書き出し_DB側.bat が書く。2026-10-22）
# 2026-10-22 あっせんの表で整理番号を照らすため：設定.json に「あっせん_置き場のファイル」が無いときに使う既定のファイルの名前（あっせん_DB書き出し.tsv）
MEDIATION_FILE_NAME = 'あっせん_DB書き出し.tsv'
# 予定表の書き出したファイルの既定の名前（予定表_DB書き出し.csv。名簿ファイルと同じフォルダに置く。2026-10-26）
SCHEDULE_FILE_NAME = '予定表_DB書き出し.csv'  # 予定表（nvis_mediation_races の書き出し）の既定の名前（名簿ファイルと同じフォルダ。2026-10-26）
# 手元の控えから名簿を作るとき、この日以降に出走した選手を現役とみなす既定の日（設定.json の「名簿_現役とみなす出走日」。2026-10-10 コードの直書きから出した。値は前と同じ）
# 名簿_現役とみなす出走日の既定値（2024/01/01）。この日以降に出走した選手を現役とみなす
ACTIVE_SINCE = '2024/01/01'
# 読み取りの部品の調整（設定.json の項目 → 環境変数）。2026-10-10 前は環境変数を手で入れるしかなかった。
# 部品（ocr/engine.py・ocr/page_engine.py・ocr/reread/rec.py）は読み込むときに環境変数を読むので、入口が部品を読み込む前に入れる。
# 書かなければ環境変数に入れず、部品の中の既定の値（スレッド数8・場所探しの大きさ2000・最低幅96・場所探しは openvino）のまま
# TUNING（読み取りの部品の調整の表）を作り始める。左が設定.json の項目の名前、右が環境変数の名前
TUNING = {
    # 読み取りのスレッド数（同時に動かす処理の筋の数）は OCR_THREADS に入れる
    '読み取りのスレッド数': 'OCR_THREADS',
    # 場所探しの大きさ（文字の場所を探すときの画像の長い辺の画素）は OCR_DET に入れる
    '場所探しの大きさ': 'OCR_DET',
    # 文字読みの最低幅（ページ全体を読むとき）は OCR_RECW に入れる
    '文字読みの最低幅': 'OCR_RECW',
    # 照合の読み直しの文字読みの最低幅は OCR_RECW_X に入れる
    '照合の読み直しの文字読みの最低幅': 'OCR_RECW_X',
    # 場所探しの部品（openvino か onnxruntime）は OCR_DET_ENGINE に入れる
    '場所探しの部品': 'OCR_DET_ENGINE',
# TUNING の辞書の終わり
}
# 「場所探しの部品」に書いてよい値は、この2つだけ（tuple：変えられない並び）
DET_ENGINES = ('openvino', 'onnxruntime')
```

【クラス Settings（頭の説明と持ち物）】

```python
# この下のクラスを dataclass にする印（デコレーター：@ で書いて役目を足す仕組み）。frozen=True は「作った後は中身を書き換えられない」という意味
@dataclasses.dataclass(frozen=True)
# Settings というクラス（データと処理をまとめた型）を作る。設定.json の中身を持つ入れ物
class Settings:
    # ここから51行目までがクラスの説明の文。設定.json の中身で、起動のときに1回だけ作り、要る部品へ渡す（作った後は書き換えない）
    """現場の設定.json の中身。起動のときに1回だけ作り、要る部品へ渡す（作った後は書き換えない）。
    # 寿命は起動から終わりまで
    寿命：起動から終わりまで
    # roster_file などの場所の欄は、設定.json の必須の項目（NEEDED）と予備の項目（EXTRA）から作る
    ・roster_file など場所の項目は、設定.json の必須の項目（NEEDED）と開発の予備の項目（EXTRA）
    # raw は設定.json の中身そのもの。見張りの間隔・AIの上限など、場所でない項目は raw から読む。「"""」で説明の文が終わる
    ・raw は設定.json の中身そのもの（見張りの間隔・AIの上限など、場所でない項目はここから読む）"""

    # 欄 path：設定.json の場所（文字）。環境変数から作ったときは OCR_CONF の値、無ければ空
    path: str  # 設定.json の場所（環境変数から作ったときは OCR_CONF。無ければ空）
    # 欄 roster_file：名簿.csv の場所
    roster_file: str  # 名簿ファイル（名簿.csv）
    # 欄 venue_master：開催場マスタ.csv の場所
    venue_master: str  # 開催場マスタ.csv
    # 欄 tesseract：Tesseract の場所
    tesseract: str  # Tesseract の場所
    # 欄 win_tmp：Windows の一時フォルダの場所
    win_tmp: str  # Windows の一時フォルダ
    # 欄 ai_key_file：AIのキーのファイルの場所
    ai_key_file: str  # AIのキーのファイル
    # 欄 work_db：名簿_手元のDB の場所（無ければ空）
    work_db: str  # 名簿_手元のDB（開発の予備。無ければ空）
    # 欄 tess_timeout：Tesseract の待ちの秒（小数）。書かなければ既定の10秒
    tess_timeout: float = TESS_TIMEOUT
    # 欄 active_since：現役とみなす出走日（文字）。書かなければ既定の 2024/01/01
    active_since: str = ACTIVE_SINCE
    # 欄 book_dir：台帳フォルダの場所（文字）。見張り以外の入口が、詳しい記録_日付.log を書く置き場に使う。書かなければ空（2026-10-19）
    book_dir: str = ''  # 台帳フォルダ（詳しい記録_日付.log の置き場。2026-10-19。設定.json に無ければ空）
    # 欄 schedule_file：予定表の書き出したファイルの場所（文字）。2026-10-26 予定表で R番号を照らすために足した。書かなければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv。無いうちは照らさない（今と同じ）
    schedule_file: str = ''  # 予定表_置き場のファイル（2026-10-26。書かなければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv。無いうちは照らさない＝今と同じ）
    # 欄 mediation_file：あっせんの書き出したファイルの場所（文字）。2026-10-22 あっせんの表で整理番号を照らすため。ファイルがまだ無いうちは照らさない（今と同じ動き）
    mediation_file: str = ''  # あっせん_置き場のファイル（2026-10-22。書かなければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv。無いうちは照らさない＝今と同じ）
    # 欄 raw：設定.json の中身そのもの（辞書）。default_factory=dict は「作るたびに新しい空の辞書を入れる」、compare=False は「2つの Settings を比べるときにこの欄は見ない」という意味
    raw: dict[str, Any] = dataclasses.field(default_factory=dict, compare=False)  # 設定.json の中身そのもの
```

【関数 Settings.load】

```python
    # この下の関数をクラスの関数（classmethod：作る前のクラスそのものから呼べる関数。最初の引数 cls はクラス自身）にする印
    @classmethod
    # load という関数を作る。設定.json の場所 path を受け取り、Settings を1つ作って返す
    def load(cls, path: str) -> 'Settings':
        # 関数の説明の文。設定.json を読み、場所の項目を環境変数に入れて返す。読めない・足りない・形が違うときは止める
        """設定.json を読み、場所の項目を環境変数に入れて返す。読めない・項目が足りない・値の形が違うときは止める。"""
        # 場所が空か、そこにファイルが無ければ
        if not path or not os.path.isfile(path):
            # 理由と対処の文を付けて止める（SystemExit：プログラムを終わらせる特別な例外。入口の stop_reasons が受け止めて記録に出す）。{path!r} は場所を引用符つきで出す書き方
            raise SystemExit(f'設定.json が見つからない（{path!r}）。対処: 起動の bat に書いた設定.json の場所を確かめる')
        # 受け止めた例外（処理を続けられない知らせ）を入れておく、空の入れ物（リスト）を用意する。list[BaseException] は「例外の一覧」という型の注釈
        caught: list[BaseException] = []
        # with で囲んだ下の1行で JSON の書き方の誤りか文字コードの誤り（どちらも ValueError の仲間）が起きたら、そこで受け止めて caught に足す（catch：例外を受け止める共通の形。この資料の (8)。with：囲んだ処理の前後に決まった仕掛けを動かす書き方。caught.append は「入れ物に足す」働き）。ほかの種類の例外は受け止めずに外へ上がる
        with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            # 設定.json を開いて JSON として読み、辞書 c にする。utf-8-sig はメモ帳が頭に付ける印（BOM）があっても読める文字の形。open をそのまま渡しているので、閉じるのは Python の後片付け任せ
            c = json.load(open(path, encoding='utf-8-sig'))
        # 受け止めた例外があれば（読めなかったとき）
        if caught:
            # 受け止めた例外を e に取り出す
            e = caught[0]
            # この中で起きた失敗の道筋に e をつなぐ（chained：受け止めた後に起きた失敗に、最初の失敗をつなぐ物。この資料の (8)）。下の止まる知らせ（SystemExit）の例外のつながりに、受け止めた ValueError が入る（2026-10-19）
            with chained(e):
                # 例外の中身 e と、カンマ・かっこ・引用符の抜けを直すように、という対処を付けて止める
                raise SystemExit(f'設定.json が読めない（{path}）: {e}。対処: カンマ・かっこ・引用符の抜けを直す')
        # NEEDED の項目のうち、設定.json に無いか空の物を並べる（リストの内包表記：for で回した結果を [ ] に集める書き方）
        miss = [k for k in NEEDED if not c.get(k)]
        # 足りない項目が1つでもあれば
        if miss:
            # 見出しの名前を README の実際の見出し「設定.json の全項目」に合わせた（2026-10-10。前は「設定.json の項目」で探せなかった）
            # 足りない項目を「・」でつないで、README の見出しを案内して止める（f文字列：f'…{値}…' の { } の所に値を入れる書き方）
            raise SystemExit(f'設定.json（{path}）に項目が無い: {"・".join(miss)}。対処: 設定.json に足す（項目の説明は README の「設定.json の全項目」）')
        # 読み取りの部品の調整の項目を確かめ、環境変数に入れる値の表を受け取る（下の _tuning。形が違えばそこで止まる）
        tuning = _tuning(c, path)
        # 現役とみなす出走日を確かめて受け取る（下の _active_since。形が違えばそこで止まる）
        active_since = _active_since(c, path)
        # Tesseract の待ちの秒を確かめて受け取る（下の _tess_timeout。書いてなければ既定の10秒。数でない・0以下ならそこで止まる。環境変数を入れる前に確かめる）
        tess_timeout = _tess_timeout(c, path)
        # 必須の項目と予備の項目と、見張り以外の入口も使う見張りの項目（台帳フォルダ）を1つずつ見る（k＝項目の名前、e＝環境変数の名前）
        for k, e in {**NEEDED, **EXTRA, **SHARED}.items():
            # 設定.json にその項目が書いてあり、空でなければ
            if c.get(k):
                # その値を文字にして環境変数に入れる（この処理と、ここから動かす別の処理に渡る）
                os.environ[e] = str(c[k])
        # 調整の項目を1つずつ見る（e＝環境変数の名前、v＝入れる文字）
        for e, v in tuning.items():
            # 環境変数がまだ無いときだけ入れる（setdefault）。試験や調べ物で手で入れてあれば、そちらを使う
            os.environ.setdefault(e, v)
        # 設定.json の場所を、どこから起動しても同じ所を指す形（絶対の場所）にして、環境変数 OCR_CONF に入れる
        os.environ['OCR_CONF'] = os.path.abspath(path)
        # 2026-10-22 あっせんの表で整理番号を照らすため：あっせんのファイルの場所を下の mediation_path で決め、環境変数 OCR_MEDIATION に入れる（別の処理として動く照合の段も同じファイルを読む）
        os.environ['OCR_MEDIATION'] = mediation_path(str(c.get('あっせん_置き場のファイル') or ''), str(c['名簿ファイル']))  # 別の処理として動かす照合の段にも渡す（2026-10-22）
        # 設定.json の「予定表_置き場のファイル」（無ければ名簿ファイルと同じフォルダの既定の名前）を、環境変数 OCR_SCHEDULE に入れる（別の処理として動かす照合の段にも渡すため。2026-10-26）
        os.environ['OCR_SCHEDULE'] = schedule_path(str(c.get('予定表_置き場のファイル') or ''), str(c['名簿ファイル']))  # 別の処理として動かす照合の段にも渡す（2026-10-26）
        # 確かめた Tesseract の待ちの秒を文字にして環境変数 OCR_TESS_TIMEOUT に入れる（別の処理の照合の段も同じ秒を使う）
        os.environ['OCR_TESS_TIMEOUT'] = str(tess_timeout)
        # Settings を1つ作って返す。ここから102行目までが、欄ごとに入れる値
        return cls(
            # path には設定.json の絶対の場所
            path=os.path.abspath(path),
            # roster_file には「名簿ファイル」の値を文字にして入れる
            roster_file=str(c['名簿ファイル']),
            # venue_master には「開催場マスタ」の値
            venue_master=str(c['開催場マスタ']),
            # tesseract には「Tesseractの場所」の値
            tesseract=str(c['Tesseractの場所']),
            # win_tmp には「Windowsの一時フォルダ」の値
            win_tmp=str(c['Windowsの一時フォルダ']),
            # ai_key_file には「AIのキーのファイル」の値
            ai_key_file=str(c['AIのキーのファイル']),
            # work_db には「名簿_手元のDB」の値。無いか空なら空の文字（「A or B」は A が空なら B）
            work_db=str(c.get('名簿_手元のDB') or ''),
            # tess_timeout には上で読んだ秒
            tess_timeout=tess_timeout,
            # active_since には上で確かめた日付
            active_since=active_since,
            # book_dir には「台帳フォルダ」の値。無いか空なら空の文字（2026-10-19）
            book_dir=str(c.get('台帳フォルダ') or ''),
            # mediation_file には、mediation_path で決めたあっせんのファイルの場所（2026-10-22 あっせんの表で整理番号を照らすため）
            mediation_file=mediation_path(str(c.get('あっせん_置き場のファイル') or ''), str(c['名簿ファイル'])),
            # 欄 schedule_file に、設定.json の「予定表_置き場のファイル」か、名簿ファイルと同じフォルダの既定の名前を入れる（schedule_path。2026-10-26）
            schedule_file=schedule_path(str(c.get('予定表_置き場のファイル') or ''), str(c['名簿ファイル'])),
            # raw には設定.json の中身そのもの
            raw=c,
        # Settings を作るかっこの終わり
        )
```

【関数 Settings.from_env】

```python
    # この下の関数もクラスの関数（classmethod）にする印
    @classmethod
    # from_env という関数を作る。環境変数から Settings を作って返す
    def from_env(cls) -> 'Settings':
        # 関数の説明の文。入口が環境変数に入れた場所から作る（別の処理として動いた各段・試験の道具が使う）。足りなければ止める
        """入口が環境変数に入れた場所から作る（別の処理として動いた各段・試験の道具が使う）。足りなければ止める"""
        # Settings を1つ作って返す。ここから117行目までが欄ごとの値
        return cls(
            # path には環境変数 OCR_CONF の値。無ければ空の文字
            path=os.environ.get('OCR_CONF', ''),
            # roster_file には OCR_ROSTER の値。need は無ければ止める関数（このファイルの最後）
            roster_file=need('OCR_ROSTER'),
            # venue_master には OCR_MASTER の値（無ければ止める）
            venue_master=need('OCR_MASTER'),
            # tesseract には OCR_TESS の値（無ければ止める）
            tesseract=need('OCR_TESS'),
            # win_tmp には OCR_WINTMP の値（無ければ止める）
            win_tmp=need('OCR_WINTMP'),
            # ai_key_file には OCR_AIKEY の値（無ければ止める）
            ai_key_file=need('OCR_AIKEY'),
            # work_db には OCR_WORKDB の値。無ければ空（予備の項目なので止めない）
            work_db=os.environ.get('OCR_WORKDB', ''),
            # tess_timeout には OCR_TESS_TIMEOUT の値を小数に直した物。無ければ既定の10秒。active_since と raw は書いていないので、既定の値（2024/01/01・空の辞書）になる
            tess_timeout=float(os.environ.get('OCR_TESS_TIMEOUT', TESS_TIMEOUT)),
            # book_dir には、下の book_dir_from_env で取った台帳フォルダ（環境変数 OCR_BOOK の値。無ければ空。止めない）（2026-10-19）
            book_dir=book_dir_from_env(),
            # mediation_file には、環境変数 OCR_MEDIATION の値（無ければ空）を mediation_path に渡して決めた場所。空なら名簿ファイルと同じフォルダの既定の名前（2026-10-22 あっせんの表で整理番号を照らすため）
            mediation_file=mediation_path(os.environ.get('OCR_MEDIATION', ''), need('OCR_ROSTER')),
            # 欄 schedule_file に、環境変数 OCR_SCHEDULE か、名簿ファイル（OCR_ROSTER）と同じフォルダの既定の名前を入れる（schedule_path。2026-10-26）
            schedule_file=schedule_path(os.environ.get('OCR_SCHEDULE', ''), need('OCR_ROSTER')),
        # Settings を作るかっこの終わり
        )
```

【関数 mediation_path】

```python
# mediation_path という関数を作る。引数は設定に書かれた場所（given）と名簿ファイルの場所（roster_file）で、あっせんのファイルの場所を文字で返す（2026-10-22 あっせんの表で整理番号を照らすため）
def mediation_path(given: str, roster_file: str) -> str:
    # 関数の説明の文（1行目）。設定.json の「あっせん_置き場のファイル」があればそれ、無ければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv
    """あっせんの書き出したファイルの場所（2026-10-22）。設定.json の「あっせん_置き場のファイル」があればそれ、無ければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv
    # 説明の文（2行目）。名簿の置き方と同じ既定にして、取り込みが始まった日から設定を触らずに照らし始められるようにした
    （名簿の「名簿_置き場のファイル」と同じ既定の置き方。取り込みが始まった日から、設定を触らずに照らし始める）"""
    # 書かれた場所があればそれを返す。空なら、名簿ファイルのフォルダ（os.path.dirname）に既定の名前をつないだ場所を返す（「A or B」は A が空なら B）
    return given or os.path.join(os.path.dirname(roster_file), MEDIATION_FILE_NAME)


# 関数 schedule_path の始まり。given（設定に書いた場所）と roster_file（名簿ファイルの場所）を受け取り、予定表のファイルの場所を返す（2026-10-26 足した）
def schedule_path(given: str, roster_file: str) -> str:
    # 関数の説明の文：設定.json の「予定表_置き場のファイル」があればそれ、無ければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv を返すこと
    """予定表の書き出したファイルの場所（2026-10-26）。設定.json の「予定表_置き場のファイル」があればそれ、無ければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv（あっせんと同じ置き方）"""
    # given が空でなければそれを、空なら名簿ファイルのフォルダに既定の名前をつないだ場所を返す
    return given or os.path.join(os.path.dirname(roster_file), SCHEDULE_FILE_NAME)
```

【関数 book_dir_from_env】

```python
# book_dir_from_env という関数を作る。引数は無く、台帳フォルダの場所を文字で返す（2026-10-19）
def book_dir_from_env() -> str:
    # 関数の説明の文。入口が環境変数に入れた台帳フォルダを返す。Settings を作らない段・道具も、詳しい記録の置き場に使う。無ければ空
    """入口が環境変数に入れた台帳フォルダ（Settings を作らない段・道具も、詳しい記録の置き場に使う。2026-10-19）。無ければ空"""
    # SHARED の表から「台帳フォルダ」の環境変数の名前（OCR_BOOK）を引き、その値を返す。無ければ空の文字（必須でないので need のように止めない）
    return os.environ.get(SHARED['台帳フォルダ'], '')
```

【関数 _tuning】

```python
# _tuning という関数を作る（名前の頭の「_」は、このファイルの中だけで使うという目印）。設定.json の中身 c と場所 path を受け取り、環境変数の名前 → 入れる文字 の辞書を返す
def _tuning(c: dict[str, Any], path: str) -> dict[str, str]:
    # 関数の説明の文。調整の項目のうち、書いてある物を確かめて返す
    """設定.json の読み取りの部品の調整（TUNING）のうち、書いてある物を確かめ、環境変数の名前 → 入れる文字 にして返す。"""
    # 返す辞書を空で用意する（out: dict[str, str] は「文字 → 文字の辞書」という型の注釈：中身の形を書いた目印で、Python は検査しない）
    out: dict[str, str] = {}
    # 形の違う項目の文を集める一覧を空で用意する
    bad = []
    # 調整の項目を1つずつ見る（k＝項目の名前、e＝環境変数の名前）
    for k, e in TUNING.items():
        # 設定.json に書いてなければ
        if k not in c:
            # 飛ばして次の項目へ（continue：この回の残りをやめて、次の回へ進む）
            continue
        # 書いてある値を v に取る
        v = c[k]
        # 場所探しの部品の項目なら
        if e == 'OCR_DET_ENGINE':
            # 値が openvino・onnxruntime のどちらでもなければ
            if v not in DET_ENGINES:
                # 「どれか」と書いた文を一覧に足す
                bad.append(f'「{k}」は {"・".join(DET_ENGINES)} のどれか（{v!r}）')
                # この項目は返す辞書に入れずに次へ
                continue
        # それ以外の項目（数の項目）で、整数でないか、true/false か、1より小さければ（Python では true/false も整数の仲間として扱われるので、isinstance(v, bool) で別に外す）
        elif not isinstance(v, int) or isinstance(v, bool) or v < 1:
            # 「1以上の整数」と書いた文を一覧に足す
            bad.append(f'「{k}」は1以上の整数（{v!r}）')
            # この項目は返す辞書に入れずに次へ
            continue
        # 合格した値を文字にして、環境変数の名前で辞書に入れる
        out[e] = str(v)
    # 形の違う項目が1つでもあれば
    if bad:
        # 全部を「／」でつないで、1回で止める（1つ直してまた止まる、を繰り返さないで済む）
        raise SystemExit(f'設定.json（{path}）の値の形が違う: {"／".join(bad)}。対処: 設定.json の値を直す（項目の説明は README の「設定.json の全項目」）')
    # 環境変数の名前 → 入れる文字 の辞書を返す
    return out
```

【関数 _active_since】

```python
# _active_since という関数を作る。現役とみなす出走日を確かめて返す
def _active_since(c: dict[str, Any], path: str) -> str:
    # 関数の説明の文。書いていなければ既定の ACTIVE_SINCE を返す
    """設定.json の「名簿_現役とみなす出走日」（YYYY/MM/DD）を確かめて返す。書いていなければ既定の ACTIVE_SINCE。"""
    # 設定.json の「名簿_現役とみなす出走日」を取る。無ければ既定の 2024/01/01
    v = c.get('名簿_現役とみなす出走日', ACTIVE_SINCE)
    # 文字で、ちょうど10字（2024/01/01 の長さ）なら、ひとまず合格の印 ok を真にする
    ok = isinstance(v, str) and len(v) == 10
    # ひとまず合格なら、本当にある日付かを確かめる
    if ok:
        # 受け止めた例外を入れておく、空の入れ物を用意する
        caught: list[BaseException] = []
        # with で囲んだ下の1行で日付として読めない例外（ValueError）が起きたら、受け止めて caught に足す（catch は (8) の共通の形）
        with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            # 年4桁/月2桁/日2桁 の形で日付に直してみる（2024/13/01 のような、ありえない日付は例外になる）
            datetime.datetime.strptime(v, '%Y/%m/%d')
        # 受け止めた例外があれば（日付として読めなかったとき）
        if caught:
            # 不合格にする（受け止めた例外の中身は使わず、すぐ下で書いた値と正しい書き方の例を出して止める）
            ok = False
    # 不合格なら
    if not ok:
        # 正しい書き方の例を付けて止める
        raise SystemExit(f'設定.json（{path}）の「名簿_現役とみなす出走日」の形が違う（{v!r}）。対処: 2024/01/01 の形（年4桁/月2桁/日2桁）で書く')
    # 確かめた日付の文字を返す
    return v
```

【関数 _tess_timeout】

```python
# 2026-10-10：「Tesseractの待ち_秒」の形を確かめるようにした（前は float() で直すだけで、数でないと ValueError の例外の流れで止まり、0以下も通った）
# _tess_timeout という関数を作る。設定.json の中身 c と場所 path を受け取り、Tesseract の待ちの秒を小数（float）で返す
def _tess_timeout(c: dict[str, Any], path: str) -> float:
    # 関数の説明の文。書いていなければ既定の TESS_TIMEOUT、数でない・0以下なら止める
    """設定.json の「Tesseractの待ち_秒」を確かめて秒の数で返す。書いていなければ既定の TESS_TIMEOUT。数でない・0以下なら理由と直し方で止める"""
    # 設定.json の「Tesseractの待ち_秒」を取る。無ければ既定の10秒
    v = c.get('Tesseractの待ち_秒', TESS_TIMEOUT)
    # 整数か小数でない（文字の "10" や null も含む）・真偽（true も Python では整数の仲間なので別に外す）・無限大や数でない値・0以下、のどれかなら
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
        # 書いた値と、0より大きい数で書くという直し方を出して止める（入口の with stop_reasons(): がこの文を loguru で出す）
        raise SystemExit(f'設定.json（{path}）の「Tesseractの待ち_秒」の形が違う（{v!r}）。対処: 0より大きい数（秒。例 10）で書く（項目の説明は README の「設定.json の全項目」）')
    # 確かめた秒を小数にして返す（整数で書いても、前と同じく小数にそろえる）
    return float(v)
```

【関数 need】

```python
# need という関数を作る。環境変数の名前 name を1つ受け取り、その値（場所）を返す
def need(name: str) -> str:
    # 関数の説明の文。無ければ、どの項目が足りないかを出して止める
    """場所の設定を1つ受け取る（name は OCR_…）。無ければ、どの項目が足りないかを出して止める"""
    # 環境変数の値を取る。無ければ None（何も無いことを表す値）
    v = os.environ.get(name)
    # 無いか空なら
    if not v:
        # 環境変数の名前と、それに当たる設定.json の項目の名前（KEY_OF の逆引き）を出し、起動の仕方を案内して止める
        raise SystemExit(f'場所の設定 {name}（設定.json の「{KEY_OF.get(name, name)}」）が無い。対処: 入口（起動.bat・名簿更新.bat）から起動する。試験の道具なら test_config.json に書く')
    # 値を返す
    return v
```


### このファイルのくせ・直すべき点

くせ
・止めるときは例外の種類を作らず、SystemExit に理由の文を渡す。入口の with stop_reasons(): がその文を loguru で出し、終了コード1にする（logsetup.py の (6) を見る）。
・調整の項目は os.environ.setdefault で入れるので、試験や調べ物で環境変数を手で入れてあれば、そちらが勝つ。場所の項目（NEEDED・EXTRA・SHARED）は os.environ[…] = … で、設定.json の値が必ず上書きする。2つで決まりが違う。
・from_env で作った Settings は、active_since が既定の 2024/01/01、raw が空の辞書になる（環境変数に入れていないため）。active_since を使う名簿づくり・あっせん表の道具は load で作るので、困る所は今は無い。book_dir は環境変数 OCR_BOOK から入る（2026-10-19）。
・「台帳フォルダ」（SHARED）は必須でない。書いていなければ環境変数に入れず、Settings.book_dir と book_dir_from_env は空になり、見張り以外の入口は詳しい記録を書かない（common/logsetup.py の add_detail が何もせずに戻る。この資料の (6)）。台帳フォルダの場所があるか・書けるかは、ここでは確かめない（無い場所なら add_detail が注意を出す）。
・「台帳フォルダ」は見張りの設定（watch/base/config.py）でも必須の項目として読む。見張りは自分の設定の book_dir を使い、ここの book_dir は使わない。ここで受け取るのは、見張り以外の入口が見張りと同じ置き場に詳しい記録を書くため（2026-10-19。コードのコメントのとおり。受け止めた所の例外の道筋を詳しい記録に残す決まりは、決めたこと 9-21 の【守ること】(1)）。
・SHARED を環境変数に入れるのは Settings.load だけ。一括の入口（run.py）が load で入れた OCR_BOOK が、別の処理として動く各段（ocr/pages.py・judge/result.py は from_env、ocr/header_race.py・ocr/pdf/image.py は book_dir_from_env）にも渡る。試験 tests/test_detail_log_tools.py の test_settings_carry_book_dir で確かめている。
・例外の受け止めは try/except でなく、common/catch.py の catch で書く（2026-10-19。決めたこと 9-21）。受け止めた後の処理は with の外の「if caught:」に書く。止まり方と文は前と同じ。
・Settings.load で設定.json が読めないときの SystemExit（76行目）は with chained（受け止めた後に起きた失敗に、最初の失敗をつなぐ物。(8) を見る）で包んでいるので、止まる知らせの例外のつながりに、受け止めた ValueError が入る（2026-10-19。前は包んでおらず、ValueError は文の中にだけ入っていた）。_active_since（156行目）は、受け止めた例外は「不合格」にするだけで、中身は使わない。

［コード・試験・記録で確かめた］
・場所：Settings.load の「Tesseractの待ち_秒」（83行目で _tess_timeout を呼ぶ。関数は163行目）。
・直した（2026-10-10）：前は float() で数に直すだけで形を確かめず、数に直せない値（例 "十秒"）だと ValueError の例外の流れで止まり、0 や負の数はそのまま通った。
  今は _tuning・_active_since と同じ形で、正の数（整数か小数。文字の "10"・true・null は数でない扱い）かを確かめ、違えば項目の名前・書いた値・直し方の1行で止める。環境変数を入れる前に確かめる。
  書いていないとき・正の数のときの動きは前と同じ（試験 tests/test_settings.py の test_tess_timeout_bad_value_stops・test_tess_timeout_good_value）。

・場所：Settings.load の json.load(open(…))（72行目）。logsetup.py の setup_tool も同じ（同じファイルの add_detail は with open(…) as f: で開いている）。
・今こう：with を使わずに開いているので、ファイルを閉じるのは Python の後片付け任せ。
・何が困るか：今の Python（CPython）ではすぐ閉じられるので、実害は小さい。
・こう直すとよい：with open(…) as f: の形にそろえる。

・場所：Settings.load の with catch(ValueError, caught.append)（71行目）。
・今こう：受け止めるのは ValueError の仲間（JSON の書き方の誤りと、UTF-8 として読めない文字コードの誤り）だけ。ファイルはあるのに読む権限が無い（OSError）ときや、中身が { } でなく [ ] の JSON のとき（77行目の c.get で AttributeError）は受け止めない。
・何が困るか：理由と直し方の文でなく、例外の流れで止まる（起きる場面は少ない）。

====

## (3) karimen/common/fileio.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
ファイルを「書きかけのまま置かない」ための書き方を1か所にまとめた物です。いきなり本当の名前で書くと、書いている途中で別のプログラム（取り込みのアプリや見張り）がそのファイルを開き、半分しか書いていない中身を読むことがあります。そこで、まず横に「名前.tmp」という一時ファイルを書き、書き終わってから一瞬で本当の名前に付け替えます。

使い方は次の形です（data/make_roster.py の write から）。

```text
with write_then_replace(名簿.csv の場所) as tmp:
    tmp（名簿.csv.tmp）に書く
（with を無事に抜けたら、名簿.csv.tmp が 名簿.csv に付け替わる）
```

### 開発者向け：中にある物
・write_then_replace(path, tmp_suffix='.tmp')：with で使う仕掛け（contextmanager）。入ると一時ファイルの場所を渡し、無事に抜けると os.replace で path に付け替える。
・副作用：path を置き替える。with の中で例外が起きたときは付け替えず、例外はそのまま呼んだ側へ伝わる（前の path の中身はそのまま）。
・使う所（grep で確かめた）：run.py・data/make_roster.py・ocr/pages.py・ocr/header_race.py・watch/process_pdf.py・judge/ai/rows.py・judge/ai/usage.py。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ファイルの説明の文。書きかけのファイルを置かないための書き方を1か所にまとめる（前は8か所で同じ手順を別々に書いていた）
"""書きかけのファイルを置かないための書き方を1か所にまとめる（2026-10-10。前は8か所で同じ手順を別々に書いていた）。"""

# contextlib を読み込む。with で使える仕掛け（入る前と抜けた後に決まった処理をする物）を、関数で短く作れる部品
import contextlib
# os を読み込む。ファイルの名前の付け替え（os.replace）に使う
import os
# Iterator を読み込む。型の注釈で「順に値を出す物」を表す印
from collections.abc import Iterator
```

【関数 write_then_replace】

```python
# この下の関数を、with で使える仕掛けにする印（デコレーター）。yield の前が「入るとき」、後が「抜けるとき」の処理になる
@contextlib.contextmanager
# write_then_replace という関数を作る。置きたい場所 path と、一時ファイルに付ける後ろの文字（既定 .tmp）を受け取る
def write_then_replace(path: str, tmp_suffix: str = '.tmp') -> Iterator[str]:
    # 関数の説明の文。一時ファイルの場所を渡し、with を抜けたら path に置き替える
    """一時ファイルの場所（path に tmp_suffix を付けた物）を渡し、with を抜けたら path に置き替える"""
    # 一時ファイルの場所＝置きたい場所の後ろに .tmp を付けた物（例：名簿.csv.tmp）
    tmp = path + tmp_suffix
    # 一時ファイルの場所を、with の「as 名前」に渡して、with の中の処理が終わるまで待つ（yield：ここで一度止まって値を渡す）。with の中で例外が起きると、ここから先へは進まない
    yield tmp
    # with の中が無事に終わったら、一時ファイルを本当の名前に付け替える（os.replace は一瞬で入れ替わるので、読む側が書きかけを見ることがない）
    os.replace(tmp, path)
```


### このファイルのくせ・直すべき点

［コード・試験・記録で確かめた］
・場所：with の中で例外が起きたとき。
・今こう：付け替えないが、書きかけの一時ファイル（名前.tmp）は消さずに残る。
・何が困るか：失敗した跡の .tmp がフォルダに残る。次に同じ所へ書くときは上書きされるので、動きは困らない。
・こう直すとよい：失敗したときに一時ファイルを消すかどうかを決める（残すと原因を調べる手がかりになるので、相談したい点）。

====

## (4) karimen/common/image_io.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
画像のファイルを読む・書くための部品です。画像を扱う部品 OpenCV※ の読み書きは、Windows では日本語を含む場所（例：デスクトップの「仮メンOCR_試作」）を読み書きできず、しかもエラーを出さずに黙って失敗します。そこで、ファイルの読み書きは numpy※ に任せ、「バイトの並び ↔ 画像」の変換だけを OpenCV にさせる形にしています。

画像が読めなかったとき（無い・読めない・空・壊れている）は、前と同じく「画像なし」（None）を返し、プログラムは止めません。2026-10-19 からは、そのとき「どの画像が、なぜ読めないか」を注意（WARNING）として表示に出すようにしました（前は黙って画像なしにしていた）。見張りでは、この注意は画面と 詳しい記録_日付.log に出て、人が読む記録_日付.txt には入りません。見張り以外の入口（一括の入口・各段・道具）では、画面と、台帳フォルダが分かっていればその 詳しい記録_日付.log に出ます（common/logsetup.py の add_detail。この資料の (6)）。

あわせて、読めなかった画像を一覧（NOT_READ）にためておきます。見張りは、PDF を画像にした後と1ページ読み終えるたびに take_not_read でこの一覧を取り出し、画像の場所ごとに「画像が読めない（n回）: 場所。理由: …」の注意を1行、人が読む記録・プログラムが読む記録（ev は image_unread）に載せます（watch/process_pdf.py の _image_notes。同じ画像を切り抜きごとに何度も読み直すので、場所ごとに回数をまとめる）。

※ OpenCV（cv2）：画像を読み書きし、回す・切り抜く・色を変えるなどをする部品。
※ numpy：数の並び（画像もその一種）を速く扱う部品。

### 開発者向け：中にある物
・imread(path, flags=カラー)：画像を返す。無い・読めない・空・壊れているときは None（止めない）。副作用：読めなかったときは _not_read で、場所と理由を WHY と NOT_READ に覚え、loguru の注意（WARNING）で出す（2026-10-19 から）。
・WHY（辞書）：最後に読めなかった画像の場所（'path'）と理由（'why'）。読めなかったたびに上書きする。ファイルを読み込んだときに空で作り、プログラムが終わるまで残る。今は WHY を読む所は無い（grep で確かめた）。
・NOT_READ（一覧）：読めなかった画像の（場所, 理由）の組を、読めなかった順にためる（2026-10-19）。ファイルを読み込んだときに空で作る。take_not_read で取り出すと空になる。取り出されなければ、プログラムが終わるまでたまり続ける。
・_not_read(path, why, e=None)：WHY と NOT_READ に覚え、「画像が読めない: 場所。理由: …。呼んだ処理は画像なしとして続ける」を注意で出す。例外 e があれば、その例外の道筋（どこで起きたか）も一緒に出す。記録の「場所」の欄は、_not_read でなく、呼んだ imread の行になる。
・take_not_read()：NOT_READ を古い順に全部取り出して空にし、場所 → （最後の理由, 回数）の辞書にまとめて返す（2026-10-19）。読めなかった画像が無ければ空の辞書。副作用：NOT_READ を空にする。
・imwrite(path, im, params=())：画像を書く。拡張子（無ければ .png）で形を決める。画像にできなければ ValueError、書けなければ OSError（止める）。副作用：ファイルを書く。
・使う所（grep で確かめた）：imread は common/job.py・ocr/pages.py・ocr/header_race.py・judge/ai/parts.py、imwrite は ocr/pages.py、take_not_read は watch/process_pdf.py の _image_notes（PDF を画像にした後と、1ページ読み終えるたび）だけ。
・使う物：common/catch.py の catch と chained（この資料の (8)）。imread の2か所の例外の受け止めに使う（2026-10-19。前は try/except だった）。
・試験：tests/test_detail_log.py の test_detail_log_has_reason_and_trace（無い画像を imread で読むと、詳しい記録に「画像が読めない」・FileNotFoundError・例外の道筋（Traceback）・画像の名前が入り、人が読む記録には入らない）。tests/test_watch_catch_logs.py の test_unread_images_go_to_page_record（無い画像を2回・空の画像を1回読むと、ページの記録に場所ごとに1行ずつ、注意・回数（2と1）・ページ・理由で載り、出した後は空になって次のページには出ない）。tests/test_detail_log_tools.py の test_tool_detail_has_debug_and_trace（見張り以外の入口でも、無い画像の注意と例外の道筋が台帳フォルダの詳しい記録に入る）。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから5行目までがファイルの説明の文。画像の読み書きの部品（2026-10-08 に分けた）
"""画像の読み書き（2026-10-08 構成の作り直しで分けた）。
# OpenCV（画像を扱う部品）の cv2.imread・cv2.imwrite は、Windows では日本語を含む場所を読み書きできず、エラーにならずに黙って失敗する
OpenCV の cv2.imread・cv2.imwrite は、Windows では日本語を含む場所を読み書きできず、エラーにならずに失敗する（None・False を返す）。
# そのため、ファイルの読み書きは numpy（数の並びを扱う部品）で行い、画像への変換だけを OpenCV に任せる。Linux では前と1バイトも同じ画像になる
そのため、ファイルの読み書きは numpy で行い、画像への変換だけを OpenCV に任せる形にする。Linux では、前と1バイトも同じ画像になる。
# imread は、前の cv2.imread と同じく、無い・読めないときは None を返す
・imread：前の cv2.imread と同じく、無い・読めないときは None を返す
# imwrite は、書けないときは例外で止める（前は書けなかったことに気づけなかった）。「"""」で説明の文が終わる
・imwrite：書けないときは例外で止める（前は書けなかったことに気づけなかった）"""

# os を読み込む。ファイルの名前から拡張子（.png など）を取り出すのに使う
import os
# cv2（OpenCV）を読み込む。画像の形の変換に使う
import cv2
# numpy を np という短い名前で読み込む。ファイルを数の並びとして読み書きするのに使う
import numpy as np
# TYPE_CHECKING を読み込む。型を検査する道具が読むときだけ真になり、実行するときは偽になる値
from typing import TYPE_CHECKING
# loguru の logger を読み込む。表示と記録を出す部品（読めなかった画像の注意を出すのに使う。2026-10-19）
from loguru import logger
# common/catch.py から catch（例外を受け止める共通の形）と chained（受け止めた後に起きた失敗に、最初の失敗をつなぐ物）を読み込む（2026-10-19。前の try/except の代わり。この資料の (8) を見る）
from common.catch import catch, chained

# 型の検査のときだけ、この下の読み込みをする（実行のときは読み込まない）
if TYPE_CHECKING:
    # Sequence（順に並んだ物）を読み込む。型の注釈だけで使う
    from collections.abc import Sequence
```

【関数 imread】

```python
# imread という関数を作る。場所 path と読み方 flags（既定はカラー）を受け取り、画像か None を返す
def imread(path: str, flags: int = cv2.IMREAD_COLOR) -> 'np.ndarray | None':
    # 関数の説明の文。無い・空・壊れているときは None
    """画像を読む。入力：場所・読み方（カラー／グレー）。出力：画像。無い・空・壊れているときは None"""
    # 2026-10-19 に、読めないときに黙って None を返すのをやめ、どの画像がなぜ読めないかを画面に出して WHY に覚えるようにした、という印（下の _not_read がする。_not_read は NOT_READ にもためる）
    # 2026-10-19 前は読めない・空・画像にできないときに黙って None を返していた。どの画像がなぜかを画面に出し、WHY に覚える（呼ぶ側が記録に載せるため）
    # 受け止めた例外（処理を続けられない知らせ）を入れておく、空の入れ物（リスト）を用意する。list[BaseException] は「例外の一覧」という型の注釈
    caught: list[BaseException] = []
    # with で囲んだ下の1行で、ファイルが無い・読めない（OSError）か、読み方の誤り（ValueError）が起きたら、受け止めて caught に足す（catch：例外を受け止める共通の形。with：囲んだ処理の前後に決まった仕掛けを動かす書き方。caught.append は「入れ物に足す」働き）
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # ファイルの中身を、0〜255 の数（1バイト）の並びとして全部読む
        buf = np.fromfile(path, np.uint8)
    # 受け止めた例外があれば（ファイルが読めなかったとき）
    if caught:
        # 受け止めた例外を e に取り出す
        e = caught[0]
        # この中で万一また失敗が起きたら、その失敗の道筋に e をつなぐ（chained）
        with chained(e):
            # 「ファイルが読めない（例外の種類: 中身）」を理由に、下の _not_read で WHY と NOT_READ に覚えて注意を出す。例外 e も渡し、道筋を一緒に出す（type(e).__name__ は例外の種類の名前。FileNotFoundError など）
            _not_read(path, f'ファイルが読めない（{type(e).__name__}: {e}）', e)
        # None を返す（止めない）
        return None
    # 中身が0バイト（空のファイル）なら
    if buf.size == 0:
        # 「ファイルが空（0バイト）」を理由に、WHY と NOT_READ に覚えて注意を出す（例外は無いので道筋は出さない）
        _not_read(path, 'ファイルが空（0バイト）')
        # None を返す
        return None
    # 画像を入れる所を、まず「無し」（None）にしておく
    im = None
    # with で囲んだ下の1行で OpenCV の誤り（cv2.error）が起きたら、受け止めて caught に足す（caught は上で空のまま。空でなければ上で戻っている）
    with catch(cv2.error, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # バイトの並びを画像に直す（cv2.imdecode。形が分からなければ None を返す）
        im = cv2.imdecode(buf, flags)
    # 画像にできていれば
    if im is not None:
        # その画像を返す
        return im
    # 画像にできず、OpenCV の誤りを受け止めていれば
    if caught:
        # 受け止めた例外を e に取り出す
        e = caught[0]
        # この中で万一また失敗が起きたら、その失敗の道筋に e をつなぐ
        with chained(e):
            # 「画像にできない（例外の種類: 中身）」を理由に、WHY と NOT_READ に覚えて注意を出す。例外 e の道筋も一緒に出す
            _not_read(path, f'画像にできない（{type(e).__name__}: {e}）', e)
    # 例外は起きず、OpenCV が None を返しただけなら（中身が壊れている・画像の形でない）
    else:
        # 「画像にできない（壊れている・画像の形でない）」を理由に、WHY と NOT_READ に覚えて注意を出す
        _not_read(path, '画像にできない（壊れている・画像の形でない）')
    # None を返す（止めない）
    return None
```

【定数 WHY・NOT_READ】

```python
# WHY：最後に読めなかった画像の場所（'path'）と理由（'why'）を覚えておく辞書（名前と値の組の表）。ファイルを読み込んだときに空で作る。dict[str, str] は「文字 → 文字の辞書」という型の注釈
WHY: dict[str, str] = {}  # 2026-10-19 最後に読めなかった画像の場所（'path'）と理由（'why'）
# NOT_READ：読めなかった画像の（場所, 理由）の組を、読めなかった順にためておく一覧（list：順に並べた入れ物。tuple[str, str] は「文字2つの組」という型の注釈）。ファイルを読み込んだときに空で作る。見張りがページを読み終えるたびに、下の take_not_read で取り出して空にし、そのページの記録に載せる（2026-10-19）
NOT_READ: list[tuple[str, str]] = []  # 2026-10-19 読めなかった画像の (場所, 理由)。見張りがページを読み終えるたびに take_not_read で取り出して、そのページの記録に載せる
```

【関数 _not_read】

```python
# _not_read という関数を作る（名前の頭の「_」は、このファイルの中だけで使うという目印）。場所 path・理由の文 why・例外 e（無ければ None）を受け取る。何も返さない
def _not_read(path: str, why: str, e: BaseException | None = None) -> None:
    # 関数の説明の文。読めなかった画像の場所と理由を WHY と NOT_READ に覚え、画面に注意で出す（例外があれば道筋も）
    """読めなかった画像の場所と理由を WHY と NOT_READ に覚え、画面に注意で出す（例外があれば道筋も）"""
    # WHY の 'path' と 'why' を、今回の場所と理由に書き換える（前に覚えていた物は上書きされる）
    WHY.update(path=path, why=why)
    # NOT_READ の最後に、今回の（場所, 理由）の組を足す（append：一覧の最後に足す働き）。WHY と違い、前の物は消えずにたまる（2026-10-19）
    NOT_READ.append((path, why))
    # 「画像が読めない: 場所。理由: …。呼んだ処理は画像なしとして続ける」を注意（WARNING）で出す。logger.opt(…) は出し方の指定で、depth=1 は記録の「場所」の欄をこの関数でなく1つ上の呼んだ所（imread の行）にする指定、exception=e は例外の道筋（どの関数のどの行を通ったか）を一緒に出す指定（e が None なら道筋は出ない）
    logger.opt(depth=1, exception=e).warning(f'画像が読めない: {path}。理由: {why}。呼んだ処理は画像なしとして続ける')
```

【関数 take_not_read】

```python
# take_not_read という関数を作る。引数は無く、場所 → （最後の理由, 回数）の辞書を返す（dict[str, tuple[str, int]] は「文字 → 文字と整数の組 の辞書」という型の注釈）（2026-10-19）
def take_not_read() -> dict[str, tuple[str, int]]:
    # 関数の説明の文。前に取り出してから読めなかった画像を、場所ごとに1つにまとめて返し、NOT_READ を空にする。同じ画像を切り抜きごとに読み直すので、場所ごとにまとめる
    """前に取り出してから読めなかった画像を、場所 → (最後の理由, 回数) にまとめて返し、空にする（2026-10-19。同じ画像の切り抜きごとに読み直すので、場所ごとに1つにまとめる）"""
    # 返す辞書を空で用意する
    got: dict[str, tuple[str, int]] = {}
    # NOT_READ に1件でも残っている間、繰り返す（while：条件が真の間、下を繰り返す書き方。空の一覧は偽になる）
    while NOT_READ:
        # NOT_READ の一番前の1件を取り出して一覧から消し（pop(0)：0番目＝先頭を取り出す働き）、場所 path と理由 why に分ける。古い順に取り出す
        path, why = NOT_READ.pop(0)
        # その場所の組を（今回の理由, 前の回数＋1）にする。前に無い場所なら回数は 0＋1＝1（got.get(path, ('', 0)) は「あれば前の組、無ければ（空の理由, 0回）」）。理由は後の物で上書きされるので、最後の理由が残る
        got[path] = (why, got.get(path, ('', 0))[1] + 1)
    # 場所 → （最後の理由, 回数）の辞書を返す（NOT_READ はここで空になっている）
    return got
```

【関数 imwrite】

```python
# imwrite という関数を作る。場所 path・画像 im・書き方の数の並び params（既定は空）を受け取る。何も返さない（-> None）
def imwrite(path: str, im: np.ndarray, params: 'Sequence[int]' = ()) -> None:
    # 関数の説明の文。拡張子で画像の形を決める。書けないときは例外
    """画像を書く。入力：場所（拡張子で形を決める）・画像・書き方。書けないときは例外"""
    # 場所の拡張子（無ければ .png）の形で、画像をバイトの並びに直す。ok は直せたか、buf はバイトの並び
    ok, buf = cv2.imencode(os.path.splitext(path)[1] or '.png', im, list(params))
    # 直せなかったら
    if not ok:
        # 理由を付けて例外（ValueError）を投げて止める
        raise ValueError(f'画像にできない: {path}')
    # バイトの並びをファイルに書く（書けなければ OSError がそのまま呼んだ側へ伝わる）
    buf.tofile(path)
```


### このファイルのくせ・直すべき点

くせ
・読むときは「無ければ None」、書くときは「失敗したら例外」と、わざと決まりを分けている（説明の文のとおり。読むのは前の cv2.imread と同じ動き、書くのは失敗に気づけるようにした）。
・読めないときの戻り値（None）と、止めずに続ける動きは前と同じ。2026-10-19 から、読めなかった理由を4つに分けて注意で出す：ファイルが読めない（例外の種類と中身・道筋つき）／ファイルが空（0バイト）／画像にできない（OpenCV の例外の種類と中身・道筋つき）／画像にできない（壊れている・画像の形でない。OpenCV が例外を出さずに None を返したとき）。
・注意の出る所は、呼んだ入口が用意した loguru の出し先で決まる。見張りでは画面と 詳しい記録_日付.log（例外の道筋つき）で、人が読む記録_日付.txt・プログラムが読む記録_日付.jsonl には入らない（watch/base/log.py の Recorder.setup と tests/test_detail_log.py で確かめた）。一括の入口・各段・道具では、setup_tool が用意した画面に出て、add_detail が台帳フォルダの詳しい記録を足していればそこにも出る（2026-10-19。tests/test_detail_log_tools.py で確かめた）。
・見張りの記録（人が読む記録・プログラムが読む記録）に載るのは、_not_read の注意そのものでなく、見張りが take_not_read で取り出してまとめ直した「画像が読めない（n回）: …。例外の道筋は台帳フォルダの 詳しい記録_日付.log」の1行（区分は注意、ev は image_unread）。同じ場所が何度読めなくても、取り出すたびに場所ごとに1行で、理由は最後の物だけが載る（前の理由が違っても残らない）。
・take_not_read を呼ぶのは見張りだけ。一括の入口・各段・道具では呼ぶ所が無いので、読めなかった画像の組は NOT_READ にプログラムが終わるまでたまる（記録には載らない。注意の表示と詳しい記録には1件ずつ出る）。
・WHY は最後の1件だけを覚える（読めない画像が続けば、後の物で上書きされる）。コードのコメントには「呼ぶ側が記録に載せるため」とあるが、今は WHY を読む所は無い（karimen の中を grep で確かめた。記録に載せるのは NOT_READ の方。watch/base/log.py にも WHY という名前の辞書があるが、別の物）。
・cv2.imread・cv2.imwrite を直接使わない決まりがある（docs/チートシート.md の「画像の読み書きは image_io だけ」）。ただし assen_ocr.py は cv2.imread を直接使っている（07_入口.md の (4) を見る）。

====

## (5) karimen/common/job.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
PDF1本を読んでいる間だけ覚えておく物を、1つの入れ物（PdfJob）にまとめたファイルです。見張りは PDF が来るたびに新しい PdfJob を作るので、前の PDF の画像などが次の PDF に紛れ込むことがありません。前は3か所の入れ物を毎回「空にする」必要があり、空にし忘れる恐れがありました。

PdfJob が覚える物
・向きをそろえたページの画像（読み取り・見出しの読み直し・照合・AIの切り抜きが、ファイルから読み直さずに使う）
・裏で画像のファイルを保存している処理の一覧（終わるのを待つため）
・AI の答えが返らなかった問い合わせの指紋（このPDFの間は聞き直さない）
・Tesseract の失敗を数えた切り抜きの指紋（同じ失敗を2回数えない）
・レース番号の確認を記録に出したページと、出した文（同じ文を2回出さない。中身が変わったときだけ出し直す。2026-10-17）
・AIを残高切れで止めている間に、この紙で試しの1回を許したか（紙ごとに1回だけ。2026-10-17）
・この紙で「残高切れのため送っていない」を記録に出したか（紙ごとに1行。2026-10-17）

※ 指紋（ハッシュ）：中身から計算した短い値。中身が1文字でも違えば値が変わるので、同じ物かを見分けられる。

### 開発者向け：中にある物
・クラス PdfJob。寿命：PDF1本（見張りは watch/process_pdf.py で PDF ごとに作る。一括の入口の各段と試験の道具は1つ作って使う）。

| 持ち物・関数 | 中身 | 書く所・使う所（grep で確かめた） |
|--|--|--|
| images | 画像の場所 → グレーの画像 | ocr/pages.py が入れる。照合・AI が使う |
| writers | 裏で画像を保存しているスレッドの一覧 | ocr/pages.py が足す。flush で待つ |
| ai_noans | AI の答えが無かった問い合わせの指紋の集合 | judge/ai/rows.py が足し、judge/ai/check.py が見る |
| tess_seen | 失敗を数えた切り抜きの指紋の集合 | ocr/reread/reader.py が tess_lock をかけて見る・足す |
| race_logged | (元ファイル, ページ) → レース番号の確認で記録に出した文 の辞書（2026-10-17） | judge/ai/rows.py の _apply_race_numbers が見る・書く |
| ai_probed | AIを残高切れで止めている間に、この紙で試しの1回を許したか（はじめは False。2026-10-17） | judge/ai/check.py の run が見る・立てる |
| ai_stop_noted | この紙で「残高切れのため送っていない」か上限に入った文を記録に出したか（はじめは False。2026-10-17） | judge/ai/rows.py の _limit_notes が見る・立てる |
| tess_lock | tess_seen を数えるときの鍵 | ocr/reread/reader.py |
| color(path) | カラーの画像を返す。メモリに無ければファイルから読み、それも無ければ None。副作用なし | match/page_loop.py・match/page_race.py ほか |
| flush() | 保存中のスレッドが全部終わるまで待つ。副作用：writers が空になる | ocr/pages.py・watch/process_pdf.py |

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから4行目までがファイルの説明の文。PDF1本の間だけ覚える物を1つの入れ物にまとめる（2026-10-10。前は common/state.py の IMCACHE と、読み取り・AIの確かめ・Tesseract の
"""PDF1本の間だけ覚える物を1つの入れ物にまとめる（2026-10-10。前は common/state.py の IMCACHE と、読み取り・AIの確かめ・Tesseract の
# それぞれの部品の中の入れ物に分かれていて、新しいPDFの前に3か所の new_pdf() を呼んで空にしていた）
それぞれの部品の中の入れ物に分かれていて、新しいPDFの前に3か所の new_pdf() を呼んで空にしていた）。
# 見張りは PDF ごとに PdfJob を新しく作り、読み取り・見出しの読み直し・照合・AIの確かめへ渡す（前のPDFの物を空にし忘れることが無い）
・見張りは PDF ごとに PdfJob を新しく作り、読み取り・見出しの読み直し・照合・AIの確かめへ渡す（前のPDFの物を空にし忘れることが無い）
# 一括の入口の各段（別の処理）と試験の道具は、それぞれ1つ作って使う。「"""」で説明の文が終わる
・一括の入口の各段（別の処理）と試験の道具は、それぞれ1つ作って使う"""

# threading を読み込む。同時に動く処理の筋（スレッド）と鍵（Lock）を扱う部品
import threading
# cv2（OpenCV）を読み込む。グレーの画像をカラーに直すのに使う
import cv2
# 同じフォルダの image_io（日本語の場所でも読める画像の読み書き）を読み込む
from common import image_io
# TYPE_CHECKING を読み込む（型の検査のときだけ真になる値）
from typing import TYPE_CHECKING

# 型の検査のときだけ、この下の読み込みをする
if TYPE_CHECKING:
    # numpy を np として読み込む。型の注釈（画像の型 np.ndarray）だけで使う
    import numpy as np
```

【クラス PdfJob（頭の説明と持ち物）】

```python
# PdfJob というクラスを作る。PDF1本の間だけ覚える物の入れ物
class PdfJob:
    # ここから23行目までがクラスの説明の文。寿命は PDF1本（見張りは PDF ごとに作り直す）
    """PDF1本の間だけ覚える物。寿命：PDF1本（見張りは PDF ごとに作り直す）
    # images：向きをそろえたページの画像（画像の場所 → グレーの画像）。照合・見出しの読み直し・AIの切り抜きが、ディスクから読み直さずに使う
    ・images：向きをそろえたページの画像（画像の場所 → グレーの画像）。照合・見出しの読み直し・AIの切り抜きが、ディスクから読み直さずに使う
    # writers：裏で画像を保存しているスレッドの一覧（flush で書き終わりを待つ）
    ・writers：裏で画像を保存しているスレッド（flush で書き終わりを待つ）
    # ai_noans：AIの答えが返らなかった問い合わせの指紋（このPDFの間は聞き直さない）
    ・ai_noans：AIの答えが返らなかった問い合わせの指紋（このPDFの間は聞き直さない。控えには入れない）
    # tess_seen：Tesseract の失敗を数えた切り抜きの指紋（同じ切り抜きの失敗を重ねて数えない）
    ・tess_seen：Tesseract の失敗を数えた切り抜きの指紋（照合は1ページ読むごとに前のページの行も読み直すので、同じ切り抜きの失敗を重ねて数えない）
    # race_logged：レース番号の確認を記録に出したページ → 出した文（同じ文を2回出さず、中身が変わったときだけ出し直す。2026-10-17）
    ・race_logged：レース番号の確認を記録に出したページ (元ファイル, ページ) → 出した文（同じ文を2回出さない。中身が変わったときだけ出し直す。2026-10-17）
    # ai_probed：AIを残高切れで止めている間に、この紙で試しの1回を許したか（紙ごとに1回だけ。2026-10-17）
    ・ai_probed：AIを残高切れで止めている間に、この紙で試しの1回を許したか（紙ごとに1回だけ。2026-10-17）
    # ai_stop_noted：この紙で「残高切れのため送っていない」を記録に出したか（紙ごとに1行。2026-10-17）。「"""」で説明の文が終わる
    ・ai_stop_noted：この紙で「残高切れのため送っていない」を記録に出したか（紙ごとに1行。2026-10-17）"""
```

【関数 PdfJob.__init__】

```python
    # __init__ という関数を作る。クラスから1つ作るときに必ず動く関数（self は作られた1つ自身）
    def __init__(self) -> None:
        # 関数の説明の文。空の入れ物を作る（どれも空から始める）
        """空の入れ物を作る（画像・保存中のスレッド・答えの無かった問い合わせ・数えた切り抜きの指紋は、どれも空から始める）"""
        # images を空の辞書にする（画像の場所 → 画像）
        self.images: dict[str, np.ndarray] = {}
        # writers を空の一覧にする（保存中のスレッド）
        self.writers: list[threading.Thread] = []
        # ai_noans を空の集合にする（集合：順番が無く、同じ物を2つ持たない入れ物。「入っているか」をすぐ調べられる）
        self.ai_noans: set[str] = set()
        # tess_seen を空の集合にする
        self.tess_seen: set[str] = set()
        # race_logged を空の辞書にする（(元ファイル, ページ) → 記録に出した文。AIの確かめは見張りが1ページ読むごとに呼ぶので、前のページの同じ文を出し直さないために覚える）
        self.race_logged: dict[tuple[str, str], str] = {}
        # ai_probed を False にする（この紙ではまだ試しの1回を許していない）
        self.ai_probed = False
        # ai_stop_noted を False にする（この紙ではまだ残高切れの行を出していない）
        self.ai_stop_noted = False
        # tess_seen を数えるときの鍵を作る（Lock：同時に1つの筋だけが中に入れる仕組み。Tesseract は並行して読むので、数え間違いを防ぐ）
        self.tess_lock = threading.Lock()  # tess_seen を数えるときの鍵（Tesseract は並行して読む）
```

【関数 PdfJob.color】

```python
    # color という関数を作る。画像の場所 path を受け取り、カラーの画像か None を返す
    def color(self, path: str) -> 'np.ndarray | None':
        # 関数の説明の文。メモリに無ければディスクから読む。無ければ None
        """向きをそろえたページの画像をカラー（BGR）で返す。メモリに無ければディスクから読む。無ければ None"""
        # メモリの images からその場所の画像を取る（無ければ None）
        g = self.images.get(path)
        # メモリにあれば、グレーの画像をカラー（BGR：青・緑・赤の順の形）に直して返す。無ければ image_io.imread でディスクから読む（ファイルも無ければ None）。「A if 条件 else B」は条件が真なら A、偽なら B
        return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR) if g is not None else image_io.imread(path)
```

【関数 PdfJob.flush】

```python
    # flush という関数を作る。何も返さない
    def flush(self) -> None:
        # 関数の説明の文。裏で書いている画像ファイルを書き終えるまで待つ
        """裏で書いている画像ファイルを書き終えるまで待つ"""
        # 保存中のスレッドが一覧に残っている間、繰り返す（while）
        while self.writers:
            # 一覧の最後のスレッドを取り出し（pop）、そのスレッドが終わるまで待つ（join）
            self.writers.pop().join()
```


### このファイルのくせ・直すべき点

［コード・試験・記録で確かめた］
・場所：color の返り値。
・今こう：画像がメモリにもファイルにも無いと None を返す。呼ぶ側（match/page_loop.py・match/page_race.py ほか）は None を確かめずに画像の処理へ渡す。
・何が困るか：照合の前半ではそのページが「人が打つ扱い」になる。docs/開発の決まりと手順.md の「問題点」の表の1行目と同じ件で、直すと動きが変わるので、構成の直しとは別のプルリクエストにする決め（2026-10-09）がある。

====

## (6) karimen/common/logsetup.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
見張り以外の入口（一括の入口・各段・名簿づくり・あっせん表の道具）が、表示を loguru で出すための用意です。次の仕掛けがあります。
・setup_tool：画面への出し方を settings/logging.json の「道具の画面」のとおりに決める。入口の最初に1回呼ぶ。画面の出口は2つで、ふだんの行は標準出力、詳しい記録の用意の注意（下の add_detail・_drop_old_detail が出す物）は標準エラーに出す（2026-10-19）
・stop：理由を出して終了コード1で止める
・stop_reasons：with で囲んだ中で「理由の文つきの止まり方（SystemExit）」が起きたら、その文を loguru で出して終了コード1で止める
・InterceptHandler・route_std_logging：RapidOCR などの部品が Python 標準の logging で出す表示を、loguru へ流して同じ形で出す
・log_uncaught：受け止められなかった例外を、どこで起きたか（呼び出しの道筋）まで loguru で出す
・_stop_without_setting：「道具の画面」の設定が使えないとき、設定に頼らない loguru の既定の形で理由を出して止める（2026-10-10）
・add_detail：見張りと同じ「詳しい記録_日付.log」を台帳フォルダに書く出し先を足す（2026-10-19）。部品の細かい表示（DEBUG から）と、受け止めた失敗の理由・例外の道筋（どこで起きたか）が残るので、見張り以外の入口で起きた障害も記録で切り分けられる。画面の出方は変わらない。設定.json を読んで台帳フォルダが分かった後に1回呼ぶ。台帳フォルダが設定に無ければ何もしない。フォルダが無い・記録の設定が使えないときは理由を注意で出して続ける（入口は止めない）
・_drop_old_detail：add_detail が出し先を足した後、台帳フォルダの古い詳しい記録（名前の日付が「今日 − 残す日数」より前の物）を消す。消せなかった物は理由を注意で出して残す。名前の形なのに日付として読めない物は消さずに残し、別の注意の1行で出す。台帳フォルダの中の一覧が取れないときは、理由を注意で出し、何も消さずに続ける（2026-10-19）

一括の入口（run.py）は、照合の段（judge/result.py）の標準出力の1行目を、そのまま自分の表示に使います。詳しい記録の用意の注意がその1行目に入ると一括の入口の表示が前と変わるので、2026-10-19 から、その注意は標準エラーという別の出口に出します（コードの中では _ASIDE という名前の、印を付けた記録係で出す）。

※ 標準エラー：プログラムが文字を出す出口のもう1つ。ふつうは標準出力と同じ画面に出るが、呼んだ側のプログラムは別々に受け取れる。

※ 詳しい記録（詳しい記録_日付.log）：障害を切り分けるための開発者向けの記録。見張りが台帳フォルダに書いている物と同じ名前・同じ形で、settings/logging.json の「詳しい記録」の項目で出し方を決める。人が読む記録_日付.txt とは別のファイル。
※ 台帳フォルダ：見張りの設定.json に書く、台帳・記録の置き場のフォルダ。

途中の失敗（例外）の受け止めは、2026-10-19 から try/except でなく、隣の common/catch.py の catch と chained（この資料の (8)）で書いています。このファイルは、catch.py を名前でなく「このファイルと同じフォルダの catch.py」という場所で読み込みます。試験の道具（tests/testlog.py）がこのファイルを場所で直に読み、そのとき Python が部品を探す先の頭には、試される側のコード（catch.py の無い前の版のこともある）が入っているためです。catch.py が無ければ、読み込んだ時点で理由と直し方を出して止まります。

見張りの中の記録（記録_日付.txt・詳しい記録_日付.log など）は watch/base/log.py の Recorder が出すので、ここの形とは別です（add_detail は、Recorder の詳しい記録と同じ設定の項目・同じ選び方で書く）。

※ 終了コード：プログラムが終わるときに、呼んだ側（bat や親のプログラム）へ返す数。0 は成功、0 以外は失敗の決まり。
※ 標準出力：プログラムが文字を出す出口の1つ。ふつうは画面に出る。
※ 例外の流れ（トレースバック）：例外が起きたとき、どの関数のどの行を通って止まったかの一覧。開発する人が原因を探すのに使う。

### 開発者向け：中にある物

| 名前 | 種類 | 中身・寿命・副作用 | 使う所（grep で確かめた） |
|--|--|--|--|
| _CATCH_PY | 定数 | このファイルと同じフォルダの catch.py の場所（2026-10-19） | 読み込みの時の確かめと読み込み |
| catch・chained | 読み込んだ関数・クラス | catch.py を場所で読んだ物（部品の名前は _karimen_common_catch。common.catch として読んだ物とは別の写しだが、同じファイルなので動きは同じ）。無ければ ImportError で止まる | InterceptHandler.emit・stop_reasons・setup_tool・add_detail・_drop_old_detail |
| SETTINGS | 定数 | karimen/settings/logging.json の場所 | setup_tool・add_detail の既定 |
| LIB_LOGGERS | 定数 | ('RapidOCR',)。出し先を付け替える部品の記録係 | route_std_logging |
| _ASIDE | 印を付けた記録係 | logger.bind(aside=True)。出す行に「aside」の印を付ける loguru の記録係。setup_tool が、この印の付いた行だけを標準エラーへ、付いていない行を標準出力へ分ける。詳しい記録の出し先（add_detail）は印を見ないので、足せていればそこにも入る（2026-10-19） | add_detail・_drop_old_detail の注意（WARNING） |
| DETAIL_NAME | 定数 | 古くなったら消す詳しい記録の名前の形「詳しい記録_数字8つ.log」（正規表現。見張りの OLD_LOGS の詳しい記録と同じ形。2026-10-19） | _drop_old_detail |
| InterceptHandler | クラス | 標準の logging の出し先の形。emit が1件ずつ loguru へ出し直す。route_std_logging で付けると、プログラムが終わるまで付いたまま | setup_tool・watch/base/log.py・tests/testlog.py |
| route_std_logging(handler) | 関数 | 副作用：標準の logging の大もと（WARNING 以上を通す）と RapidOCR の記録係の出し先を handler だけに付け替える | setup_tool・watch/base/log.py・tests/testlog.py |
| stop(msg) | 関数 | msg を CRITICAL で出し、SystemExit(1)。戻らない | run.py・assen_ocr.py・試験の道具 |
| stop_reasons() | with の仕掛け | 中の SystemExit(文) を CRITICAL の表示＋SystemExit(1) に言い直す。数だけの SystemExit はそのまま。受け止めは catch(SystemExit, _stop_on_text, reraise=True)（2026-10-19） | watcher.py・run.py・assen_ocr.py・data/make_roster.py・ocr/pages.py・judge/result.py |
| _stop_on_text(e) | 関数 | stop_reasons が受け止めた SystemExit の中身が文なら、CRITICAL で出して SystemExit(1) で止め直す。数なら何もしない（元の SystemExit のまま外へ上がる）（2026-10-19） | stop_reasons |
| log_uncaught(t, v, tb) | 関数 | 受け止められなかった例外を出す。Ctrl+C なら「手で止めた」だけ | setup_tool が sys.excepthook に入れる |
| setup_tool(path=SETTINGS) | 関数 | 副作用：loguru の出し先を全部外して画面の2つ（印 aside の無い行は標準出力、印の付いた行は標準エラー。細かさと形式はどちらも「道具の画面」のとおり。2026-10-19）だけにする・標準の logging を付け替える・sys.excepthook を差し替える。どれもプログラムが終わるまで続く。「道具の画面」が使えなければ _stop_without_setting で止まる（2026-10-10） | 入口と各段の最初 |
| _stop_without_setting(msg) | 関数 | 副作用：loguru の出し先を画面のエラー出力（既定の形）だけにして msg を CRITICAL で出し、SystemExit(1)。戻らない | setup_tool |
| add_detail(book_dir, path=SETTINGS) | 関数 | 返り値：詳しい記録の出し先を足せたら True、足さなかったら False。副作用：logging.json の「詳しい記録」のとおりの出し先（台帳フォルダの 詳しい記録_日付.log。区分の印 kind が無い行だけ）を loguru に足す（プログラムが終わるまで付いたまま）・古い詳しい記録を消す。台帳フォルダが空なら何も出さずに False。フォルダが無い・「詳しい記録」「残す日数」が使えないときは理由を WARNING で標準エラーへ出して False（止めない。_ASIDE で出す）（2026-10-19） | run.py・assen_ocr.py・data/make_roster.py・ocr/pages.py・judge/result.py（Settings.book_dir を渡す）、ocr/header_race.py・ocr/pdf/image.py の直に動かす入口（common/config.py の book_dir_from_env を渡す）、試験 tests/test_detail_log_tools.py |
| _drop_old_detail(book_dir, days) | 関数 | 副作用：台帳フォルダの 詳しい記録_日付.log のうち、名前の日付が「今日 − days」より前の物を消す。消した物は DEBUG、ほかの処理が先に消していた物は DEBUG、消せなかった物は理由をまとめて WARNING の1行（最初の例外の道筋つき）。名前の形なのに日付として読めない物は消さずに残し、別の WARNING の1行。台帳フォルダの一覧が取れない（OSError）ときは、理由を WARNING（例外の道筋つき）で出して何も消さずに戻る。WARNING はどれも _ASIDE で標準エラーへ出す（2026-10-19） | add_detail |

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ファイルの説明の文。見張り以外の入口（一括の入口・python -m で動かす各段・名簿づくり・道具）の表示を、loguru で出す用意
"""見張り以外の入口（一括の入口・python -m で動かす各段・名簿づくり・道具）の表示を、loguru で出す用意（2026-10-10）。"""

# codecs を読み込む。文字コード（utf-8-sig など、文字をバイトに直す決まり）を扱う Python の部品（詳しい記録の「文字コード」が Python の知っている名前かを確かめるのに使う。2026-10-19）
import codecs
# contextlib を読み込む。with で使える仕掛けを関数で作る部品（stop_reasons に使う）
import contextlib
# datetime を読み込む。日付を扱う部品（古い詳しい記録の名前の日付と、今日から「残す日数」を引いた日を比べるのに使う。2026-10-19）
import datetime
# importlib.util を読み込む。部品（.py のファイル）を、名前でなくファイルの場所を指して読み込むための Python の部品（隣の catch.py を読むのに使う。2026-10-19）
import importlib.util
# json を読み込む。settings/logging.json を読むのに使う
import json
# logging を読み込む。Python に最初から入っている記録の部品（標準の logging）。RapidOCR などの部品はこちらで記録を出す
import logging
# os を読み込む。ファイルの場所を組み立てるのに使う（台帳フォルダがあるかを確かめる・中のファイルの一覧を取る・古い詳しい記録を消すのにも使う）
import os
# re を読み込む。正規表現（文字の並びの形で探す仕組み）の部品（古い詳しい記録の名前の形を見分けるのに使う。2026-10-19）
import re
# sys を読み込む。画面への出口（標準出力）と、受け止めなかった例外の受け口（excepthook）を扱う
import sys
# Iterator を読み込む（型の注釈で「順に値を出す物」を表す印）
from collections.abc import Iterator
# TracebackType を読み込む（型の注釈で「例外の呼び出しの道筋」を表す印）
from types import TracebackType
# NoReturn を読み込む（型の注釈で「この関数は戻ってこない＝必ず止まる」を表す印）
from typing import NoReturn
# loguru の logger を読み込む。表示と記録を出す部品（print は使わない決まり）
from loguru import logger

# 2026-10-19 に足した下の8行の理由の印：試験の道具（tests/testlog.py）はこのファイルを場所で直に読み、そのとき Python が部品を探す先（sys.path）の頭には試される側のコード（catch.py の無い前の版のこともある）が入る。そのため、隣の catch.py も名前でなく場所で読む
# 2026-10-19 試験の道具（tests/testlog.py）はこのファイルを場所で直に読み、sys.path の頭には試すコード（前の版を含む）が入るので、隣の catch.py も場所で読む
# _CATCH_PY：このファイルのあるフォルダ（common）の catch.py の場所。__file__ はこのファイルの場所、abspath は絶対の場所、dirname はその入っているフォルダ
_CATCH_PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'catch.py')
# その場所に catch.py が無ければ
if not os.path.isfile(_CATCH_PY):
    # 無い場所と、同じ版の catch.py を置くという直し方を付けて、読み込みの失敗（ImportError：部品を読み込めないときの例外）で止める
    raise ImportError(f'例外の受け止めの共通の形 {_CATCH_PY} が無い。対処: karimen/common/catch.py を、このファイルと同じ版で置く')
# catch.py を読み込む段取り（spec）を、部品の名前 _karimen_common_catch・場所 _CATCH_PY で作る
_catch_spec = importlib.util.spec_from_file_location('_karimen_common_catch', _CATCH_PY)
# 段取りと、その読み手（loader）が作れていることを確かめる（assert：「必ずこうなっているはず」を確かめる命令。違えば AssertionError で止まる。型を検査する道具に「None でない」と伝える役目もある）
assert _catch_spec is not None and _catch_spec.loader is not None
# 段取りから、中身がまだ空の部品を1つ作る
_catch_mod = importlib.util.module_from_spec(_catch_spec)
# catch.py の中身を動かして、その部品の中に catch と chained を作る
_catch_spec.loader.exec_module(_catch_mod)
# 読んだ部品の catch（例外を受け止める共通の形）と chained（受け止めた後に起きた失敗に、最初の失敗をつなぐ物）を、このファイルの中で catch・chained の名前で使えるようにする
catch, chained = _catch_mod.catch, _catch_mod.chained

# SETTINGS：記録の設定ファイルの場所。このファイルの絶対の場所から2つ上（karimen）へ上がり、settings/logging.json をつなぐ
SETTINGS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'settings', 'logging.json')
# LIB_LOGGERS：出し先を付け替える部品の記録係の名前の一覧（今は RapidOCR だけ）。自分で出し先を持ち、上の記録係へ伝えない部品
LIB_LOGGERS = ('RapidOCR',)
# _ASIDE：出す行に「aside」（脇へ）の印を付けた loguru の記録係（bind：記録係に追加の情報を結び付けた写しを作る働き。付けた情報は1行ごとの extra に入る）。setup_tool が、この印の付いた行を画面の別の流れ（標準エラー）へ分ける。詳しい記録の用意の注意を出すのに使う（2026-10-19）
_ASIDE = logger.bind(aside=True)  # 画面の別の流れ（標準エラー）に出す注意（詳しい記録の用意の注意。setup_tool が分ける。2026-10-19）
# DETAIL_NAME：古くなったら消す詳しい記録の名前の形を、先に組み立てておく（re.compile）。「詳しい記録_」のあとに数字8つ（\d{8}。年月日。かっこで囲んだので、後で group(1) で取り出せる）、そのあとに「.log」（\. は「.」そのもの）。見張りが古い記録を消すときの形（watch/base/log.py の OLD_LOGS）の、詳しい記録の部分と同じ（2026-10-19）
DETAIL_NAME = re.compile(r'詳しい記録_(\d{8})\.log')  # 古くなったら消す詳しい記録の名前（見張りの OLD_LOGS の詳しい記録と同じ形）
```

【クラス InterceptHandler（頭の説明と持ち物）】

```python
# InterceptHandler というクラスを作る。標準の logging の出し先（Handler）の形をしていて、来た記録を loguru へ渡し直す。( ) の中は受け継ぐ元のクラス
class InterceptHandler(logging.Handler):
    # クラスの説明の文。標準の logging の1件を、loguru の同じ細かさで出し直す（出した場所は、部品の中の元の場所を指す）
    """標準の logging の1件を、loguru の同じ細かさで出し直す（出した場所は、部品の中の元の場所を指す）"""
```

【関数 InterceptHandler.emit】

```python
    # emit という関数を作る。標準の logging が記録1件（record）を渡してくるたびに呼ばれる
    def emit(self, record: logging.LogRecord) -> None:
        # 関数の説明の文。細かさの名前が loguru に無ければ数のまま、出した場所は元の部品の名前・関数・行にする
        """標準の logging の1件を受け取り、loguru で出し直す（細かさの名前が loguru に無ければ数のまま。出した場所は元の部品の名前・関数・行にする）"""
        # 受け止めた例外を入れておく、空の入れ物（リスト）を用意する（この関数では、入れた後に中を見ない）
        caught: list[BaseException] = []
        # 細かさを、まず数の細かさ（20 など）にしておく（loguru に無い名前のときは、このまま使う）。str | int は「文字か整数」という型の注釈
        level: str | int = record.levelno
        # with で囲んだ下の1行で、細かさの名前が loguru に無い（ValueError）ときは、受け止めて caught に足し、先へ進む（catch は (8) の共通の形）
        with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            # 記録の細かさの名前（INFO・WARNING など）が loguru にもあれば、その名前に置き換える
            level = logger.level(record.levelname).name
        # loguru で1件出す。patch で出した場所（部品の名前・関数・行）を元の部品の物に差し替え、例外が付いていれば一緒に渡し、決めた細かさで本文を出す（lambda：名前の無い小さな関数）
        logger.patch(lambda r: r.update(name=record.name, function=record.funcName, line=record.lineno)).opt(exception=record.exc_info).log(level, record.getMessage())
```

【関数 route_std_logging】

```python
# route_std_logging という関数を作る。出し先 handler を受け取り、標準の logging の行き先をそれだけにする
def route_std_logging(handler: logging.Handler) -> None:
    # 関数の説明の文。root（大もとの記録係）と、上に伝えない部品の記録係の両方を付け替える
    """標準の logging の行き先を handler だけにする（root と、上に伝えない部品のロガーの両方）。"""
    # 大もとの記録係の出し先を handler だけにし、WARNING（注意）以上だけを通す。force=True は前の設定を消して付け直す
    logging.basicConfig(handlers=[handler], level=logging.WARNING, force=True)
    # 上に伝えない部品の記録係を1つずつ見る
    for name in LIB_LOGGERS:
        # 名前でその記録係を取り出す
        lg = logging.getLogger(name)
        # その記録係の出し先を handler だけにする
        lg.handlers = [handler]
        # 上の記録係へ同じ記録を回さない（同じ行が2回出ないように）
        lg.propagate = False
```

【関数 stop】

```python
# stop という関数を作る。止まる理由の文 msg を受け取り、戻ってこない（必ず止まる）
def stop(msg: str) -> NoReturn:
    # 関数の説明の文。止まる理由（入口の使い方の誤りなど）を loguru で出して、終了コード1で止める
    """止まる理由（入口の使い方の誤りなど）を loguru で出して、終了コード1で止める"""
    # 理由の文を、一番重い細かさ（CRITICAL）で出す
    logger.critical(msg)
    # 終了コード1でプログラムを終わらせる（終了コード：終わったときに呼んだ側へ返す数。0 は成功、1 は失敗の決まり）
    raise SystemExit(1)
```

【関数 stop_reasons】

```python
# この下の関数を、with で使える仕掛けにする印
@contextlib.contextmanager
# stop_reasons という関数を作る。with stop_reasons(): の形で、止まる所を囲んで使う
def stop_reasons() -> Iterator[None]:
    # 関数の説明の文。中で SystemExit に文を渡して止まったとき、その文を loguru で出して終了コード1で止める
    """中で SystemExit に文を渡して止まったとき（設定.json が無い・項目が無い・フォルダに書けない等）、その文を loguru で出して終了コード1で止める"""
    # with の中で SystemExit（プログラムを終わらせる例外）が起きたら受け止め、下の _stop_on_text にその例外を渡す（catch は (8) の共通の形）。reraise=True は「_stop_on_text が何もせずに戻ったら、受け止めた例外をそのまま外へ上げ直す」という指定。SystemExit 以外の例外は受け止めずに外へ上がる
    with catch(SystemExit, _stop_on_text, reraise=True):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # ここで with stop_reasons(): の中の処理が動く（yield：呼んだ側の with の中身に、いったん順番を渡す）
        yield
```

【関数 _stop_on_text】

```python
# _stop_on_text という関数を作る。stop_reasons が受け止めた例外 e を受け取る。何も返さない（2026-10-19 に、前の except の中の処理をここへ移した）
def _stop_on_text(e: BaseException) -> None:
    # 関数の説明の文。SystemExit に文が渡されていれば、その文を loguru で出して終了コード1で止める。数のときは何もせず、元の SystemExit のまま外へ上がる
    """stop_reasons で受け止めた SystemExit に文が渡されていれば、その文を loguru で出して終了コード1で止める（数のときは何もせず、元の SystemExit のまま外へ上がる）"""
    # 受け止めた物が SystemExit で、渡された物が文（止まる理由の文）なら（e.code は SystemExit に渡された物。文か、終了コードの数か、None）
    if isinstance(e, SystemExit) and isinstance(e.code, str):
        # その文を CRITICAL で出す
        logger.critical(e.code)
        # 終了コード1で止め直す（この新しい SystemExit が、受け止めた元の例外の代わりに外へ上がる）。from None は、元の例外の流れを後ろに付けない書き方
        raise SystemExit(1) from None
```

【関数 _stop_without_setting】

```python
# _stop_without_setting という関数を作る。止まる理由の文 msg を受け取り、戻らない（NoReturn：必ず止まる印）
def _stop_without_setting(msg: str) -> NoReturn:
    # 関数の説明の文。表示の設定が使えないときは、設定に頼らない loguru の既定の形で、画面のエラー出力に理由を出して止まる
    """表示の設定が使えないときの止まり方：設定に頼らない loguru の既定の形で、画面のエラー出力に理由を出し、終了コード1で止める"""
    # loguru に付いている出し先を全部外す（前に何が付いていても、出す所を1つに決めるため）
    logger.remove()
    # 画面のエラー出力（標準エラー出力）を出し先に足す。形式は書かず loguru の既定の形（時刻 | 細かさ | 場所 - 本文）で、色は付けない
    logger.add(sys.stderr, level='INFO', colorize=False)
    # 止まる理由を CRITICAL で出す
    logger.critical(msg)
    # 終了コード1で止める
    raise SystemExit(1)
```

【関数 log_uncaught】

```python
# log_uncaught という関数を作る。受け止められなかった例外の種類 t・中身 v・道筋 tb を受け取る
def log_uncaught(t: type[BaseException], v: BaseException, tb: TracebackType | None) -> None:
    # 関数の説明の文。どこで起きたか（呼び出しの道筋）まで loguru で出す
    """入口で受け止めなかった例外を、どこで起きたか（呼び出しの道筋）まで loguru で出す"""
    # 手で止めた（Ctrl+C を押した：KeyboardInterrupt）なら
    if issubclass(t, KeyboardInterrupt):
        # 「手で止めた」を注意（WARNING）で出す
        logger.warning('手で止めた（Ctrl+C）')
        # それ以上は出さずに戻る
        return
    # 例外の流れ（どのファイルの何行目を通ったか）を付けて、CRITICAL で「思わぬ例外で止まった：種類：中身」を出す
    logger.opt(exception=(t, v, tb)).critical(f'思わぬ例外で止まった: {t.__name__}: {v}')
```

【関数 setup_tool】

```python
# 2026-10-10：「道具の画面」（細かさ・形式）が無い・読めないときは、理由と直し方の1行で止める（前は KeyError などの例外の流れで止まった）
# setup_tool という関数を作る。記録の設定ファイルの場所 path（既定は SETTINGS）を受け取る
def setup_tool(path: str = SETTINGS) -> None:
    # 関数の説明の文。画面に出す出し先を「道具の画面」のとおりに用意する（入口の最初に1回呼ぶ）。設定が使えなければ止まる
    """画面に出す出し先を、settings/logging.json の「道具の画面」のとおりに用意する（入口の最初に1回呼ぶ）。設定が使えなければ止まる理由を出して終了コード1"""
    # 受け止めた例外を入れておく、空の入れ物（リスト）を用意する
    caught: list[BaseException] = []
    # with で囲んだ下の処理で、ファイルが無い・読めない（OSError）、JSON の誤りや細かさの名前違い（ValueError）、項目が無い（KeyError）、形が違う（TypeError）のどれかが起きたら、そこで中断して受け止め、caught に足す（catch は (8) の共通の形）
    with catch((OSError, ValueError, KeyError, TypeError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # logging.json を読み、その中の「道具の画面」の項目を取る。open をそのまま渡しているので、閉じるのは Python の後片付け任せ
        c = json.load(open(path, encoding='utf-8'))['道具の画面']
        # 「道具の画面」の細かさ（INFO など）と形式（loguru の書き方）を取る。どちらかが無ければ KeyError
        level, fmt = c['細かさ'], c['形式']
        # 細かさか形式が文字でなければ（数や null を書いたとき）
        if not isinstance(level, str) or not isinstance(fmt, str):
            # 書いた値を付けて、形が違うという例外（TypeError）にする（すぐ上の with catch(…) で受け止める）
            raise TypeError(f'「細かさ」「形式」は文字で書く（細かさ {level!r}・形式 {fmt!r}）')
        # 細かさの名前が loguru にあるかを確かめる（INFOO のような書き間違いは ValueError）
        logger.level(level)  # 細かさの名前が loguru に無ければ ValueError
    # 受け止めた例外があれば（「道具の画面」が使えなかったとき）
    if caught:
        # 受け止めた例外を e に取り出す
        e = caught[0]
        # この中で起きた失敗の道筋に e をつなぐ（chained）。下の _stop_without_setting は必ず止まる知らせ（SystemExit）を出すので、その知らせの例外のつながりに、最初の失敗 e が入る
        with chained(e):
            # 表示の設定にまだ頼れないので、上の _stop_without_setting で理由を出して止まる（ここから先へは進まない）
            _stop_without_setting(
                # 止まる理由：どのファイルの「道具の画面」が使えないかと、例外の種類と中身
                f'表示の設定 {path} の「道具の画面」が使えない: {type(e).__name__}: {e}。'
                # 直し方：「道具の画面」と、その中の「細かさ」「形式」を書く
                '対処: settings/logging.json に「道具の画面」を書き、その中に「細かさ」（INFO など）と「形式」（loguru の書き方）を書く'
            # _stop_without_setting に渡す文の終わり
            )
    # loguru に最初から付いている出し先を全部外す
    logger.remove()
    # 2026-10-19 に足した下の2行の理由の印（その1）：詳しい記録の用意（add_detail）の注意は、画面の別の流れ（標準エラー）へ分ける。一括の入口は照合の段の
    # 2026-10-19 詳しい記録の用意（add_detail）の注意は、画面の別の流れ（標準エラー）へ分ける。一括の入口は照合の段の
    # 理由の印（その2）：標準出力の1行目を自分の表示に使うので、ここに注意が入ると一括の入口の表示が前と変わる。印 aside（行の extra に入る追加の情報）で見分ける
    # 標準出力の1行目を自分の表示に使うので、ここに注意が入ると一括の入口の表示が前と変わる（extra の aside で見分ける）
    # 画面（標準出力）を出し先に足す。細かさと形式は「道具の画面」のとおり。色は付けない。例外の流れを外側までさかのぼらず（backtrace=False）、変数の中身も出さない（diagnose=False）。filter は入れる行の選び方（lambda：名前の無い小さな関数。r は1行分の記録）で、印 aside の付いていない行（ふだんの行）だけを入れる
    logger.add(sys.stdout, level=level, format=fmt, colorize=False, backtrace=False, diagnose=False, filter=lambda r: not r['extra'].get('aside'))
    # 画面のもう1つの出口（標準エラー）を出し先に足す。細かさ・形式・色・例外の流れの出し方は上と同じで、印 aside の付いた行（_ASIDE で出した、詳しい記録の用意の注意）だけを入れる（bool：真か偽に直す働き）
    logger.add(sys.stderr, level=level, format=fmt, colorize=False, backtrace=False, diagnose=False, filter=lambda r: bool(r['extra'].get('aside')))
    # 標準の logging の行き先を InterceptHandler（loguru へ渡し直す物）にする
    route_std_logging(InterceptHandler())
    # 受け止められなかった例外は、Python の既定の出し方の代わりに log_uncaught で出すようにする
    sys.excepthook = log_uncaught
```

【関数 add_detail】

```python
# add_detail という関数を作る。台帳フォルダの場所 book_dir と、記録の設定ファイルの場所 path（既定は SETTINGS）を受け取り、詳しい記録を足せたか（真か偽。bool）を返す（2026-10-19）
def add_detail(book_dir: str, path: str = SETTINGS) -> bool:
    # ここから121行目までが関数の説明の文。見張りと同じ「詳しい記録_日付.log」を台帳フォルダに足す。見張り以外の入口も、部品の表示と、受け止めた失敗の理由と
    """見張りと同じ「詳しい記録_日付.log」を台帳フォルダに足す（2026-10-19。見張り以外の入口も、部品の表示と受け止めた失敗の理由・
    # 例外の道筋を DEBUG（開発者向けの細かい表示の段。画面に出す INFO より細かい）から残し、障害を記録で切り分けられるようにするため。setup_tool の後、設定.json を読んだ後に1回呼ぶ
    例外の道筋を DEBUG から残し、障害を記録で切り分けられるようにする）。setup_tool の後、設定.json を読んだ後に1回呼ぶ。
    # 画面の出方は変えない（出し先を足すだけ）。古い詳しい記録は「残す日数」を過ぎた物を消す。足せないときは理由を出して続け（読み取りは止めない）、False（偽）を返す
    画面の出方は変えない（出し先を足すだけ）。古い詳しい記録は「残す日数」を過ぎた物を消す。足せないときは理由を出して続け（読み取りは止めない）、False を返す。
    # 一括の入口（run.py）は照合の段の画面（標準出力）の1行目を読んで自分の表示に使うので、注意は画面の別の流れ（標準エラー。_ASIDE で出す）に出し、ふつうの分かれ道（古い物を消した）は画面に出ない DEBUG で出す
    一括の入口は照合の段の画面（標準出力）の1行目を読むので、注意は画面の別の流れ（標準エラー。_ASIDE）に出し、ふつうの分かれ道（古い物を消した）は画面に出ない DEBUG にする。
    # 設定.json に「台帳フォルダ」が無いときは何も出さない（失敗ではない。出し先が無く、画面は INFO からなので、出してもどこにも残らない）。「"""」で説明の文が終わる
    設定.json に「台帳フォルダ」が無いときは何も出さない（失敗ではない。詳しい記録の出し先が無く、画面は INFO からなので、出してもどこにも残らない）"""
    # 台帳フォルダの場所が空なら（設定.json に「台帳フォルダ」が無い・環境変数 OCR_BOOK が無い）
    if not book_dir:
        # 何も出さず、足さなかった印の False を返す
        return False
    # 台帳フォルダの場所はあるが、そこにフォルダが無ければ
    if not os.path.isdir(book_dir):
        # 無いフォルダの場所と、設定.json の「台帳フォルダ」を確かめるという対処を、_ASIDE で注意（WARNING）として出す（詳しい記録が無いので、画面の標準エラーにだけ出る。標準出力には出ない）
        _ASIDE.warning(f'台帳フォルダ {book_dir} が無いので、詳しい記録は書かずに続ける。対処: 設定.json の「台帳フォルダ」の場所を確かめる')
        # 足さずに False を返す（入口は続く）
        return False
    # 受け止めた例外を入れておく、空の入れ物（リスト）を用意する
    caught: list[BaseException] = []
    # 残す日数を、まず 0 にしておく（下で設定から読む。読めずに受け止めたときは、この後で使わずに戻る）
    days = 0
    # 2026-10-19 try/except を書かない（精髄 04 I15）。設定の項目の取り出しと出し先を足すところまでを受け止め、どの項目でも足せなければ理由を出して続ける
    # with で囲んだ下の処理で、ファイルが無い・読めない（OSError）、JSON の誤り・値の誤り（ValueError）、項目が無い（KeyError）、形が違う（TypeError）、知らない文字コード（LookupError。KeyError もこの仲間）のどれかが起きたら、そこで中断して受け止め、caught に足す（catch は (8) の共通の形）
    with catch((OSError, ValueError, KeyError, TypeError, LookupError), caught.append):
        # 記録の設定ファイル（settings/logging.json）を、文字コード utf-8 で開いて f と呼ぶ。with open(…) as f: の形なので、下を終えたら（途中で失敗しても）ファイルは閉じられる
        with open(path, encoding='utf-8') as f:
            # 開いたファイルを JSON として読み、辞書 c にする
            c = json.load(f)
        # 「詳しい記録」の項目（ファイルの名前・細かさ・形式など）を dt に、「残す日数」を days に取る。どちらかが無ければ KeyError
        dt, days = c['詳しい記録'], c['残す日数']
        # 残す日数が整数でないか、true/false か（Python では整数の仲間なので別に外す）、1より小さければ
        if not isinstance(days, int) or isinstance(days, bool) or days < 1:
            # 書いた値を付けて、値の誤り（ValueError）にする（すぐ上の with catch(…) で受け止める）
            raise ValueError(f'「残す日数」は1以上の整数（{days!r}）')
        # 「文字コード」の名前を Python が知っているかを確かめる（codecs.lookup：文字コードの名前を引く働き。知らない名前なら LookupError）。ファイルは最初の1行を書くまで開かない（下の delay=True）ので、ここで先に確かめる
        codecs.lookup(dt['文字コード'])  # 書き出しは最初の1行まで遅らせるので、文字コードと改行は先に確かめる（知らない文字コードは LookupError）
        # 「改行」が、空・\n・\r・\r\n（行の終わりの印。Windows のメモ帳は \r\n）のどれでもなければ
        if dt['改行'] not in ('', '\n', '\r', '\r\n'):
            # 書ける値の一覧と書いた値を付けて、値の誤り（ValueError）にする（"\\r\\n" は、文に「\r\n」の4字をそのまま出す書き方）
            raise ValueError(f'「改行」は "\\r\\n"・"\\n"・"\\r"・"" のどれか（{dt["改行"]!r}）')
        # loguru に出し先を1つ足す（今ある画面の出し先はそのまま）。ここから150行目までが、足す出し先の中身
        logger.add(
            # 書くファイルの場所：台帳フォルダ＋「ファイル」の名前（詳しい記録_{time:YYYYMMDD}.log。{time:…} は書いた日の日付になる）
            os.path.join(book_dir, dt['ファイル']),
            # この細かさより重い行だけを書く（今の設定は DEBUG。画面は INFO からなので、DEBUG の行は詳しい記録にだけ入る）
            level=dt['細かさ'],  # 細かさの名前が loguru に無ければ ValueError
            # 1行の形（時刻 | 細かさ | 場所 | 本文 の並び。loguru の書き方）
            format=dt['形式'],
            # 入れる行の選び方（lambda：名前の無い小さな関数。r は1行分の記録）。行に付いた区分の印 kind（extra は行に付けた追加の情報）が無いか空の行だけを入れる。r['extra'].get('kind', '') は「kind が無ければ空」
            filter=lambda r: r['extra'].get('kind', '') == '',  # 見張りの詳しい記録と同じ：区分の付いた記録（人が読む記録など）の行は入れない
            # 書くときの文字コード（今の設定は utf-8-sig）
            encoding=dt['文字コード'],
            # 書くときの改行（今の設定は \r\n）
            newline=dt['改行'],
            # ファイルを切り替える時刻（今の設定は 00:00＝毎日0時に、その日の日付の名前の新しいファイルへ移る）
            rotation=dt['切り替え'],  # 切り替えの書き方が違えば ValueError
            # 最初の1行を書くときまでファイルを作らない
            delay=True,
            # 例外の道筋は、受け止めた所より外側までさかのぼらない
            backtrace=False,
            # 例外の道筋に、変数の中身を出さない（見張りの記録と同じ決まり。watch/base/log.py の説明の文では、変数の中身が記録に漏れないようにするためと、Python 3.14 で表示が崩れる loguru の不具合を避けるため）
            diagnose=False,
        # 出し先を足すかっこの終わり
        )
    # 受け止めた例外があれば（設定が使えず、出し先を足せなかったとき）
    if caught:
        # 受け止めた例外を e に取り出す
        e = caught[0]
        # この中で万一また失敗が起きたら、その失敗の道筋に e をつなぐ（chained。(8) を見る）
        with chained(e):
            # 理由を _ASIDE で注意（WARNING）として出す（画面の標準エラーに出る。詳しい記録は足せていないので、そこには入らない）。opt(exception=e) は、例外 e の道筋（どの関数のどの行を通ったか）を一緒に出す指定
            _ASIDE.opt(exception=e).warning(
                # 理由：どのファイルの「詳しい記録」「残す日数」が使えないか、詳しい記録は書かずに続けることと、例外の種類と中身
                f'表示の設定 {path} の「詳しい記録」「残す日数」が使えないので、詳しい記録は書かずに続ける: {type(e).__name__}: {e}。'
                # 対処：settings/logging.json を見張りの記録の設定と同じ形に直す（見張りは同じ書き間違いのとき、起動のときに止まる）
                '対処: settings/logging.json を見張りの記録の設定と同じ形に直す（見張りは同じ書き間違いで起動のときに止まる）'
            # 注意に渡す文の終わり
            )
            # 足せなかった印の False を返す（入口は止めずに続く）
            return False
    # 出し先を足せたので、台帳フォルダの古い詳しい記録を、下の _drop_old_detail で消す
    _drop_old_detail(book_dir, days)
    # 足せた印の True（真）を返す
    return True
```

【関数 _drop_old_detail】

```python
# _drop_old_detail という関数を作る（名前の頭の「_」は、このファイルの中だけで使うという目印）。台帳フォルダの場所 book_dir と残す日数 days を受け取る。何も返さない（2026-10-19）
def _drop_old_detail(book_dir: str, days: int) -> None:
    # ここから167行目までが関数の説明の文。台帳フォルダの古い詳しい記録（名前の日付が「今日 − 残す日数」より前の物）を消す。見張りの古い記録の消し方と同じく、ファイルの更新日時は使わない
    """台帳フォルダの古い詳しい記録（名前の日付が「今日 − 残す日数」より前の物）を消す。見張りの古い記録の消し方と同じ決まり（更新日時は使わない）。
    # 消した物は DEBUG で出し、消せなかった物は理由をまとめて注意の1行で出し、次に呼ばれたときにもう一度消す
    消した物は DEBUG、消せなかった物は理由をまとめて注意の1行で出し、次に呼ばれたときにもう一度消す。
    # 名前の形なのに日付として読めない物は、消す対象か決められないので消さずに残し、別の注意の1行で出す（見張りの古い記録の消し方と同じ。2026-10-19）
    名前の形なのに日付として読めない物は、消す対象か決められないので消さずに残し、別の注意の1行で出す（見張りの古い記録の消し方と同じ。2026-10-19）。
    # 台帳フォルダの一覧が取れないときは、理由を注意で出して消さずに続ける（詳しい記録の用意は入口を止めない）。注意は画面の別の流れ（_ASIDE。標準エラー）に出す。「"""」で説明の文が終わる
    台帳フォルダの一覧が取れないときは、理由を注意で出して消さずに続ける（詳しい記録の用意は入口を止めない）。注意は画面の別の流れ（_ASIDE）に出す"""
    # 消すかどうかの境目の日：今日から残す日数を引いた日（timedelta：日数の差）。名前の日付がこの日より前の物を消す
    limit = datetime.date.today() - datetime.timedelta(days=days)
    # 台帳フォルダの中のファイルの名前の一覧を入れる所を、まず空にしておく（一覧が取れなかったときは、この後で使わずに戻る）
    names: list[str] = []
    # 受け止めた例外を入れておく、空の入れ物（リスト）を用意する
    caught: list[BaseException] = []
    # with で囲んだ下の1行で、一覧が取れない（OSError。読む権限が無い・ネットワークのドライブが切れている など）ときは、受け止めて caught に足す（catch は (8) の共通の形）
    with catch(OSError, caught.append):  # 2026-10-19 try/except を書かない（精髄 04 I15）
        # 台帳フォルダの中のファイルの名前の一覧を取り、名前の順に並べる（os.listdir：フォルダの中の名前の一覧。sorted：並べ替え）
        names = sorted(os.listdir(book_dir))
    # 受け止めた例外があれば（一覧が取れなかったとき）
    if caught:
        # 受け止めた例外を e に取り出す
        e = caught[0]
        # この中で万一また失敗が起きたら、その失敗の道筋に e をつなぐ（chained。(8) を見る）
        with chained(e):
            # 理由を _ASIDE で注意（WARNING）として出す（画面の標準エラーと、足せていれば詳しい記録に出る）。opt(exception=e) は、例外 e の道筋を一緒に出す指定
            _ASIDE.opt(exception=e).warning(
                # 理由：どの台帳フォルダの一覧が取れないか、古い詳しい記録は消さずに続けることと、例外の種類と中身
                f'台帳フォルダ {book_dir} の一覧が取れないので、古い詳しい記録は消さずに続ける: {type(e).__name__}: {e}。'
                # 次の起動でもう一度消すことと、対処：台帳フォルダを開けるか（場所・権限・ネットワークのドライブのつながり）を確かめる
                '次の起動でもう一度消す。対処: 台帳フォルダを開けるか（場所・権限・ネットワークのドライブのつながり）を確かめる'
            # 注意に渡す文の終わり
            )
            # 何も消さずに戻る（add_detail は続けて True を返し、入口は止まらない）
            return
    # 消した名前の一覧 gone と、消せなかった名前（理由つき）の一覧 ng と、日付として読めなかった名前（理由つき）の一覧 odd を、空で用意する（odd は 2026-10-19 に足した）
    gone, ng, odd = [], [], []
    # 消せなかった最初の例外を入れる所を、まず「無し」（None）にしておく（注意の行に、その例外の道筋を付けるため）
    first: BaseException | None = None
    # 一覧の名前を、名前の順に1つずつ見る
    for name in names:
        # 名前が「詳しい記録_数字8つ.log」の形にぴったり合うかを見る（fullmatch：名前の全体が形に合うときだけ合格。合えば m に結果、合わなければ None）
        m = DETAIL_NAME.fullmatch(name)
        # 形に合わなければ（台帳・記録_日付.txt など、ほかのファイル）
        if not m:
            # 触らずに次の名前へ
            continue
        # 受け止めた例外の入れ物を、空にし直す（名前ごとに新しく作る）
        caught = []
        # with で囲んだ下の1行で、日付として読めない（ValueError）ときは、受け止めて caught に足す
        with catch(ValueError, caught.append):  # 2026-10-19 try/except を書かない（精髄 04 I15）
            # 名前の数字8つ（m.group(1)：かっこで囲んだ所）を、年4桁・月2桁・日2桁の日付に直す（20261399 のような、ありえない日付は ValueError）
            d = datetime.datetime.strptime(m.group(1), '%Y%m%d').date()
        # 日付として読めなかったら
        if caught:
            # 名前と理由（例外の中身）を、日付として読めなかった一覧に足す。消す対象か決められないので消さない。下で別の注意の1行にまとめる
            odd.append(f'{name}（{caught[0]}）')  # 消す対象か決められないので消さない。下で別の注意の1行にまとめる
            # 消さずに次の名前へ
            continue
        # 境目の日か、それより後なら（まだ残す日数の中）
        if d >= limit:
            # 消さずに次の名前へ
            continue
        # ここに来るのは、境目の日より前の古い物。with で囲んだ下の1行で、消せない（OSError。開いている・権限が無い・もう無い など）ときは、受け止めて caught に足す
        with catch(OSError, caught.append):  # 2026-10-19 try/except を書かない（精髄 04 I15）
            # その古い詳しい記録を消す
            os.remove(os.path.join(book_dir, name))
        # 受け止めた例外が無ければ（消せた）
        if not caught:
            # 消した名前の一覧に足す
            gone.append(name)
        # 受け止めた例外が「ファイルが無い」（FileNotFoundError：OSError の仲間）なら
        elif isinstance(caught[0], FileNotFoundError):
            # 見張りなど、ほかの処理が先に消していたことを DEBUG で出す（消したかった物はもう無いので、失敗には数えない）
            logger.debug(f'古い詳しい記録 {name} は、ほかの処理（見張りなど）がもう消していた')
        # それ以外の例外なら（開いている・権限が無い などで消せなかった物）
        else:
            # 名前と、例外の種類と中身を、消せなかった一覧に足す
            ng.append(f'{name}（{type(caught[0]).__name__}: {caught[0]}）')
            # まだ最初の例外を覚えていなければ、この例外を覚える（「A or B」は A が None なら B）
            first = first or caught[0]
    # 消した物が1つでもあれば
    if gone:
        # 何日より前の物を消したかと、消した名前を「、」でつないで DEBUG で出す（画面には出ず、詳しい記録にだけ入る）
        logger.debug(f'古い詳しい記録を消した（{days}日より前）: {"、".join(gone)}')
    # 消せなかった物が1つでもあれば
    if ng:
        # 消せなかった名前と理由を「、」でつなぎ、次の起動でもう一度消すことと、開いているなら閉じるという対処を、_ASIDE で注意（WARNING）の1行として出す（画面の標準エラーと詳しい記録に出る）。最初の例外 first の道筋も一緒に出す
        _ASIDE.opt(exception=first).warning(f'古い詳しい記録を消せなかったので残した: {"、".join(ng)}。次の起動でもう一度消す。対処: 開いているなら閉じる')
    # 日付として読めなかった名前が1つでもあれば（2026-10-19）
    if odd:
        # その名前と理由を「、」でつなぎ、消さずに残したことと、手で名前を付けたファイルなら台帳フォルダから別の場所へ移すという対処を、_ASIDE で注意（WARNING）の1行として出す（見張りの古い記録の消し方の注意と同じ書き方）
        _ASIDE.warning(f'古い詳しい記録の名前の日付が読めないので、消さずに残した: {"、".join(odd)}。対処: 手で名前を付けたファイルなら、台帳フォルダから別の場所へ移す')
```


### このファイルのくせ・直すべき点

くせ
・入口の書き方は決まっていて、最初に setup_tool()、止まる所を with stop_reasons(): で囲む（watcher.py・run.py・assen_ocr.py・data/make_roster.py が同じ形。07_入口.md を見る）。2026-10-19 から、見張り以外の入口と各段は、設定.json を読んで台帳フォルダが分かった後に add_detail を呼ぶ（run.py・assen_ocr.py・data/make_roster.py は Settings.load の後、ocr/pages.py・judge/result.py は Settings.from_env の後、ocr/header_race.py・ocr/pdf/image.py は book_dir_from_env で）。見張り（watcher.py）は呼ばない（watch/base/log.py の Recorder が同じ詳しい記録を書く）。
・add_detail は setup_tool と違い、設定が使えなくても止めない。台帳フォルダが空なら黙って False、フォルダが無い・「詳しい記録」「残す日数」が使えないなら理由と対処を注意（WARNING）で標準エラーへ出して False を返し、入口はそのまま続く（試験 tests/test_detail_log_tools.py の test_no_book_writes_nothing_and_stays_quiet・test_missing_book_is_warned・test_broken_setting_does_not_stop_entry。後の2つは、注意が標準エラーにあり標準出力に無いこと、標準出力の1行目が前と同じことも確かめる）。どの入口も返り値は使っていない。
・add_detail が足す出し先は、区分の印 kind が無い行だけを入れる（見張りの Recorder の詳しい記録と同じ選び方）。見張り以外の入口は kind を付けないので、出した行は全部入る。画面の出し先（「道具の画面」の INFO から）はそのままなので、DEBUG の行は詳しい記録にだけ入る（試験 test_tool_detail_has_debug_and_trace）。
・add_detail は呼ぶたびに出し先を1つ足す（loguru の logger.add）。説明の文のとおり1回だけ呼ぶ決まりで、今はどの入口も1回だけ呼ぶ。
・一括の入口（run.py）が動かす各段（ocr/pages.py・ocr/header_race.py・judge/result.py）は別の処理で、どれも環境変数 OCR_BOOK の台帳フォルダに add_detail で出し先を足すので、同じ日の 詳しい記録_日付.log に入口と各段の行が書かれる。
・詳しい記録の用意の注意（台帳フォルダが無い・記録の設定が使えない・台帳フォルダの一覧が取れない・古い物を消せなかった・名前の日付が読めない）は、どれも _ASIDE で出すので、画面の標準エラーにだけ出て、標準出力には出ない（2026-10-19）。一括の入口（run.py）は照合の段（judge/result.py）の標準出力の1行目をそのまま自分の表示に使うので、照合の段で台帳フォルダが無くても、その1行目は前と同じ結果の行のまま（試験 test_stage_first_line_unchanged_when_book_missing）。一括の入口は各段の標準エラーを、段が失敗したときの「失敗 …」の行にだけ入れる（run.py。コードを読んで確かめた）ので、段がうまく終わったときの段の注意は一括の入口の画面には出ない。ふつうの分かれ道（古い物を消した・ほかの処理がもう消していた）は DEBUG なので画面には出ない。
・_ASIDE の印 aside は画面の2つの出口の分け方にだけ使う。add_detail が足す詳しい記録の出し先は区分の印 kind だけを見るので、詳しい記録が足せた後に出た注意（一覧が取れない・消せなかった・日付が読めない）は詳しい記録にも入る（コードを読んで確かめた）。
・_drop_old_detail は、見張りの古い記録の消し方（watch/base/log.py の Recorder.cleanup）と同じく、名前の日付で数え、更新日時は使わない。名前の形なのに日付として読めない物（例 詳しい記録_20261399.log）は、見張りと同じく消さずに残し、「消せなかったので残した」とは別の注意の1行（名前の日付が読めないので、消さずに残した）にまとめる（2026-10-19。試験 test_odd_date_name_is_kept_and_warned）。ほかの処理（見張りなど）が先に消していた物（FileNotFoundError）は失敗に数えず DEBUG に出す（試験 test_old_detail_logs_are_dropped は、残す日数より1日古い物を消し、残す日数ちょうどの物・今日の物・名前の違うファイルを残すことを確かめる）。
・_drop_old_detail は、台帳フォルダの中の一覧を取る os.listdir の失敗（OSError）も受け止める（2026-10-19）。フォルダはあるのに一覧を取れない（読む権限が無いなど）ときは、理由と対処を注意で出し、何も消さずに戻る。add_detail は出し先を足し終えているので True を返し、詳しい記録はそのまま書かれ、入口は続く（試験 test_unlistable_book_is_warned_and_entry_goes_on）。
・route_std_logging は大もとの記録係の細かさを WARNING にしている。関数ごとの説明_common.md によると、AI の通信の部品 httpx が1回ごとに出す INFO で画面が流れないようにするため。RapidOCR だけは自分の記録係の細かさ（INFO）で出る。
・stop_reasons が受け止めるのは SystemExit だけ。ValueError などのほかの例外は受け止めず、setup_tool が付けた log_uncaught が例外の流れつきで出す。
・例外の受け止めは try/except でなく catch で書く（2026-10-19。決めたこと 9-21）。catch は loguru の logger.catch を包んだ物で、logger.catch 自身が足す記録の1行は、どの出し先にも届かない細かさ（0）で出すので、表示には何も足されない（(8) を見る）。止まり方・終了コード・出す文は前と同じ（試験 tests/test_logging_all.py の test_stop_reasons_and_uncaught_go_through_loguru・test_stop_reasons_passes_numeric_exit・test_setup_tool_stops_with_reason）。
・stop_reasons の止め直しは _stop_on_text の中で起きる。文の SystemExit は、_stop_on_text が上げた SystemExit(1) が外へ出る。数の SystemExit（sys.exit(3) など）は、_stop_on_text が何もせず戻り、reraise=True で元の SystemExit がそのまま外へ出る。
・InterceptHandler.emit は、細かさの名前が loguru に無いときに受け止めた ValueError を caught に入れるが、その後に中を見ない。そのときは数の細かさで出すだけで、受け止めたことは表示に出ない（前の except の中も、数の細かさにするだけだった）。
・このファイルの catch・chained は、隣の catch.py を場所で読んだ物（_karimen_common_catch）で、ほかのファイルが common.catch として読んだ物とは別の写しになる。中身は同じファイルなので動きは同じ。

［コード・試験・記録で確かめた］
・場所：setup_tool（91行目）と _stop_without_setting（74行目）。
・直した（2026-10-10）：前は logging.json に「道具の画面」が無い・ファイルが無いと、KeyError・FileNotFoundError の例外の流れで止まった（setup_tool は入口の一番初めに呼ぶので、log_uncaught もまだ付いておらず、Python の既定の形で出た）。
  今は、ファイルが無い・JSON の誤り・「道具の画面」や「細かさ」「形式」が無い・文字でない・細かさの名前が loguru に無い、のどれでも、理由と直し方の1行を出して終了コード1で止まる。
・止まる理由の出し方（決め）：表示の設定そのものが使えないので、設定に頼らない loguru の既定の形で、画面のエラー出力（標準エラー出力）へ CRITICAL の1行を出す。Python の標準の表示（例外の流れ）には頼らない。
  ふだんの道具の画面（標準出力・「道具の画面」の形）とは出す口と形が違う。見張りの記録の設定の確かめ（watch/base/log.py の _check）より前に setup_tool が呼ばれるので、見張りでも「道具の画面」が無いときはここで止まる。
・試験：tests/test_logging_all.py の test_setup_tool_stops_with_reason（節が無い・細かさが無い・形式が無い・細かさの名前違い・形式が数・ファイルが無い）。
・前と違う所：前は「細かさ」に数（例 20）を書いても動いたが、今は文字だけを受け付ける（見張りの _check と同じ決まり。今の logging.json は文字の "INFO"）。

====

## (7) karimen/common/text.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
読み取った文字を比べやすくするための小道具と、紙の決まった書き方を集めたファイルです。
・文字の形をそろえる：全角の「１２」と半角の「12」、全角の「Ａ」と半角の「A」などを1つの形にそろえる（NFKC※）
・名前を比べやすくする：空白を消し、古い字・別の形の字（髙・﨑・澤など）を今の字（高・崎・沢）に直す
・箱の位置を測る：読み取りの部品は、文字のかたまりごとに「4つの角の座標（箱）」を返す。その箱の上下左右の端・真ん中・高さを測る
・紙の決まった書き方：選手の目印「登録番号5桁＋期」（ANCH）、級班（CLS）、1日のレースの数の上限 12（RACE_MAX）

※ NFKC：文字の形をそろえる国際的な決まりの1つ。全角の英数字を半角に、半角のカタカナを全角に、などをする。
※ 正規表現：「数字5つのあとに期」のような、文字の並びの形を書く決まり。その形に合う所を探したり取り出したりできる。
※ 級班：選手の格付け（SS・S1・S2・A1・A2・A3・L1）。
※ 期：選手が養成所を出た回。

### 開発者向け：中にある物
・定数（読み込んだときに1回作り、変えない）：ANCH・CLS（正規表現）・RACE_MAX（12）・OLD2NEW（古い字 → 今の字の表。55字。2026-10-24 に11字を足し、照合・AI の確かめ・あっせん表で1つの表にした。2026-10-28 中身を settings/old_kanji.json に移し、起動のときに read_old_kanji で読む。蔣・樂・栁 を足した）。OLD_KANJI（そのファイルの場所）。
・関数（どれも副作用なし。入力を見て値を返すだけ）

| 関数 | 入力 | 出力 | 使う所（grep で確かめた） |
|--|--|--|--|
| normalize_text(s) | 文字か None | NFKC でそろえた文字（None は空） | data/names.py・match/・ocr/・assen_ocr.py |
| normalize_name(s) | 文字か None | そろえて空白を消し、古い字を直した文字 | data/names.py・data/roster.py・match/page_rows.py |
| read_old_kanji(path) | 表のファイルの場所 | str.translate に渡す表。ファイルが無い・1字→1字でない組があれば SystemExit（止まる理由と対処の文） | OLD2NEW を作る所・試験 |
| box_center_y(i) | 箱の辞書（'box' に4つの角） | 縦の真ん中 | match/・ocr/・assen_ocr.py |
| box_center_x(i) | 同上 | 横の真ん中 | match/・ocr/ |
| box_left(i)・box_right(i) | 同上 | 左の端・右の端 | match/・ocr/・assen_ocr.py |
| box_top(i) | 同上 | 上の端 | match/race_cands.py・match/page_rows.py |
| box_height(i) | 同上 | 高さ（下の端 − 上の端） | match/・ocr/header_race.py・assen_ocr.py |

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから5行目までがファイルの説明の文。文字の形をそろえる小道具と、読み取った箱（4つの角の座標）の位置の小道具と、紙の決まった書き方の正規表現（文字の並びの形を書く決まり）
"""文字の正規化と、読み取りの箱（4つの角の座標）の位置の小道具と、紙の決まった書き方の正規表現（2026-10-08 構成の作り直しで分けた）。
# 照合と見出しの読み直しに同じ物が2つずつあったので、1つにまとめた（中身は1文字も変えていない）
・照合（extract）と見出しの読み直し（header_pass）に同じ物が2つずつあったので、1つにまとめた（中身は1文字も変えていない）
# OLD2NEW（古い字 → 今の字の表）と normalize_name は、照合・AIの確かめ（judge/ai）・あっせん表の道具（assen_ocr）の名前の比べに使う1つの表
・OLD2NEW（古い字→今の字の表）と normalize_name は、照合・AIの確かめ（judge/ai）・あっせん表（assen_ocr）の名前の比べに使う1つの表
  # 2026-10-24 前は3か所に字の数の違う表があり、名簿が「龍」「爲」の選手の紙が「竜」「為」で刷られて合わなかったので、1つにまとめて字を足した
  （2026-10-24 3か所に字の数の違う表があり、名簿が「龍」「爲」の選手の紙が「竜」「為」で刷られて AI の確かめ・照合で合わなかったので、1つにまとめて字を足した）
  # 2026-10-28 表の中身は settings/old_kanji.json に移し、起動のときに読む
  （2026-10-28 表の中身は settings/old_kanji.json に移し、起動のときに読む）
# ANCH・CLS・RACE_MAX は、読み取り（ocr）と照合（match）にあった同じ中身の写しを、ここの1か所にまとめた。「"""」で説明の文が終わる
・ANCH・CLS・RACE_MAX（2026-10-10）：読み取り（ocr）と照合（match）に同じ中身の写しがあったので、ここの1か所にまとめた（中身は1文字も変えていない）"""

# json を読み込む。古い字の表のファイル（settings/old_kanji.json）を読む部品（2026-10-28）
import json
# os を読み込む。ファイルの場所を組み立て、有る無しを見る部品（2026-10-28）
import os
# re を読み込む。正規表現（文字の並びの形で探す仕組み）の部品
import re
# unicodedata を読み込む。全角・半角などの文字の形をそろえる部品
import unicodedata
# TYPE_CHECKING を読み込む（型の検査のときだけ真になる値）
from typing import TYPE_CHECKING

# 型の検査のときだけ、この下の読み込みをする
if TYPE_CHECKING:
    # Any を読み込む（型の注釈だけで使う）
    from typing import Any

# 選手の目印「登録番号5桁＋期」（例「15106 117期」）。向きの判定（ocr/orient.py）と見出しの読み直し（ocr/header_race.py）が、
# 有る無しだけを見る。2026-10-10 同じ中身の2か所をここへまとめた。照合の1段目（match/page_loop.py）の物は、番号と期を取り出す
# かっこ（グループ）が付いていて中身が違うので、まとめていない
# ANCH：選手の目印「登録番号5桁＋期」の形を先に組み立てておく（re.compile）。\d{5}＝数字5つ、[\s.,・:;]*＝空白や点などが0個以上、\d{2,3}＝数字2〜3つ、\s*期＝空白が0個以上のあとに「期」。r'…' は「\」をそのまま書く文字の書き方
ANCH = re.compile(r'\d{5}[\s.,・:;]*\d{2,3}\s*期')
# 級班（SS・S1・S2・A1・A2・A3・L1。字の間の空白も認める）。照合の3段目（match/page_rows.py）と4段目（match/page_missing.py）が使う。
# 2026-10-10 同じ中身の2か所（名簿の側 data/names.py と、照合の4段目の中）をここへまとめた
# CLS：級班の形。SS、または S のあと空白0個以上で 1か2、A で 1〜3、L で 1（「|」は「または」、[12] は「1か2のどれか1字」）
CLS = re.compile(r'(SS|S\s*[12]|A\s*[123]|L\s*1)')
# レース番号の上限（1日のレースは1〜12R）。見出しの読み直し（ocr/header_race.py）と照合の2段目（match/page_race.py）の「1〜12」（2026-10-10 名前を付けた）
# RACE_MAX：レース番号の上限。1日のレースは 1〜12R なので 12
RACE_MAX = 12

# 古い字・異体字 → 今の字の表（2026-10-28 コードの直書きから settings/old_kanji.json へ移した。選手は増えたり引退したりし、紙や AI の字の形もそのたびに
# 変わるので、字を足すときにコードを触らずに済むようにした。中身は前の52字に、AI の答えで名簿と1字だけ違った同じ字の古い形 蔣・樂・栁 を足した55字）
# OLD_KANJI：古い字の表のファイルの場所。このファイル（common/text.py）の2つ上のフォルダ（karimen）の settings/old_kanji.json
OLD_KANJI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'settings', 'old_kanji.json')
```

【関数 read_old_kanji と OLD2NEW（2026-10-28 足した）】

```python
# read_old_kanji という関数を作る。表のファイルの場所を受け取り、str.translate に渡す表（字の番号 → 今の字）を返す
def read_old_kanji(path: str) -> 'dict[int, str]':
    # 関数の説明の文。ファイルが無い・形が違うときは、止まる理由と対処を渡して止める
    """古い字の表のファイルを読み、str.translate に渡す表（字の番号 → 今の字）を返す。ファイルが無い・形が違うときは、止まる理由と対処を渡して止める"""
    # ファイルが無ければ
    if not os.path.exists(path):
        # 止まる理由と対処の文を渡して止める（入口の stop_reasons が文を記録に出し、終了コード1で止まる）
        raise SystemExit(f'古い字の表 {path} が無いので止めた。対処: リポジトリの karimen/settings/old_kanji.json を元の場所に戻す')
    # ファイルを JSON として読み、「古い字と今の字」の項目（古い字 → 今の字の辞書）を取り出す。項目が無ければ None
    table = json.load(open(path, encoding='utf-8')).get('古い字と今の字')
    # 古い字・今の字のどちらかが1字でない組を「古い→今」の形で集める（2字の組は str.maketrans が受け付けず、名前のそろえ方が崩れる）
    bad = [f'{k}→{v}' for k, v in (table or {}).items() if not (isinstance(k, str) and isinstance(v, str) and len(k) == 1 and len(v) == 1)]
    # 表が空か、1字でない組があれば
    if not table or bad:
        # 止まる理由（初めの5組まで）と対処の文を渡して止める
        raise SystemExit(f'古い字の表 {path} の「古い字と今の字」が空か、1字→1字でない組がある（{"・".join(bad[:5])}）ので止めた。対処: 1字→1字の組だけにする')
    # 1字ずつの置き換え表を作って返す（str.maketrans）
    return str.maketrans(table)


# OLD2NEW：起動のとき（このファイルを読み込んだとき）に1回だけファイルを読んで作る置き換え表。名前をそろえる normalize_name が使う
OLD2NEW = read_old_kanji(OLD_KANJI)
```

【関数 normalize_text】

```python
# normalize_text という関数を作る。文字か None を受け取り、形をそろえた文字を返す
def normalize_text(s: str | None) -> str:
    # 関数の説明の文。全角・半角などを1つの形にそろえる（NFKC）。None は空文字
    """全角・半角などを1つの形にそろえる（NFKC）。None は空文字"""
    # NFKC という決まりで形をそろえる（例：全角の「１２Ａ」→ 半角の「12A」）。s が None や空なら空の文字を使う
    return unicodedata.normalize('NFKC', s or '')
```

【関数 normalize_name】

```python
# normalize_name という関数を作る。名前を比べやすい形にして返す
def normalize_name(s: str | None) -> str:
    # 関数の説明の文。normalize_text のうえで空白を消し、古い字を今の字にする
    """名前の比べ用：normalize_text のうえで空白を消し、古い字を今の字にする"""
    # 形をそろえ、半角の空白と全角の空白を消し、OLD2NEW の表で古い字を今の字に置き換えて返す（translate：表に従って1字ずつ置き換える）
    return normalize_text(s).replace(' ', '').replace('　', '').translate(OLD2NEW)
```

【関数 box_center_y】

```python
# box_center_y という関数を作る。読み取った1つの箱（辞書。'box' に4つの角の [横, 縦] の座標）を受け取り、縦の真ん中を返す
def box_center_y(i: 'dict[str, Any]') -> float:
    # 関数の説明の文。箱の縦の真ん中
    """箱の縦の真ん中"""
    # 4つの角の縦の座標（p[1]）を足して4で割る（平均）。( ) の中の for は、その場で1つずつ値を作って sum に渡す書き方
    return sum(p[1] for p in i['box']) / 4
```

【関数 box_center_x】

```python
# box_center_x という関数を作る。箱の横の真ん中を返す
def box_center_x(i: 'dict[str, Any]') -> float:
    # 関数の説明の文。箱の横の真ん中
    """箱の横の真ん中"""
    # 4つの角の横の座標（p[0]）の平均
    return sum(p[0] for p in i['box']) / 4
```

【関数 box_left】

```python
# box_left という関数を作る。箱の左の端を返す
def box_left(i: 'dict[str, Any]') -> float:
    # 関数の説明の文。箱の左の端
    """箱の左の端"""
    # 4つの角の横の座標のうち一番小さい値（画像は左が0なので、小さいほど左）
    return min(p[0] for p in i['box'])
```

【関数 box_right】

```python
# box_right という関数を作る。箱の右の端を返す
def box_right(i: 'dict[str, Any]') -> float:
    # 関数の説明の文。箱の右の端
    """箱の右の端"""
    # 4つの角の横の座標のうち一番大きい値
    return max(p[0] for p in i['box'])
```

【関数 box_height】

```python
# box_height という関数を作る。箱の高さを返す
def box_height(i: 'dict[str, Any]') -> float:
    # 関数の説明の文。箱の高さ
    """箱の高さ"""
    # 縦の座標の一番大きい値から一番小さい値を引く（画像は上が0なので、下の端 − 上の端）
    return max(p[1] for p in i['box']) - min(p[1] for p in i['box'])
```

【関数 box_top】

```python
# box_top という関数を作る。箱の上の端を返す
def box_top(i: 'dict[str, Any]') -> float:
    # 関数の説明の文。箱の上の端
    """箱の上の端"""
    # 4つの角の縦の座標のうち一番小さい値（上が0なので、小さいほど上）
    return min(p[1] for p in i['box'])
```


### このファイルのくせ・直すべき点

くせ
・画像の座標は、左上が (0, 0) で、右へ行くほど横の値が、下へ行くほど縦の値が大きくなる。そのため「上の端」は縦の値の一番小さい物、「下の端」は一番大きい物になる。
・古い字の表はここの OLD2NEW の1つだけ（55字。中身は settings/old_kanji.json。字を足すときはそのファイルに1行足すだけで、コードは触らない。足した字で名簿の別の選手どうしが同じ名前になると、名簿を読むたびに data/roster.py が注意を出す）。照合・AI の確かめ（judge/ai/parts.py の normalize_ai_text）・あっせん表（assen_ocr.py）の名前の比べは、どれもこの表と normalize_name を使う（2026-10-24 まで、assen_ocr.py に21字・judge/ai に15字の別の表があった）。
・照合の1段目（match/page_loop.py）にも ANCH という名前の物があるが、番号と期を取り出すかっこが付いていて中身が違うので、ここにはまとめていない（14〜16行目のコメントのとおり）。

［コード・試験・記録で確かめた］
・場所：settings/old_kanji.json の「古い字と今の字」の '塚': '塚'（2026-10-28 まではこのファイルの OLD2NEW の55行目）。
・今こう：左右が同じ字（文字の番号まで同じ。バイトで確かめた）なので、この1行は何も変えない。
・何が困るか：動きには害が無い。ただ、読む人は「何かを直している」と思う。

［現時点では不明］
・この組の左の字は、もとは別の形の「塚」（互換の字など）を書くつもりだったのか。
・理由：今のファイルには同じ字しか残っておらず、書いたときの意図がコードにもコメントにも無いため。直すと照合の結果が変わることがあるので、別のプルリクエストで試験の見本と比べてから決める物。

====

## (8) karimen/common/catch.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
処理の途中で起きた失敗（例外※）を受け止めるための、共通の形です。2026-10-19 に、プログラムの中から try/except（Python で例外を受け止める書き方）を全部なくし、loguru の logger.catch に任せると決めました（docs/決めたこと.md の 9-21。精髄 04 I15）。このファイルはその土台で、2つの物が入っています。
・catch：前の except と同じ種類の例外だけを受け止め、受け止めた例外を、渡された関数（onerror）に渡す。中身は loguru の logger.catch。logger.catch はそのままだと、受け止めたときに自分で英語の文と呼び出しの道筋を記録に足し、今の記録の「1行1件」の形が崩れる。そこで、その自分の記録の1行を、どの出し先にも届かない細かさ※（0）で出す。記録に出す文は、受け止めた後の処理（呼んだ側）が自分で出す
・chained：受け止めた後の処理の中で、また別の失敗が起きたとき、その失敗の道筋に最初の失敗をつなぐ。前の try/except では、except の中で起きた失敗に、Python が自動で最初の失敗をつないでいた（「During handling of the above exception, another exception occurred」の形）。with catch の後の処理では自動ではつながらないので、道筋を減らさないために、これでつなぐ

使い方は、前の try/except と同じ流れになる決まりの形です。
・前の try の中の処理を「with catch(型, caught.append):」で囲む（with：囲んだ処理の前後に、決まった仕掛けを動かす書き方）
・前の except の中の処理は、その後の「if caught:」の中に書き、さらに「with chained(caught[0]):」で囲む。受け止めた失敗は、何が・どこで・なぜ・どう続けたかを記録に出す（決めたこと 9-21 の【守ること】）

※ 例外：処理を続けられないときに Python が出す知らせ。種類がある（OSError＝ファイルの読み書きの失敗、ValueError＝値の形の誤り、など）。受け止めないと、プログラムはそこで止まる。
※ 細かさ（レベル）：記録1行の重さを表す数。loguru では TRACE＝5・DEBUG＝10・INFO＝20・WARNING＝30 などと決まっていて、出し先ごとに「この細かさ以上だけ出す」という下限を持つ。このプログラムの出し先の下限は細かさの名前で書くので、一番低くても TRACE の5。0 の行はどこにも出ない。

### 開発者向け：中にある物

| 名前 | 種類 | 中身・副作用 |
|--|--|--|
| QUIET | 定数 | 0。logger.catch 自身の記録の細かさ。どの出し先の下限よりも低いので出ない |
| catch(exception, onerror=None, *, reraise=False, default=None) | 関数 | logger.catch(exception, level=QUIET, reraise=reraise, default=default, onerror=onerror) を返す。with でも関数の飾り（@catch(…)）でも使える。受け止めたとき：onerror(例外) を呼び、reraise=False なら with の後へ進む（飾りなら default を返す）、reraise=True なら外へ上げ直す。渡した型でない例外は受け止めない |
| chained(first) | クラス（with の仕掛け） | with chained(first): の中で例外が起きたら、その例外のつながりをたどり、つながりの無い一番奥の例外に first をつなぐ（__context__ に入れる）。例外はそのまま外へ上がる。例外が起きなければ何もしない |

使う所（grep で確かめた。2026-10-19 の版）
・from common.catch import で読む所：試験以外の 25 ファイル（common/config.py・common/image_io.py・watch/・ocr/・judge/ai/・data/ など）。そのうち chained も読むのは 13 ファイル（common/config.py は 2026-10-19 の設定.json が読めないときの止まり方から）
・場所で直に読む所：common/logsetup.py（(6) を見る）と tests/testlog.py
・関数の飾り（@catch(…)）の形で使う所は、試験の外には無い
・試験：tests/test_catch.py の6件（自身の記録が TRACE の出し先にも出ない・onerror が呼ばれる／例外が無ければ呼ばれない／ほかの型は外へ上がる／reraise=True と onerror の中で上げ直した例外／飾りで default を返す／chained で最初の失敗がつながる）

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから13行目までがファイルの説明の文（docstring）。1行目は「例外の受け止めを loguru の logger.catch に任せる共通の形」という、このファイルの役目と、決めた日・決めの出どころ（精髄 04 I15）
"""例外の受け止めを loguru の logger.catch に任せる共通の形（2026-10-19 try/except をなくす。精髄 04 I15「try/except で握りつぶさず loguru.catch に任せる」）。
# logger.catch は受け止めたとき、自分の記録（英語の文と呼び出しの道筋）を1行足す。今の記録の文・区分を変えないため、その1行の細かさを
・logger.catch は受け止めたとき、自分の記録（英語の文と呼び出しの道筋）を1行足す。今の記録の文・区分を変えないため、その1行の細かさを
# QUIET（0）にして、どの出し先にも届かないようにする（出し先の下限は一番低くても TRACE＝5）。記録の文は onerror（受け止めたときに呼ぶ関数）で今と同じ物を出す
  QUIET（0）にして、どの出し先にも届かないようにする（出し先の下限は一番低くても TRACE＝5）。記録の文は onerror で今と同じ物を出す
# 受け止める例外の種類は、前の except と同じ種類だけを渡す（ほかの種類は前と同じく外へ上がる）
・受け止める型は、今の except と同じ型だけを渡す（ほかの型は今と同じく外へ上がる）
# ここから下は使い方の見本（前の try/except と同じ流れになる書き方）
・使い方（今の try/except と同じ流れ）：
# 受け止めた例外を入れる、空の入れ物（リスト）を用意する
    caught: list[BaseException] = []
# with catch(…) で、前の try の中の処理を囲む。OSError が起きたら受け止めて caught に足す（caught.append は「入れ物に足す」働き）
    with catch(OSError, caught.append):
# ここに、前に try の中にあった処理を書く
        （今 try の中にあった処理）
# with の後で、受け止めた例外があれば
    if caught:
# 受け止めた例外を e に取り出す
        e = caught[0]
# with chained(e): で囲み、この中で起きた失敗の道筋に e をつなぐ
        with chained(e):
# ここに、前に except の中にあった処理を書く。何が・どこで・なぜ・どう続けたかを記録に出し、黙って捨てない
            （今 except の中にあった処理。何が・どこで・なぜ・どう続けたかを記録に出す。黙って捨てない）
# 関数の飾り（@ で関数に役目を足す書き方）としても使える。続けられない失敗は reraise=True で外へ上げ直す。「"""」で説明の文が終わる
  関数の飾り（@catch(OSError, onerror, default=…)）としても使える。続けられない失敗は reraise=True"""

# collections.abc から Callable を読み込む。型の注釈で「呼べる物（関数）」を表す印
from collections.abc import Callable
# typing から Any を読み込む。型の注釈で「どんな型でもよい」を表す印
from typing import Any

# loguru の logger を読み込む。表示と記録を出す部品。ここでは logger.catch（例外を受け止める仕掛け）を使う
from loguru import logger

# QUIET：logger.catch 自身の記録の細かさ（0）。出し先の下限（一番低くても TRACE＝5）より低いので、どこにも出ない
QUIET = 0  # logger.catch 自身の記録の細かさ。どの出し先の下限よりも低いので出ない
```

【関数 catch】

```python
# catch という関数を作る。受け止める例外の種類 exception（種類1つか、種類の組）、受け止めたときに呼ぶ関数 onerror（例外を1つ受け取る関数。無ければ None）を受け取る。「*」より後ろの reraise（受け止めた後に外へ上げ直すか。既定は上げ直さない）と default（関数の飾りで使ったとき、失敗したら返す値。既定は None）は、名前を付けて渡す決まり。返すのは logger.catch が作る仕掛け（Any：どんな型でもよい）
def catch(exception: 'type[BaseException] | tuple[type[BaseException], ...]', onerror: 'Callable[[BaseException], Any] | None' = None, *, reraise: bool = False, default: Any = None) -> Any:
    # 関数の説明の文。前の except と同じ型だけを受け止め、onerror(例外) を呼ぶ logger.catch を返す。with でも関数の飾りでも使える
    """今の except と同じ型（exception）だけを受け止め、onerror(例外) を呼ぶ logger.catch を返す。with でも関数の飾りでも使える"""
    # logger.catch を作って返す。受け止める種類は exception、自身の記録の細かさは QUIET（0。どこにも出ない）、上げ直すかは reraise、飾りで失敗したときに返す値は default、受け止めたときに呼ぶ関数は onerror。受け止めたとき、logger.catch は自身の記録を出した後に onerror(例外) を呼び、reraise が False なら with の後へ進む
    return logger.catch(exception, level=QUIET, reraise=reraise, default=default, onerror=onerror)
```

【クラス chained（頭の説明）】

```python
# chained というクラスを作る。with chained(最初の例外): の形で使う仕掛け（with の前後で動く __enter__・__exit__ を持つ）
class chained:
    # ここから31行目までがクラスの説明の文。if caught: の中で起きた例外の道筋に、受け止めた最初の例外をつなぐ（2026-10-19）。前の except の中で起きたときと同じく、
    """if caught: の中で起きた例外の道筋に、受け止めた最初の例外をつなぐ（2026-10-19。今の except の中で起きたときと同じく、
    # 「During handling of the above exception, another exception occurred」（上の例外を扱っている途中で、別の例外が起きた）の形で、最初の失敗も道筋に残す。道筋を減らさないため
    「During handling of the above exception, another exception occurred」の形で最初の失敗も道筋に残す。道筋を減らさないため）。
    # 使い方：if caught: の中を with chained(caught[0]): で包む。中で例外が起きなければ何もしない。例外は止めずに外へそのまま上がる。「"""」で説明の文が終わる
    使い方：if caught: の中を with chained(caught[0]): で包む。中で例外が起きなければ何もしない。例外は外へそのまま上がる"""
```

【関数 chained.__init__】

```python
    # __init__ という関数を作る。chained(…) と書いて仕掛けを作るときに呼ばれる。受け止めた最初の例外 first を受け取る
    def __init__(self, first: BaseException) -> None:
        # 関数の説明の文。受け止めた最初の例外を覚える
        """受け止めた最初の例外を覚える"""
        # 受け止めた最初の例外を、この仕掛けの持ち物 first に覚える（self はこの仕掛けそのもの）
        self.first = first
```

【関数 chained.__enter__】

```python
    # __enter__ という関数を作る。with chained(…): の中に入るときに呼ばれる
    def __enter__(self) -> BaseException:
        # 関数の説明の文。受け止めた最初の例外を返す
        """受け止めた最初の例外を返す"""
        # 覚えた最初の例外を返す（with chained(e) as x: と書けば x に入る）
        return self.first
```

【関数 chained.__exit__】

```python
    # __exit__ という関数を作る。with の中を出るときに呼ばれる。中で例外が起きていれば、その種類 kind・例外そのもの value・道筋 tb が渡る（起きていなければ、どれも None）
    def __exit__(self, kind: 'type[BaseException] | None', value: 'BaseException | None', tb: Any) -> bool:
        # 関数の説明の文。起きた例外のつながりをたどり、つながりの無い一番奥の例外に、最初の例外をつなぐ（もうつながっていれば何もしない）
        """起きた例外のつながりをたどり、つながりの無い一番奥の例外に、最初の例外をつなぐ（もうつながっていれば何もしない）"""
        # たどった例外の番号（id：Python が物ごとに付ける番号）を覚えておく、空の集まり（set：同じ物を2回入れない入れ物）。つながりが輪になっていても、同じ所を回り続けないため
        seen: set[int] = set()
        # たどる先 last を、中で起きた例外から始める（例外が起きていなければ None）
        last = value
        # last があり、まだたどっていない物で、最初の例外そのものでない間、くり返す（最初の例外に行き着いたら、もうつながっているので何もしない）
        while last is not None and id(last) not in seen and last is not self.first:
            # 今の例外の番号を、たどった物として覚える
            seen.add(id(last))
            # 今の例外がつながっている1つ奥の例外を取る。__cause__ は「raise … from 元」で付けた元、__context__ は扱っている途中で起きたときに Python が付けた元。__cause__ が無ければ __context__（「A or B」は A が無ければ B）
            nxt = last.__cause__ or last.__context__
            # 1つ奥が無ければ（ここがつながりの一番奥なら）
            if nxt is None:
                # ここに最初の例外をつなぐ（扱っている途中で起きた形のつながり）。道筋を出すとき、最初の失敗が「During handling …」の形で一緒に出る
                last.__context__ = self.first
                # つないだので、くり返しを終える（break：くり返しを途中で抜ける）
                break
            # 1つ奥へ進む
            last = nxt
        # False を返す。中で起きた例外は止めずに、そのまま外へ上がる
        return False
```

### このファイルのくせ・直すべき点

くせ
・catch は例外を受け止めても、自分では何も記録に出さない（logger.catch 自身の1行は細かさ0で、どこにも出ない）。受け止めた失敗を記録に出すのは、onerror か「if caught:」の中の処理の役目。どう出すかは、呼んだ所ごとの節を見る。
・onerror に caught.append を渡す形では、caught に入るのは受け止めた1件だけ（with の中は最初の失敗でそこから先が動かないため）。使う側は caught[0] を取り出す。
・reraise=True で onerror の中から別の例外を上げると、その例外が外へ出る（common/logsetup.py の stop_reasons の止め直しがこの形。tests/test_catch.py の test_reraise_after_onerror）。
・chained は例外を受け止めない。中で起きた例外のつながりの一番奥に、最初の例外をつなぐだけで、例外はそのまま外へ上がる。つながりの途中に最初の例外がもうあれば、何もしない。
・logger.catch の決まりで、受け止めた後に onerror を呼ぶ前に、logger.catch 自身の記録を出す（loguru 0.7.3 の _logger.py の Catcher.__exit__ で確かめた。決めたこと 9-21 の【調べたこと】）。

