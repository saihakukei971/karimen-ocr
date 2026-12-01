# 関数ごとの説明：照合の後半（PDF全体）と AI の確かめ（karimen/judge/・judge/ai/）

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
| karimen/judge/__init__.py | 0 | 0 |
| karimen/judge/ai/__init__.py | 1 | 0 |
| karimen/judge/ai/check.py | 1 | 5 |
| karimen/judge/ai/parts.py | 1 | 0 |
| karimen/judge/ai/prompt.py | 0 | 0 |
| karimen/judge/ai/rows.py | 0 | 3 |
| karimen/judge/ai/settings.py | 2 | 11 |
| karimen/judge/ai/usage.py | 1 | 7 |
| karimen/judge/entry_no.py | 0 | 0 |
| karimen/judge/file_race.py | 5 | 3 |
| karimen/judge/result.py | 1 | 4 |
| karimen/judge/verdict.py | 0 | 4 |
| 合計 | 12 | 37 |

## ［コード・試験・記録で確かめた］karimen/judge/ai/__init__.py

### （ファイルの説明）

1行目から書いてあった、ファイルの説明文：

```text
AIの確かめの部品（2026-10-10 judge フォルダから役割ごとに分けた。中身は変えていない）。
・check.py：AIの確かめの入口（AiChecker。settings.py・rows.py の名前も check.py から読める）
・settings.py：設定と料金の既定・記録の1行（AiSettings・AiNote）
・rows.py：結果の CSV と控えの小道具
・usage.py：AIの使用量と1日の上限（AiUsage）
・parts.py：共有の状態を持たない小道具
・prompt.py：AIへの指示文と答えの形
```

## ［コード・試験・記録で確かめた］karimen/judge/ai/check.py

### AiChecker._send

205行目で始まる定義（def・class）に書いてあった説明文：

```text
問い合わせ（指紋 → 画像）をまとめて同時に送り、最長「待ち時間_秒」だけ待つ。答えは控えに入れ、答えの無かった物はこのPDFの間だけ覚える。
        (答えのあった数, 返事が来た数, 待ちの秒で返事が無かった数) を返す
```

### 処理の行に付けていた解説

- 24行目（ファイルの直下）`from loguru import logger`
  既定の記録の出し先（見張りは ailog を渡す）
- 69行目（ファイルの直下）`__all__ = [`
  この部品から読める名前（分けた2つの部品の名前も、前と同じく judge.ai.check から読めるように並べる）
- 112行目（AiChecker.__init__）`self.fail_detail: dict[str, str] = {}`
  送れなかった種類 → 最後に起きたエラーの文（先頭200字。記録の jsonl に残し、原因を切り分けられるようにする）
- 114行目（AiChecker.__init__）`self.token_price = cfg.token_yen()`
  1トークンあたりのドル (入力, 出力)。None：単価が分からない（1回ごとに見込みの額で数える）
- 245行目（AiChecker._ask_rows）`'注意' if nlate or noans or skip or self.fails else '正常',`
  人に回す行がある・送れなかった問い合わせがあるときは「注意」

## ［コード・試験・記録で確かめた］karimen/judge/ai/parts.py

### （ファイルの説明）

1行目から書いてあった、ファイルの説明文：

```text
AIの確かめで使う、共有の状態を持たない小道具（2026-10-09 judge/ai/check.py から移した。2026-10-10 開発の基準との照合で、数に名前を付け、送り方の誤りの見分けを1か所にした）。
・normalize_ai_text：名前の正規化（全角半角・空白・旧字）／_crop：行の画像の切り抜き（PNG）／_kind：送れなかった理由の種類（残高切れ・送り方の誤りの見分けは送り口に聞く。2026-10-19）
・_keep：返ってきた答えを控えに入れる／_eligible：AIに送る行か（理由が整理番号・名前・級班年齢・期（読めない・近い選手と合わない）・別の選手も名簿と合う（2026-10-20。2026-10-24 から2字違いまで）だけの要確認の行）
```

## ［コード・試験・記録で確かめた］karimen/judge/ai/rows.py

### 処理の行に付けていた解説

- 9行目（ファイルの直下）`from common.fileio import write_then_replace`
  一時ファイルに書いてから置き替える（書きかけを置かない）
- 18行目（ファイルの直下）`from judge.ai.settings import RACE_PENDING_REASONS, CACHE_NAME, AiNote`
  記録の1行・R番号の確かめ待ちの理由・控えの名前
- 46行目（_load_cache）`except (OSError, ValueError) as e:`
  開けない・JSON でない・文字の形が違う（UnicodeDecodeError は ValueError の仲間）

## ［コード・試験・記録で確かめた］karimen/judge/ai/settings.py

### AiNote

27行目で始まる定義（def・class）に書いてあった説明文：

```text
AIの確かめの記録の1行。文に、記録の区分（kubun：正常・注意）と記録の種類（ev）を値で持たせる（2026-10-10 開発の基準との照合で足した。
    前は見張りが文の中の言葉（人に回す・上限など）で区分を決めていたので、文を直すと区分が変わり、いつも付ける部分に使える言葉も縛られていた）。
    文（str の仲間）なので、文だけを受け取る記録の出し先（logger.info・試験の道具など）にもそのまま渡せる
```

### AiSettings.token_yen

90行目で始まる定義（def・class）に書いてあった説明文：

```text
1トークンあたりの円の元になる単価 (入力, 出力)（ドル／トークン）。設定に書いた単価を使い、書いていなければ
        既定のモデルのときだけ既定の単価を使う。単価が分からない（既定の単価を持たないモデルで、設定に2つとも書いていない）ときは None
```

### 処理の行に付けていた解説

- 14行目（ファイルの直下）`DEFAULT_MODEL = 'gemini-3.8-flash'`
  既定のモデル（「AIのモデル」）
- 15行目（ファイルの直下）`DEFAULT_PRICE_IN_USD = 0.75`
  既定のモデルの入力の単価（100万トークンあたりのドル。有料枠・2026年末まで）
- 16行目（ファイルの直下）`DEFAULT_PRICE_OUT_USD = 3.75`
  既定のモデルの出力の単価（100万トークンあたりのドル。考えた分も出力に数える）
- 17行目（ファイルの直下）`DEFAULT_YEN_PER_USD = 160.0`
  1ドルの円（多めに見積もる）
- 18行目（ファイルの直下）`PRICE_UNIT_TOKENS = 1e6`
  単価の何トークンあたりか（100万）
- 24行目（ファイルの直下）`CACHE_NAME = 'ai_cache.json'`
  AIの答えの控えのファイル名（作業フォルダの中。PDF ごとに1つ）
- 77行目（AiSettings）`tries: int = 3`
  1行を送る回数の上限（通信の失敗だけやり直す。「AIの送る回数」）
- 78行目（AiSettings）`retry_wait_sec: float = 2.0`
  やり直すまで待つ秒（「AIのやり直しの間隔_秒」）
- 80行目（AiSettings）`price_in_usd: float | None = None`
  入力の単価（100万トークンあたりのドル。「AIの単価_入力_100万トークン_ドル」。None：書いていない）
- 81行目（AiSettings）`price_out_usd: float | None = None`
  出力の単価（100万トークンあたりのドル。「AIの単価_出力_100万トークン_ドル」。None：書いていない）
- 82行目（AiSettings）`yen_per_usd: float = DEFAULT_YEN_PER_USD`
  1ドルの円（「AIの為替_円」）

## ［コード・試験・記録で確かめた］karimen/judge/ai/usage.py

### AiUsage.problem

43行目で始まる定義（def・class）に書いてあった説明文：

```text
AI使用量.json が読めて、今日の分の回数・額が数になっているかを確かめる。読めなければ理由の文（種類と中身）を、問題が無ければ None を返す。
        ファイルが無いのは問題にしない（初めて使う日。送ったときに作る）
```

### 処理の行に付けていた解説

- 12行目（ファイルの直下）`from common.fileio import write_then_replace`
  一時ファイルに書いてから置き替える（書きかけを置かない）
- 18行目（ファイルの直下）`USAGE_KEYS = ('回数', '円', '送った行', '確定にした行')`
  1日の分の項目（problem() で、どれも数であることを確かめる）
- 41行目（AiUsage.today）`return d, d.setdefault(time.strftime('%Y-%m-%d'), dict(回数=0, 円=0.0, 送った行=0, 確定にした行=0))`
  項目は USAGE_KEYS と同じ
- 48行目（AiUsage.problem）`except (OSError, ValueError) as e:`
  開けない・JSON でない・文字の形が違う（UnicodeDecodeError は ValueError の仲間）
- 50行目（AiUsage.problem）`except AttributeError:`
  中身が辞書でない（setdefault が無い）
- 54行目（AiUsage.problem）`bad = [k for k in USAGE_KEYS if not isinstance(u.get(k), (int, float))]`
  無い項目も数えられないので問題にする（足すときに例外になる）
- 65行目（AiUsage.add）`with write_then_replace(self.path) as tmp, open(tmp, 'w', encoding='utf-8') as f:`
  閉じてから置き替える（前はファイルを閉じずに置き替えていた）

## ［コード・試験・記録で確かめた］karimen/judge/file_race.py

### _stop_out_of_order

97行目で始まる定義（def・class）に書いてあった説明文：

```text
R番号の並び：同じファイル・同じ場・同じ送り元の中では、Rは下のページほど増える（FAXは若い番号から順に送る。仮メンのあと正メンが続くと1Rに戻る）。
    前と後のページのRが読めていて「前＜後」（同じ並びの途中）なのに、このページのRが前と後の間に入らなければ読み違い
    （2026-10-05 奈良：6R・?・8Rの真ん中の「7R」を縮小読みで1と読み、7人を1Rで確定した）。Rを空けて下の「前後のページから」に回す。
    間隔がぴったり合えば埋まり、合わなければ人へ。片側にしかページが無いとき・前＞後（途中で1Rに戻る）ときは決めない（正しい紙を止めないため）。
    止めたページは known から外す。止めた (前, このページ, 後) の一覧を返す
```

### _time_interval

114行目で始まる定義（def・class）に書いてあった説明文：

```text
発走時刻の並び（2026-10-06）：同じ送りの中では、Rが大きいほど発走が遅く、1レースの間隔はほぼ一定（防府20分・松山22〜28分・奈良28分）。
    間隔は、時刻とRの読めたページの組の中央値で決める（読み違いのページが1つあっても中央値は動きにくい）。
    時刻とRの読めたページが3つ以上で、同じ時刻が2回ない（仮メンと正メンが1つのPDFでない）ときだけ。間隔が範囲の外・求まらないときは None
```

### _stop_time_mismatch

128行目で始まる定義（def・class）に書いてあった説明文：

```text
時刻とRの読めたほかのページの過半数と、発走時刻の並びが合わないページは読み違いとして止める（前後のページの並びでは止められない先頭・最後のページも止まる）。
    止めたページは known から外す。止めたページの集まりを返す
```

### _confirm_pending

147行目で始まる定義（def・class）に書いてあった説明文：

```text
確かめ待ちのページ（「1か2」・手がかり1つ）：AIに聞かなくても、別に読めたページとRが1つずつ続いていれば並びで確かめられる
    （例：1R・2R・3Rの順で、3Rは確かめ待ちでない）。11R・12Rの頭の1を落とすと1・2と続くので、1と2だけの確かめ待ちどうしでは決めない。
    下のページほど増える向きだけ（逆順にスキャンしたPDF＝2R・1Rの順の実例があるので、その向きはAIに回す）。badp：並び・発走時刻で止めたページ
```

### _fill_from_start_time

235行目で始まる定義（def・class）に書いてあった説明文：

```text
発走時刻から埋める（2026-10-06）：R番号が空のページでも、発走時刻が読めて、同じ送りの時刻とRの読めたページ（2つ以上）から
    「間隔×レース数」でぴったり1つの番号に決まり、どのページとも合うときだけ埋める（大垣p08：1R 20:40・3R 21:20・4R 21:40・6R 22:20 → 23:00は8R）
```

### 処理の行に付けていた解説

- 7行目（ファイルの直下）`from common.text import RACE_MAX`
  レース番号の上限（12。照合の前半と同じ値）
- 18行目（ファイルの直下）`PEND = ('R番号の確認待ち(1か2)', 'R番号の確認待ち(手がかり1つ)')`
  確かめ待ちのページの理由（「1か2」・手がかり1つ）。並び・発走時刻で確かめられたら外す
- 26行目（run）`for f, plc, sfx in {(r['元ファイル'], r['場'], r.get('送り元FAX', '')) for r in rows if r['場']}:`
  R番号の並び・発走時刻の並び・確かめ待ちのページ（同じファイル・同じ場・同じ送り元ごと）

## ［コード・試験・記録で確かめた］karimen/judge/result.py

### Judge.run

105行目で始まる定義（def・class）に書いてあった説明文：

```text
1回分の照合（見張りから、引数の形を組み立てずに呼ぶ口。2026-10-10 開発の基準との照合で main から分けた。中身は前の main のまま）。
        dirs：ページの読み（JSON）のフォルダ／out：結果の CSV の場所／status：「状態」列に入れる文（空なら「完了」）／
        quiet：途中の表示を画面に出さない／job：PDF1本の入れ物／assen：あっせん表の CSV（空なら使わない）。行のリストを返す
```

### 処理の行に付けていた解説

- 13行目（ファイルの直下）`from loguru import logger`
  表示と記録は loguru で出す（print は使わない）
- 14行目（ファイルの直下）`from common.logsetup import setup_tool, stop_reasons`
  画面の出し先の用意（settings/logging.json の「道具の画面」）と、止まる理由を loguru で出す仕掛け
- 153行目（ファイルの直下）`setup_tool()`
  画面の出し先を用意する（settings/logging.json の「道具の画面」のとおり）
- 157行目（ファイルの直下）`with stop_reasons():`
  場所の設定が無いときは、理由を loguru で出して止める

## ［コード・試験・記録で確かめた］karimen/judge/verdict.py

### 処理の行に付けていた解説

- 7行目（ファイルの直下）`from match.page_context import ROSTER_COUNT_UNKNOWN`
  名簿の番号の数が分からない印（照合の前半と同じ値）
- 16行目（ファイルの直下）`KI_REG_STEP = 25`
  期の検算：登録番号が KI_REG_STEP 離れるごとに、期は1つまでしか離れない（＋KI_MARGIN 期の余裕を見る）
- 19行目（ファイルの直下）`SEIRI_MAX = 200`
  整理番号として認める最大の番号（これより大きい番号は範囲外として人に回す）
- 20行目（ファイルの直下）`RIDERS_MIN = 5`
  1レースの選手数として認める範囲（抜けた人数の警告で、PDFのほかのページの人数を数えるときに、この範囲のページだけを使う）

## ［コード・試験・記録で確かめた］2026-10-16 見出しのRの字が読めないページの直しで足した・変えた所

きっかけは `関数ごとの説明_match.md` の同じ日付の節と同じ（別府5R・6R）。

### PEND（karimen/judge/file_race.py 19行目。変えた）

- RACE_WAIT_RNONE（`R番号の確認待ち(Rなし)`）を足した。今の「1か2」「手がかり1つ」と同じく、前後のページの並び・発走時刻の並びで確かめられたら外す。

### _confirm_pending（karimen/judge/file_race.py。変えた）

- 確かめられた行の理由に RACE_WAIT_RNONE があったときは、R番号の決め方の頭に「Rの字が読めず、」を付ける（例「Rの字が読めず、前後のページと並びが合う」）。確かめ方は今までと同じ。

### RACE_PENDING_REASONS（karimen/judge/ai/settings.py。変えた）

- RACE_WAIT_RNONE を足した。並び・時刻で決まらなかった Rなしのページは、AI にもレース番号を読ませ、機械の読みと一致したときだけ使う。

### _race_pending（karimen/judge/ai/rows.py。変えた）

- 理由が RACE_WAIT_RNONE の行は、結果の CSV の状態が「完了」（PDF の最後のページを読んだ後）になるまで AI に聞かない。後ろのページの並びで決まることが多く、1ページ読むごとに聞くと、きれいな紙の1枚1〜5秒の要件を超えるため（試しの実測で、毎回聞くと別府の1ページ目が5.2秒→8.2秒）。

### _apply_race_numbers（karimen/judge/ai/rows.py。変えた）

- RACE_WAIT_RNONE の行を AI で決めたときは、R番号の決め方の頭に「Rの字が読めず、」を付ける（例「Rの字が読めず、レース番号を機械とAIが一致」）。一致しなければ今までと同じく R を空けて人に回す。

## ［コード・試験・記録で確かめた］2026-10-17 先頭の行の抜けの疑い・記録の文の直しで変えた所

### Judge.run（karimen/judge/result.py。変えた）

- 行の場所の控え（結果の CSV の名前＋.rows.json）の1行に、head（先頭の行の抜けの疑いの中身）・headoff（疑いを外した訳）・page（ページ）・car（車番）を足した。記録の文（watch/check_text.py）が (ページ, 車番) で引いて使う。結果の CSV の列と中身は変えていない。AI の確かめ（judge/ai/rows.py）は「行」で引くので、足した欄は使わない。

## ［コード・試験・記録で確かめた］2026-10-17 先頭の行の抜けの疑いを外した行の名前の読み直し

### run（karimen/judge/verdict.py。変えた）

- 名前の帯の読み直し（Rereader.band）は、照合の4段目で先頭の行の抜けの疑いを外した行（_headoff のある行）では行わない。前の版は、その行の理由に「先頭の行の抜けの疑い」があるので読み直しを飛ばしていた。外すと名前が名簿と合わない行で読み直しが新しく動き、青森 10/17 18:00 の1本で4回・約7秒延びた（ノートの測り）。
- 飛ばした行は理由（「名前が名簿と合わない」など）が残るので、要確認のまま人に回る。確定になるのは、ほかの確定行と同じく理由が残らない行だけ。
- 試験：tests/test_head_row.py の test_headoff_row_is_not_reread（外した行で名前が合わないとき、読み直し0回・確定にならない。外していない行は今までどおり1回読み直す）。
## ［コード・試験・記録で確かめた］2026-10-17 AIの送り先が残高切れ（402）で断ったときの直しで足した・変えた所

きっかけ：AIの送り先（Gemini）が「402 RESOURCE_EXHAUSTED … prepayment credits are depleted」（前払いの残高切れ）で断るようになった後も、PDF ごと・ページごとに送っては断られて待ち、記録_日付.txt には断られた理由が出ず（種類は「不明（ClientError）」）、上限の文はページごとに出ていた。レース番号の確認の行も、照合をやり直すたびに前のページの分まで毎回出て、答えが無いわけは「AIなし」だけだった。同じ日のうちに、止めている間も紙（PDF）ごとに1回だけ試しに送り、通れば（残高が戻っていれば）見張りを起動し直さずに送りを再開する直しを足した。行の番号は版 e37aae6 のファイルの行。試験は karimen/tests/test_ai_quota.py（本物のAIには送らず、送り口を身代わりに差し替える）。

### CAP_REASON（karimen/judge/ai/usage.py 24行目。足した）

- 値：`設定の上限に達した`。設定.json の「AIの1日の上限_円」「AIの1日の上限_回数」に達したときの、上限に入った理由の文。
- 使う所：AiUsage.limit_note（理由と戻し方を分ける）・AiChecker._ask_race_numbers（レース番号の記録の言葉「AIに送らなかった（1日の上限：…）」）。

### QUOTA_REASON（karimen/judge/ai/usage.py 25行目。足した。前は check.py に置いていた）

- 値：`AIの前払いの残高が切れた`。送り先が 402 で断ったときに AiUsage.stop へ渡す理由の文。上限に入った記録の文と、レース番号の記録の言葉に入る。
- 置き場：最初は check.py に置いた。今は usage.py（allow_probe）と rows.py（_limit_notes）も、止めている理由が残高切れかを見るのに使うので、usage.py に置き、check.py・rows.py は usage.py から読み込む。

### AiUsage.stopped・AiUsage.noted_day・AiUsage.probe_left（karimen/judge/ai/usage.py 47〜49行目。足した）

- stopped：送り先が断ってその日の AI を止めた (日付, 理由)。止めていなければ None。
- noted_day：上限に入った記録の文を出した日。同じ日の2回目からは文を出さない。
- probe_left：止めている間に、試しに送ってよい残りの回数（0か1）。allow_probe で1にし、take で使う。
- どれも __init__ で None（probe_left は0）から始まるので、見張りを起動し直す（AiChecker と AiUsage を作り直す）と空に戻る。AI使用量.json には書かない。

### AiUsage.stop（karimen/judge/ai/usage.py 80行目。足した）

- 入力：reason（上限に入った理由の文。check.py は QUOTA_REASON「AIの前払いの残高が切れた」を渡す）。
- 出力：無し。
- 変える物：stopped に (今日の日付, reason) を入れる（鍵をかけて）。
- 呼ぶ所：AiChecker.ask（送り先が 402 で断ったとき）。

### AiUsage.allow_probe（karimen/judge/ai/usage.py 85行目。足した）

- 出力：無し。
- 変える物：今日止めている理由が QUOTA_REASON（残高切れ）なら、probe_left を1にする（鍵をかけて）。設定の上限で止まっているとき・止めていないときは何もしない。
- 呼ぶ所：AiChecker.run の初め（残高切れで止めていて、その紙の job.ai_probed がまだ False のときだけ。紙ごとに1回）。

### AiUsage.probing（karimen/judge/ai/usage.py 91行目。足した）

- 出力：今日止めていて、probe_left が1以上なら True。
- 副作用：無し。
- 呼ぶ所：AiChecker._send（まず1つだけ送るかを決める）。

### AiUsage.resume（karimen/judge/ai/usage.py 95行目。足した）

- 出力：無し。
- 変える物：stopped を None、probe_left を0、noted_day を None にする（鍵をかけて）。noted_day を消すのは、同じ日にまた止めたときに、上限に入った記録の文をもう一度出すため。
- 呼ぶ所：AiChecker.ask（止めている間に送った試しの1回に、答えが返ったとき）。
- 試験：test_balance_added_resumes_without_restart。

### AiUsage.stopped_today（karimen/judge/ai/usage.py 102行目。足した）

- 出力：今日止めていれば、その理由の文。止めていない・止めたのが前の日なら None。
- 副作用：無し。日付が変われば、stopped を消さなくても None を返すので、次の日は試しでなくふつうに送る。
- 呼ぶ所：AiUsage の allow_probe・probing・over・limit_note・take、AiChecker の ask・_send・_ask_race_numbers・run、rows.py の _limit_notes。
- 試験：test_next_day_or_restart_sends_again。

### AiUsage.over（karimen/judge/ai/usage.py 107行目。変えた）

- 足した所：今日止めていれば（stopped_today が None でない）、AI使用量.json を読まずに「試しの1回が残っていなければ True（上限に達した扱い）、残っていれば False（送る）」を返す。
- 変わらない所：止めていなければ、前と同じく今日の額・回数が上限以上かで決める。

### AiUsage.limit_note（karimen/judge/ai/usage.py 114行目。足した）

- 出力：上限に入った記録の文。その日の最初の1回だけ文を返し、2回目からは None（resume の後にまた止めたときは、もう一度返す）。
- 文の中身：上限に入った理由・今日の使用（円。小数2桁）・設定の上限（円）・要確認の行は人に回ること・現場ですること（きれいな紙だけを流すか、部長に上限を上げるか聞く）・戻し方。
- 戻し方：理由が CAP_REASON（設定の上限）なら「上限を上げるときは、設定.json の「AIの1日の上限_円」を書き換えて、見張りを起動し直すとすぐ送り始める」。それ以外（残高切れ）なら「残高を足せば、次の紙から自動で送り始める（見張りの起動し直しは要らない）」（紙ごとの試しの1回が通るため。最初の直しでは「残高を足したら、見張りを起動し直すとすぐ送り始める」だった）。設定の上限のときは、残高を足しても起動し直しても今日の使用が残って送らないため、戻し方は上限の上げ方にしている。
- 変える物：noted_day を今日にする（鍵をかけて）。AI使用量.json は読むだけ。
- 呼ぶ所：rows.py の _limit_notes（over が True のときだけ）。
- 試験：test_note_once_a_day_with_reason_and_action・test_cap_reached_uses_same_note。

### AiUsage.take（karimen/judge/ai/usage.py 134行目。変えた）

- 足した所：鍵をかけた中で、今日止めていれば、試しの1回が残っていない（probe_left が0以下）なら見込みを取らずに False（送らない）を返す。残っていれば probe_left を1減らし、そのあとはふだんと同じ上限の確かめに進む。同時に送っているほかの問い合わせは、次の take で止まる。
- 変わらない所：止めていなければ、前と同じく使った額・送っている途中の見込み・この1回の見込みで決める。

### QUOTA_CODES（karimen/judge/ai/parts.py 33行目。足した）

- 値：`('402',)`。送り先がその日の分を使い切ったことを表す番号（402＝前払いの残高切れ）。
- 429（1分あたりの回数の制限。同じ RESOURCE_EXHAUSTED の文が付く）は、少し待てば戻る一時的な制限なので入れない。

### _quota_exhausted（karimen/judge/ai/parts.py 71行目。足した）

- 入力：e（送ったときの例外）。
- 出力：エラーの文の頭の BAD_REQUEST_HEAD（5）文字の中に 402 があれば True。送り方の誤りの見分け（_bad_request）と同じ見方。
- 副作用：無し。
- 呼ぶ所：_kind（記録に出す種類）・AiChecker.ask（その日の AI を止めるか）。

### _kind（karimen/judge/ai/parts.py 77行目。変えた）

- 足した所：一番先に _quota_exhausted を見て、402 なら「前払いの残高切れ」を返す。前は 402 がどの見分けにも当たらず「不明（ClientError）」だった。
- 変わらない所：ほかの種類（回数の制限・拒否・送り方の誤り・時間切れ・通信の失敗・不明）の見分け方と順は前と同じ。

### AiChecker.resumed（karimen/judge/ai/check.py 123行目。足した）

- 中身：試しの1回が通って止めを解いたか（はじめは False）。ask が True にし、run の最後に _limit_notes へ渡して「送りを再開した」を記録に出した後、False に戻す。

### AiChecker.ask（karimen/judge/ai/check.py 164行目。変えた）

- 足した所1：送ったときの例外が 402（_quota_exhausted）なら、usage.stop(QUOTA_REASON) で今日の AI を止め、やり直さずに None を返す。見る順は、回数と fails を数えた後、送り方の誤り（_bad_request）の前。
- 足した所2：答えが返ったときに今日止めていれば（止めている間の試しの1回が通った）、usage.resume() で止めを解き、resumed を True にする。
- 変わらない所：400・404 は前と同じく送り直さない。429 などそのほかは前と同じくやり直す（どちらも1日の上限には入れない）。
- 試験：test_402_stops_then_tries_once_per_paper・test_balance_added_resumes_without_restart・test_other_errors_do_not_stop_the_day・test_no_wait_after_402。

### AiChecker._send（karimen/judge/ai/check.py 220行目。変えた）

- 出力：前は (答えのあった数, 返事の来た数, 待ち時間切れの数) の3つ。今は、それに「送った数」を足した4つ。
- 足した所：止めていて試しの1回が残っていて（usage.probing）、送る物が2つ以上あるときは、まず最初の1つだけを _send_now で送る。送った後もまだ止めていれば（試しが断られた）、残りは送らずに「送った数1」を返す。止めが解けていれば（試しが通った）、残りを _send_now で送り、2回分を足した数と、送った数（全部）を返す。
- ふだん（止めていない・送る物が1つ）：全部を _send_now でまとめて送り、送った数は全部の数。
- 試験：test_402_stops_then_tries_once_per_paper・test_balance_added_resumes_without_restart。

### AiChecker._send_now（karimen/judge/ai/check.py 232行目。名前を変えた）

- 前の _send の中身を、名前だけ変えて残した（問い合わせを同時に送り、最長「待ち時間_秒」だけ待つ。答えは控えに入れ、答えの無かった物はこの PDF の間だけ覚える）。中身は前と同じ。

### AiChecker._ask_race_numbers（karimen/judge/ai/check.py 245行目。変えた）

- 出力：前は (元ファイル, ページ, R) → 切り抜きの PNG だけ。今は (その辞書, 問い合わせの指紋 → AIの答えが無いときの記録の言葉) の組。
- 答えが無いときの言葉（問い合わせごと）：
  - このPDFで前に答えが無かった物：「AIが答えなかった（このPDFで前に答えが無かった）」
  - 送った物の言葉は rows.py の _race_why が作る（下の _race_why を見る）
  - 上限に入っていて送らなかった物：「AIに送らなかった（1日の上限：理由）」。理由は stopped_today の理由（残高切れ）か、CAP_REASON
- 変わらない所：送る物の選び方（控えに無く、このPDFで前に答えが無かったのでもない物）と、上限に達していれば送らないことは前と同じ。

### AiChecker._ask_rows（karimen/judge/ai/check.py 263行目。変えた）

- 変えた所1：送る行はあるが上限に入っているときは、記録を出さない（pass）。前はページごとに「AIの1日の上限に達しているため送らない（n行は人に回す）」を出していた。上限の記録は run の最後に _limit_notes で出す。
- 変えた所2：記録の「AIにn行を送った」の n は、_send が返す送った数にした。試しの1回が断られて残りを送らなかったときは「（試しの1回が残高切れで断られたので、ほかのn行は送らず人に回す）」を足す。
- 変わらない所：このPDFで前に答えが無かった行の記録は前と同じ。

### AiChecker.run（karimen/judge/ai/check.py 309行目。変えた）

- 足した所1：初めに、今日止めている理由が QUOTA_REASON（残高切れ）で、その紙の job.ai_probed がまだ False なら、job.ai_probed を True にして usage.allow_probe() を呼ぶ（紙ごとに1回だけ試しを許す。同じ紙の次のページでは許さない）。
- 変えた所：_ask_race_numbers から (rpng, why_none) を受け取り、_apply_race_numbers に job と why_none も渡す。
- 足した所2：最後に、rows.py の _limit_notes が返す記録の行を全部出し、resumed を False に戻す。_limit_notes に渡す「送れなかった物があるか」は、送ろうとした選手の行があるか、レース番号の言葉に「AIに送らなかった」で始まる物があるか。
- 変わらない所：返り値（確定にした行の数。0 でもレース番号を書き換えたら1）は前と同じ。

### _race_why（karimen/judge/ai/rows.py 32行目。足した）

- 入力：rneed（送ったレース番号の問い合わせ 指紋 → 画像）・cache（答えの控え）・job・kinds（送れなかった種類を「・」でつないだ文。無ければ「答えが空」）・stopped（今日止めている理由か None）・wait_sec（待ち時間_秒）。
- 出力：控えに答えが入らなかった物ごとの「指紋 → 言葉」。
  - 返事は来たが答えが無かった物（job.ai_noans に入った物）：「AIが答えなかった（送れなかった種類）」（例「前払いの残高切れ」）
  - そうでなく、今日止めている（試しの1回が断られて、残りを送らなかった）物：「AIに送らなかった（1日の上限：理由）」
  - どちらでもない物：「AIが答えなかった（n秒の待ち時間切れ）」。次の照合でもう一度送る
- 副作用：無し。
- 呼ぶ所：AiChecker._ask_race_numbers（送った後）。前は _ask_race_numbers の中で、ai_noans に入った物と待ち時間切れの2つに分けて書いていた。今は、試しが断られて送らなかった物を3つ目に分ける。

### _limit_notes（karimen/judge/ai/rows.py 42行目。足した）

- 入力：usage（AiUsage）・job・unsent（この紙で送れなかった物があるか）・resumed（試しの1回が通って止めを解いたか）。
- 出力：記録に出す AiNote の一覧（0〜2行）。
  - resumed なら「AIの送り先がまた答えるようになった（残高が戻った）ので、止めていたAIへの送りを再開した」（正常）
  - 上限に入っていて（usage.over）、limit_note が文を返したら、その文（注意。その日の最初の1回だけ）
  - 上限の文が無く、この紙ではまだ出しておらず（job.ai_stop_noted が False）、送れなかった物があり、止めている理由が残高切れなら「AIの残高切れのため、この紙ではAIに送っていない（紙ごとに1回だけ試しに送り、断られた）。要確認の行は人に回る。残高を足せば、次の紙から自動で送り始める（見張りの起動し直しは要らない）」（注意。紙ごとに1行）
- 変える物：上限の文か紙ごとの行を出したら job.ai_stop_noted を True にする（上限の文を出した紙では、紙ごとの行は出さない）。上限の文を作るとき usage の noted_day が変わる。
- 呼ぶ所：AiChecker.run の最後。
- 試験：test_402_stops_then_tries_once_per_paper・test_balance_added_resumes_without_restart・test_note_once_a_day_with_reason_and_action。

### _apply_race_numbers（karimen/judge/ai/rows.py 105行目。変えた）

- 入力に足した物：job（PdfJob。記録に出した文を race_logged に覚える）・why_none（問い合わせの指紋 → AIの答えが無いときの言葉）。
- 記録の文のAIの所：AIが数字を読めば「AI＋数字」（前と同じ）。控えに答えが無ければ why_none の言葉（無ければ「AIが答えなかった」）。答えはあるが数字が空なら「AIは数字を読めなかった」。前はどれも「AIなし」だった。
- 決まらないとき：前の「食い違い（レース番号を空けて要確認）」を「決められない（レース番号を空けて要確認）」にした。行の理由に足す「R番号が機械とAIで食い違う(機械/AI)」は前と同じ。
- 記録の出し方：(元ファイル, ページ) ごとに前に出した文を job.race_logged に覚え、同じ文なら出さない。文が変わったとき（待ち時間切れの後に答えが来て決まった・並びで機械の読みが変わった）だけ出し直す。照合は1ページ読むごとに全ページをやり直すので、前は前のページの分も毎回出ていた。
- 変わらない所：行の書き換え（決める・空ける）と、書き換えたかの返り値は前と同じ。
- 試験：test_race_line_once_per_page_with_reason・test_race_line_when_ai_answers_differently・test_race_line_again_when_late_answer_decides。
## ［コード・試験・記録で確かめた］2026-10-17 R番号の確かめ待ちのページを AI に回す前に機械で決める直しで変えた所

きっかけは `決めたこと.md` の 9-9 と同じ。

### PEND（karimen/judge/file_race.py。変えた）

- `R番号の確認待ち(縦書き)` を足した。縦書きだけの手がかりのページも、前後のページと並びが合えば決める（確かめ待ちどうしなら3以上の番号を含むときだけ。今までと同じ決まり）。

### _confirm_pending（karimen/judge/file_race.py。変えた）

- 前後のページの並び・発走時刻で決まらなかった確かめ待ちのページで、行の `_rsure`（照合の段の2通りの読み直しが同じだった番号）がそのページの R と同じなら決める。並び・時刻と合わないページ（badp）は決めない。決め方は「見出しの番号を2通りに読み直して一致」（Rなしのときは頭に「Rの字が読めず、」）。
- 試験：tests/test_race_before_ai.py（1ページだけの1か2・手がかり1つで決まる／控えが無い・違うなら確かめ待ちのまま／並びで決まるページは並びの決め方／並びと合わないページはその番号で決めない／縦書き1〜4は並びで決まり、1・2の2ページだけでは決まらない）。
## ［コード・試験・記録で確かめた］2026-10-19 期を読み違えた行の直しで足した・変えた所

きっかけは `決めたこと.md` の 9-16 と同じ（大宮 10/01 12:31 2R 6番車。かすれた68期を180度の紙で「08」、0度・270度の紙で「88」と読んだ）。

### _ki_from_roster（karimen/judge/verdict.py 23行目。足した）

- 入力：r（選手の1行）・roster（名簿）。
- 出力：名前・級班・年齢が全部名簿と合う行（裏付けに3つともある行）で、名簿の現役にいて期が分かれば、r の期を名簿の値にして True。そうでなければ何も変えず False。
- 呼ぶ所：run の期の検算の2か所（期が読めない行・期が近い選手と合わない行）。期が読めない行の処理は、前は run の中に同じ条件を書いていた。中身は前と同じ。

### run（karimen/judge/verdict.py。変えた）

- 期が近い選手と合わない行（近い3人のうち2人以上と食い違う行）も、_ki_from_roster が True なら期を名簿の値にし、「期nが登録番号の近い選手と合わない」を足さない。裏付けが3つそろわない行は前と同じく足す。
- 確定・確定（選手変更の可能性）にした行で、名簿の現役にいて期が分かり、裏付けに名前があり、読んだ期が名簿の期と違えば、期の欄だけ名簿の値にする。判定・理由・入力に使う番号は変えない。期の検算（pairs）は読んだ期のまま行う。
- 試験：tests/test_ki_roster.py（test_misread_ki_takes_roster_when_three_match・test_misread_ki_still_stops_with_two_proofs・test_confirmed_row_shows_roster_ki）。

## ［コード・試験・記録で確かめた］2026-10-19 AIの送り先ごとに違う所を送り口に分けた直しで足した・変えた・移した所

きっかけは `決めたこと.md` の 9-18 と同じ（送り先を Gemini から Anthropic へ替えるときに、送り口のファイル1本と設定だけで済むようにする）。

### Reply（karimen/judge/ai/send/__init__.py 19行目。足した）

- 中身：text（答えの本文。無ければ None）・tokens_in（送ったトークン数）・tokens_out（返ってきたトークン数。考えた分を含む）。答えに使用量が無ければ tokens_in・tokens_out は None。作った後は変えない。

### Judge・Sender（karimen/judge/ai/send/__init__.py 27・39行目。足した）

- Judge：quota_exhausted(e)（残高切れか）・bad_request(e)（送り方の誤りか）を持つ物の形。parts._kind が使う。
- Sender：Judge に send(model, png, prompt, schema) → Reply を足した形。送れなかったときは送り先の部品の例外をそのまま上げる。

### make（karimen/judge/ai/send/__init__.py 47行目。足した）

- 入力：name（設定の「AIの送り先」）・key（キーのファイルの中身）・wait_sec（1回の待ち秒）。
- 出力：送り口。gemini なら GeminiSender.connect の結果。知らない名前は ValueError（書いた名前と書ける名前を文に入れる）。
- 副作用：無し（送り口を作るだけで送らない）。
- 呼ぶ所：AiChecker.setup。

### GeminiSender（karimen/judge/ai/send/gemini.py 20行目。足した・移した）

- connect：前の AiChecker.setup の送り先の作り方（キーと、待ち秒×1000 のミリ秒の待ちの上限）。
- send：前の AiChecker.ask の送る所（画像と指示文・JSON の答えの形・temperature=0・AFC を切る）と使用量の読み替え（送った＝prompt_token_count、返ってきた＝candidates_token_count＋thoughts_token_count。無い項目は0。使用量が無ければ None）。
- bad_request・quota_exhausted：前の parts._bad_request・parts._quota_exhausted（見分け方は同じ。番号の一覧 BAD_REQUEST_CODES・BAD_REQUEST_HEAD・QUOTA_CODES もこのファイルへ移した）。

### _kind（karimen/judge/ai/parts.py 58行目。変えた）

- 入力に sender（断られた理由の見分け）を足した。残高切れ・送り方の誤りは sender に聞く。ほかの種類（回数の制限・拒否・時間切れ・通信の失敗・不明）の見分け方と順は前と同じ。

### AiSettings.sender・CONF_KEYS（karimen/judge/ai/settings.py。足した）

- 設定.json の「AIの送り先」。書いていなければ DEFAULT_SENDER（gemini）。

### AiChecker.setup・ask（karimen/judge/ai/check.py。変えた）

- setup：送り先を make で作る。知らない名前なら AI を止め（送り口は None のまま）、problems に ai_sender_unknown（何が違うか・読み取りは続く・対処）を足す。
- ask：送り口の send を呼ぶ。料金は Reply の tokens_in・tokens_out で数える（式は前と同じ）。送れなかった種類・残高切れ・送り方の誤りは送り口の見分けで決める。送り口が None なら送らずに None を返す（run の頭で戻るので、ふつうは来ない）。
- 試験：tests/test_ai_sender.py（8件）。前からの AI の試験も、身代わりが本物の GeminiSender を通る形で全部合格。

## ［コード・試験で確かめた］2026-10-19 Anthropic の送り口を足し、送り先を設定の1語で切り替える直しで足した・変えた所

きっかけは `決めたこと.md` の 9-20 と同じ（Anthropic と Gemini の両方で動き、現場はキーを貼る・送り先の1語を替えるだけで切り替える）。本物の Anthropic へは送っていない（試験は httpx の送り先を身代わりにした）。どの関数にも try/except は書いていない（精髄 04 I15）。

### AnthropicSender（karimen/judge/ai/send/anthropic.py。足した）

- connect：キーと1回の待ち秒で httpx※ の送り先を作る（待ち秒を httpx の待ち時間にする）。新しい部品は入れていない（httpx は本番の部品一式に前から入っている）。
- send：Anthropic の Messages API※（`https://api.anthropic.com/v1/messages`、版 2023-06-01）へ、画像（PNG を base64※ にした物）と指示文を1回送る。答えの形は output_config.format（json_schema）で決めた JSON に従わせ、考える量（effort）は low。temperature は送らない（claude-haiku-5-5 は1以外を断るため）。答えの文のブロックだけをつないで本文にし、使用量は送った＝input_tokens、返ってきた＝output_tokens（考えた分を含む）。使用量が無ければ None。断った（refusal）・上限で切れた（max_tokens）答えは本文なし（料金は数える）。断られたら AnthropicError（文の頭は番号）、通信の失敗・時間切れは httpx の例外をそのまま上げる。
- bad_request：文の頭が 400・401・403・404・413 で、残高切れではない物。送り直さない。
- quota_exhausted：文の頭が 402、または AnthropicError の文に credit balance・spend limit・usage limit・spend cap がある、または 429 で retry-after が無い物。その日はもう送らない。

### AnthropicError・_error（karimen/judge/ai/send/anthropic.py。足した）

- 断られた答えを「番号 種類: 文」の1行にする。本文が JSON の決まった形（error の中に type・message）でなければ本文の頭200文字。429 で retry-after が無いときは「（retry-after なし）」を足し、数の retry-after は retry_after（秒）として持たせる（日時の形は0）。

### strict_schema（karimen/judge/ai/send/anthropic.py。足した）

- 入力：答えの形（JSON Schema※）。出力：object の所すべてに additionalProperties: false を付けた写し（Anthropic の決まり）。たどるのは properties と items の中だけ（今の SCHEMA・RSCHEMA が使う物）。元の形（Gemini と共通）は書き換えない。

### make・NAMES・unknown_text（karimen/judge/ai/send/__init__.py。変えた・足した）

- NAMES に anthropic を足し、make は anthropic なら AnthropicSender.connect を返す。知らない名前の文を unknown_text に出し、make と起動の確かめで同じ文を使う。

### _kind（karimen/judge/ai/parts.py。変えた）

- 文に authentication_error があれば「キーの誤り」（Anthropic の 401）。ほかの種類の見分け方と順は前と同じ（拒否の後・送り方の誤りの前に足した）。

### DEFAULT_MODELS・MODEL_MARKS・DEFAULT_PRICES_USD・ANTHROPIC_KEY_ITEM・ANTHROPIC_KEY_HEAD・STOP_EVS（karimen/judge/ai/settings.py。足した）

- 送り先ごとの既定のモデル（gemini：gemini-3.8-flash、anthropic：claude-haiku-5-5）と、モデルの名前に入る送り先ごとの印（gemini・claude）。モデルごとの既定の単価（100万トークンあたりのドル。gemini-3.8-flash は 0.75・3.75、claude-haiku-5-5 は 0.10・0.50）。Anthropic のキーのファイルの項目名（AIのキーのファイル_Anthropic）とキーの頭（sk-ant-）。起動の確かめで見つけたら AI を止める問題の種類（ai_sender_unknown・ai_key_missing・ai_key_bad）。

### AiSettings.from_conf・token_yen・pick_key_file・read_key・start_problems（karimen/judge/ai/settings.py。変えた・足した）

- 「AIの送り先」：書き揺れ（全角・大文字・前後の空白）を NFKC※ と小文字でそろえる（_sender_name）。
- from_conf：「AIのモデル」を書いていなければ送り先の既定のモデルにする。ほかの送り先のモデル（名前にほかの送り先の印が入る）なら使わず、送り先の既定のモデルと単価を使い、書いた名前を other_model に残す（書いた単価も使わない）。モデルの行が無く単価の行があり、送り先が gemini でなければ、その単価は gemini の物とみなして使わず、dropped_prices に残す。
- token_yen：既定の単価を、DEFAULT_PRICES_USD にあるモデルなら使う（前は gemini-3.8-flash のときだけ）。
- pick_key_file：送り先が anthropic なら設定.json の「AIのキーのファイル_Anthropic」（無ければ空）、ほかは前からの「AIのキーのファイル」。
- read_key：キーのファイルを読み、頭の BOM※ と前後の空白・改行を除く。UTF-8 で読めない字は置き換えの字にする（形の確かめで止まる）。
- start_problems：起動の記録に出す問題。AI を使わない設定なら空。知らない送り先（キーより先に見る）→ ai_sender_unknown。anthropic でキーのファイルが無い → ai_key_missing、中身が sk-ant- で始まる半角の1語でない → ai_key_bad。キーがあって AI を使うときだけ、other_model → ai_model_other、dropped_prices → ai_price_other。gemini のキーが無いときは前からの通り出さない。

### AiChecker.setup・ask（karimen/judge/ai/check.py。変えた）

- setup：キーのファイルを pick_key_file で送り先に合わせて選び、start_problems の問題を problems に足す。STOP_EVS の問題があれば AI を止める。前の「知らない送り先の ValueError を受け止める」所は、start_problems が先に見るので外した。キーは read_key で読む。
- ask：送り直すまでの待ちを、「AIのやり直しの間隔_秒」と、断りに付いた待ち秒（retry_after。Anthropic の 429）の長い方にした。
- 試験：tests/test_ai_anthropic.py（21件）。test_ai_fixes.py の「設定の項目は欄と1対1」の確かめから other_model・dropped_prices を外した（書いた項目でなく、外した印のため）。

## ［コード・試験・記録で確かめた］2026-10-19 try/except をなくし、失敗の記録で原因を見分けられるようにした直しで足した・変えた所

きっかけは `決めたこと.md` の 9-21 と同じ（try/except で握りつぶさず loguru の logger.catch に任せる。精髄 04 I15）。受け止めは共通の catch（karimen/common/catch.py。logger.catch を細かさ0で包んだ物）で、受け止めた後に起きた例外には chained で最初の失敗の道筋をつなぐ。受け止めた所ごとに、何をしていて・どこで・なぜ・どう続けたか・現場が次にすることを記録に出し、詳しい方（jsonl の trace・画面の道筋）に例外の道筋を残す。試験は tests/test_log_reasons.py（11件）。

### Judge.__init__・take_tess_fails（karimen/judge/result.py 68・88行目。変えた）

- 属性 tess_fail_trace を足した（Tesseract が例外で失敗した最初の1件の道筋。無ければ ''）。
- take_tess_fails は戻り値（理由 → 回数）を変えずに、読み手の first_trace を tess_fail_trace へ移して読み手の側を空にする。見張りはページごとに数と一緒に受け取り、記録（tess_fail）の trace に出す。


## ［コードと試験で確かめた］2026-10-22 R番号の手がかりが割れたページを AI の確かめに乗せる直しで足した・変えた所

きっかけ：2026-10-22 の本番（0f01e8b）で、四日市 10/21 20:53 着の2枚目＝7R の6人が人に回った。見出しの手がかりが Rの左(形確認)「7」と見出し縮小読み（0.35倍）「1」に割れて R が空になり、2枚の FAX で前後のページ・発走時刻から埋める相手が足りず、割れたページは AI の確かめにも入らなかった。割れたページだけを、照合の後半で埋まらなければ AI の確かめに乗せる（`決めたこと.md` 9-26）。

### RACE_PENDING_REASONS（karimen/judge/ai/settings.py。変えた）

- レース番号を AI にも読ませる行の理由に、RACE_WAIT_SPLIT（R番号の確認待ち(割れ)）を足した（5つ目）。

### _race_pending（karimen/judge/ai/rows.py。変えた）

- 確認待ち(割れ)の行も、Rなしと同じく、PDF の最後のページを読むまで聞かない。

### _apply_race_numbers（karimen/judge/ai/rows.py。変えた）

- 初めに、AI の段に入る前の行の写し（base_）を作る（割れの並びの確かめが、この段で先に決まったページを使わないため。並べる順で答えを変えない）。
- 理由が確認待ち(割れ)のページは、_apply_split に渡して次のページへ進む。今の4つの確認待ちの比べ方は変えていない。
- AI で決めた行の理由と確定の数行は、割れと同じ _settle_race_row に移した（中身は同じ）。

### _apply_split（karimen/judge/ai/race_split.py。足した。2026-10-22 rows.py から分けた）

```text
確認待ち(割れ)のページに AI のレース番号の答えを当てる（2026-10-22 四日市 10/21 20:53 の7R：Rの左「7」・縮小読み「1」に割れ、2枚の FAX で人に回った）。
    AI の答えが割れた候補の片方と同じで、さらに (a) 番号の箱の2通りの読み直し（match/page_race.py の _split_cands）がその番号に当たっている か
    (b) 2通りの読み直しが当たっておらず、同じPDF・同じ場・同じ送り元の決まったページ（確かめ待ちでない）と、並びも発走時刻も合う ときだけ決める。
    (a)(b) とも、決まったページが1つも無い・全部が「Rの差＝ページの差」でそろわない（番号が重なる・抜け・降順・入れ替わり・別の送りの疑い）・時刻が読めていて合わない
    なら決めない。(a) は、時刻も合うか、時刻を照らせなくても決まったページ2つ以上とそろうときだけ（相手1つの並びだけでは、降順の途中の入れ替わりを見分けられない）。
    (b) は、決まったページが片側にしか無いとき、いちばん近いそのページが隣のページ（間に人へのページを挟まない）のときだけ
    （_split_order。2026-10-22 割れの場面の乱数5,000通りで、片側1枚の並び・2通りの読み直しと AI の同じ誤り・1枚だけの送りで26ページを誤って決めた）。
    さらに (a)(b) とも、同じ組の R の入った確かめ待ちのページ（今の4つ）の読みと並びが合わなければ決めない（2026-10-22 穴の組の並び3412：決まったページが
    読み違いの6Rで、割れたページを5Rに誤って決めた。3枚目の確かめ待ちのページの読みと並びが合わない）。確かめ待ちのページは決める相手には使わない。
    2通りの読み直しが AI と別の番号に当たったときも決めない。AI の答えだけでは決めない（ノートで、上の切れた7Rを AI が1と読んだ。割れた向きと同じ誤り）。
    決まらなければ今の4つと同じく R を空けて人に回し、記録の文に決めなかった訳を書く（2026-10-22）。
    base_：AI の段に入る前の行の写し（並びは、この段で先に決まったページを使わない。並べる順で答えを変えない）。
    pend_：(行の場所, 行の番号の一覧, 理由)。行を書き換えたかを返す（決めても決めなくても書き換える）。記録の行の出し方は今の4つと同じ（job.race_logged）
```

- 決めたときの R番号の決め方：「手がかりが割れ、2通りの読み直しとAIが一致」か「手がかりが割れ、前後のページの並び・発走時刻とAIが一致」。
- 決めてよい並び・時刻の答え（_split_order の答え）：(a) は ORDER_SEQ・ORDER_SEQ_TIME・ORDER_SEQ_TIME_FAR、(b) は ORDER_SEQ_TIME だけ。ORDER_NG・ORDER_ALONE・ORDER_SEQ_ONE はどちらも決めない。
- 守りを足したきっかけ（2026-10-22）：割れの場面の乱数5,000通り（AI は身代わり・送信0）で、最初の形（1d53789〜f1cbbef）は 0f01e8b に無い誤確定を26ページ出した。(a) で2通りの読み直しと AI が同じ誤った相手を指した12ページと、(b) で片側1枚だけの並びに合った14ページ（途中のページの抜け・降順・ページの入れ替わり・別の送り）。
- 1〜12 の外の読みのページで、行の場所の ms が MS_NO_TIME（judge/schedule_check.py。その日の予定表に紙の発走時刻のレースが無い）なら決めない。訳は「DB の予定表に紙の発走時刻のレースが無い」（2026-10-31）。
- 決めないときの理由：「R番号が機械とAIで食い違う(候補1か候補2/AIの読み)」（AI が答えなければ「読めない」）。
- 決めないときの記録の文：「決められない（レース番号を空けて要確認。訳）」。訳は、2通りの読み直しが別の番号を指した・並び・時刻の答えごとの文（WHY_ORDER）（2026-10-22）。
- R の入った確かめ待ちのページ（今の4つ）の読みと並びが合わなければ決めない（ORDER_PENDING_NG）。確かめ待ちのページは合わないと言うためにだけ使い、決める相手には使わない（2026-10-22 穴の組の並び3412：決まったページが読み違いの6Rで、割れたページを5Rに誤って決めた）。
- 決めた行の理由と確定（整理番号の注意→確定→入力に使う番号）は、今の4つと同じ _settle_race_row を呼ぶ（`決めたこと.md` 9-26）。

### _settle_race_row（karimen/judge/ai/parts.py。足した。2026-10-22 rows.py から移した）

```text
レース番号を AI で決めた行に、残りの理由 rs を書き、ほかに理由が無く整理番号があれば確定にする（整理番号の注意があれば理由に戻す）。
    今の4つの確認待ち（judge/ai/rows.py の _apply_race_numbers）と確認待ち(割れ)（judge/ai/race_split.py の _apply_split）の両方から呼ぶ
    （2026-10-22 同じ数行の写しをまとめた。中身は変えていない。2026-10-22 割れの決め方を race_split.py へ分けたので、両方が読める parts.py へ移した）
```

- _apply_race_numbers の、AI で決めた行の数行（整理番号の注意→理由→確定→入力に使う番号）を、そのまま関数に移した。_apply_race_numbers の行の値・理由・判定・入力に使う番号・記録の文は前と同じ（まとめる前の版 f225ca7 と乱数5,000通りで比べて違い0）。

### _same_cue_page・_split_nos（karimen/judge/ai/race_split.py。足した。2026-10-31）

```text
_split_nos：行の理由「R番号の手がかりが食い違う(候補,候補)」の候補の一覧
_same_cue_page：同じ送りの別の R の空いたページも、割れの候補に av があるか（同じレースは2枚来ないので、どちらかの読み違い）。
    2026-10-31 1〜12 の外の読みと字のかたまりの読みが分かれたページだけで使う。崩した紙で、紙 8R と 7R が入れ替わり字のかたまりがどちらも 7 の送りを 7R に決めた
```

- 見る相手は、同じ PDF・同じ場・同じ送り元（group_rows）の、ページが違って R が空の行。候補は1つ目も2つ目も見る。
- 2つ目の候補が 1〜12 の外のページだけで使う。普通の割れのページの決まり方は変えない。別の割れのページの候補が別の番号なら、今までどおり決まる。

### _split_order・_known（karimen/judge/ai/race_split.py。足した。2026-10-22 rows.py から分けた）

```text
割れたページ（rows[i0] のページ）を番号 c にしたとき、同じPDF・同じ場・同じ送り元の決まったページ（R が1つに決まり、確かめ待ちの理由が無いページ）と
    並び・発走時刻が合うかを返す（2026-10-22）。ORDER_NG：合わない／ORDER_ALONE：決まったページが無い／ORDER_SEQ：決まったページ2つ以上と並びは合い、時刻は照らせない／
    ORDER_SEQ_ONE：決まったページ1つとだけ並びが合い、時刻は照らせない／ORDER_SEQ_TIME：並びも時刻も合う／
    ORDER_SEQ_TIME_FAR：並びも時刻も合うが、決まったページが片側にしか無く、いちばん近いそのページが隣のページでない（間に人へのページを挟む）／
    ORDER_PENDING_NG：決まったページとはそろうが、R の入った確かめ待ちのページの読みと「Rの差＝ページの差」でそろわない（確かめ待ちのページは合わないと言うためにだけ使う）。
    並び：決まったページが全部「Rの差＝ページの差」でそろう（番号が重なる・抜け・降順・入れ替わり・別の送りの疑いでは合わない）。
    場が読めないページは合わない（judge/file_race.py と同じく、場の空のページどうしを同じ組にしない）。
    時刻：times（ページ → 発走時刻の分。judge/result.py の _split_times が行の場所に書く）で、このページと時刻の読めた決まったページの1レースあたりの間隔が、どれも
    RACE_INTERVAL_MIN〜MAX に入る。時刻の読めた決まったページが2つ以上なら、その間の間隔（中央値）でも judge/file_race.py の tfit で確かめる
```

| 答え | 意味 | (a) で決める | (b) で決める |
|---|---|---|---|
| ORDER_NG | 合わない（場が読めない・決まったページとそろわない・時刻が合わない） | しない | しない |
| ORDER_ALONE | 同じ組に決まったページが1つも無い | しない | しない |
| ORDER_SEQ | 決まったページ2つ以上と並びがそろい、時刻は照らせない | する | しない |
| ORDER_SEQ_ONE | 決まったページ1つとだけ並びが合い、時刻は照らせない | しない | しない |
| ORDER_SEQ_TIME | 並びも時刻も合う（片側だけの相手は隣のページ） | する | する |
| ORDER_SEQ_TIME_FAR | 並びも時刻も合うが、片側だけの相手が隣のページでない | する | しない |
| ORDER_PENDING_NG | 決まったページとはそろうが、R の入った確かめ待ちのページの読みと並びが合わない | しない | しない |

- 並びの確かめは、決まったページの全部で「Rの差＝ページの差」。前は両側のいちばん近いページだけを見ていた。
- 時刻の範囲（RACE_INTERVAL_MIN〜MAX の12〜50分）と tfit（2026-10-22 _tfit から名前を変えた）は、judge/file_race.py の物を使い回す（新しい値は作らない）。

- _known：同じ組の、並べたページの一覧・決まったページの R・確かめ待ちのページの R を返す（_split_order が使う）。
- ファイルを分けた訳：守りを足すと judge/ai/rows.py が350行の決まりを超えるため、割れの決め方を judge/ai/race_split.py に分けた。rows.py の _apply_race_numbers は、確認待ち(割れ)のページを race_split.py の _apply_split に渡すだけ。

### _split_times（karimen/judge/result.py。足した）

```text
確認待ち(割れ)の行 r0 と同じPDF・同じ場・同じ送り元のページの、ページ → 発走時刻（分）。読めたページだけ。
    結果の CSV には発走時刻の欄が無いので、割れの行の場所（.rows.json）にだけ書き、AI の確かめ（judge/ai/race_split.py の _split_order）が読む（2026-10-22）
```

### rows.json の rbox・split・stimes（karimen/judge/result.py。変えた）

- 確認待ち(割れ)のまま残った行だけ、rbox（AI に見せる箱）と split（[候補1, 候補2, 当たり]）と stimes（同じ組のページ → 発走時刻の分。_split_times）を書く。前後のページ・発走時刻で埋まった行は、前と同じく rbox を書かず、split・stimes の項目も書かない（前と同じ中身にするため）。

## ［コードと試験で確かめた］2026-10-22 夜 割れの決め方の守り（起こりうる番号）・作りの質の直しで足した・変えた所

きっかけ：割れの場面の乱数で、2枚だけの送りで途中のレースが抜ける形（TWOGAP）に後だけの誤確定が4ページ出た。作りの質の照らしで、組を作る条件の写し・頭に _ の付いた関数を外から読む・理由の文の直書き・数の直書きが見つかった（`決めたこと.md` 9-26）。

### _split_possible（karimen/judge/ai/race_split.py。足した）

```text
割れたページ（rows[i0] のページ）の番号として、1〜12 のうち起こりうる番号の集まり（2026-10-22）。割れた候補の中だけでは考えない
    （正しい番号がどちらの候補にも無い形がある）。同じ組の決まったページそれぞれについて：
    並び：Rの差がページの差と同じ向きで、ページの差以上（間のレースのページが抜けていてもよい）。
    時刻：両方の時刻が読めていれば、時刻の差 ÷ Rの差（1レースあたりの間隔）が RACE_INTERVAL_MIN〜MAX に入る。決まったページが1つだけのときは、
    本物の紙の幅 SPLIT_ONE_PARTNER_INTERVAL_MIN〜MAX（20〜26分。2レース分は最小27分）に入る（12〜50分では、1レースとも2レースとも見られて決まらない。四日市 24分は7Rだけになる）。
    時刻の読めた決まったページが2つ以上なら、その間の間隔（中央値）で judge/file_race.py の tfit にも合う（間隔がそろう送りで、抜けたレースの数を見分ける）
```

- _apply_split は、(a)(b) の条件に当たっても、この集まりが AI の答えただ1つでなければ決めない。記録の文に「並び（途中のページの抜けを含む）と発走時刻では、7R・8Rのどれもありうる」のように書く。

### SPLIT_ONE_PARTNER_INTERVAL_MIN・SPLIT_ONE_PARTNER_INTERVAL_MAX・RACE_AI_NG（karimen/judge/ai/settings.py。足した）

| 名前 | 値 | 意味 |
|---|---|---|
| SPLIT_ONE_PARTNER_INTERVAL_MIN・MAX | 20・26 | 決まったページが1つだけのときに見る、1レースの発走の間隔の幅（分）。手元DB nvis_race_result_programs.rhtime（2025/01〜2026/08 の全場）で1レース分40,034件・2レース分35,503件、2レース分の最小が27分 |
| RACE_AI_NG | `R番号が機械とAIで食い違う(` | レース番号を AI で決められなかった行の理由の頭（rows.py・race_split.py・watch/check_text.py が使う。直書きの3か所を1つにした） |

### ORDER_SEQ_MIN_KNOWN（karimen/judge/ai/race_split.py。足した）

- 値は2。時刻を照らせなくても並びだけで (a) を決めてよい決まったページの数。これより少ないと、_split_possible は片側1枚の幅（20〜26分）で時刻を見る。

### group_rows・group_pages・tfit（karimen/judge/file_race.py。足した・名前を変えた）

```text
同じファイル・同じ場・同じ送り元の番号の行（組を作る条件のただ1つの所。AI の確かめの割れの決め方 judge/ai/race_split.py と、
    行の場所の発走時刻 judge/result.py も使う。2026-10-22 写しを1つにまとめた）
```

- group_pages（前の _group_pages）と tfit（前の _tfit）は、ほかのファイルからも使うので名前の頭の _ を外した。中身は同じ。

## ［コード・試験・記録で確かめた］2026-10-22 整理番号をあっせんの表（DB の書き出し）と照らす直しで足した・変えた所

### run・_lookup・paper_day（karimen/judge/mediation_check.py。足した）

- run：照合の後半4。選手の行ごとに、(場コード, 紙の日付か翌日を含む開催, 読んだ登録番号) で表の整理番号を引き、読んだ整理番号と比べる。合えば欄「整理番号照合」を「DBのあっせん表と一致」にするだけ（判定・番号は変えない）。合わなければ要確認に下げ、理由「あっせんの表と整理番号が違う（読みx・表ではy）」を足す（理由の頭が「整理番号」でないので AI の確かめに回らない）。読みは違うが機械の別の読み（欄だけの読み直し・桁落ちの疑いの長いほう）が表と同じ要確認の行は、理由「整理番号は表ではy（機械の別の読みと同じ）」を足して今の AI の確かめの道に残す。照らせた行には表の番号を _md に入れる（.rows.json の md）。照らせない行は何も変えない。返り値は (元ファイル, ページ) → 照らした・一致・違う・別の読み・照らせない・訳・載っていない の数（見張りが記録に出す）。
- _lookup：1行の表の整理番号を引き、照らせなかった訳（表が無い・読めない・場コードが無い・日付が読めない・開催が無い・照らす選手でない）と、照らす選手でない訳の中身（表の区分の名前か「表にこの登録番号が無い」）を返す。
- paper_day：紙の日付（月/日）を、今日にいちばん近い年の日にする（年をまたぐ紙のため）。暦にある日かは data/mediation.py の real_day で見る（2026-10-24 から。月の日数の表を day_of と1つにした）。
- 今のあっせん表の道（judge/verdict.py の AS。一括の入口の --assen）は通らない。verdict.py は変えていない。

### Judge.__init__・Judge.run・build（karimen/judge/result.py。変えた）

- __init__ に4つ目の引数 mediation（あっせんの表。省くとファイルの無い空の表＝照らさない）を足し、venues・mediation・mediation_pages を持つ。run は後半3（verdict）の後に後半4（mediation_check.run）を呼び、照らせた行だけ .rows.json に md を書く（照らせない行は前と同じ中身）。build は設定の mediation_file から表を作って渡す。

### machine_seiri（karimen/judge/ai/parts.py。check.py の _match_rows から中身を変えずに移した）・_row_targets（karimen/judge/ai/rows.py。変えた）

- machine_seiri：AI の答えと照らす機械の整理番号の候補（読んだ番号・桁落ちの疑いの長いほう・枠の読み直しの番号）。表で照らせた行（_md）は表の番号だけに絞る（表と違う番号を、機械と AI の読みの一致で確定にしない）。
- _row_targets：AI に送る行の .rows.json に md があれば、行の _md に入れる。

## ［コードと試験で確かめた］2026-10-26 きれいな紙で R番号が人に回る形と、AI を通らずに誤って確定する道を直した所（版 a16f3c8）

### _confirm_pending（karimen/judge/file_race.py。変えた）

- 並び・発走時刻で決まらなかった確かめ待ちのページを、2段目が控えた2通りの読み直しの番号（`_rsure`）が同じなら決めていた所（`reok`。2026-10-17）を外した。そのページは確かめ待ちのまま AI の確かめに回る（機械と AI が同じ番号のときだけ決まり、食い違えば人へ）。決め方「見出しの番号を2通りに読み直して一致」は出なくなった。説明の文の2行目も書き直した。
- 理由：2つの読みが同じ誤りにそろう形（12R→2R の頭の1の読み落とし・7R→9 など）で、AI を通らずに誤って確定していた。乱数5,000通りの比べで、この道の誤確定は Rなしの印あり 44ページ・なし 62ページで、外すと0になる（決めたこと.md 9-29）。

### drop_nonrace（karimen/judge/result.py。足した）

- 印 `_nonrace`（match/page_loop.py の mark_nonrace が付ける）の付いた行と、読み取れなかった行の控えのあるページを、出走表ではないページとして外す。外したページは記録に「出走表ではないページ（「…」の字がある）なので、結果に行を出さない」を1行ずつ出す（黙って捨てない）。返すのは（外した後の行, 外したページの集まり）。

### Judge.run（karimen/judge/result.py。変えた）

- 後半4（あっせんの表の照らし）の後、行を並べ替えて書く前に `drop_nonrace` で通報書のページの行を外し、あっせんの照らしのページごとの数からもそのページを除く。場名・R番号の補い（後半1）には、外す前の行を使う。

### _left_pend・_confirm_left（karimen/judge/file_race.py。足した）と、_check_group・_fill_from_neighbors・_fill_from_start_time（変えた）

- `_left_pend(rows, f, pages)`：行の印 `_leftbox`（match/page_rows.py）が付き、理由に確かめ待ちが残っているページの集まりを返す。副作用なし。
- `_check_group`：そのページを、並びの確かめ（_stop_out_of_order）・時刻の確かめ・確かめ待ちの確かめ（_confirm_pending）の相手の known から外し、最後に `_confirm_left` で、そのページだけを確かめる。
- `_confirm_left(rows, f, pages, known, tm, tk, I_, left_)`：確かめ待ちでない読めたページのうち、すぐ前とすぐ後のページ（あれば）と「Rの差＝ページの差」がぴったり合えば「前後のページと並びが合う」、発走時刻の読めた確かめ待ちでないページ（2つ以上）の全部と時刻の並びが合えば「発走時刻の並びと合う」で決め、理由から確かめ待ちを外す。合わなければ R も理由も変えず、確かめ待ちのまま AI の確かめに回す。
- `_fill_from_neighbors`・`_fill_from_start_time`：そのページを、埋める元にも埋める先にもしない。
- 理由：乱数5,000通りに見出しの下の端の手がかりを足した写しの道具で、版 01876b0 は main に無い誤確定が Rなしの印あり31・なし47ページ出た（ページの順が入れ替わった送り・同じRが2ページある送りで、正しく読めた「Rの左」の確かめ待ちのページが隣のページの R を空けさせ、前後のページから誤って埋めさせた。印なしの47は、前後のページから43・並びが合う2・発走時刻から2）（版 a3cecdb〜01876b0 の形）。AI の確かめなら、機械と AI が同じ番号のときだけ決まり、食い違えば人へ回る（版 a16f3c8。試験 tests/test_header_band.py の test_left_page_out_of_order_waits_for_ai・test_left_page_in_order_decided・test_left_page_not_used_to_fill）。

## ［コードと試験で確かめた］2026-10-26 R番号の確かめ待ちのページを、紙の発走時刻で予定表と照らす段を足した所（版 f97aa94）

### schedule_check（karimen/judge/schedule_check.py。足した。版 c48c09d で同じ送りの並びの照らしを足した）

- ファイルの説明：照合の後半1（judge/file_race.py）で決まらなかった R番号の確かめ待ちのページを、紙の発走時刻で予定表と照らす段。R番号は「処理（並び・発走時刻の並び）→ 予定表 → AI → 予定表 → 人」の順で決める。紙の R の欄と発走時刻の欄は紙の別の所の2つの手がかりなので、機械の読み1つだけで決めることにはならない。何日目は使わず、紙の日付で引く。
- `SCHEDULE_HOW`（「予定表の発走時刻と合う」）：この段で決めた行の R番号の決め方。`WEAK_WHY`（「R番号が読めない」）：弱い手がかりだけで R が空のページの理由。
- `_clash(rows, pages, cand, f, pg, ms)`：予定表で決めようとするページが、同じ送りのほかのページと合わない訳（合えば空）。同じ R のページがあれば「同じ送りの（ページ）も nR」、すぐ前・すぐ後の R の分かっているページ（R の決まったページか、予定表で決めようとするほかのページ）のどちらとも R の差が同じ送りの並びの中の順番の差とぴったり合わなければ「…と並びがぴったり合わない」。副作用なし（版 c48c09d）。
- `_page_date(rows, r)`：行のページの紙の日付。空なら同じPDF・同じ場のほかのページの日付が1つだけのとき、その日付（judge/mediation_check.py と同じ決め方）。`_hm(st)`：0時からの分を「H時MM分」にする。
- `run(rows, sched, codes, today)`：予定表を読めていなければ、何も照らさずに空の数と記録を返す（無い・読めないことは起動の1行で知らせ、ページごとには書かない。版 9093045）。確かめ待ちのページ（R があり理由に PEND がある）と、弱い手がかりだけで R が空のページを照らす。予定表で紙の場・日付・発走時刻に当たるレースが1つだけで、車立てがページの選手の数と同じなら、そのページの行に `_ms`（予定表の R）を書く。機械の読みと同じなら、まず候補に集め、同じ送りのほかのページ（確かめ待ちでなく R の決まったページと、予定表で決めようとするほかのページ）と照らし、同じ R のページがある・すぐ前とすぐ後の R の分かっているページ（R の決まったページか、予定表で決めようとするほかのページ）のどちらとも R の差が同じ送りの並びの中の順番の差とぴったり合わないときは決めずに AI へ回す（_clash。R の読み違いと発走時刻の読み違いが同じ別のレースにそろう形を止める。崩した紙の乱数で、この照らしの無い版 f97aa94 は後だけの誤確定 Rなしの印なし8・あり4 ページ、版 c48c09d で 0・0。前後のどちらにも R の決まったページが無い送りは照らさない）。合えば R を決め（理由から確かめ待ちと「R番号が読めない」を外し、決め方 SCHEDULE_HOW）、違えば何も変えずに AI へ回す。どのページも (元ファイル, ページ) → (区分, 現場の人が読む文) の記録を作り、logger.info にも出す。(数, ページごとの記録) を返す。

- 2026-10-31 に足した所：機械の読みが無く R が空のページ（理由「R番号が読めない」・弱い手がかりも無い）は、照らさなかった訳を記録に「注意」で1行出す。決め方と件数の `n` は変えない。

### Judge（karimen/judge/result.py。変えた）

- `__init__` に `schedule`（予定表。渡さなければファイルの無い空の予定表）を足し、`schedule_counts`・`schedule_pages`（最後の run で照らした数とページごとの記録）を持つようにした。`build` は設定の schedule_file から Schedule を作って渡す。
- `run`：後半1（file_race.run）の後に `schedule_check.run` を呼ぶ。行の場所の控え（rows.json）には、予定表で R が引けた行だけ `ms`（予定表の R）を書く。

### _apply_race_numbers と RACE_AI_MS_NG（karimen/judge/ai/rows.py。変えた・足した）

- AI と機械の読み（または広げた読み直し）で番号が決まっても、行の場所の控えの `ms`（予定表の R）があってそれと違えば、R を空けて理由に「R番号がAIと予定表で食い違う(AI n/予定表 m)」（`RACE_AI_MS_NG`）を足し、人へ回す（AI の後も予定表と照らす）。

## ［コード・試験で確かめた］2026-10-25・2026-10-27 何日目と日付の無い紙の照らしで足した・変えた所

### _undo_duplicates（karimen/judge/ai/rows.py。変えた。2026-10-25）

- AI で確定にした後の重なりの確かめの組を（場, 日目, R, 整理番号）から（場, R, 整理番号）にした。日目が読めたページと読めないページが同じ PDF にあると、組が分かれて整理番号の重なりを見落とすため（judge/verdict.py の重なりと同じ考え）。組が大きくなる向きだけなので、確定が増える道は無い。

### DAYS_BEFORE・ARRIVED_DAY・dayno_day（karimen/judge/mediation_check.py。足した。2026-10-27）

- `DAYS_BEFORE`：3（紙の届いた日から何日以内に始まる開催を引くか。仮メン入力の DaysBefore と同じ）。
- `ARRIVED_DAY`：FAX の PDF の名前の「_年_月_日_時_分_秒_」から届いた日を取り出す形（watch/check_text.py の ARRIVED と同じ形で、年・月・日を取る）。
- `dayno_day(r, med, code)`：日付の無い行 r の日目と届いた日から、開催の日（初日＋日目−1）を決める。届いた日から DAYS_BEFORE 日以内（届いた日を含む）に初日がある、その場の開催がちょうど1つで、日目が開催の日数を超えないときだけ (日, 決め方の文)。それ以外は (None, 訳)。訳は「日付が読めない（日目Nは読めたが、…）」の形で、届いた日が名前に無い・開催が表に何個・日数を超える、を書く。日目が無ければ前と同じ「日付が読めない」。副作用なし。
- 例：別府 10/27 10:03 着・日目1。別府の開催は 10/28〜10/30・11/04〜11/06・11/15〜11/17 で、3日以内に始まるのは 10/28 の1つ。10/28 の開催の表で照らす。

### DAY1_HOW・first_day（karimen/judge/mediation_check.py。足した。2026-10-27 青森）

- `DAY1_HOW`：1日目と決めたときに記録へ出す決め方の文のひな形（届いた日・開催の初日・選手の行の数・表と整理番号が合った数を入れる）。
- `first_day(rows, med, codes)`：照合の後半4（`run`）の頭で、あっせんの表が読めているときだけ呼ぶ。行を（元ファイル, 場）ごとにまとめ（出走表ではないページの行は外す）、次の全部がそろった紙だけ、全部の行の 日目 に 1 を入れ、印 `_day1` に決め方の文を書く。(1) 同じ元ファイルのどの行にも（場の読めないページの行も含め）日付も日目も無い (2) 届いた日（FAX の PDF の名前）がある (3) 届いた日にその場の開催が無い（初日の当日・開催中は外す） (4) 届いた日の次の日から DAYS_BEFORE 日後までに初日がある開催がちょうど1つ (5) 同じ紙に同じ R のページが2つ無く、R の読めないページも無い (6) その開催の表と読んだ整理番号が合う選手が過半（選手は登録番号で数え、同じ登録番号の行が2つあっても1人。その選手の行がすべて表と合うときだけ合うと数える）。(3)〜(6) のどれかが欠けた紙は行の欄を変えず、印 `_day1_no` に「日付が読めない（紙に日付も日目も無く、訳）」を書く。返り値は（元ファイル, 場）→ 文。日付の欄には何も書かない。
- 例：青森 10/27 15:45 着。青森の開催は 10/24〜10/26（届いた日の前に終わった）と 10/29〜10/31。届いた日は開催中でなく、3日以内に始まるのは 10/29 の1つ、12ページの R は 1〜12 で重なりなし、表と整理番号が合う選手は84人中69人 → 84行の日目に 1。

### _lookup・run（karimen/judge/mediation_check.py。変えた。2026-10-27）

- `_lookup`：紙の日付 ds が空なら、`dayno_day` で開催の日と訳を決める。ds があれば前と同じ（紙の日付を使い、日目と届いた日は見ない）。
- 2026-10-27 青森：`dayno_day` は、日目が無い行で印 `_day1_no` があればその訳を返し、印 `_day1` がある行は決め方にその文を返す。`run` は頭で `first_day` を呼ぶ（あっせんの表が読めているときだけ）。
- `run`：日付が無いページで `dayno_day` が日を決めたら、ページの数の辞書の 日付 にその日（月/日）、決め方 に文を入れる（決まらなかったページには 決め方 を入れない。前と同じ辞書の形）。照らしは前と同じく止めるだけ（合わない行を要確認に下げる。確定に上げない。照らせた行は _md に表の番号を入れ、AI の確かめはその番号でしか確定にしない）。

### _dayno_agree（karimen/judge/file_race.py。足した。2026-10-27）と run（変えた）

- `_dayno_agree(rows)`：同じ元ファイル・同じ開催場の行で、空でない日目が2つ以上の数に割れたら、その組の行の日目を全部空にし、詳しい記録に INFO で1行出す（割れた日目とページ）。そろっていれば変えない。別の場・別の紙は巻き込まない。
- `run`：後半1の3段目（前後のページから埋める）の後に `_dayno_agree` を呼ぶ。
- きっかけ：#96 の誤確定の道の照らし（2026-10-27）。日目を読み違えると（1→2 など）、仮メン入力が日目で別の日のレースに入れる道がある。照合は同じ開催なら整理番号が同じなので止められない。同じ送りのページを2つ目の読みとして使う（場名を同じ送りのページで補うのと同じ考え）。
- 残る弱いところ：1ページだけの紙や、全部のページで同じ数に読み違えた形は止まらない。最後は現場の人が紙と画面を見比べる。過去の紙585ページでは、1本の PDF の中で空でない日目が2つ以上の数に割れた PDF は0本（9-32 の数え）。

### one_char_notes（karimen/judge/ai/parts.py。足した。2026-10-28）と AiChecker.run（変えた）

- `one_char_notes(rows, todo, cache, hit, names)`：AI に送った行のうち、確定にしなかった行で、AI の登録番号が機械と同じ・AI の整理番号が機械の候補（machine_seiri。照らせた行は表の番号）にある・AI の名前と名簿の名前（どちらも normalize_ai_text でそろえる）が同じ長さで1字だけ違う行について、「3R 2番車（登録番号12878）：AIの名前 安藤宣明 が名簿の 安藤宜明 と1字だけ違う（宣と宜）ので確定にしなかった。同じ字の古い形なら settings/old_kanji.json に足すと次の紙から確定になる」の形の文の一覧を返す。副作用なし。
- `AiChecker.run`：_match_rows の後に one_char_notes を呼び、文を1つずつ注意（AiNote の区分「注意」）で記録に出す。確定・要確認・理由・欄は変えない。
- きっかけ：大垣 10/28 9R 4番車は、AI が「蔣野翔太」と正しく読んだのに、古い字の表に 蔣→蒋 が無く名簿の「蒋野翔太」と合わずに人へ回った。記録には「AIに2行を送った」だけで訳が出ていなかった（決めたこと.md 9-35）。

### _head1_why（karimen/judge/ai/race_split.py。足した。2026-10-31）と _apply_split・schedule_check.run（変えた）

- `_head1_why(rows, i0, av, reads, ms, fit)`：頭の1の組のページを AI の答えに決めない訳を返す。空なら決めてよい。AI が高い番号でない・2通りの読み直しが別の番号・予定表が引けない・紙の時刻のレースが無い・予定表が別の番号・同じ送りの別のページも同じ候補・並びか時刻が合わない、のどれかで訳を返す。決まったページが無い送りは決めてよい。
- `_apply_split`：候補が頭の1の組なら `_head1_why` で決め、決め方の文は HEAD1_HOW。ほかの割れの決め方は変えていない。
- `_head1_split`（schedule_check.py）と `run`：頭の1の組のページは R を決めず、行に _ms（予定表の R）だけを書く。機械の読みは高い番号として記録に出す。
- `_near_low_time`（schedule_check.py）：紙の発走時刻が同じ日の低い番号のレースの時刻と4桁で1字違いなら真。真なら `run` は _ms に MS_NEAR_LOW を書き、記録に「注意」で1行出し、`_head1_why` が決めない訳を返す。
- きっかけと決めは決めたこと.md 9-40。

### roster_place.py（karimen/judge/。足した。2026-11-03）と file_race.run・mediation_check.run・Judge.run（変えた）

- `meet_of(regs, med, got)`：届いた日 got に開催中か、got から3日以内に始まる開催のうち、選手 regs の過半があっせんの表に入る開催がちょうど1つなら (場コード, 初日, 人数) を返す。無い・2つ以上なら None。副作用なし。
- `run(rows, med, codes)`：ページごとに、車番と5桁の登録番号が読めた選手が3人以上で、届いた日が PDF の名前にあり、`meet_of` で開催が1つに決まり、その場コードが開催場マスタの1つの場に当たるときだけ見る。場名が空のページは、その場にし、印 `_place_roster` に決め方の文を入れ、「場名が読めない」を外す。場名がある（刷られた・拾った・同じ送りで補えた）のに顔ぶれの場と違うページは、場名を変えずに理由「場名と選手のあっせんの開催の場が食い違う(読み/顔ぶれ)」を足す。どちらも詳しい記録に INFO で1行出す。(元ファイル, ページ) → 文 を返す。
- `file_race.run(rows, more_place=None)`：同じ送りのページで場名を補った直後（_fill_place の後）に more_place を呼ぶ。渡さなければ前と同じ。
- `Judge.run`（result.py）：`file_race.run` に `roster_place.run` を渡す。
- `mediation_check.run`：印 `_place_roster` のある行で、表に整理番号が無い（表に居ない選手・開催の日が決まらない）ときは、判定を要確認・入力に使う番号を空にし、理由「場名を選手の顔ぶれで決めた行で、あっせんの表と照らせない（訳）」を足す（REASON_ROSTER_OFF。頭が「整理番号」でないので AI の確かめに回らない）。印の無い行は前と同じ。
- きっかけと決めは決めたこと.md 9-43。
