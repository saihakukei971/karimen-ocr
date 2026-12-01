# 関数ごとの説明：共通の部品（karimen/common/）

コードの中に書いていた説明文（docstring：ファイル・関数・クラスの頭に書く、そのものの説明の文）の全文と、処理の行に付けていた解説のコメントを、コードから移した物である。コードを読みやすく保つため、コードの中には次の3つだけを残している。

- ファイルの頭：何のファイルかの1行（前からあった設計のメモは、そのまま残す）
- 関数・クラス：何をするかの1行の説明文（前からあった説明文の行は、そのまま残す）
- 直した日付と理由のコメント（例「# 2026-10-10：…」）と、検査の道具への印（noqa・pyright: ignore・fmt: skip）

確かさの見出し（［ ］）の読み方は、README の「確かさの見出しの読み方」を見る。

## ［コード・試験・記録で確かめた］この資料の読み方

| 項目 | 中身 |
|---|---|
| 移した時点 | 版 4dcd443 のコード（移す前）。行の番号は、その版のファイルの行である（`git show 4dcd443:ファイル` で同じ行を見られる） |
| 説明文 | 「### 名前」の下に、コードに書いてあった説明文の全文を、1字も変えずに載せる。コードに残した1行目も含む。名前の「クラス.関数」はクラスの中の関数、「（ファイルの説明）」はファイルの頭の説明文 |
| 処理の行の解説 | 「### 処理の行に付けていた解説」の下に、コメントが付いていた行の番号・その行を含む関数（ファイルの直下のときは「ファイルの直下」）・そのコードの行（コードの上に書いたコメントは、すぐ下のコードの行）と、コメントの全文を載せる |
| 前の名前 | 2026-10-10 に名前と置き場を変えた物（`docs/決めたこと.md` 9-4）は、今の名前で書く。文の中の名前も、コードに書いてあったとき（変えた後）のまま |
| 見出しの確かさ | 移した文が、そのファイルのその場所に書いてあったことを、版 4dcd443 と照らして確かめた。文の中身は、コードに書いてあったときのまま（ここで書き直していない） |

## ［コード・試験・記録で確かめた］ファイルごとの数

| ファイル | 移した説明文 | 移した解説のコメント |
|---|---:|---:|
| karimen/common/__init__.py | 0 | 0 |
| karimen/common/config.py | 3 | 12 |
| karimen/common/fileio.py | 1 | 0 |
| karimen/common/image_io.py | 0 | 0 |
| karimen/common/job.py | 0 | 0 |
| karimen/common/logsetup.py | 5 | 3 |
| karimen/common/text.py | 0 | 0 |
| 合計 | 9 | 15 |

## ［コード・試験・記録で確かめた］karimen/common/config.py

### Settings.load

62行目で始まる定義（def・class）に書いてあった説明文：

```text
設定.json を読み、場所の項目を環境変数に入れて返す。読めない・項目が足りない・値の形が違うときは止める。
        読み取りの部品の調整（TUNING）は、設定.json に書いてあるときだけ環境変数に入れる。ただし、その環境変数がもう入っている
        （試験・調べ物で手で入れた）ときは、手で入れた値を使い、設定.json の値では上書きしない（環境変数は試験の上書き用に残すため。
        見張りから動かす名簿づくりなど、同じ設定.json を読む別の処理には同じ値が渡る）
```

### _tuning

115行目で始まる定義（def・class）に書いてあった説明文：

```text
設定.json の読み取りの部品の調整（TUNING）のうち、書いてある物を確かめ、環境変数の名前 → 入れる文字 にして返す。
    数の項目は1以上の整数、「場所探しの部品」は DET_ENGINES のどれか。違えば、どの項目か・どう直すかを出して止める
    （部品は読み込むときに int() するので、ここで止めないと、読み取りの部品を読み込む所で分かりにくい例外になる）
```

### _active_since

138行目で始まる定義（def・class）に書いてあった説明文：

```text
設定.json の「名簿_現役とみなす出走日」（YYYY/MM/DD）を確かめて返す。書いていなければ既定の ACTIVE_SINCE。
    形が違うときは止める（出走記録の日付と文字で比べるので、形が違うと黙って現役の数が変わるため）
```

### 処理の行に付けていた解説

- 26行目（ファイルの直下）`TESS_TIMEOUT = 10.0`
  Tesseract が1か所を読む待ちの既定の秒（設定.json の「Tesseractの待ち_秒」。環境変数 OCR_TESS_TIMEOUT で各段へ渡す）。既定の秒はここが正（ほかの所はここを読む）
- 33行目（ファイルの直下）`'読み取りのスレッド数': 'OCR_THREADS',`
  ページ全体を読む部品のスレッド数（ocr/engine.py）
- 34行目（ファイルの直下）`'場所探しの大きさ': 'OCR_DET',`
  文字の場所探しに渡す画像の長い辺（ocr/page_engine.py）
- 35行目（ファイルの直下）`'文字読みの最低幅': 'OCR_RECW',`
  ページ全体の文字読みの最低幅（ocr/page_engine.py）
- 36行目（ファイルの直下）`'照合の読み直しの文字読みの最低幅': 'OCR_RECW_X',`
  照合の読み直しの文字読みの最低幅（ocr/reread/rec.py）
- 37行目（ファイルの直下）`'場所探しの部品': 'OCR_DET_ENGINE',`
  場所探しの部品（openvino・onnxruntime。ocr/page_engine.py・ocr/reread/rec.py）
- 39行目（ファイルの直下）`DET_ENGINES = ('openvino', 'onnxruntime')`
  「場所探しの部品」に書ける値（打ち間違いで黙って遅い部品に替わらないように、この2つ以外は止める）
- 56行目（Settings）`tess_timeout: float = TESS_TIMEOUT`
  Tesseract が1か所を読む待ちの秒（「Tesseractの待ち_秒」。無ければ既定の10秒）
- 57行目（Settings）`active_since: str = ACTIVE_SINCE`
  手元の控えから名簿を作るとき現役とみなす出走日（「名簿_現役とみなす出走日」）。名簿づくり・あっせん表の道具が使う。どちらも load で作るので環境変数には入れない（from_env では既定の値）
- 83行目（Settings.load）`os.environ.setdefault(e, v)`
  手で入れた環境変数があればそちらを使う（上の docstring）
- 86行目（Settings.load）`os.environ['OCR_TESS_TIMEOUT'] = str(tess_timeout)`
  別の処理として動く照合の段（一括の入口）にも同じ秒を渡す
- 145行目（_active_since）`datetime.datetime.strptime(v, '%Y/%m/%d')`
  ありえない日付（2024/13/01 など）も止める

## ［コード・試験・記録で確かめた］karimen/common/fileio.py

### （ファイルの説明）

1行目から書いてあった、ファイルの説明文：

```text
書きかけのファイルを置かないための書き方を1か所にまとめる（2026-10-10。前は8か所で同じ手順を別々に書いていた）。
・置きたい場所の横の一時ファイルに書き、書き終わってから名前を付け替える（os.replace。付け替えは一瞬で終わるので、読む側が書きかけを読むことがない）
・書いている途中で例外が起きたときは付け替えない（前の中身のまま残る。例外はそのまま呼んだ側へ伝わる）
```

## ［コード・試験・記録で確かめた］karimen/common/logsetup.py

### （ファイルの説明）

1行目から書いてあった、ファイルの説明文：

```text
見張り以外の入口（一括の入口・python -m で動かす各段・名簿づくり・道具）の表示を、loguru で出す用意（2026-10-10）。
・表示は loguru の logger（from loguru import logger）で出す。print は使わない
・出し方（細かさ・形式）は settings/logging.json の「道具の画面」で決める。既定の形式は
  「時刻（ミリ秒まで） | 細かさ | 部品の名前:関数:行 | 本文」で、どこで出したかまで1行で分かる
・標準の logging（RapidOCR など部品のロガー）も loguru へ流し、同じ形式で出す（部品が自分で持っていた出し先は外す）
・見張りの中の記録は watch/base/log.py の Recorder が出す（形式は「日時 | 区分 | 工程 | 対象 | 内容」。こちらとは別）。
  見張りの中でも、部品の表示と標準の logging は、ここの InterceptHandler と「道具の画面」の形で画面に出る（Recorder.setup が用意する）
```

### route_std_logging

35行目で始まる定義（def・class）に書いてあった説明文：

```text
標準の logging の行き先を handler だけにする（root と、上に伝えない部品のロガーの両方）。
    root の細かさは WARNING のまま（出し先の無かった前も、Python は WARNING 以上だけを画面に出していた。AIの通信の部品 httpx が
    1回ごとに出す INFO で画面が流れないように）。RapidOCR は自分のロガーの細かさ（INFO）で出す
```

### stop_reasons

53行目で始まる定義（def・class）に書いてあった説明文：

```text
中で SystemExit に文を渡して止まったとき（設定.json が無い・項目が無い・フォルダに書けない等）、その文を loguru で出して
    終了コード1で止める（Python の既定の表示は時刻もどこで出したかも付かないため）。終了コードの数だけで止まったときは、そのまま止める
```

### log_uncaught

65行目で始まる定義（def・class）に書いてあった説明文：

```text
入口で受け止めなかった例外を、どこで起きたか（呼び出しの道筋）まで loguru で出す（Python の既定の表示の代わり。
    開発の基準の「握りつぶさず loguru に任せる」。見張りは watch/startup.py が自分の受け止めに替え、記録にも残す）
```

### setup_tool

74行目で始まる定義（def・class）に書いてあった説明文：

```text
画面に出す出し先を、settings/logging.json の「道具の画面」のとおりに用意する（入口の最初に1回呼ぶ）。
    出し先は標準出力。受け止めなかった例外も、ここの形で（呼び出しの道筋つきで）出す
```

### 処理の行に付けていた解説

- 19行目（ファイルの直下）`SETTINGS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'settings', 'logging.json')`
  karimen/settings（common から1つ上）
- 20行目（ファイルの直下）`LIB_LOGGERS = ('RapidOCR',)`
  自分で出し先を持ち、上（root）に伝えない部品のロガー（propagate=False）。出し先を付け替える
- 30行目（InterceptHandler.emit）`except ValueError:`
  loguru に無い細かさの名前は、数の細かさのまま渡す

## ［コード・試験・記録で確かめた］2026-10-10 コード解説を書いて見つかった直す点で足した・変えた所

上の節は、版 4dcd443 のコードから移した説明文の記録なので、そのまま残す。ここには、そのあと直した関数の詳しい説明を書く（行の番号は直した後の今のファイルの行）。コードには1行の説明文と「# 2026-10-10：…」のコメントだけを置いている。

### karimen/common/__init__.py（ファイルの説明）

- 変えた所：説明の文の一覧に fileio.py（書きかけを置かない書き方 write_then_replace）と logsetup.py（見張り以外の入口の表示の用意 setup_tool・止まる理由の出し方 stop・stop_reasons）の2行を足した。前は config.py・job.py・text.py・image_io.py の4つだけで、2026-10-10 に足した2つが載っていなかった。
- 動き：説明の文だけの直しなので、動きは変わらない。

### _tess_timeout（karimen/common/config.py 148行目。足した）

- 入力：c（設定.json の中身の辞書）・path（設定.json の場所。止まる文に入れる）。
- 出力：Tesseract が1か所を読むのを待つ秒（float）。「Tesseractの待ち_秒」を書いていなければ既定の TESS_TIMEOUT（10.0）。
- 止まるとき：値が整数・小数でない（文字の "10"・"十秒"・true・false・null・一覧なども数でない扱い）、無限大・数でない値（NaN）、0以下。理由（項目の名前と書いた値）と直し方（0より大きい数で書く・README の「設定.json の全項目」）の1行を SystemExit に渡して止める。入口の with stop_reasons(): がその文を loguru の CRITICAL で出し、終了コード1にする。
- 呼ぶ所：Settings.load。_tuning・_active_since と同じく、環境変数を入れる前に確かめる（形が違えば、どの環境変数も入れずに止まる）。
- 前の動き：Settings.load の中で float(c.get('Tesseractの待ち_秒', TESS_TIMEOUT)) と直すだけで、数に直せない値は ValueError の例外の流れで止まり（stop_reasons は SystemExit しか受け止めない）、0 や負の数はそのまま通った。文字の "10" は float() で 10.0 になって通っていたが、今は止まる（設定.json の項目の説明では数で書く物で、今の現場の設定.json には書いていない）。
- 変わらない所：書いていないとき・正の数のときの秒と、環境変数 OCR_TESS_TIMEOUT に入る文字は前と同じ。
- 試験：tests/test_settings.py の test_tess_timeout_bad_value_stops（'十秒'・'10'・0・-1・true・null・[10]）と test_tess_timeout_good_value（書かない・2.5・30）。

### setup_tool（karimen/common/logsetup.py 73行目。変えた）

- 入力：path（表示の設定のファイル。既定は settings/logging.json）。
- 変える物：loguru の出し先を全部外して画面（標準出力）だけにする・標準の logging の行き先を loguru へ付け替える・sys.excepthook を log_uncaught にする（前と同じ）。
- 足した確かめ：ファイルが読めない（OSError）・JSON の誤り（ValueError）・「道具の画面」や「細かさ」「形式」が無い（KeyError）・「細かさ」「形式」が文字でない（TypeError）・細かさの名前が loguru に無い（logger.level が ValueError）のどれかなら、_stop_without_setting で理由と直し方の1行を出して終了コード1で止まる。
- 止まる理由の出し方の決め：表示の設定そのものが使えないので、loguru の既定の形（時刻 | 細かさ | 場所 - 本文）で画面のエラー出力（標準エラー出力）へ CRITICAL の1行を出す。Python の標準の表示（例外の流れ）には頼らない。ふだんの道具の画面（標準出力・「道具の画面」の形）とは、出す口と形が違う。
- 前の動き：「道具の画面」が無い・ファイルが無いと KeyError・FileNotFoundError の例外の流れで止まった（setup_tool は入口の一番初めなので、log_uncaught もまだ付いておらず、Python の既定の形で出た）。見張り（watcher.py）も、記録の設定の確かめ（watch/base/log.py の _check）より前に setup_tool を呼ぶので同じだった。
- 前と違う所：「細かさ」に数（例 20）を書いても前は動いたが、今は文字だけを受け付ける（見張りの _check と同じ決まり。今の logging.json は "INFO"）。
- 試験：tests/test_logging_all.py の test_setup_tool_stops_with_reason（節が無い・細かさが無い・形式が無い・細かさの名前違い・形式が数・ファイルが無い。別の処理として動かし、終了コード1・標準出力が空・標準エラー出力に CRITICAL の1行・例外の流れが無いことを見る）。

### _stop_without_setting（karimen/common/logsetup.py 56行目。足した）

- 入力：msg（止まる理由と直し方の文）。
- 出力：無し（戻らない。SystemExit(1) で止まる）。
- 変える物：loguru の出し先を全部外し、画面のエラー出力（標準エラー出力・既定の形・色なし・細かさ INFO 以上）だけを付けて、msg を CRITICAL で出す。
- 呼ぶ所：setup_tool（表示の設定が使えないときだけ）。

## ［コード・試験・記録で確かめた］2026-10-17 AIの送り先が残高切れ（402）で断ったときの直しで足した・変えた所

### PdfJob.race_logged（karimen/common/job.py 31行目。足した）

- 型：(元ファイル, ページ) → レース番号の確認で記録に出した文 の辞書。__init__ で空から始まる（PDF 1本の間だけ覚える。見張りは PDF ごとに PdfJob を作り直すので、新しい PDF では空に戻る）。
- 書く所・見る所：judge/ai/rows.py の _apply_race_numbers。前に出した文と同じなら記録に出さず、違えば文を置き替えて出す。
- 足したわけ：AIの確かめは見張りが1ページ読むごとに呼び、照合は全ページをやり直すので、前はレース番号の確認の行が前のページの分まで毎回出ていた。中身が変わったとき（待ち時間切れの後に答えが来て決まった・並びで機械の読みが変わった）だけ出し直すことで、記録と結果の CSV が食い違わないようにする。
- クラスの説明の文（16〜23行目）にも、race_logged の1行を足した。
- 試験：karimen/tests/test_ai_quota.py の test_race_line_once_per_page_with_reason・test_race_line_again_when_late_answer_decides。

### PdfJob.ai_probed（karimen/common/job.py 32行目。足した）

- 型：真偽。__init__ で False から始まる（見張りは PDF ごとに PdfJob を作り直すので、紙ごとに False に戻る）。
- 中身：AIを残高切れで止めている間に、この紙で試しの1回を許したか。
- 書く所・見る所：judge/ai/check.py の AiChecker.run。残高切れで止めていて False なら True にして usage.allow_probe() を呼ぶ。照合は1ページ読むごとに run を呼ぶので、同じ紙の次のページでは試しを許さない（紙ごとに1回だけ）。
- クラスの説明の文にも1行を足した。
- 試験：karimen/tests/test_ai_quota.py の test_402_stops_then_tries_once_per_paper・test_balance_added_resumes_without_restart。

### PdfJob.ai_stop_noted（karimen/common/job.py 33行目。足した）

- 型：真偽。__init__ で False から始まる（紙ごとに False に戻る）。
- 中身：この紙で「AIの残高切れのため、この紙ではAIに送っていない」の行か、上限に入った記録の文を出したか。
- 書く所・見る所：judge/ai/rows.py の _limit_notes。True なら、この紙では「送っていない」の行を出さない（紙ごとに1行。上限に入った文を出した紙でも出さない）。
- クラスの説明の文にも1行を足した。
- 試験：karimen/tests/test_ai_quota.py の test_402_stops_then_tries_once_per_paper。

## ［コード・試験・記録で確かめた］2026-10-22 整理番号をあっせんの表（DB の書き出し）と照らす直しで足した・変えた所

### mediation_path・Settings.mediation_file・MEDIATION_FILE_NAME（karimen/common/config.py。足した）

- mediation_path：あっせんの書き出しの場所。設定.json の「あっせん_置き場のファイル」があればそれ、無ければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv（MEDIATION_FILE_NAME）。名簿の「名簿_置き場のファイル」と同じ既定の置き方で、取り込みが始まった日から設定を触らずに照らし始める。
- Settings.mediation_file：上の場所。設定.json から作るときは環境変数 OCR_MEDIATION にも入れ、別の処理として動かす照合の段（from_env）にも渡す。

## ［コードと試験で確かめた］2026-10-26 R番号の確かめ待ちのページを、紙の発走時刻で予定表と照らす段を足した所（版 f97aa94）

- `SCHEDULE_FILE_NAME`：予定表の書き出したファイルの既定の名前（予定表_DB書き出し.csv）。
- `Settings.schedule_file`：予定表の場所。設定.json の「予定表_置き場のファイル」。書かなければ名簿ファイルと同じフォルダの既定の名前。無いうちは照らさない（今と同じ）。
- `Settings.load`：環境変数 `OCR_SCHEDULE` に予定表の場所を入れる（別の処理として動かす照合の段にも渡すため）。`Settings.from_env` は `OCR_SCHEDULE` から読む。
- `schedule_path(given, roster_file)`：given が空でなければそれ、空なら名簿ファイルのフォルダに既定の名前をつないだ場所を返す。副作用なし（あっせんの mediation_path と同じ形）。

## ［コード・試験・記録で確かめた］2026-10-28 古い字の表を設定のファイルへ移した所（決めたこと.md 9-35）

### OLD_KANJI・read_old_kanji・OLD2NEW（karimen/common/text.py。足した・変えた）

- `OLD_KANJI`：古い字の表のファイルの場所（karimen/settings/old_kanji.json）。
- `read_old_kanji(path)`：ファイルの「古い字と今の字」（古い字 → 今の字の辞書）を読み、str.translate に渡す表を返す。ファイルが無い・表が空・1字→1字でない組があるときは、止まる理由と対処の文を渡して止まる（SystemExit。入口の stop_reasons が記録に出し、終了コード1）。
- `OLD2NEW`：前はこのファイルに直書きした52字の表だった。今は読み込んだときに1回だけ read_old_kanji で作る。中身は前の52字に 蔣・樂・栁 を足した55字。照合・AI の確かめ・あっせん表の名前の比べ（normalize_name）が使うのは前と同じ1つの表。
- 字を足すとき：settings/old_kanji.json の「古い字と今の字」に1組足し、「足した記録」に日付と訳を書く。コードは触らない。足すのは同じ字の古い形・異体字だけ（形の似た別の字は足さない）。見張りの記録に「AIの名前 … が名簿の … と1字だけ違う」と出た字が候補。足した字で名簿の別の現役どうしが同じ名前になると、名簿を読むたびに注意が出る（data/roster.py の merged_names）。
