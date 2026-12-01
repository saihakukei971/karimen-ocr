# 06 watch（karimen/watch/）

このフォルダは「見張り※1」の本体です。パソコンを起動したあと、起動.bat で見張りを動かすと、ここのプログラムが次のことを1日中くり返します。

・未分類フォルダ※2を数秒ごとに見る
・新しく置かれたPDF※3が書き終わっていれば、写しを取ってから1ページずつ読み取り（OCR※4）、選手名簿と照らし合わせて、結果の CSV※5 を読取結果フォルダに置く
・読み終わったPDFを読込済フォルダへ移し、台帳※6に1行足し、記録※7に何が起きたかを書く
・毎朝決まった時刻（既定 05:00）に選手名簿を作り直し、古い記録を消す

読み取りそのもの（文字を読む・照らし合わせる・AIで確かめる）は別のフォルダ（ocr・match・judge）の部品が行います。このフォルダは、それらの部品を起動のときに1回だけ用意し、「いつ・どのPDFを・どの順で読ませるか」「失敗したらどうするか」「何を記録に残すか」を受け持ちます。記録の「人が確かめる」の文（紙のどこ・機械が何と読んだか・紙の何を見ればよいか）は check_text.py が作ります（2026-10-17）。

下の土台のフォルダ（watch/base/）には、見張りの流れを支える4つの部品（設定・記録・台帳・名簿の毎日の作り直し）が入っています。土台は流れの部品（loop・startup・venue_check・intake・process_pdf・check_text）を読み込みません。

【この資料の元にした物】
・コードは版 11871ed（2026-10-10 の「コード解説を書いて見つかった直す点」の直しを足した物）の karimen/watch/ の .py の全部（10本・1646行）。下の各節に、全部の行を一字一句そのまま引用している
・2026-10-17 の直し（intake.py の読み取り開始の時刻、process_pdf.py の記録の文、足した check_text.py）は、版 5a1f333 に合わせて書き足した
・2026-10-19 の直し（startup.py の try / except を common/catch.py の catch に置き替え、記録に道筋と対処を足したこと・開催場マスタの確かめを venue_check.py へ分けたこと・check_text.py の頭の「1」が薄い紙の文）は、版 934ad02 の後の作業中のコード（2026-10-19 時点）に合わせて書き直した。今の karimen/watch/ の .py は12本・1938行（下の表の行数は、この時点で数え直した）。check_text.py の「読み込む物」の行は、2026-10-26 に版 3647601 の読み込みに合わせた。同じ日に、check_text.py の「R番号が読めない」の文を書き直した版 a3cecdb に合わせて、その節の引用と見出しの行の番号を直した（表の check_text.py の行数も、この版の297行にした）
・2026-10-19 の try/except をなくす直し（watch の全部のファイル。まとめの版 92553da）に合わせて、全部の節の引用と行番号を今のコードと一字一句同じに直し、intake_health.py（intake.py から分けた）・page_log.py（process_pdf.py から分けた）の節を足した。この版の karimen/watch/ の .py は14本・2212行。確かめは tools/check_code_docs.py（合わない所0）
・その後の版 de434eb の直し（config.py の止める理由の文を chained で包んだこと・ledger.py の「1回目で書けず、やり直して書けた」（ledger_retry_ok）を「注意」にしたこと・startup.py の起動の行と intake.py の読み取り終了の行に、版・メモリが分からない理由を載せたこと・process_pdf.py で読めなかった画像を記録に出すようにしたこと（image_unread））に合わせて、その5本の節の引用と行番号を直した。今の karimen/watch/ の .py は14本・2240行（その後 bdc40a3 で check_text.py の長い1行を2行に分け、受け止めの型を BaseException にそろえた。今は14本・2242行）（下の表の行数もこの版で数え直した）。確かめは tools/check_code_docs.py（合わない所0）
・2026-10-20 の直し（intake.py の前に開けなかったPDFが前に読んだ同じファイルだったときの1行・loop.py の見張りを止めたときに置けていない物の1行（_log_stop））に合わせて、その2本の節の引用と行番号を直した。今は14本・2275行
・2026-11-04 の直し（版 4fd490c。手が空いた回にメモリが目安を超えていたら、見張りが自分で終わって起動し直す。loop.py・startup.py・intake_health.py・base/config.py・base/log.py）に合わせて、その5本の節の引用・行番号・中にある物の説明を直した（上の表のこの5本の行数も、この版で数え直した）。確かめは tools/check_code_docs.py（合わない所0）
・解説は、そのコードと、コードから移した説明文の全文（docs/関数ごとの説明_watch.md）を読んで書いた。読み取り・照合などほかのフォルダの部品の動きは、その部品のコードを読んで確かめた範囲だけを書いている

【用語の※注釈】
※1 見張り：未分類フォルダを一定の間隔で見て、PDFが来たら読むプログラム（入口は karimen/watcher.py）。
※2 未分類フォルダ：FAX・スキャンのPDFが置かれるフォルダ。見張りが見る唯一の入口。下のフォルダの中も見る。
※3 PDF：紙を画像にして1つのファイルにまとめた物。ここでは仮メン（レースの数日前に届く、出走予定の選手の一覧表）のFAX。
※4 OCR：画像に写った文字を読み取って、文字のデータにすること。
※5 CSV：「,」で区切った表のファイル。Excel で開ける。
※6 台帳：台帳フォルダの 台帳.csv。PDFを1本読むたびに1行（受付日時・元のファイル・指紋・状態・確定と要確認の数など13列）を足す。
※7 記録（ログ）：何をしたか・何が起きたかを時刻つきで書き残したもの。人が読む 記録_日付.txt と、プログラムが読む 記録_日付.jsonl の2つを同じ中身で書く。
※8 指紋（ハッシュ）：ファイルの中身から計算した短い値。1文字でも違えば値が変わるので、同じ中身かを見分けられる。
※9 WSL：Windows の中で Linux（Ubuntu）を動かす仕組み。見張りはその中で動く。
※10 loguru：記録を書き出す Python の部品。
※11 Tesseract：整理番号（あっせん表で選手ごとに振られた番号）を読む、3人目の読み手の部品。
※12 開催場マスタ：開催場（レースを行う競輪場）の正式名・書き方の違い・FAXの送り元の番号をまとめた表。
※13 例外：プログラムの途中で「これ以上続けられない」ことが起きたときに投げる知らせ。受け止めないとプログラムが止まる。このフォルダのファイルは、2026-10-19 から try / except を使わず、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物）で受け止め、受け止めた後に起きた例外には chained で最初の失敗の道筋をつなぐ。受け止めた所ごとに、何をしていて・どこで・なぜ・どう続けたか・次にすることを記録に出す
※14 クラス：値と、その値を使う関数をひとまとめにした型。クラスから作った1つ1つの物を、その物の「寿命」のあいだ使う。

［このフォルダのファイル］

| ファイル | 行数 | 何のためか |
|:--|--:|:--|
| karimen/watch/__init__.py | 1 | フォルダの説明の1行だけ（処理は無い） |
| karimen/watch/loop.py | 157 | 見張りの本体 Watcher。起動の順番どおりに準備し、止めるまで「名簿の確かめ → 置き直し → 未分類を1回見る → 待つ」をくり返す。手が空いた回にメモリが目安を超えていれば、止めた記録を出して終わる（起動.bat が起動し直す。2026-11-04） |
| karimen/watch/startup.py | 337 | 起動の準備。例外の仕掛け・二重起動の鍵・起動の記録（版・空きメモリが分からないときは理由も。2026-10-19。前回の止まり方を返す。2026-11-04）・名簿.csv が今日作った物か（2026-11-04）・名簿の準備・読み取りと照合とAIの部品の準備（開催場マスタの確かめは venue_check.py から読み込んで呼べるようにしている） |
| karimen/watch/venue_check.py | 74 | 起動のときの開催場マスタの確かめ（使えない・UTF-8 でないなら理由と対処を出して止める。場とFAXの番号の数・重なりの知らせ）。2026-10-19 startup.py から分けた |
| karimen/watch/intake.py | 345 | 未分類フォルダを1回見て、書き終わったPDFを小さい順に1本ずつ読ませる。消えた・開けない・壊れた・失敗したPDFの扱い（開けなかった回数・分を、読み始め・消えた・壊れたの行に足す。2026-10-19）。時間とメモリの注意は intake_health.py から受け継ぐ |
| karimen/watch/intake_health.py | 76 | 処理の重さの注意（PDF1本の秒・見張りの使用メモリが目安を超えたら「注意」）。Intake が受け継いで使う。2026-10-19 intake.py から中身を変えずに移した。見張りが自分で終わって起動し直してよいかを決める recycle_why（2026-11-04） |
| karimen/watch/process_pdf.py | 336 | PDF1本の処理 PdfProcessor。受付控えへ写し、ページごとに読み取り・照合をして結果の CSV を置く（AIの確かめは最後のページで1回だけ。2026-10-28）。置けない結果の CSV のやり直しと置き直し。ページごとの記録は page_log.py の関数を呼んで出す。読めなかった画像を場所ごとに「注意」で記録に出す（image_unread。2026-10-19） |
| karimen/watch/page_log.py | 142 | ページごとの記録（1ページの結果の行・人が確かめる行・後ろのページの照合で変わったページの行・控えが読めなかったページの数）。2026-10-19 process_pdf.py から分けた |
| karimen/watch/mediation_log.py | 175 | 整理番号のマスタ（あっせんの表）の記録（起動・入れ替え・ページごとの照らした数・照合を飛ばしたページ）。2026-10-22 |
| karimen/watch/check_text.py | 297 | 記録の「人が確かめる」の文を作る（紙のどこ・何と読んだか・なぜ・紙の何を見るか。R番号の確かめ待ちの文。2026-10-17 足した）。控えが読めなかった例外は呼ぶ側（page_log.py）へ渡す（2026-10-19） |
| karimen/watch/base/__init__.py | 1 | 土台のフォルダの説明の1行だけ（処理は無い） |
| karimen/watch/base/config.py | 107 | 見張りの設定 WatchConfig（フォルダの場所・間隔・待ちと回数・注意の目安・起動し直しのメモリの目安。2026-11-04）と、起動のときにフォルダに書けるかの確かめ |
| karimen/watch/base/log.py | 326 | 記録の書き出し Recorder（画面・記録_日付.txt・記録_日付.jsonl。2026-10-19 から部品の表示と受け止めた失敗を書く 詳しい記録_日付.log も）、落ちたときの記録、古い記録の片付け、版・メモリ・前回の止まり方（2026-11-04 から「メモリが多いので起動し直した」も見分ける） |
| karimen/watch/base/ledger.py | 153 | 台帳 Ledger（書けない行は貯めて書き足す。1回目で書けずやり直しで書けたときは「注意」。2026-10-19）、指紋、PDFの終わりの印の確かめ、読込済への移動 |
| karimen/watch/base/roster_daily.py | 140 | 名簿の毎日の作り直し RosterDaily（名簿づくりを裏で動かし、終わったら読み直す。古い・無い名簿を知らせる） |

【起動から1本読み終わるまでの流れ】

```text
起動.bat → watcher.py（設定.json を読み、WatchConfig を作り、フォルダに書けるかを確かめる）
   ↓
watch/loop.py  Watcher.run
   ├ 記録の出し先を用意（base/log.py  Recorder.setup）
   ├ 例外・落ちたとき・画面を閉じたときの仕掛け（startup.py  install_handlers）
   ├ 二重起動の鍵（take_lock）→ 起動の行と前回の止まり方（log_start）→ 古い記録を消す
   ├ 開催場マスタの確かめ（venue_check.py  check_venues。使えなければ止める）
   ├ 名簿の準備（prepare_roster。読めるまで待つ）
   ├ 読み取りと照合の部品の準備（prepare_parts → PdfProcessor）
   └ 名簿の作り直しを裏で始める（前回がメモリのための起動し直しで、名簿が今日作った物なら飛ばす。2026-11-04） → 台帳を読む（Ledger・Intake）
   ↓
くり返し（止めるまで。または手が空いた回にメモリが目安を超えるまで）
   ├ 名簿の確かめ（base/roster_daily.py  RosterDaily.tick）
   ├ 書けなかった台帳の行・置けなかった結果の CSV を置き直す
   ├ 未分類フォルダを1回見る（intake.py  Intake.scan_once）
   │    生存.txt を書く → 新しいPDFを小さい順に集める → 少しあけて（既定3秒）書き終わりを確かめる
   │    → 指紋 → PDF1本の処理（process_pdf.py  PdfProcessor.process）
   │         受付控えへ写す → ページごとに 読み取り → R番号の確かめ読み → 照合 → AIの確かめ → ページの記録（page_log.py。文は check_text.py）→ 結果の CSV を置く
   │    → 読込済へ移す → 台帳に1行 → 記録に終わりの行
   ├ 手が空いた回に使用メモリが目安（既定 2048MB）を超えていれば、止めた記録を出して終わる（intake_health.py  recycle_why。
   │    入口 watcher.py が終了コード 75 で終え、起動.bat が起動し直す。2026-11-04）
   └ 何か読んだ直後は既定1秒、そうでなければ既定5秒待つ
```

====

## (1) karimen/watch/__init__.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

「このフォルダは見張りの部品の置き場」という説明の1行だけが書いてあります。Python では、フォルダに __init__.py があると、そのフォルダを部品のまとまり（パッケージ）として読み込めます。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

・定数・クラス・関数は無い。説明の文（docstring）だけ
・副作用は無い（読み込んでも何も動かない）

### コードの全部の行（上から順に）

このファイルの 1行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの全部（説明の1行だけ）】（1行目）

```python
# フォルダの説明の文（docstring：「"""」で囲んだ説明の文字）だけの1行。見張りの部品のフォルダで、2026-10-08 に watcher.py から分けた。入口は今までどおり watcher.py
"""見張りの部品（2026-10-08 構成の作り直しで watcher.py から分けた）。入口は今までどおり watcher.py"""
```

====

## (2) karimen/watch/loop.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

見張りの「司令塔」です。起動したときに、決まった順番で準備（記録の用意・二重起動の防止・開催場マスタと名簿の確かめ・読み取りの部品の立ち上げ）をして、そのあとは Ctrl+C を押すか画面を閉じるまで、同じことを何度もくり返します。

くり返しの1回でやること
・名簿の確かめ（毎朝の作り直し・新しい名簿への入れ替え・古い名簿の知らせ）
・前の回に書けなかった台帳の行と、置けなかった結果の CSV を置き直す（Excel で開いていた等）
・未分類フォルダを1回見て、書き終わったPDFを1本ずつ読む
・起動してから1本でも読んだ後の、手が空いた回（何も読まず、置けていない物も無い回）に、見張りの使用メモリが目安（設定の「見張りの起動し直し_MB」。既定 2048MB）を超えていれば、止めた記録を出して終わる。起動.bat がそれを見て、見張りを起動し直す（2026-11-04）
・少し待つ（何か読んだ直後は既定1秒、そうでなければ既定5秒）

途中で思わぬエラーが起きても、見張りは止まらず「異常」を記録に残して次の回へ進みます。記録の文には、何をしていてエラーになったか・どう続けたか・続くときに現場がすること（記録_日付.jsonl の trace を開発者に渡す）を書きます。止まるのは、手で止めたとき（Ctrl+C・画面を閉じる・止める合図）と、手が空いた回にメモリが目安を超えたとき（このときは起動.bat が起動し直す）の2つです。

2026-11-04 から、メモリのために自分で終わる動きを足しました。紙を読むたびに見張りの使用メモリが積み上がって減らず（11/4 の記録で 1.3GB から 3.2GB。50分読まなくても 3.1GB のまま）、長く回すと上限 4,500MB に届くためです。起動し直した後は、名簿.csv が今日作った物なら、起動のときの名簿の作り直し（約380秒かかる）を飛ばします。

2026-10-19 から、失敗の受け止めは try / except でなく、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物）で行います。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

【定数】
・RECYCLE_EXIT = 75：見張りがメモリのために自分で終わったときの終了コード（2026-11-04）。入口 watcher.py が、Watcher.recycle が True のときにこの番号で終える。起動.bat はこの番号のときだけ最初に戻って起動し直す

【クラス Watcher】寿命：起動から終わりまで（入口 watcher.py が1つ作って run を呼ぶ）

| 名前 | 中身 |
|:--|:--|
| settings | 設定.json の中身（common/config.py の Settings） |
| cfg | 見張りの設定（base/config.py の WatchConfig） |
| stop_why | 止めた理由の文。はじめは「手で止めた」。画面を閉じた・止める合図のときは startup.py の _stop が「画面を閉じた・止める合図」に書き換える。メモリのために自分で終わるときは recycle_why が返した文（「メモリが多いので起動し直す（nMB・目安 nMB）」）になる |
| recycle | 手が空いた回にメモリが目安を超えて、自分で終わったか（2026-11-04）。はじめは False。入口 watcher.py が run の後に見て、True なら終了コード RECYCLE_EXIT で終える |

【関数】
・__init__(settings, cfg)：覚えるだけ。副作用なし
・run()：起動の準備をして、手で止めるか、手が空いた回にメモリが目安を超えるまで戻らない。副作用は、記録の出し先の入れ替え（loguru の設定）・例外とシグナルの仕掛けの差し替え・鍵のファイル（.見張り中.lock）の作成・名簿づくりの別の処理の起動・生存.txt や台帳や結果の CSV の書き込み（呼んだ部品が行う）
・run の中で作る物：rec（Recorder）・lockf（鍵のファイル。終わるまで持つ）・last_stop（前回の止まり方。startup.log_start が返す。2026-11-04）・venues（開催場マスタ）・daily（RosterDaily）・roster（名簿）・proc（PdfProcessor）・ledger（Ledger）・ws（Intake）。どれも run が終わるまで使う
・起動のときの名簿の作り直し（2026-11-04）：前回の止まり方が RECYCLED（base/log.py の「メモリが多いので起動し直した」）で、startup.roster_made_today が名簿.csv を今日作った物と答えたときは、daily.start を呼ばず、「起動し直しの後で、名簿は今日作った物なので、起動のときの名簿の作り直しは飛ばした」（ev=roster_skip）を出す。それ以外は今までどおり裏で作り直す。毎日の定時の作り直しは、どちらでも今のまま動く

【メモリのために自分で終わる動き（2026-11-04）】
・繰り返しの1回ごとに、1回見た後・待つ前で、intake_health.py の recycle_why に、未分類を見る物（ws）・台帳（ledger）・PDF1本を読む物（proc）・名簿の毎日の作り直し（daily）・今の使用メモリ（base/log.py の mem_used_gb。GB）・目安（cfg.recycle_mb）を渡す
・recycle_why が文を返したら、stop_why をその文に、recycle を True にして、_log_stop で最後の行を「見張りを止めた（その文）」（ev=watch_recycle）として出し、繰り返しを抜ける。次の起動では、記録の最後の出来事が watch_recycle なので、前回の止まり方が「メモリが多いので起動し直した」になる
・recycle_why が None を返したら（目安以下・何か読んだ・置けていない物がある・名簿の作り直しが走っている等）、今までどおり待って次の回へ進む

【失敗の受け止め方（2026-10-19 から catch）】
・形は startup.py と同じ：受け止めた失敗を入れる空の一覧 caught を繰り返しの1回ごとに1つ作り、with catch(種類, caught.append): の中で失敗しうる処理をする。指定した種類の失敗が起きたら、そこで処理を抜けて一覧に入る。その後 if caught: で、入っていれば caught.pop()（一覧から取り出し、一覧を空に戻す）を e として記録を出す。一覧を空に戻すので、同じ caught を次の受け止めにも使える
・if caught: の中は with chained(e): で包む。記録を出す中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ
・daily.tick の失敗（Exception）：「異常」（ev=roster_error。名簿は今のまま使う・対処）を出して続ける
・ledger.flush_pending・proc.retry_pending の失敗（Exception）：「異常」（ev=retry_error。次の回にもう一度置き直す・対処）を出して続ける
・ws.scan_once の KeyboardInterrupt と Exception を1つの catch で受け止める。KeyboardInterrupt なら _log_stop で「見張りを止めた」（ev=watch_stop）を出して繰り返しを抜ける。そのほかの失敗なら「異常」（ev=watch_error。止まった工程・ページ・対処）を出して続ける
・待っている間の KeyboardInterrupt：_log_stop で「見張りを止めた」を出して抜ける
・_log_stop の ev（2026-11-04）：最後の行の出来事の名前を受け取る。既定は watch_stop（手で止めた）。メモリのために自分で終わるときは watch_recycle を渡す。次の起動が前回の止まり方を見分けるのに使う
・_log_stop（2026-10-20）：止めるときに、台帳.csv に書けていない行（ledger.pending）・置けていない結果の CSV（proc.pending_out と置き直しの回数 proc.pending_fails）・読込済へ移せていない元のPDF（ws.to_move）・開けなかったPDF（ws.unopened）が残っていれば、先に「注意」の1行（ev=stop_left。何が・回数・最後の理由・対処）を出してから「見張りを止めた」を出す。前は黙って捨てていた。置く動きは変えない。次の起動の「前回の止まり方」は記録の最後の出来事で決めるので、「見張りを止めた」を必ず最後にする
・詳しいエラー（trace）は、どれも traceback.format_exception(e) で受け止めた例外の道筋を文字にし、最後の2000文字だけを残す
・名簿の確かめ・置き直しの catch は Exception だけを受け止めるので、そこで手で止めた（KeyboardInterrupt）ときは受け止めずに外へ上がり、run が終わって、起動の準備の仕掛け（startup.py の _fatal）が「見張りを止めた（起動の途中で止めた理由）」（ev=watch_stop）を記録する

### コードの全部の行（上から順に）

このファイルの 157行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み・定数）】（1〜28行目）

```python
# ファイルの説明の1行目。見張りの起動と繰り返しのファイル（2026-10-08 に watcher.py から分け、2026-10-09 に起動の準備を startup.py へ分けた）
"""見張りの起動と繰り返し（2026-10-08 構成の作り直しで見張り（watcher.py）から分けた。2026-10-09 起動の準備を watch/startup.py、
# 説明の2行目。名簿の毎日の作り直しを roster_daily.py、未分類を1回見る処理を intake.py へ分けた。中身と順番は変えていない
名簿の毎日の作り直しを watch/base/roster_daily.py、未分類を1回見る処理を watch/intake.py へ分けた。中身と順番は変えていない。
# 説明の3行目。設定と状態・記録・台帳・名簿の毎日の作り直しを watch/base/ へ移し、2026-10-10 に Watcher にまとめた
2026-10-09 設定と状態・記録・台帳・名簿の毎日の作り直しを watch/base/ へ。2026-10-10 Watcher にまとめた）。
# 説明の4行目。起動の順番の前半：記録の出し先 → 例外の仕掛け → 二重起動の鍵 → 起動の記録 → 古い記録を消す → 開催場マスタの確かめ → 名簿の準備 → 部品の準備
・起動：記録の出し先 → 例外の仕掛け → 二重起動の鍵 → 起動の記録 → 古い記録を消す → 開催場マスタの確かめ → 名簿の準備 → 部品の準備 →
# 説明の5行目。起動の順番の後半：名簿の作り直しを裏で始める（2026-11-04 から、前回が起動し直しで名簿が今日作った物なら飛ばす） → 台帳を読む
  名簿の作り直しを裏で始める（2026-11-04 前回が起動し直しで、名簿が今日作った物なら飛ばす） → 台帳を読む
# 説明の6行目。繰り返しの順番の前半：名簿の確かめ → 書けなかった台帳の行と結果を置き直す → 未分類フォルダを見て1本ずつ読む
・繰り返し：名簿の確かめ → 書けなかった台帳の行と結果を置き直す → 未分類フォルダを見て、書き終わったPDFを1本ずつ読む →
# 説明の7行目。繰り返しの順番の後半：（2026-11-04 から、手が空いてメモリが目安を超えていれば、止めた記録を出して終わる） → 少し待つ
  （2026-11-04 手が空いてメモリが目安を超えていれば、止めた記録を出して終わる） → 少し待つ"""

# os（ファイルの名前を取り出す部品）を読み込む（import：別の部品をこのファイルで使えるようにすること。2026-10-20 止めるときに残ったPDFの名前を出すため）
import os
# time（待つ部品）を読み込む
import time
# datetime（日付と時刻を扱う部品）を読み込む
import datetime
# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む
import traceback
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19）
from common.catch import catch, chained
# 前回の止まり方の文 RECYCLED（「メモリが多いので起動し直した」。2026-11-04）と、記録を書く Recorder と、場所を Windows の書き方にする winpath を読み込む（winpath は 2026-10-20 止めるときに残った結果の置く先を出すため）
from watch.base.log import RECYCLED, Recorder, winpath
# 台帳の Ledger を読み込む
from watch.base.ledger import Ledger
# 名簿の毎日の作り直しの RosterDaily を読み込む
from watch.base.roster_daily import RosterDaily
# 起動の準備のファイル startup.py を読み込む（中の関数を startup.名前 で呼ぶ）
from watch import startup
# 未分類フォルダを1回見る Intake を読み込む
from watch.intake import Intake
# 見張りが自分で終わって起動し直してよいかを決める recycle_why を、intake_health.py から読み込む（2026-11-04）
from watch.intake_health import recycle_why
# 記録と環境の情報のファイル base/log.py を sysinfo という名前で読み込む（今の使用メモリ mem_used_gb を見て、起動し直すかを決めるため。2026-11-04）
from watch.base import log as sysinfo  # 使用メモリ（起動し直すかを決める）
# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の3行を読み込む（動かすときは読み込まない）
if TYPE_CHECKING:
    # 設定.json の中身の Settings（型の注釈だけに使う）
    from common.config import Settings
    # 見張りの設定の WatchConfig（型の注釈だけに使う）
    from watch.base.config import WatchConfig
    # PDF1本を読む PdfProcessor（型の注釈だけに使う。2026-10-20 止めるときに置けていない結果を見るため）
    from watch.process_pdf import PdfProcessor

# 定数 RECYCLE_EXIT。見張りがメモリのために自分で終わったときの終了コード 75（2026-11-04。入口 watcher.py がこの番号で終え、起動.bat はこの番号のときだけ最初に戻って起動し直す）
RECYCLE_EXIT = 75  # 2026-11-04 見張りがメモリのために自分で終わったときの終了コード。起動.bat はこの番号のときだけ最初に戻って起動し直す
```

【クラス Watcher（見張り）と、その関数 __init__】（31〜42行目）

```python
# 見張りのクラス Watcher の始まり（クラス：値と関数をひとまとめにした型）
class Watcher:
    # クラスの説明の1行目。起動の準備をして、手で止める（Ctrl+C・画面を閉じる）まで未分類フォルダを見続ける。寿命は起動から終わりまで
    """見張り。起動の準備をして、手で止める（Ctrl+C・画面を閉じる）まで未分類フォルダを見続ける。寿命：起動から終わりまで
    # 説明：settings は設定.json（Settings）、cfg は見張りの設定（WatchConfig）
    ・settings：設定.json（Settings）。cfg：見張りの設定（WatchConfig）
    # 説明：stop_why は見張りを止めた理由。Ctrl+C は「手で止めた」。画面を閉じた・止める合図のときは、起動の準備の仕掛けが書き換える
    ・stop_why：見張りを止めた理由（Ctrl+C は「手で止めた」。画面を閉じた・止める合図は、起動の準備の仕掛けが書き換える）
    # 説明：recycle は、手が空いた回にメモリが目安を超えて、自分で終わったか（2026-11-04 足した）
    ・recycle：手が空いた回にメモリが目安を超えて、自分で終わったか（2026-11-04）"""

    # 物を作るときに1回だけ動く関数 __init__ の始まり。settings と cfg を受け取る
    def __init__(self, settings: 'Settings', cfg: 'WatchConfig') -> None:
        # 関数の説明の1行。設定を覚えるだけ。部品は run の中で、記録の出し先を用意してから作る
        """設定を覚える（部品は run の中で、記録の出し先を用意してから作る）"""
        # 設定.json の中身を覚える（self. の付いた名前は、この物が持ち続ける値）
        self.settings = settings
        # 見張りの設定を覚える
        self.cfg = cfg
        # 止めた理由は、はじめ「手で止めた」にしておく
        self.stop_why = '手で止めた'
        # 自分で終わったかの印は、はじめ False（まだ）にしておく（2026-11-04。入口 watcher.py が run の後に見て、True なら起動し直しの終了コードで終える）
        self.recycle = False
```

【クラス Watcher の関数 run（起動の準備）】（44〜65行目）

```python
    # 関数 run の始まり。見張りの本体
    def run(self) -> None:
        # 関数の説明の1行。見張りを始める。手で止める（Ctrl+C・画面を閉じる）か、手が空いた回にメモリが目安を超えるまで戻らない（後半は 2026-11-04 足した）
        """見張りを始める。手で止める（Ctrl+C・画面を閉じる）か、手が空いた回にメモリが目安を超えるまで戻らない"""
        # 見張りの設定を短い名前 cfg に入れる
        cfg = self.cfg
        # 記録の出し先を settings/logging.json のとおりに用意し、記録を書く部品 rec を作る
        rec = Recorder.setup(cfg.book_dir)  # 記録の出し先を用意する（settings/logging.json のとおり。2026-10-08 loguru に替えた）
        # 例外・落ちたとき・画面を閉じた／止める合図を記録に残す仕掛けを入れる
        startup.install_handlers(self, rec)
        # 二重起動の鍵を取る（もう動いていれば、ここで終わる）。鍵のファイル lockf は、見張りが終わるまで持ち続ける（手放すと鍵が外れる。行末の noqa: F841 は「使っていない名前」の注意を出さない、書き方を調べる道具への印）
        lockf = startup.take_lock(cfg, rec)  # noqa: F841  見張りが終わるまで持つ（手放すと鍵が外れる）
        # 起動の行（版・空きメモリ・見るフォルダ）と、前回の止まり方を記録に出し、前回の止まり方（理由の文と最後に動いていた時刻の組。分からなければ None）を last_stop に入れる（2026-11-04 下の名簿の作り直しを飛ばすかに使う）
        last_stop = startup.log_start(cfg, rec)
        # 古い記録を消す（起動時）
        rec.cleanup()  # 古い記録を消す（起動時）
        # 開催場マスタを読んで確かめる（使えなければ、ここで止まる。名簿を待つより前に）
        venues = startup.check_venues(self.settings, rec)
        # 名簿の毎日の作り直しの部品を作る
        daily = RosterDaily(cfg, rec)
        # 名簿を用意する（無ければ作る・読めなければ前回の名簿・それも無ければ読めるまで待つ）
        roster = startup.prepare_roster(cfg, daily, rec)
        # 読み取りと照合の部品を立ち上げ、PDF1本の処理の部品 proc を作る
        proc = startup.prepare_parts(cfg, self.settings, roster, venues, rec)
        # 前回の止まり方が「メモリが多いので起動し直した」（RECYCLED）で、名簿.csv が今日作った物なら（2026-11-04）
        if last_stop and last_stop[0] == RECYCLED and startup.roster_made_today(cfg.roster_file):
            # 2026-11-04 起動し直しのたびに名簿を作り直さない（毎朝のバックアップから約380秒かかる）。毎日の定時の作り直しは今のまま動く
            # 起動のときの名簿の作り直しを飛ばしたことを、名簿.csv の場所（Windows の書き方）と一緒に記録に出す（工程は「名簿」、出来事の種類は roster_skip）
            rec.log(f'起動し直しの後で、名簿は今日作った物なので、起動のときの名簿の作り直しは飛ばした: {winpath(cfg.roster_file)}', 工程='名簿', 対象='', ev='roster_skip')
        # そうでなければ（はじめての起動・手で止めた後・前の日の名簿など。今までどおり）
        else:
            # 起動時に名簿を作り直す（裏で動かし、終わりは待たない。終わったら毎回の確かめで読み直す）
            daily.job = daily.start()  # 起動時に名簿を作り直す（裏で。終わったら読み直す）
        # 今の時刻が毎日の更新時刻以後なら、今日の定時の分は起動時の分で済んだことにする（そうでなければ None＝まだ。定時に始める）
        daily.sched = datetime.date.today() if datetime.datetime.now().strftime('%H:%M') >= cfg.roster_time else None  # 今日の定時の分は起動時の分で済ませる

        # 台帳の部品を作る（ほかのソフトが開いていて書けない行は貯めて、次の回に書き足す）
        ledger = Ledger(cfg.ledger_file, rec)  # 台帳（ほかのソフトが開いていて書けない行は貯めて、次の回に書き足す。2026-10-10）
        # 未分類フォルダを見る部品を作る。前に読んだPDFの指紋（台帳から読む）など、繰り返しのあいだ覚えておく物を持つ
        ws = Intake(cfg, ledger, proc.process, rec)  # 見張りが繰り返しのあいだ覚えておく物
        # 起動してから1本でも読んだかの印を「まだ読んでいない」で始める（読んでいなければ起動し直さない。2026-11-04 起動直後に目安を超える設定で起動し直しが続かないため）
        read_any = False  # 2026-11-04 起動してから1本でも読んだか（読んでいなければ起動し直さない。recycle_why）
```

【クラス Watcher の関数 run（見張りの繰り返し）】（67〜128行目）

```python
        # ここから見張りの繰り返し（while True：止められるまでずっと繰り返す）
        while True:
            # 「この回に何か読んだか」の印を戻す
            ws.did = False
            # 2026-10-19 try/except をなくす（精髄 04 I15）。名簿の確かめ・置き直し・1回見るの失敗は共通の catch が受け、下で理由・道筋・対処を記録して続ける。
            # 記録の中で別の例外が起きても、道筋に受けた失敗をつなぐ（chained）。1回見る・待つの間に手で止めた（KeyboardInterrupt）ときは止めた記録を出して終わる
            # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親。KeyboardInterrupt も入れられるように、この型にしている）
            caught: list[BaseException] = []
            # ここから下の1行の、思わぬ失敗（Exception：ほとんどすべての例外の親）を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方
            with catch(Exception, caught.append):
                # 名簿の確かめ（名簿づくりの終わりを拾う・定時に始める・置き換わった名簿を読み直す・古すぎる名簿を知らせる）
                daily.tick(roster, proc.judge)
            # 失敗を受け止めていれば
            if caught:
                # 受け止めた失敗を一覧から取り出して e に入れる（pop：一覧の最後の物を取り出して消す。一覧が空に戻るので、下の受け止めにも同じ caught を使える）
                e = caught.pop()
                # 下の記録を出す中でまた例外が起きたら、その道筋に e の道筋をつなぐ（chained。道筋を減らさないため）
                with chained(e):
                    # 「異常」の記録を出す。ここから記録の中身
                    rec.log(
                        # 文：名簿の確かめでエラー（読み取りは続ける。名簿は今のまま使う）、エラーの種類と中身、対処は続くときに記録_日付.jsonl の trace を開発者に渡す
                        f'名簿の確かめでエラー（読み取りは続ける。名簿は今のまま使う）: {type(e).__name__}: {e}。対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
                        # 区分は「異常」
                        区分='異常',
                        # 工程は「名簿」
                        工程='名簿',
                        # 対象（PDFの名前）は空
                        対象='',
                        # 出来事の種類は roster_error
                        ev='roster_error',
                        # 受け止めた例外の道筋を文字にしてつなぎ、最後の2000文字を入れる（traceback.format_exception は、例外がどこで起きたかの道筋を文字の一覧にする関数）
                        trace=''.join(traceback.format_exception(e))[-2000:],
                    # 記録の呼び出しの閉じかっこ。見張りは止めずに次へ進む
                    )
            # ここから下の2行の、思わぬ失敗を受け止めて caught に足す
            with catch(Exception, caught.append):
                # 前の回に書けなかった台帳の行と結果の CSV を置き直す（Excel で開いていた等。2026-10-10）
                # 前の回に書けなかった台帳の行を書き足す（1回だけ試す）
                ledger.flush_pending()
                # 前の回に置けなかった結果の CSV を置き直す
                proc.retry_pending()
            # 失敗を受け止めていれば
            if caught:
                # 受け止めた失敗を取り出して e に入れる（一覧は空に戻る）
                e = caught.pop()
                # 下の記録を出す中でまた例外が起きたら、その道筋に e の道筋をつなぐ
                with chained(e):
                    # 「異常」の記録を出す。ここから記録の中身
                    rec.log(
                        # 文：書けなかった台帳・結果の置き直しでエラー（読み取りは続ける。次の回にもう一度置き直す）、エラー、対処
                        f'書けなかった台帳・結果の置き直しでエラー（読み取りは続ける。次の回にもう一度置き直す）: {type(e).__name__}: {e}。対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
                        # 区分は「異常」
                        区分='異常',
                        # 工程は「結果」
                        工程='結果',
                        # 対象は空
                        対象='',
                        # 出来事の種類は retry_error
                        ev='retry_error',
                        # 受け止めた例外の道筋の最後の2000文字
                        trace=''.join(traceback.format_exception(e))[-2000:],
                    # 記録の呼び出しの閉じかっこ。見張りは止めずに次へ進む
                    )
            # ここから下の1行の、手で止めた（KeyboardInterrupt：Ctrl+C のときに Python が起こす例外。画面を閉じた・止める合図も、起動の準備の仕掛けがこれに変える）と、思わぬ失敗（Exception）の両方を受け止めて caught に足す（( ) で2つの種類を並べる書き方）
            with catch((KeyboardInterrupt, Exception), caught.append):
                # 未分類フォルダを1回見て、書き終わったPDFを1本ずつ読む
                ws.scan_once()
            # 受け止めた失敗が、手で止めた（KeyboardInterrupt）なら（isinstance：その種類の物かを調べる関数）
            if caught and isinstance(caught[0], KeyboardInterrupt):
                # 見張りを止めた記録を出す（下の _log_stop。置けていない物があれば先に「注意」の1行、最後に「見張りを止めた」（watch_stop）。次の起動で「前回は手で止めた」と分かる）。行末のメモは 2026-10-20 の直し
                self._log_stop(rec, ledger, proc, ws)  # 2026-10-20 置けていない物があれば先に出す
                # 繰り返しを抜ける（break）。run が終わり、見張りが終わる
                break
            # そのほかの失敗を受け止めていれば
            if caught:
                # 受け止めた失敗を取り出して e に入れる（一覧は空に戻る）
                e = caught.pop()
                # 下の記録を出す中でまた例外が起きたら、その道筋に e の道筋をつなぐ
                with chained(e):
                    # 「異常」の記録を出す。ここから記録の中身
                    rec.log(
                        # 文：見張りの中でエラー（見張りは続ける）、止まった工程（記録の「今どこ」の stage。無ければ「-」）、エラー、対処は記録_日付.jsonl の trace を開発者に渡す
                        f'見張りの中でエラー（見張りは続ける）。工程: {rec.where["stage"] or "-"}。エラー: {type(e).__name__}: {e}。対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
                        # 区分は「異常」
                        区分='異常',
                        # 工程は「見張り」
                        工程='見張り',
                        # ページは、止まったときのページ
                        ページ=rec.where['page'],
                        # 出来事の種類は watch_error
                        ev='watch_error',
                        # 受け止めた例外の道筋の最後の2000文字
                        trace=''.join(traceback.format_exception(e))[-2000:],
                    # 記録の呼び出しの閉じかっこ。見張りは止めずに次へ進む
                    )
            # 2026-11-04 手が空いた回にメモリが目安を超えていたら、止める記録を出して終わる（起動.bat が起動し直す）。
            # 紙を読むたびにメモリが積み上がって減らず、長く回すと上限 4,500MB に届くため。置けていない物が残る回は起動し直さない（recycle_why）
            # この回に読んでいれば、起動してから1本でも読んだかの印を立てる（一度立てたら、この起動の間は立てたまま）
            read_any = read_any or ws.did
            # 起動し直してよいかを recycle_why に聞く（未分類を見る物・台帳・PDF1本を読む物・名簿の毎日の作り直し・今の使用メモリ（GB）・目安の MB・起動してから読んだかを渡す）。よければ訳の文、だめなら None が why_ に入る
            why_ = recycle_why(ws, ledger, proc, daily, sysinfo.mem_used_gb(), cfg.recycle_mb, read_any)
            # 起動し直してよければ
            if why_:
                # 止めた理由を訳の文に、自分で終わったかの印を True にする（入口 watcher.py がこの印を見て、起動し直しの終了コードで終える）
                self.stop_why, self.recycle = why_, True
                # 見張りを止めた記録を出す。最後の行の出来事の種類は watch_recycle（次の起動で「前回はメモリが多いので起動し直した」と分かる）
                self._log_stop(rec, ledger, proc, ws, ev='watch_recycle')
                # 繰り返しを抜ける。run が終わり、入口 watcher.py が終了コード 75 で終える
                break
            # ここから下の1行の、待っている間の手で止めた（KeyboardInterrupt）を受け止めて caught に足す
            with catch(KeyboardInterrupt, caught.append):
                # 待つ。何か読んだ直後は短く（既定1秒）、そうでなければ見張りの間隔（既定5秒）。行末のメモのとおり、読んでいる間に届いたPDFを待たせない
                time.sleep(cfg.after_read_sec if ws.did else cfg.interval)  # 何か読んだ直後は、すぐ次を見る（読んでいる間に届いたPDFを待たせない）
            # 待っている間に手で止めていれば
            if caught:
                # 見張りを止めた記録を出す（上と同じ _log_stop）。行末のメモは 2026-10-20 の直し
                self._log_stop(rec, ledger, proc, ws)  # 2026-10-20 置けていない物があれば先に出す
                # 繰り返しを抜ける。見張りが終わる
                break
```

【クラス Watcher の関数 _log_stop（見張りを止めた記録）】（130〜157行目）

```python

    # 関数 _log_stop の始まり。記録（rec）・台帳（ledger）・PDF1本を読む物（proc）・未分類を見る物（ws）と、最後の行の出来事の名前 ev（省くと watch_stop。2026-11-04 足した）を受け取る
    def _log_stop(self, rec: Recorder, ledger: Ledger, proc: 'PdfProcessor', ws: Intake, ev: str = 'watch_stop') -> None:
        # 関数の説明の1行。見張りを止めた記録を出す。まだ置けていない物と開けなかったPDFが残っていれば、先に「注意」の1行で出す
        """見張りを止めた記録を出す。台帳・結果・読込済へまだ置けていない物と、開けなかったPDFが残っていれば、先に「注意」の1行で出す"""
        # 2026-11-04 最後の行の出来事の名前を ev で受ける（起動し直すときは watch_recycle。次の起動が前回の止まり方を見分けるのに使う）
        # 直した日付と理由のコメントの1行目（前は止めるときに残っていた物を黙って捨てていた。台帳の行と結果はメモリにだけ持つので、止めると置かれない）
        # 2026-10-20 前は止めるときに残っていた物を黙って捨てていた（台帳の行と結果はメモリにだけ持つので、止めると置かれない）。
        # 2行目（置く動きは変えず、記録だけ足す。次の起動の「前回の止まり方」は記録の最後の出来事で決めるので、「見張りを止めた」の行を必ず最後にする）
        # 置く動きは変えず、何が残ったか・現場がすることを記録に足す。前回の止まり方は記録の最後の出来事で決めるので、見張りを止めた行を必ず最後にする
        # 残った物の文を入れる空の一覧を作る
        left: list[str] = []
        # 台帳.csv に書けていない行があれば
        if ledger.pending:
            # 行の数と、書けなかった回数を足す（この行は台帳に残らない）
            left.append(f'台帳.csv に書けていない行 {len(ledger.pending)}行（書けなかった回数 {ledger.fails}回。この行は台帳に残らない）')
        # 置けていない結果の CSV を1つずつ（out：置く先、src：置く元の作業フォルダの result.csv）
        for out, src in proc.pending_out.items():
            # 置き直しで置けなかった回数と最後の理由（数えていなければ 0回・空）
            n, why = proc.pending_fails.get(out, (0, ''))
            # 置く先・置く元・回数・最後の理由（あれば）を足す（場所は Windows の書き方）
            left.append(f'置けていない結果の CSV {winpath(out)}（元: {winpath(src)}。置き直しで置けなかった回数 {n}回' + (f'・最後の理由: {why}' if why else '') + '）')
        # 読込済へ移せていない元のPDFを1つずつ
        for p in ws.to_move:
            # 名前と、未分類に残るので次に起動したときにもう一度読むことを足す
            left.append(f'読込済へ移せていない元のPDF {os.path.basename(p)}（未分類に残るので、次に起動したときにもう一度読む）')
        # 開けなかったPDFを1つずつ（入れ物の中身は、最初に開けなかった時刻・回数・最後の理由）
        for p, (_, n, why) in ws.unopened.items():
            # 名前・回数・最後の理由と、次に起動したときにもう一度見ることを足す
            left.append(f'開けなかったPDF {os.path.basename(p)}（{n}回・最後の理由: {why}。未分類に残るので、次に起動したときにもう一度見る）')
        # 残った物が1つでもあれば
        if left:
            # 「注意」の記録を出す。ここから記録の中身
            rec.log(
                # 文の前半：見張りを止めたので、次の物は置かないまま終わる、と残った物を「／」でつないだ文と、対処（開いているソフトを閉じてから起動し直す）
                '見張りを止めたので、次の物は置かないまま終わる: ' + '／'.join(left) + '。対処: 結果の CSV・台帳.csv・PDF を開いているソフトを閉じてから見張りを起動し直す。'
                # 文の後半：置けていない結果の CSV は、元（作業フォルダの result.csv）を置く先へ写す（置き直しも同じ写し方なので、中身は同じ。読込済フォルダを使わない設定でも当てはまる）
                '置けていない結果の CSV は、元（作業フォルダの result.csv）を置く先へ写す（中身は同じ）',
                # 区分は「注意」（続けられずに残した物がある）
                区分='注意',
                # 工程は「終了」
                工程='終了',
                # 対象は空
                対象='',
                # 出来事の種類は stop_left
                ev='stop_left',
                # 書けていない台帳の行の数（jsonl だけに入る）
                rows=len(ledger.pending),
                # 置けていない結果の置く先の一覧（jsonl だけに入る）
                outs=list(proc.pending_out),
                # 読込済へ移せていない・開けなかったPDFの場所の一覧（jsonl だけに入る）
                pdfs=list(ws.to_move) + list(ws.unopened),
            # 記録の呼び出しの閉じかっこ
            )
        # 最後に「見張りを止めた（止めた理由）」を記録に出す（出来事の種類は受け取った ev。手で止めたときは watch_stop、メモリのために自分で終わるときは watch_recycle。2026-11-04）
        rec.log(f'見張りを止めた（{self.stop_why}）', 工程='終了', 対象='', ev=ev)
```

====

## (3) karimen/watch/startup.py

［コード・試験・記録で確かめた］（2026-10-19 の直しの分は、コードで確かめた）

### 何のためのファイルか（素人向け）

見張りが動き始めるときの「準備係」です。見張りの本体（loop.py）が、起動のときにここの関数を上から順に1回ずつ呼びます。

ここがすること
・思わぬエラーで止まったとき・画面を閉じたときにも、記録に「どう止まったか」を残す仕掛けを入れる
・見張りを2つ同時に動かさない（2つ目はすぐ終わる）。鍵のファイルそのものが使えないときは、二重起動とは別の「異常」として、場所・理由・対処を記録に出して終わる（2026-10-19）
・起動の行（プログラムの版・空きメモリ・見るフォルダ）と、前回どう止まったかを記録に出す。版・空きメモリが分からないときは「不明」に、分からない理由（git で版を聞けなかった・メモリの量を読めなかった など）を付けて書く（2026-10-19。前は「不明」だけで、理由は画面にしか出なかった）。前回どう止まったかは見張りの本体にも返す。前回がメモリのための起動し直しなら「正常」の行で出す（2026-11-04）
・名簿.csv が今日作った物かを答える（2026-11-04。起動し直しの後に、起動のときの名簿の作り直しを飛ばすかを、見張りの本体が決めるのに使う）
・開催場マスタを読んで確かめる（使えなければ、その場で止める）。この中身は 2026-10-19 に venue_check.py へ分けた（このファイルが350行を超えないようにするため）。見張りの本体や試験は、今までどおり startup.check_venues の名前で呼べる
・選手名簿を用意する（無ければ作る。読めなければ前回の名簿。それも無ければ読めるまで待つ）
・読み取り・照合・AIの確かめの部品を1回だけ立ち上げ、遅い1回目を先に済ませる
・Tesseract・描き直しの台本（render.ps1）・OpenVINO・AIの用意に問題があれば記録に出す（読み取りは続ける）。描き直しの台本を写したときは、写した訳（無い・中身が違う・読めない）も書く（2026-10-19）

2026-10-19 から、失敗の受け止めは try / except でなく、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物）で行います。受け止めた失敗は、どこで起きたかの道筋（trace）も、プログラムが読む記録（記録_日付.jsonl）に残します。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数・クラスは無い。関数だけが7つ（2026-11-04 roster_made_today を足した）と、install_handlers の中の関数が3つ。開催場マスタの確かめ check_venues は venue_check.py へ分け、ここでは読み込むだけ（読み込んだ名前 startup.check_venues で今までどおり呼べる）。

| 関数 | 入力 → 出力 | 副作用 |
|:--|:--|:--|
| tess_problem(path, tb=None) | Tesseract の場所と、道筋を足す一覧（省いてよい） → 動けば None、動かなければ理由の文 | Tesseract を --version で1回動かす（10秒で打ち切り）。動かせなかった（例外になった）ときは、tb を渡されていれば、例外の道筋の最後の2000文字を tb に足す（2026-10-19） |
| install_handlers(w, rec) | 見張りと記録 → なし | threading.excepthook と sys.excepthook を差し替える。落ちたときの記録のファイルを開く（rec.open_crash_file）。SIGHUP・SIGTERM の受け口を登録する |
| _thread_err(a)（中の関数） | 裏の処理の例外の知らせ → なし | 「異常」（ev=thread_error）を記録に出す |
| _fatal(t, v, tb)（中の関数） | 受け止めなかった例外 → なし | KeyboardInterrupt なら「見張りを止めた」（ev=watch_stop）。それ以外は「異常」（ev=watch_crash）と、画面に道筋付きの表示 |
| _stop(sig, frm)（中の関数） | 知らせの番号 → なし | w.stop_why を書き換え、KeyboardInterrupt を起こす |
| take_lock(cfg, rec) | → 鍵のファイル | 台帳フォルダに .見張り中.lock を作って鍵をかける。鍵をほかの見張りが持っている（BlockingIOError）ときだけ「注意」（ev=watch_dup。二重起動）を出す。それ以外の失敗（鍵のファイルの不具合など）は「異常」（ev=lock_error。鍵のファイルの場所・理由・対処・道筋）を出す（2026-10-19。前はどの失敗も二重起動と書いていた）。どちらも終了コード1で終わる |
| log_start(cfg, rec) | → 前回の止まり方（base/log.py の prev_stop の答え。理由の文と最後に動いていた時刻の組か None） | 起動の行（ev=watch_start）と、前回の止まり方（ev=prev_stop）を記録に出す。git を1回動かす（版を調べる）。版・空きメモリが分からないときは、起動の行の文に分からない理由（base/log.py の WHY の version・MemAvailable）を載せる（2026-10-19）。前回の止まり方を返す（2026-11-04。前は何も返さなかった。見張りの本体 loop.py が、前回が起動し直しなら起動のときの名簿の作り直しを飛ばすのに使う） |
| roster_made_today(path) | 名簿.csv の場所 → 今日作った物なら True | なし（ファイルがあるかと、最後に書いた日を見るだけ）。2026-11-04 足した。起動し直しのたびに、毎朝のバックアップからの名簿づくり（11/4 の記録で 379.9秒）を走らせないため |
| prepare_roster(cfg, daily, rec) | → 名簿（Roster） | 環境変数 OCR_ROSTER を名簿の場所にする。名簿が無ければ名簿づくりを動かして終わるまで待つ。名簿が使えない間は、設定の秒（既定60秒）ごとに作り直して待ち続ける |
| prepare_parts(cfg, settings, roster, venues, rec) | → PDF1本の処理（PdfProcessor） | 読み取り・照合・AIの部品を作って立ち上げる。描き直しの台本を Windows の一時フォルダに写すことがある（写した訳を ev=render_copied に書く）。問題があれば記録に出す（読み取りは続ける）。Tesseract を動かせなかったとき・台本を用意できないとき・OpenVINO の問題のときは、道筋（trace）も記録に入れる（2026-10-19）。設定のあっせんのファイルから整理番号のマスタ（Mediation）を作って照合の入口に渡し、読めた・無い・読めないを1行（mediation_log.loaded。2026-10-22 あっせんの表で整理番号を照らすため） |

【前回の止まり方の見分け（log_start）】

| base/log.py の prev_stop の答え | 出す記録 | 区分 |
|:--|:--|:--|
| 手で止めた | 前回は手で止めた（最後に動いていた時刻） | 正常 |
| メモリが多いので起動し直した（RECYCLED。2026-11-04） | 前回はメモリが多いので起動し直した（最後に動いていた時刻）。手が空いた回に見張りが自分で終わり、起動.bat が起動し直した正常の動き | 正常 |
| 例外で止まった | 前回は例外で止まった。対処：trace を開発者に渡す | 注意 |
| 起動の確かめで止めた | 前回は起動の確かめで止めた。対処：前回の最後の「異常」の行のとおりに直す | 注意 |
| 記録が読めない（理由） | 前回の止まり方が分からない | 注意 |
| 記録なし | 前回は記録を残さずに止まった（パソコンを落とした・メモリの上限で止められた） | 注意 |
| None（前回の記録・生存.txt が無い） | 何も出さない | なし |

【失敗の受け止め方（2026-10-19 から catch）】
・形はどこも同じ：受け止めた失敗を入れる空の一覧 caught を作り、with catch(種類, caught.append): の中で失敗しうる処理をする。指定した種類の失敗が起きたら、そこで処理を抜けて一覧に入る（ほかの種類は受け止めず外へ上がる）。その後 if caught: で、入っていれば caught[0] を e として、記録を出す
・if caught: の中は with chained(e): で包む。この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ（前の except の中で起きたときと同じ道筋を残すため）
・tess_problem：どんな失敗でも（Exception）受け止め、「動かせない（種類: 中身）」を返す
・take_lock：ファイルの操作の失敗（OSError）を受け止める。鍵のファイルを開くこと（open）そのものは受け止めの外なので、開けなければ例外が外へ上がる（起動の途中なら _fatal が記録する）
・prepare_parts：台本の元が読めない・写せない（RuntimeError）を受け止め、「異常」（ev=render_missing）を出して続ける

### コードの全部の行（上から順に）

このファイルの 337行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み）】（1〜31行目）

```python
# ファイルの説明の1行目。見張りの起動の準備（2026-10-09 に loop.py から分けた。中身は変えていない）
"""見張りの起動の準備（2026-10-09 見張りの起動と繰り返し（watch/loop.py）から分けた。中身は変えていない）。
# 説明の2行目。順番：例外と落ちたときの記録の仕掛け → 二重起動の鍵 → 起動の記録（版・空きメモリ・前回の止まり方）
・例外と落ちたときの記録の仕掛け → 二重起動の鍵 → 起動の記録（版・空きメモリ・前回の止まり方）
# 説明の3行目。続き：開催場マスタの確かめ → 名簿の準備 → 読み取りと照合の部品の準備 → Tesseract とAIの確かめ
・開催場マスタの確かめ（無い・列が足りない・0件なら止める。2026-10-10）→ 名簿の準備（無ければ作る・読めなければ前回の名簿・それも無ければ待つ）→ 読み取りと照合の部品の準備 → Tesseract とAIの確かめ
# 説明の4行目。名簿・開催場マスタ・読み取りと照合とAIの確かめの部品はここで1回だけ作り、見張り（Watcher）へ返す
・名簿（Roster）・開催場マスタ（VenueMaster）・読み取りと照合とAIの確かめの部品はここで1回だけ作り、見張り（watch/loop.py の Watcher）へ返す。
  # 説明の5行目。開催場マスタは、名簿を待つより前に確かめるため、名簿の準備の前に読む。ほかの順番は前と同じ
  開催場マスタは、名簿を待つより前に確かめるため、名簿の準備の前に読む（2026-10-10。前は照合の部品を読み込む時点）。ほかの順番は前と同じ"""

# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印（import：別の部品をこのファイルで使えるようにすること）
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の9行を読み込む（行末のメモのとおり、動かすときは読み込まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # FrameType（動いている関数の場所）と TracebackType（例外の道筋）の型の印
    from types import FrameType, TracebackType
    # TextIO（文字を書くファイル）の型の印
    from typing import TextIO
    # 設定.json の中身の Settings（型の注釈だけに使う）
    from common.config import Settings
    # 名簿の Roster（型の注釈だけに使う）
    from data.roster import Roster
    # 開催場マスタの VenueMaster（型の注釈だけに使う）
    from data.venues import VenueMaster
    # 見張りの設定の WatchConfig（型の注釈だけに使う）
    from watch.base.config import WatchConfig
    # 名簿の毎日の作り直しの RosterDaily（型の注釈だけに使う）
    from watch.base.roster_daily import RosterDaily
    # 見張りの Watcher（型の注釈だけに使う）
    from watch.loop import Watcher
    # PDF1本の処理の PdfProcessor（型の注釈だけに使う）
    from watch.process_pdf import PdfProcessor

# os（ファイルやフォルダの場所・環境変数を扱う部品）を読み込む
import os
# sys（例外の仕掛け・プログラムの終わり方など、Python そのものを扱う部品）を読み込む
import sys
# time（時刻を数える・待つ部品）を読み込む
import time
# datetime（日付と時刻を扱う部品）を読み込む（2026-11-04 名簿.csv が今日作った物かを見るため）
import datetime
# fcntl（ファイルに鍵をかける Linux の部品）を読み込む
import fcntl
# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む
import traceback
# subprocess（別のプログラムを動かす部品）を読み込む
import subprocess
# loguru の logger を読み込む（画面への表示に使う。記録の行は Recorder が出す）
from loguru import logger
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19）
from common.catch import catch, chained
# 記録の Recorder と、場所を Windows の書き方に直す winpath を読み込む
from watch.base.log import Recorder, winpath
# 記録の部品 log.py を sysinfo という別の名前で読み込む（版・メモリ・前回の止まり方を調べる関数を使う。as は別の名前を付ける書き方）
from watch.base import log as sysinfo  # 版・メモリ・前回の止まり方（記録に出す環境の情報）
# 開催場マスタの確かめ check_venues を venue_check.py から読み込む。行末のメモのとおり、2026-10-19 に行数のため venue_check.py へ分けたが、見張り・試験はここ（startup.check_venues）から呼ぶ。noqa: F401 は「読み込んだのにこのファイルで使っていない」の注意を出さない、書き方を調べる道具への印
from watch.venue_check import check_venues  # noqa: F401  開催場マスタの確かめ（2026-10-19 行数のため venue_check.py へ分けた。見張り・試験はここから呼ぶ）
```

【関数 tess_problem（Tesseract が動くか）】（34〜51行目）

```python
# 関数 tess_problem の始まり。Tesseract の場所 path と、動かせなかったときの道筋を足す一覧 tb（省くと None＝足さない）を受け取り、動けば None、動かなければ理由の文を返す
def tess_problem(path: str, tb: 'list[str] | None' = None) -> str | None:
    # 関数の説明の1行目。整理番号の3人目の読み手（Tesseract）が動くかを確かめる
    """整理番号の3人目の読み手（Tesseract）が動くかを確かめる。動けば None、動かなければ理由。
    # 説明の2行目。読み手の部品は、部品が無いと何も言わずに空の答えを返すので、起動のときにここで確かめて記録に出す
    読み手の部品は、部品が無いと何も言わずに空の答えを返すので、起動のときにここで確かめて記録に出す。
    # 説明の3行目。tb を渡すと、動かせなかった（例外になった）ときの道筋をそこへ足す（起動の記録の詳しい方に出す。2026-10-19）
    tb を渡すと、動かせなかった（例外になった）ときの道筋をそこへ足す（起動の記録の詳しい方に出す。2026-10-19）"""
    # 場所が空、またはそこにファイルが無ければ
    if not path or not os.path.isfile(path):
        # 「部品が無い（場所）」を返す
        return f'部品が無い（{path}）'
    # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
    caught: list[BaseException] = []
    # ここから下の1行の失敗を受け止める。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方。Exception（ほとんどすべての例外の親）なら、どんな失敗でも受け止めて caught に足す（行末のとおり、2026-10-19 に try/except をなくした）
    with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # Tesseract を「--version（版を出すだけ）」で動かし、出力を受け取る。10秒で打ち切る
        r = subprocess.run([path, '--version'], capture_output=True, timeout=10)
    # 動かせない・10秒を超えたなどで、失敗を受け止めていれば
    if caught:
        # 受け止めた失敗を e と呼ぶ
        e = caught[0]
        # 行末のとおり、この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            # 道筋を足す一覧を渡されていれば
            if tb is not None:
                # 例外の道筋を文字にしてつなぎ、最後の2000文字を一覧に足す（traceback.format_exception は、例外がどこで起きたかの道筋を文字の一覧にする関数）
                tb.append(''.join(traceback.format_exception(e))[-2000:])
            # 「動かせない（失敗の種類と中身）」を返す
            return f'動かせない（{type(e).__name__}: {e}）'
    # 終了コードが 0（うまく終わった）でなければ
    if r.returncode != 0:
        # 「動かない（終了コード、エラーの出力か出力の先頭200文字）」を返す（decode はバイトを文字に直す関数。"ignore" は直せない字を飛ばす指定）
        return f'動かない（終了コード {r.returncode}: {(r.stderr or r.stdout).decode("utf-8", "ignore").strip()[:200]}）'
    # 動いたので None を返す
    return None
```

【関数 install_handlers（例外・落ちたとき・止める合図の仕掛け）と、中の関数 _thread_err】（54〜71行目）

```python
# 関数 install_handlers の始まり。w（見張り）と rec（記録）を受け取る
def install_handlers(w: 'Watcher', rec: Recorder) -> None:
    # 関数の説明の1行。裏の処理の例外・落ちる直前の例外・部品の中で落ちたとき・画面を閉じた／止める合図を、記録に残す仕掛けを入れる
    """裏の処理の例外・落ちる直前の例外・部品の中で落ちたとき・画面を閉じた／止める合図を、記録に残す仕掛けを入れる"""
    # threading（裏で同時に動く処理＝スレッドを扱う部品）を、この関数の中で読み込む
    import threading

    # 裏の処理（画像の保存など）で起きた例外と、落ちる直前の例外を記録に残す（2026-10-08。前は画面にしか出ず、記録に残らなかった）
    # 関数の中の関数 _thread_err の始まり。裏の処理で受け止められなかった例外の知らせ a を受け取る
    def _thread_err(a: threading.ExceptHookArgs) -> None:
        # 関数の説明の1行。裏の処理（スレッド）の例外を「異常」で記録に残す。読み取りは続ける
        """裏の処理（スレッド）の例外を「異常」で記録に残す。読み取りは続ける"""
        # 記録を出す。ここから記録の中身
        rec.log(
            # 文の前半：裏の処理で例外が起きた（読み取りは続ける）、処理の名前、エラー
            f'裏の処理で例外が起きた（読み取りは続ける）。処理: {a.thread.name if a.thread else "-"}。エラー: {a.exc_type.__name__}: {a.exc_value}。'
            # 文の後半：対処（続くときは記録_日付.jsonl の trace を開発者に渡す）
            '対処: 続くときは記録_日付.jsonl の trace を開発者に渡す',
            # 区分は「異常」
            区分='異常',
            # 工程は「見張り」
            工程='見張り',
            # ページは今のページ
            ページ=rec.where['page'],
            # 出来事の種類は thread_error
            ev='thread_error',
            # 例外の道筋を文字にしてつなぎ、最後の2000文字を trace に入れる
            trace=''.join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback))[-2000:],
        # 記録の呼び出しの閉じかっこ
        )

    # 裏の処理で受け止められなかった例外が起きたら、上の _thread_err を呼ぶように差し替える
    threading.excepthook = _thread_err
```

【関数 install_handlers の中の関数 _fatal（受け止めなかった例外）】（73〜88行目）

```python
    # 関数の中の関数 _fatal の始まり。例外の種類 t・例外 v・道筋 tb を受け取る
    def _fatal(t: type[BaseException], v: BaseException, tb: TracebackType | None) -> None:
        # 関数の説明の1行。受け止めなかった例外（見張りが止まる）を、呼び出しの道筋付きで記録に残し、画面にも loguru で出す
        """受け止めなかった例外（見張りが止まる）を、呼び出しの道筋（trace）付きで記録に残し、画面にも loguru で出す"""
        # 手で止めた（KeyboardInterrupt）なら。行末のメモのとおり、起動の途中で Ctrl+C・画面を閉じたときは手で止めた扱い（issubclass は「その種類か、その仲間か」を調べる関数）
        if issubclass(t, KeyboardInterrupt):  # 起動の途中で止めた（Ctrl+C・画面を閉じた）：手で止めた扱い
            # 「見張りを止めた（起動の途中で 止めた理由）」を記録に出す
            rec.log(f'見張りを止めた（起動の途中で{w.stop_why}）', 工程='終了', 対象='', ev='watch_stop')
            # 終わる
            return
        # 「異常」の記録を出す。ここから記録の中身
        rec.log(
            # 文：見張りが例外で止まった、エラー、対処（trace を開発者に渡し、起動.bat で起動し直す）
            f'見張りが例外で止まった。エラー: {t.__name__}: {v}。対処: 記録_日付.jsonl の trace を開発者に渡し、起動.bat で起動し直す',
            # 区分は「異常」
            区分='異常',
            # 工程は「終了」
            工程='終了',
            # 対象は空
            対象='',
            # 出来事の種類は watch_crash（次の起動で「前回は例外で止まった」と分かる）
            ev='watch_crash',
            # 例外の道筋の最後の2000文字を trace に入れる
            trace=''.join(traceback.format_exception(t, v, tb))[-2000:],
        # 記録の呼び出しの閉じかっこ
        )
        # 画面にも、どこで起きたかまで loguru で出す（opt(exception=…) は例外の道筋を一緒に出す指定。critical は一番重い細かさ）
        logger.opt(exception=(t, v, tb)).critical('見張りが例外で止まった（呼び出しの道筋）')

    # 受け止めなかった例外が起きたら、上の _fatal を呼ぶように差し替える
    sys.excepthook = _fatal
```

【関数 install_handlers の続き（落ちたときの記録と、止める合図）と、中の関数 _stop】（89〜99行目）

```python
    # 部品の中で落ちたとき（Python の例外にならない落ち方）の記録。日付ごとのファイル（古い物は消す）。毎日の名簿の時刻に開き直す（2026-10-10）
    # 上のメモのとおり、落ちたときの記録のファイルを今日の日付の名前で開く
    rec.open_crash_file()
    # signal（画面を閉じた・止める合図などの知らせを受ける部品）を読み込む
    import signal

    # 関数の中の関数 _stop の始まり。知らせの番号 sig と、そのとき動いていた場所 frm を受け取る
    def _stop(sig: int, frm: FrameType | None) -> None:
        # 関数の説明の1行。画面を閉じた（SIGHUP）・止める合図（SIGTERM）を Ctrl+C と同じく受け取り、記録に「見張りを止めた」を残して止める
        """画面を閉じた（SIGHUP）・止める合図（SIGTERM）を、Ctrl+C と同じく受け取り、記録に「見張りを止めた」を残して止める"""
        # 止めた理由を「画面を閉じた・止める合図」に書き換える（記録に出る文）
        w.stop_why = '画面を閉じた・止める合図'  # 記録に出る文。2026-10-10 言葉を「画面」にそろえた
        # Ctrl+C と同じ例外を起こす（見張りの繰り返しの中なら繰り返しが、起動の途中なら上の _fatal が受け止めて、記録を残して止まる）
        raise KeyboardInterrupt

    # 画面を閉じた（SIGHUP）と止める合図（SIGTERM）の2つについて繰り返す
    for s_ in (signal.SIGHUP, signal.SIGTERM):
        # その知らせが来たら _stop を呼ぶように登録する
        signal.signal(s_, _stop)
```

【関数 take_lock（二重起動の鍵）】（102〜127行目）

```python
# 関数 take_lock の始まり。cfg（見張りの設定）と rec（記録）を受け取り、鍵のファイルを返す
def take_lock(cfg: 'WatchConfig', rec: Recorder) -> 'TextIO':
    # 関数の説明の1行。同時に2つ動かさない。鍵は持っている間だけ効くので、呼んだ側が見張りの終わりまで持つ
    """同時に2つ動かさない。鍵のファイルを返す（持っている間だけ鍵が効くので、呼んだ側が見張りの終わりまで持つ）"""
    # 鍵のファイルの場所＝台帳フォルダの「.見張り中.lock」
    path = os.path.join(cfg.book_dir, '.見張り中.lock')
    # そのファイルを書く形で開く（ここは受け止めの外なので、開けなければ例外が外へ上がる）
    lockf = open(path, 'w')
    # 受け止めた失敗を入れる空の一覧 caught を作る
    caught: list[BaseException] = []
    # ここから下の1行の、ファイルの操作の失敗（OSError）を受け止めて caught に足す（行末のとおり、2026-10-19 に try/except をなくした）
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # そのファイルに、ほかが持てない鍵（LOCK_EX）を、待たずに（LOCK_NB）かける
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    # 鍵をかけられなかった（失敗を受け止めた）ときは
    if caught:
        # 受け止めた失敗を e と呼ぶ
        e = caught[0]
        # 行末のとおり、この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            # 2026-10-19 鍵をほかの見張りが持っている（BlockingIOError）ときだけ二重起動と書く。前はどの失敗も二重起動と書き、鍵のファイルの不具合を見分けられなかった
            # 上のメモのとおり、失敗が BlockingIOError（鍵をほかが持っていて、待たない指定なのですぐ返ってきた、という失敗の種類。OSError の仲間）なら（isinstance は「その種類か、その仲間か」を調べる関数）
            if isinstance(e, BlockingIOError):
                # 「すでに見張りが動いています。この画面は終わります」を「注意」で記録に出す（画面と記録の両方に出る）
                rec.log('すでに見張りが動いています。この画面は終わります（2つ目は動かさない決まり）。', 区分='注意', 工程='起動', 対象='', ev='watch_dup')
            # それ以外の失敗（鍵のファイルの不具合など）なら
            else:
                # 「異常」の記録を出す。ここから記録の中身
                rec.log(
                    # 文の前半：鍵のファイルを使えないので、この画面は終わる、鍵のファイルの場所（Windows の書き方）、理由（失敗の種類と中身）
                    f'二重起動を防ぐ鍵のファイルを使えないので、この画面は終わります。鍵のファイル: {winpath(path)}。理由: {type(e).__name__}: {e}。'
                    # 文の後半：対処（台帳フォルダに書けるか・ディスクに空きがあるかを確かめ、見張りを起動し直す）
                    '対処: 台帳フォルダに書けるか・ディスクに空きがあるかを確かめ、見張りを起動し直す',
                    # 区分は「異常」
                    区分='異常',
                    # 工程は「起動」
                    工程='起動',
                    # 対象は空
                    対象='',
                    # 出来事の種類は lock_error
                    ev='lock_error',
                    # 鍵のファイルの場所も入れる
                    path=path,
                    # 例外の道筋を文字にしてつなぎ、最後の2000文字を trace に入れる
                    trace=''.join(traceback.format_exception(e))[-2000:],
                # 記録の呼び出しの閉じかっこ
                )
            # どちらの場合も、終了コード1で終わる
            sys.exit(1)
    # 鍵のファイルを返す
    return lockf
```

【関数 log_start（起動の記録と前回の止まり方）】（130〜195行目）

```python
# 関数 log_start の始まり。cfg と rec を受け取り、前回の止まり方（理由の文と最後に動いていた時刻の組。前回の記録・生存.txt が無ければ None）を返す（返すのは 2026-11-04 から）
def log_start(cfg: 'WatchConfig', rec: Recorder) -> tuple[str, str] | None:
    # 関数の説明の1行。起動の行（版・空きメモリ・見るフォルダ）と、前回の止まり方を記録に出し、前回の止まり方を返す
    """起動の行（版・空きメモリ・見るフォルダ）と、前回の止まり方を記録に出し、前回の止まり方を返す"""
    # 2026-11-04 前回の止まり方を返すようにした（前回が起動し直しなら、起動のときの名簿の作り直しを飛ばすのに使う）
    # 前回の止まり方を調べる。行末のメモのとおり、今回の起動の行を書く前に見る（書いた後だと、最後の出来事が今回の起動の行になるため）
    last_stop = sysinfo.prev_stop(cfg.book_dir)  # 前回の止まり方（生存.txt と記録を、今回の起動の行を書く前に見る）
    # プログラムの版と、パソコンの空きメモリを調べる
    ver_, mem_ = sysinfo.version(cfg.here), sysinfo.mem_avail_gb()
    # 2026-10-19 版・空きメモリが分からないときは、分からない理由（sysinfo.WHY）も記録の文に載せる（前は「不明」だけで、理由は画面にしか出なかった）
    # 記録の文に出す版の字 vtxt。版が分かればその版、分からなければ「不明（理由）」。理由は、log.py の version が覚えた WHY['version']（git が無い・版を返さなかった など。覚えていなければ「-」。get(キー, 既定) は、キーが無いとき既定を返す取り出し方）
    vtxt = ver_ or f'不明（{sysinfo.WHY.get("version", "-")}）'
    # 記録の文に出す空きメモリの字 mtxt。gb は「1.2GB」の形（分からなければ「不明」）。分からない（mem_ が None）ときだけ、後ろに「（分からない理由: …）」を付ける。理由は、log.py がメモリを読めなかったときに覚えた WHY['MemAvailable']（/proc/meminfo を読めなかった・項目が無い など）
    mtxt = sysinfo.gb(mem_) + (f'（分からない理由: {sysinfo.WHY.get("MemAvailable", "-")}）' if mem_ is None else '')
    # 「見張りを始めた」の記録を出す。ここから記録の中身
    rec.log(
        # 文：版（上の vtxt）・空きメモリ（上の mtxt）・見るフォルダ（Windows の書き方）・何秒ごと（:g は 5.0 を「5」と出す書き方）
        f'見張りを始めた（版 {vtxt}・空きメモリ {mtxt}）。見るフォルダ: {winpath(cfg.in_dir)}（{cfg.interval:g}秒ごと）',
        # 工程は「起動」
        工程='起動',
        # 対象は空
        対象='',
        # 出来事の種類は watch_start
        ev='watch_start',
        # プログラムが読む記録に、見るフォルダ
        folder=cfg.in_dir,
        # 見張りの間隔
        interval=cfg.interval,
        # 版
        ver=ver_,
        # 空きメモリ（小数1桁。分からなければ None）
        mem_gb=round(mem_, 1) if mem_ is not None else None,
    # 記録の呼び出しの閉じかっこ
    )
    # 前回が「手で止めた」なら
    if last_stop and last_stop[0] == '手で止めた':
        # 「前回は手で止めた（最後に動いていた時刻）」を「正常」で記録に出す
        rec.log(f'前回は手で止めた（最後に動いていた時刻 {last_stop[1]}）', 工程='起動', 対象='', ev='prev_stop', how=last_stop[0], last_alive=last_stop[1])
    # 前回が「メモリが多いので起動し直した」（base/log.py の RECYCLED）なら（2026-11-04）
    elif last_stop and last_stop[0] == sysinfo.RECYCLED:
        # 2026-11-04 手が空いた回に見張りが自分で終わり、起動.bat が起動し直した（正常の動き。訳とメモリの量は前回の記録の最後の行）
        # 「前回はメモリが多いので起動し直した（最後に動いていた時刻）」を「正常」で記録に出す（出来事の種類は prev_stop）
        rec.log(f'前回はメモリが多いので起動し直した（最後に動いていた時刻 {last_stop[1]}）', 工程='起動', 対象='', ev='prev_stop', how=last_stop[0], last_alive=last_stop[1])
    # 前回が「例外で止まった」なら
    elif last_stop and last_stop[0] == '例外で止まった':
        # 「注意」の記録を出す。ここから記録の中身
        rec.log(
            # 文：前回は例外で止まった（最後に動いていた時刻）、対処（その時刻の trace を開発者に渡す）
            f'前回は例外で止まった（最後に動いていた時刻 {last_stop[1]}）。対処: その時刻の記録_日付.jsonl の trace を開発者に渡す',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は prev_stop
            ev='prev_stop',
            # 止まり方も入れる
            how=last_stop[0],
            # 最後に動いていた時刻も入れる
            last_alive=last_stop[1],
        # 記録の呼び出しの閉じかっこ
        )
    # 前回が「起動の確かめで止めた」なら
    elif last_stop and last_stop[0] == '起動の確かめで止めた':
        # 「注意」の記録を出す。ここから記録の中身
        rec.log(
            # 文：前回は起動の確かめで止めた、理由は前回の記録の最後の「異常」の行、対処はその行の対処のとおりに直してから起動する
            f'前回は起動の確かめで止めた（最後に動いていた時刻 {last_stop[1]}）。理由は前回の記録の最後の「異常」の行。対処: その行の対処のとおりに直してから起動する',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は prev_stop
            ev='prev_stop',
            # 止まり方も入れる
            how=last_stop[0],
            # 最後に動いていた時刻も入れる
            last_alive=last_stop[1],
        # 記録の呼び出しの閉じかっこ
        )
    # 前回の止まり方が「記録が読めない」で始まるなら
    elif last_stop and last_stop[0].startswith('記録が読めない'):
        # last_stop[0] は「記録が読めない（理由）」。頭の「記録」を外した残り（「が読めない（理由）」）をつなぐ（2026-10-10。前は「生存.txt が」の後につないで「がが」になっていた）
        # 「注意」の記録を出す。ここから記録の中身
        rec.log(
            # 文：前回の止まり方が分からない（前回の記録か生存.txt が読めない（理由））。[2:] は頭の2文字「記録」を外す書き方。対処は記録_日付.jsonl と 生存.txt を開けるか確かめる
            f'前回の止まり方が分からない（前回の記録か生存.txt {last_stop[0][2:]}）。対処: 台帳フォルダの いちばん新しい 記録_日付.jsonl と 生存.txt を開けるか確かめる',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は prev_stop
            ev='prev_stop',
            # 止まり方も入れる
            how=last_stop[0],
            # 最後に動いていた時刻も入れる（読めなかったので空）
            last_alive=last_stop[1],
        # 記録の呼び出しの閉じかっこ
        )
    # それ以外で前回があれば（記録なし）
    elif last_stop:
        # 「注意」の記録を出す。ここから記録の中身
        rec.log(
            # 文の前半：前回は記録を残さずに止まった（最後に動いていた時刻）。パソコンを落とした・メモリの上限で止められた、のどれか
            f'前回は記録を残さずに止まった（最後に動いていた時刻 {last_stop[1]}）。パソコンを落とした・メモリの上限で止められた、のどれか。'
            # 文の後半：続くときの対処（その時刻の前後の記録と、落ちたときの記録_日付.txt を見る）
            '続くときの対処: その時刻の前後の記録と、台帳フォルダの 落ちたときの記録_日付.txt を見る',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は prev_stop
            ev='prev_stop',
            # 止まり方も入れる
            how=last_stop[0],
            # 最後に動いていた時刻も入れる
            last_alive=last_stop[1],
        # 記録の呼び出しの閉じかっこ
        )
    # 前回の止まり方を返す（見張りの本体 loop.py が、起動のときの名簿の作り直しを飛ばすかに使う。2026-11-04）
    return last_stop
```

【関数 roster_made_today（名簿.csv が今日作った物か。2026-11-04 足した）】（198〜201行目）

```python
# 関数 roster_made_today の始まり。名簿.csv の場所 path を受け取り、今日作った物なら True を返す
def roster_made_today(path: str) -> bool:
    # 関数の説明の1行。名簿.csv が今日作った物か
    """名簿.csv が今日作った物か"""
    # 2026-11-04 起動し直しのたびに、毎朝のバックアップからの名簿づくり（11/4 の記録で 379.9秒）を走らせないため
    # ファイルがあり、最後に書いた日（os.path.getmtime の時刻を日付にした物）が今日なら True（無ければ False）
    return os.path.exists(path) and datetime.date.fromtimestamp(os.path.getmtime(path)) == datetime.date.today()
```

【関数 prepare_roster（名簿の準備）】（204〜233行目）

```python
# 関数 prepare_roster の始まり。cfg・daily（名簿の毎日の作り直し）・rec を受け取り、名簿を返す
def prepare_roster(cfg: 'WatchConfig', daily: 'RosterDaily', rec: Recorder) -> 'Roster':
    # 関数の説明の1行。選手名簿（名簿.csv）を用意して返す。読み取り部品より先に作る
    """選手名簿（名簿.csv）を用意して返す。読み取り部品より先に作る"""
    # 名簿の場所を環境変数 OCR_ROSTER（プログラムの外から渡せる「名前＝値」の組）に入れる
    os.environ['OCR_ROSTER'] = cfg.roster_file
    # 名簿.csv が無ければ
    if not os.path.exists(cfg.roster_file):
        # 「名簿が無いので、読み取りの前に作る」を「注意」で記録に出す
        rec.log(f'名簿が無いので、読み取りの前に作る: {winpath(cfg.roster_file)}', 区分='注意', 工程='名簿', 対象='', ev='roster_missing')
        # 名簿づくりを始める
        roster_job = daily.start()
        # 終わるまで待つ（wait）
        roster_job[0].wait()
        # 結果を記録に出す
        daily.finish(roster_job)
    # 名簿のクラスを、この時点で読み込む
    from data.roster import Roster

    # 名簿を読む（名簿の場所を決めたこの時点で読む）
    roster = Roster(cfg.roster_file)  # 名簿（名簿の場所を決めたこの時点で読む）

    # 前回の名簿（名簿.csv と同じフォルダの 名簿_前回.csv）の場所
    _prev = os.path.join(os.path.dirname(cfg.roster_file), '名簿_前回.csv')
    # 名簿が使えず（現役が1人もいない）、前回の名簿があり、それが読めたら（A and B は、A が True のときだけ B を調べる）
    if not roster.ok() and os.path.exists(_prev) and roster.reload(_prev):
        # 「名簿が読めないので、前回の名簿で動く」を「注意」で記録に出す
        rec.log(f'名簿が読めないので、前回の名簿で動く: {winpath(_prev)}。対処: 名簿づくりの記録（名簿づくり_日付.txt）を見る', 区分='注意', 工程='名簿', 対象='', ev='roster_prev')
    # 名簿が使えない間は繰り返す
    while not roster.ok():
        # 「異常」の記録を出す。ここから記録の中身
        rec.log(
            # 文：名簿が読めないので、読み取りを止めている（何秒ごとに作り直す）、理由、対処
            f'名簿が読めないので、読み取りを止めている（{cfg.roster_retry_sec:g}秒ごとに作り直す）。理由: {roster.error}。対処: 名簿づくりの記録（名簿づくり_日付.txt）を見る',
            # 区分は「異常」
            区分='異常',
            # 工程は「名簿」
            工程='名簿',
            # 対象は空
            対象='',
            # 出来事の種類は roster_bad
            ev='roster_bad',
        # 記録の呼び出しの閉じかっこ
        )
        # 設定の秒（既定60秒）待つ
        time.sleep(cfg.roster_retry_sec)
        # 名簿づくりを始める
        roster_job = daily.start()
        # 終わるまで待つ
        roster_job[0].wait()
        # 結果を記録に出す
        daily.finish(roster_job)
        # 名簿.csv を読み直す
        roster.reload(cfg.roster_file)
    # 「名簿を読んだ（場所・要約）」を記録に出す
    rec.log(f'名簿を読んだ: {winpath(roster.loaded_path)}（{daily.note(roster)}）', 工程='起動', 対象='', ev='roster_loaded', rows=roster.rows)
    # 名簿を返す
    return roster
```

【関数 prepare_parts（読み取りと照合の部品の準備）】（236〜337行目）

```python
# 関数 prepare_parts の始まり。cfg・settings・roster（名簿）・venues（開催場マスタ）・rec を受け取り、PDF1本の処理の部品を返す
def prepare_parts(cfg: 'WatchConfig', settings: 'Settings', roster: 'Roster', venues: 'VenueMaster', rec: Recorder) -> 'PdfProcessor':
    # 関数の説明の1行。部品を立ち上げ、Tesseract とAIを確かめて、PdfProcessor を返す（名簿を用意した後に呼ぶ）
    """読み取りと照合の部品を立ち上げ、Tesseract とAIを確かめて、PDF1本の処理（PdfProcessor）を返す（名簿を用意した後に呼ぶ。開催場マスタは check_venues で読んだ物）"""
    # 準備の始めの時刻（行末のメモのとおり、名簿を待った時間を含めない）
    t0 = time.time()  # 読み取り部品の準備の時間は、名簿を待った時間を含めない
    # cv2（画像を扱う部品 OpenCV）を読み込む
    import cv2
    # numpy（数の並びを速く計算する部品）を np という名前で読み込む
    import numpy as np
    # ページを読む PageReader を読み込む（前と同じこの時点で読み込む）
    from ocr.pages import PageReader  # 読み取り（前と同じこの時点で読み込む）
    # 見出しを読み直す HeaderReader を読み込む
    from ocr.header_race import HeaderReader  # 見出しの読み直し
    # 照合のときの読み直しの Rereader を読み込む
    from ocr.reread.reader import Rereader  # 照合のときの読み直し
    # 照合の入口 Judge を読み込む
    from judge.result import Judge  # 照合の入口（前の extract.py）
    # PDF1本の処理の PdfProcessor を読み込む
    from watch.process_pdf import PdfProcessor  # PDF1本の処理

    # ページを読む部品を作る（Windows の一時フォルダと、名簿の全員を渡す）
    pages = PageReader(settings.win_tmp, roster.everyone)
    # 見出しを読み直す部品を作る
    header = HeaderReader()
    # 整理番号のマスタ（あっせんの表）を読む Mediation を、使うここで読み込む（2026-10-22 あっせんの表で整理番号を照らすため）
    from data.mediation import Mediation  # 整理番号のマスタ（あっせんの表。2026-10-22）
    # 読めた・無い・読めないを記録に出す mediation_log.py を読み込む
    from watch import mediation_log

    # 予定表の入れ物 Schedule を読み込む（行末のとおり 2026-10-26）
    from data.schedule import Schedule  # 予定表（R番号を紙の発走時刻で照らす。2026-10-26）

    # 照合の入口 Judge を、名簿・開催場マスタ・読み直しの部品（Tesseract の場所と待ちの秒）・あっせんの表・予定表を渡して作る（予定表は 2026-10-26 に足した）
    judge = Judge(roster, venues, Rereader(settings.tesseract, settings.tess_timeout), Mediation(settings.mediation_file), Schedule(settings.schedule_file))
    # 整理番号のマスタが読めたか・ファイルが無い（照合は飛ばす）か・読めないかを記録に1行出す
    mediation_log.loaded(rec, judge.mediation)  # 読めた・無い（照合は飛ばす）・読めないを1行
    # 予定表を読めた・無い（照らしは飛ばす）・読めない を、記録に1行出す（mediation_log.py の schedule_loaded。2026-10-26）
    mediation_log.schedule_loaded(rec, judge.schedule)  # 予定表を読めた・無い（照らしは飛ばす）・読めないを1行（2026-10-26）

    # 白い画像（縦200・横600・色3つ、全部 255＝白）を作る
    _w = np.full((200, 600, 3), 255, np.uint8)
    # その画像に黒い字で「12345」を書く
    cv2.putText(_w, '12345', (20, 130), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 0), 6)
    # 文字読みの部品に1回読ませる。行末のメモのとおり、立ち上げ直後の遅い1回目をここで済ませる（字を書いた画像にするのは、真っ白だと「字が見つからない」の警告が出るため）
    pages.engine.get()(_w)  # 立ち上げ直後の遅い1回目をここで済ませる（真っ白の画像だと部品が「字が見つからない」の警告を見張りの画面に出すので、字を書いた画像で 2026-10-06）
    # 照合で使う部品も先に立ち上げる（1枚目の結果が遅れないように）
    judge.warm()  # 照合で使う部品も先に立ち上げる（1枚目の結果が遅れないように）

    # Tesseract を動かせなかったときの道筋を入れる空の一覧 tess_tb を作る（2026-10-19）
    tess_tb: list[str] = []
    # Tesseract が動くかを確かめる（動かせなかったときは、その道筋を tess_tb に足してもらう）
    tess_reason = tess_problem(settings.tesseract, tess_tb)
    # 動かなければ
    if tess_reason:
        # 「異常」の記録を出す。ここから記録の中身
        rec.log(
            # 文：Tesseract が使えない、理由、読み取りは続けるが2回の読みが割れた行はAIか人に回る（確定の数が減る）
            f'整理番号の3人目の読み手（Tesseract）が使えない。理由: {tess_reason}。読み取りは続けるが、2回の読みが割れた行はAIか人に回る（確定の数が減る）。'
            # 続き：対処（Tesseract を入れ直す・場所の設定 OCR_TESS を確かめる）
            '対処: Tesseract を入れ直す・場所の設定（OCR_TESS）を確かめる',
            # 区分は「異常」
            区分='異常',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は tess_missing
            ev='tess_missing',
            # 場所も入れる
            path=settings.tesseract,
            # 理由も入れる
            why=tess_reason,
            # 動かせなかったときの道筋も trace に入れる（無い・動かないだけのときは空）
            trace=''.join(tess_tb),
        # 記録の呼び出しの閉じかっこ
        )
    # 描き直しの台本（render.ps1）を起動のときに用意する（無い・プログラムの置き場の物と違えば写す。PowerShell は台本が無くても成功を返すので、
    # 起動のときに確かめて記録に残す。描き直しの前にも毎回同じ確かめをする（ocr/pages.py の render）。2026-10-10）
    # 描き直しの台本を用意する関数 ensure_script を読み込む
    from ocr.pages import ensure_script

    # 台本の置き場所＝Windows の一時フォルダの render.ps1
    ps1 = os.path.join(settings.win_tmp, 'render.ps1')
    # 受け止めた失敗を入れる空の一覧 caught を作る
    caught: list[BaseException] = []
    # ここから下の、台本の元が読めない・写せない（RuntimeError）失敗を受け止めて caught に足す（行末のとおり、2026-10-19 に try/except をなくした）
    with catch(RuntimeError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 台本を用意し、写したら、写した訳（「無い」「中身が違う」「読めない（種類: 文）」）を why に入れて、その訳があれば下の記録を出す（もう同じ中身があれば空の文が返り、何も出さない。:= は、値を名前に入れながら、その値で if を調べる書き方。行末のとおり、前は「無い・古い」とだけ書いていた）
        if why := ensure_script(settings.win_tmp):  # 写した訳（無い・中身が違う・読めない（種類: 文））を記録に出す（2026-10-19 前は「無い・古い」とだけ）
            # 「台本が（写した訳）ので、プログラムの置き場から写した」を「注意」で記録に出す（場所と写した訳も入れる）
            rec.log(f'PDF を画像に描き直す台本（render.ps1）が{why}ので、プログラムの置き場から写した: {winpath(ps1)}', 区分='注意', 工程='起動', 対象='', ev='render_copied', path=ps1, why=why)
    # 台本の元が読めない・写せない（失敗を受け止めた）ときは
    if caught:
        # 受け止めた失敗を e と呼ぶ
        e = caught[0]
        # 行末のとおり、この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            # 「異常」の記録を出す。ここから記録の中身
            rec.log(
                # 文：台本を用意できない、理由、読み取りは続けるが、画像を直接取り出せないPDFは読み取りに失敗し、3回で人に回る
                f'PDF を画像に描き直す台本（render.ps1）を用意できない。理由: {e}。読み取りは続けるが、画像を直接取り出せない PDF は読み取りに失敗し、3回で人に回る。'
                # 続き：対処（一時フォルダに書けるか・karimen\render.ps1 があるかを確かめる）
                '対処: 設定.json の「Windowsの一時フォルダ」に書けるか・プログラムの置き場に karimen\\render.ps1 があるかを確かめる',
                # 区分は「異常」
                区分='異常',
                # 工程は「起動」
                工程='起動',
                # 対象は空
                対象='',
                # 出来事の種類は render_missing
                ev='render_missing',
                # 場所も入れる
                path=ps1,
                # 例外の道筋を文字にしてつなぎ、最後の2000文字を trace に入れる
                trace=''.join(traceback.format_exception(e))[-2000:],
            # 記録の呼び出しの閉じかっこ
            )
    # OpenVINO の利用状況の送信を止める部品を読み込む（もう読み込まれていれば、そのとき止めた結果をそのまま使う）
    import openvino_guard
    # 照合の読み直しの部品（OpenVINO を使えたかを持つ）を reread_rec という名前で読み込む
    from ocr.reread import rec as reread_rec

    # 送信を止められなかった理由があれば
    if openvino_guard.PROBLEM:
        # 「注意」の記録を出す。ここから記録の中身
        rec.log(
            # 文：送信を止められなかった、理由、読み取りは続けるがメモリが2倍になって落ちることがある
            f'OpenVINO の利用状況の送信を止められなかった。理由: {openvino_guard.PROBLEM}。読み取りは続けるが、メモリが2倍になって落ちることがある。'
            # 続き：対処（~/intel/openvino_telemetry に 0 を書けるかを確かめる）
            '対処: ~/intel/openvino_telemetry に 0 を書けるか（場所と権限）を確かめる',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は ovguard_fail
            ev='ovguard_fail',
            # 止められなかったときの道筋も入れる（openvino_guard が受け止めた失敗の道筋。2026-10-19）
            trace=openvino_guard.TRACE,
            # 理由も入れる
            why=openvino_guard.PROBLEM,
        # 記録の呼び出しの閉じかっこ
        )
    # 照合の読み直しで OpenVINO を使えない理由があれば
    if reread_rec.DETOV_PROBLEM:
        # 「注意」の記録を出す。ここから記録の中身
        rec.log(
            # 文：OpenVINO を使えない、理由、今の部品で読むので遅くなることがある、対処（部品一式に openvino が入っているかを確かめる）
            f'照合の読み直しで OpenVINO を使えない。理由: {reread_rec.DETOV_PROBLEM}。読み取りは続けるが、今の部品で読むので遅くなることがある。対処: 部品一式に openvino が入っているかを確かめる',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は openvino_missing
            ev='openvino_missing',
            # 使えなかったときの道筋も入れる（照合の読み直しの部品が受け止めた失敗の道筋。2026-10-19）
            trace=reread_rec.DETOV_TRACE,
            # 理由も入れる
            why=reread_rec.DETOV_PROBLEM,
        # 記録の呼び出しの閉じかっこ
        )
    # AIの確かめの部品のクラスを読み込む
    from judge.ai.check import AiChecker

    # AIの確かめの部品を用意する（設定.json の中身・台帳フォルダ・AIの鍵のファイル・名簿を渡す）
    ai = AiChecker.setup(settings.raw, cfg.book_dir, settings.ai_key_file, roster)
    # 記録を出す。ここから記録の中身
    rec.log(
        # 文：AIでの読み直しを「使う（モデルの名前・1日何円まで）」か「使わない（設定で止めている／キーが無い）」
        'AIでの読み直し: ' + ('使う（' + ai.cfg.model + f'・1日{ai.cfg.cap_yen:g}円まで）' if ai.enabled else '使わない（設定で止めている／キーが無い）'),
        # 工程は「起動」
        工程='起動',
        # 対象は空
        対象='',
        # 出来事の種類は ai_setup
        ev='ai_setup',
        # 使うかどうかも入れる
        ai=ai.enabled,
    # 記録の呼び出しの閉じかっこ
    )
    # AIの確かめの部品が起動のときに見つけた問題（AI使用量.json が読めない等）を、1件ずつ「異常」で起動の記録に出す（2026-10-10。無ければ何も出さない）
    # AIの部品が起動のときに見つけた問題（出来事の種類, 文）を1件ずつ見る
    for ev_, msg_ in ai.problems:
        # 「異常」で記録に出す
        rec.log(msg_, 区分='異常', 工程='起動', 対象='', ev=ev_)
    # 「読み取りの準備ができた（何秒）。PDFを待っている」を記録に出す
    rec.log(f'読み取りの準備ができた（{time.time() - t0:.1f}秒）。PDFを待っている', 工程='起動', 対象='', ev='ready', sec=round(time.time() - t0, 1))
    # PDF1本の処理の部品を作って返す
    return PdfProcessor(cfg, pages, header, judge, ai, rec)
```

====

## (4) karimen/watch/venue_check.py

［コードで確かめた］

### 何のためのファイルか（素人向け）

見張りが動き始めるときに、開催場マスタ（開催場の正式名・書き方の違い・FAXの送り元の番号の表）を読んで確かめる「確かめ係」です。2026-10-19 に startup.py から分けました（startup.py が1ファイル350行を超えるため）。見張りの本体（loop.py）や試験は、今までどおり startup.check_venues の名前で呼びます（startup.py がここから読み込んでいる）。

ここがすること
・開催場マスタを読む。使えない（無い・列が足りない・場が0件・開けない・UTF-8 でない）ときは、理由と対処を「異常」で記録に出し、見張りを止める
・UTF-8 でないとき（Excel で別の文字コードのまま保存した等）は、ファイルの頭から何バイト目が読めないかと、「CSV UTF-8（コンマ区切り）」で保存し直す対処を書く（2026-10-19）
・読めたら、何場・FAXの番号が何個かを起動の記録に出す。FAXの番号が1つも無ければ「注意」にする
・別の行に同じ書き方・同じFAXの番号があれば「注意」も出す（止めない）

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数・クラスは無い。関数が2つ。どちらも、このファイルの中に値を覚えない。

| 関数 | 入力 → 出力 | 副作用 |
|:--|:--|:--|
| _bad_byte(path) | ファイルの場所 → UTF-8 として読めない最初のバイトが、ファイルの頭から何バイト目か（1から数える。全部読めれば0） | ファイルを1回、バイトのまま全部読む（書き込みは無い） |
| check_venues(settings, rec) | 設定.json の中身と記録 → 開催場マスタ（VenueMaster） | 使えなければ（VenueMasterError＝無い・列が足りない・場が0件、OSError＝開けない、UnicodeDecodeError＝UTF-8 でない）「異常」（ev=venue_bad。場所と、理由と対処の文と、道筋 trace）を出して SystemExit(1)。読めれば場とFAXの番号の数を記録に出す（ev=venue_loaded。FAXの番号が0個なら「注意」）。別の行に同じ書き方・同じFAXの番号があれば「注意」（ev=venue_dup）も出す |

【失敗の受け止め方】
・check_venues：開催場マスタを読む1行の失敗のうち、VenueMasterError・OSError・UnicodeDecodeError の3種類だけを catch で受け止める（ほかの種類は受け止めず外へ上がる）。受け止めたら、種類ごとに理由の文を作って記録に出し、見張りを止める。前は VenueMasterError と OSError だけを受け止め、理由は例外の文のままだった（2026-10-19 に UTF-8 でないときと開けないときの対処を足した）
・_bad_byte：UTF-8 として読めない所を探すためだけに UnicodeDecodeError を受け止める（読めれば何もしない）。読む部品が知らせる位置は、読んだ区切りの中の位置なので、ここでファイル全体の頭から数え直す

### コードの全部の行（上から順に）

このファイルの 74行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み）】（1〜13行目）

```python
# ファイルの説明の1行目。見張りの起動のときの開催場マスタの確かめ（2026-10-19 に startup.py から分けた。startup.py が1ファイル350行を超えるため）
"""見張りの起動のときの開催場マスタの確かめ（2026-10-19 watch/startup.py から分けた。startup.py が1ファイル350行を超えるため）。
# 説明の2行目。開催場マスタを読み、使えない（無い・列が足りない・場が0件・読めない・UTF-8 でない）なら理由と対処を記録に出して見張りを止める
・開催場マスタを読み、使えない（無い・列が足りない・場が0件・読めない・UTF-8 でない）なら理由と対処を記録に出して見張りを止める
# 説明の3行目。読めたら場の数とFAXの番号の数を起動の記録に出す。別の行に同じ書き方・同じFAXの番号があれば「注意」も出す。行の終わりの """ で説明の文が閉じる
・読めたら場の数とFAXの番号の数を起動の記録に出す。別の行に同じ書き方・同じFAXの番号があれば「注意」も出す"""

# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印（import：別の部品をこのファイルで使えるようにすること）
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の2行を読み込む（行末のメモのとおり、動かすときは読み込まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # 設定.json の中身の Settings（型の注釈だけに使う）
    from common.config import Settings
    # 開催場マスタの VenueMaster（型の注釈だけに使う）
    from data.venues import VenueMaster

# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む
import traceback
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む
from common.catch import catch, chained
# 記録の Recorder と、場所を Windows の書き方に直す winpath を読み込む
from watch.base.log import Recorder, winpath
```

【関数 _bad_byte（UTF-8 として読めない最初のバイトの場所）】（16〜25行目）

```python
# 関数 _bad_byte の始まり。ファイルの場所 path を受け取り、UTF-8 として読めない最初のバイトが頭から何バイト目かを返す（名前の頭の「_」は、このファイルの中だけで使う印）
def _bad_byte(path: str) -> int:
    # 関数の説明の1行目。UTF-8 として読めない最初のバイトが、ファイルの頭から何バイト目か（1から数える。全部読めれば0）
    """UTF-8 として読めない最初のバイトが、ファイルの頭から何バイト目か（1から数える。全部読めれば0）。
    # 説明の2行目。読む部品の知らせる位置は読んだ区切りの中の位置なので、ファイル全体で数え直す
    読む部品の知らせる位置は読んだ区切りの中の位置なので、ファイル全体で数え直す"""
    # ファイルをバイトのまま読む形（'rb'）で開き、f と呼ぶ（with は、下の字下げした行が終わったら、ファイルを自動で閉じる書き方）
    with open(path, 'rb') as f:
        # 中身を全部、バイトのまま raw に読む
        raw = f.read()
    # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
    caught: list[BaseException] = []
    # 行末のとおり、読めない所を探すための受け止め。UnicodeDecodeError（文字を UTF-8 などの決まりで読めなかった、という失敗の種類）だけを受け止めて caught に足す
    with catch(UnicodeDecodeError, caught.append):  # 読めない所を探すための受け止め（読めれば何もしない）
        # 中身の全部を UTF-8 の文字に直してみる（decode はバイトを文字に直す関数）
        raw.decode('utf-8')
    # 受け止めていれば、その失敗を e に、無ければ None を e に入れる
    e = caught[0] if caught else None
    # e が UnicodeDecodeError なら、読めなかった所の位置（e.start。0から数える）に1を足して返す。そうでなければ（全部読めた）0を返す
    return e.start + 1 if isinstance(e, UnicodeDecodeError) else 0
```

【関数 check_venues（開催場マスタの確かめ）】（28〜74行目）

```python
# 関数 check_venues の始まり。settings（設定.json）と rec を受け取り、開催場マスタを返す
def check_venues(settings: 'Settings', rec: Recorder) -> 'VenueMaster':
    # 関数の説明の1行。開催場マスタを読んで確かめ、場の数とFAXの番号の数を起動の記録に出して返す。別の行に同じ書き方・FAXの番号があれば「注意」も出す
    """開催場マスタを読んで確かめ、場の数とFAXの番号の数を起動の記録に出して返す（2026-10-10）。別の行に同じ書き方・FAXの番号があれば「注意」も出す"""
    # 開催場マスタのクラスと、その誤りの例外を、この関数の中で読み込む
    from data.venues import VenueMaster, VenueMasterError

    # 受け止めた失敗を入れる空の一覧 caught を作る
    caught: list[BaseException] = []
    # ここから下の1行の、開催場マスタの誤り（VenueMasterError）・ファイルの操作の失敗（OSError）・UTF-8 で読めない（UnicodeDecodeError）の3種類の失敗を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方（行末のとおり、2026-10-19 に try/except をなくした）
    with catch((VenueMasterError, OSError, UnicodeDecodeError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 開催場マスタを読む（無い・列が足りない・場が0件なら VenueMasterError になる）
        venues = VenueMaster(settings.venue_master)
    # 失敗を受け止めていれば
    if caught:
        # 受け止めた失敗を e と呼ぶ
        e = caught[0]
        # 行末のとおり、この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            # 2026-10-19 読めない（OSError）・UTF-8 でない（UnicodeDecodeError）ときも、なぜと対処を出し、詳しい記録に道筋を残す（使えない形の文には前から対処が入っている）
            # 上のメモのとおり、開催場マスタの誤り（VenueMasterError）なら（isinstance は「その種類か、その仲間か」を調べる関数）
            if isinstance(e, VenueMasterError):
                # 理由は、その誤りの文のまま（無い・列が無い・場が0件の文に、対処がもとから入っている）
                why = str(e)
            # UTF-8 で読めない（UnicodeDecodeError）なら
            elif isinstance(e, UnicodeDecodeError):
                # 理由の文を作る。ここから文の中身
                why = (
                    # 文の前半：UTF-8 で読めない（頭から何バイト目か・読めなかった訳）と場所。何バイト目かは上の _bad_byte でファイル全体の頭から数える。e.reason は読めなかった訳（英語の短い文。例 invalid start byte）
                    f'UTF-8 で読めない（頭から{_bad_byte(settings.venue_master)}バイト目: {e.reason}）: {settings.venue_master}。'
                    # 文の後半：対処（開催場マスタ.csv を UTF-8 で保存し直す。Excel なら「CSV UTF-8（コンマ区切り）」で保存）
                    '対処: 開催場マスタ.csv を UTF-8 で保存し直す（Excel なら「CSV UTF-8（コンマ区切り）」で保存）'
                # 文の閉じかっこ
                )
            # それ以外（ファイルの操作の失敗 OSError）なら
            else:
                # 理由は、失敗の種類と中身と、対処（ファイルが開けるか、ほかで開いていないか・権限を確かめる）
                why = f'{type(e).__name__}: {e}。対処: 開催場マスタのファイルが開けるか（ほかで開いていないか・権限）を確かめる'
            # 例外の道筋を文字にしてつなぎ、最後の2000文字を tb に入れる（traceback.format_exception は、例外がどこで起きたかの道筋を文字の一覧にする関数）
            tb = ''.join(traceback.format_exception(e))[-2000:]
            # 「開催場マスタが使えないので、見張りを止める。理由」を「異常」で記録に出す（出来事の種類 venue_bad。次の起動で「起動の確かめで止めた」と分かる。場所と道筋も入れる）
            rec.log(f'開催場マスタが使えないので、見張りを止める。理由: {why}', 区分='異常', 工程='起動', 対象='', ev='venue_bad', path=settings.venue_master, trace=tb)
            # 終了コード1で止める（起動.bat は止まって画面に理由を残す。from e は、止めた訳として最初の失敗をつなぐ書き方）
            raise SystemExit(1) from e
    # FAXの番号の数を数える
    nf = len(venues.faxmap)
    # 記録を出す。ここから記録の中身
    rec.log(
        # 文：開催場マスタを読んだ（場所・何場・FAXの番号何個）
        f'開催場マスタを読んだ: {winpath(settings.venue_master)}（{venues.n_places}場・FAXの番号{nf}個）'
        # FAXの番号が0個なら、その困りごとと対処（開催場マスタに「FAXの送り元の番号」を書く）もつなぐ
        + ('。FAXの番号が1つも無いので、見出しの場名が読めない紙は送り元の番号で開催場を決められない。対処: 開催場マスタに「FAXの送り元の番号」を書く' if nf == 0 else ''),
        # 区分：FAXの番号が0個なら「注意」、そうでなければ「正常」
        区分='注意' if nf == 0 else '正常',
        # 工程は「起動」
        工程='起動',
        # 対象は空
        対象='',
        # 出来事の種類は venue_loaded
        ev='venue_loaded',
        # 場の数も入れる
        places=venues.n_places,
        # FAXの番号の数も入れる
        fax=nf,
    # 記録の呼び出しの閉じかっこ
    )
    # 2026-10-10：別の行に同じ書き方・同じFAXの番号があれば「注意」で知らせる（止めない。後の行の場で読む動きは前のまま）
    # 開催場マスタが重なりを見つけていれば（venues.dups が空でなければ）
    if venues.dups:
        # 記録を出す。ここから記録の中身
        rec.log(
            # 文の頭：別の行に同じ書き方・同じFAXの番号がある（後の行の場で読む。見張りは止めない）
            '開催場マスタの別の行に、同じ書き方・同じFAXの番号がある（後の行の場で読む。見張りは止めない）: '
            # 重なりごとに「種類「値」前の場→後の場」を作り、「・」でつなぐ（例：書き方「函館競輪」函館→青森）
            + '・'.join(f'{k_}「{v_}」{a_}→{b_}' for k_, v_, a_, b_ in venues.dups)
            # 直し方（重なっている行を直し、見張りを起動し直す）をつなぐ
            + '。対処: 開催場マスタ.csv の重なっている行を直し、見張りを起動し直す',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は venue_dup
            ev='venue_dup',
            # 重なりの一覧も、種類・値・前の場・後の場の辞書の一覧にして入れる（プログラムが読む記録で数えられるように）
            dups=[dict(種類=k_, 値=v_, 前の場=a_, 後の場=b_) for k_, v_, a_, b_ in venues.dups],
        # 記録の呼び出しの閉じかっこ
        )
    # 開催場マスタを返す
    return venues
```

====

## (5) karimen/watch/intake.py

［コード・試験・記録で確かめた］（2026-10-19 の直しの分は、コードと試験 tests/test_watch_catch_logs.py で確かめた）

### 何のためのファイルか（素人向け）

未分類フォルダの「受付係」です。見張りが数秒ごとに呼ぶと、フォルダを1回見て、読んでよいPDFだけを1本ずつ読み取りに回します。

読む前に確かめること
・書き込みの途中でないか：少しあけて（既定3秒）大きさを見直し、変わっていれば待つ
・PDFの終わりの印（%%EOF）があるか：無ければ待ち、大きさが変わらないまま既定3回続いたら「壊れている」として人に回す
・読む前に消えていないか：消えていたら記録と台帳に残す。フォルダの一覧を取った直後、大きさを調べる前に消えたPDFも「注意」で記録に出す（2026-10-19。前は黙って飛ばしていた）
・開けるか：ほかのソフトが開いているなどで開けなければ、そのPDFだけ飛ばして次へ（次の回にもう一度見る）。「開けない」の記録は同じ状態のファイルにつき1回だけ出し、開けなかった回数・最初に開けなかった時刻・最後の理由は毎回数える。そのPDFを読み始めた・読む前に消えた・壊れていたと分かったときの行に「前に n回・m分開けなかった（最後の理由）」を足す（2026-10-19。開けないまま消えたPDFも、前は黙っていた）

読む順番は、小さい（ページの少ない）PDFが先です。汚い長いPDFの後ろで、短いPDFを待たせないためです。

読み取りに失敗したら次の回にもう一度読み、既定3回失敗したら台帳に「失敗」と書いて人に回します。読み終わったら、元のPDFを読込済フォルダへ移し、台帳に1行足し、記録に終わりの行を出します。終わりの行の見張りの使用メモリが分からないときは「不明」に、分からない理由を付けて書きます（2026-10-19。前は「不明」だけ）。1本にかかった秒と、見張りの使用メモリが目安を超えたら「注意」も出します（この2つの関数は 2026-10-19 に intake_health.py へ移し、Intake が受け継いで使う）。

2026-10-19 から、失敗の受け止めは try / except でなく、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物）で行います。受け止めた失敗は、どこで起きたかの道筋（trace）も、プログラムが読む記録（記録_日付.jsonl）に残します。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数

| 名前 | 中身 | 使う所 |
|:--|:--|:--|
| STEP_OF_STAGE | 止まった工程（記録の「今どこ」の stage）→ 記録の「工程」の欄。無い工程は「受付」 | _failed |
| MEM_LIMIT_MB | 4500。2026-10-19 から intake_health.py にあり、ここでは読み込むだけ（このファイルの中では使わない。前と同じ watch.intake.MEM_LIMIT_MB の名前でも読める） | intake_health.py の check_memory |

【クラス Intake】寿命：起動から終わりまで（loop.py の Watcher.run が1つ作る）。intake_health.py の IntakeHealth を受け継ぐ（_check_slow・check_memory は IntakeHealth の関数を使う）

| 持つ物 | 中身 |
|:--|:--|
| cfg・rec・ledger・process | 見張りの設定・記録・台帳・PDF1本の処理（PdfProcessor.process。試験では身代わり） |
| done_hash | 指紋 → 台帳の行。起動のとき台帳の 読取済・対象外・失敗 の行から作り、読み終わる・失敗にするたびに足す |
| pending | 見つけたがまだ読めていないファイル → 何回目か |
| fails | 指紋 → 読み取りに失敗した回数 |
| lastsize | 終わりの印が無いPDF → 前の回の大きさ |
| to_move | 読込済へ移せなかった元のPDF → 指紋 |
| seen | （パス, 大きさ, 更新時刻）→ 'done'・'broken'・'fail'。同じ状態のファイルを調べ直さない |
| found | 見つけたPDF → 見張りが最初に見つけた時刻（2026-10-17）。読み取り開始の「見つけてから n 秒」に使う。読み取りに失敗してやり直す間は残し、読み終えた・人に回した・読まずに人に回した・読む前に消えた・前に読んだ同じファイルと分かったときに外す |
| unreadable | 開けなかったPDFの状態の集まり。同じ状態の「注意」は1回だけ |
| unopened | 開けなかったPDF → [最初に開けなかった時刻, 回数, 最後の理由]（2026-10-19）。開けなかったたびに数え、読み始め・読む前に消えた・壊れていたの行に足したら外す。前に読んだ同じファイルと分かったときは、行に出さずに外す |
| mem_over | 使用メモリが目安を超えているか（intake_health.py の check_memory が使う） |
| did | この回に何か読んだか（loop.py が待つ秒を決めるのに使う） |

関数（scan_once が上から順に呼ぶ）

| 関数 | すること | 副作用 |
|:--|:--|:--|
| scan_once() | 1回分の段をまとめて呼ぶ | 下の関数のとおり。KeyboardInterrupt と思わぬ例外は受け止めず、loop.py へ出す |
| _write_alive() | 生存.txt に今の時刻を書く | 生存.txt を書き直す |
| _retry_moves() | 移せなかったPDFを移し直す | PDFを移す。to_move・seen を変える |
| check_memory() | 使用メモリが目安を超えたら「注意」（ev=mem_high）を1回（intake_health.py の IntakeHealth の関数） | mem_over を変える |
| _new_files() | 状態の変わったPDFを小さい順に集める | 待っていたPDF・開けなかったPDFのうち消えた物を _vanished に回す。一覧を取った後に消えたPDFを _gone_after_list に回す。初めて見つけたPDFの時刻を found に入れる |
| _gone_after_list(p, e) | 一覧を取った後、大きさを調べる前に消えたPDFを記録（2026-10-19） | 待っていたPDFなら _vanished に回す。そうでなければ「注意」（ev=vanished_after_list。理由・道筋）だけ |
| _finished_size(p, size, k) | 書き終わったかを見る | pending・lastsize・seen を変える。待ち（ev=wait_write・wait_eof）・壊れた（ev=broken_pdf）の記録、壊れたときは台帳に1行。消えた・開けないは _vanished・_open_failed へ |
| _fingerprint(p, k) | 指紋を計算する | 消えた・開けないときは _open_failed で記録 |
| _open_failed(p, k, e) | 終わりの印・指紋を調べるときの失敗を分ける（2026-10-19） | 消えていた（FileNotFoundError）なら _vanished、そのほかのファイルの操作の失敗（OSError）なら _cannot_open |
| _same_file_again(p, h, k) | 前に読んだ同じファイルなら何もしない | 同じ中身の別のPDFなら「もう一度読む」（ev=same_again）を記録。何もしないときは found・unopened から外す |
| _read(p, size2, k, h) | 読み取り開始を記録し（見張りが見つけた時刻・見つけてから何秒・ファイルの更新日時・開けなかった回数と分）、process を呼ぶ | rec.where を変える。did を True に。found は読むだけ（外さない）。unopened から外す。process のどんな失敗（Exception）も受け止めて _failed へ |
| _failed(p, size2, k, h, e) | 失敗を数えて記録（ev=read_fail。道筋は受け止めた例外 e から作る）。決まりの回数で台帳に「失敗」 | fails・seen・done_hash を変える。決まりの回数で found から外す |
| _finished(p, size2, k, h, res) | 読込済へ移し、台帳に1行、終わりの行（ev=read_end。読取済のときは使用メモリも載せ、分からなければ理由（base/log.py の WHY の VmRSS）も載せる。2026-10-19） | seen・done_hash・to_move を変える。found から外す |
| _check_slow(sec) | 1本の秒が目安を超えたら「注意」（ev=slow_pdf）（intake_health.py の IntakeHealth の関数） | 記録だけ |
| _vanished(p, e=None) | 読む前に消えたPDFを記録（ev=vanished）と台帳に残す。例外 e で気づいたときは理由と道筋も、開けなかったことがあればその回数と分も足す | pending・found・unopened から外す |
| _cannot_open(p, k, e) | 開けないPDFを同じ状態につき1回「注意」（ev=pdf_unreadable。道筋付き） | 回数を unopened に数える（毎回）。unreadable に足す |
| _unopened_note(p) | 開けなかった回数・分・最後の理由の文を返す（無ければ空の文字）（2026-10-19） | unopened から外す |

【失敗の受け止め方（2026-10-19 から catch）】
・形は startup.py と同じ：受け止めた失敗を入れる空の一覧 caught を作り、catch(種類, caught.append) の中で失敗しうる処理をする。その後 if caught: で、入っていれば caught[0] で記録を出す。if caught: の中で記録を出す所は with chained(…): で包み、その中でまた例外が起きたら、最初の失敗の道筋をつなぐ
・このファイルでは、catch を「関数を包む」形でも使う：catch(種類, caught.append, default=None)(os.stat)(p) は、os.stat(p) を動かし、指定した種類の失敗なら caught に足して None を返す（default=None）
・_new_files の os.stat：消えた（FileNotFoundError）だけを受け止め、_gone_after_list へ
・_finished_size の os.path.getsize：消えた（FileNotFoundError）だけを受け止め、_vanished へ
・_finished_size の has_eof・_fingerprint の sha：ファイルの操作の失敗（OSError）を受け止め、_open_failed で「消えた」と「開けない」に分ける
・_read の process：どんな失敗（Exception）も受け止め、_failed へ（このPDFだけ数えて、見張りは続ける）。手で止めた（KeyboardInterrupt）は受け止めず、loop.py へ上がる

### コードの全部の行（上から順に）

このファイルの 345行（2026-11-04 に、壊れたPDFの行を起動し直しの後に二重に書かない直しを足した。2026-10-19 の、try / except を catch に替えた直し・秒とメモリの注意を intake_health.py へ移した直し・開けなかった回数を記録に出す直し（版 95d8cbb）の後。版 de434eb で、使用メモリが分からない理由を終わりの行に載せる直しを足した。2026-10-20 に、前に開けなかったPDFが前に読んだ同じファイルだったときの1行を足した）を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み・定数）】（1〜31行目）

```python
# ファイルの説明の1行目。未分類フォルダを1回見て、書き終わったPDFを1本ずつ読む（2026-10-09 に loop.py から分けた。中身は変えていない）
"""未分類フォルダを1回見て、書き終わったPDFを1本ずつ読む（2026-10-09 見張りの起動と繰り返し（watch/loop.py）から分けた。中身は変えていない）。
# 説明の2行目。見張りが覚えておく物（前に読んだ指紋・待っているPDF・失敗の回数・移せなかったPDF・調べたファイルの状態）は Intake が持ち、繰り返しのあいだ持ち続ける
見張りが覚えておく物（前に読んだ指紋・待っているPDF・失敗の回数・移せなかったPDF・調べたファイルの状態）は Intake が持ち、繰り返しのあいだ持ち続ける（2026-10-10 Intake にまとめた）。
# 説明の3行目。2026-10-10 に scan_once を段ごとに名前を付けた関数に分けた（文の順と結果は前と同じ）。開けないPDFは、そのPDFだけ飛ばして次へ進む
2026-10-10 scan_once を段ごとに名前を付けた関数に分けた（文の順と結果は前と同じ）。開けないPDFは、そのPDFだけ飛ばして次へ進む。"""

# os（ファイルやフォルダの場所を扱う部品）を読み込む（import：別の部品をこのファイルで使えるようにすること）
import os
# glob（「*」などの形でファイルを探す部品）を読み込む
import glob
# time（待つ部品）を読み込む
import time
# datetime（日付と時刻を扱う部品）を読み込む
import datetime
# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む
import traceback
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19）
from common.catch import catch, chained
# 記録の部品から、Recorder（記録を書く）・now（今の日時）・winpath（場所を Windows の書き方に直す）を読み込む
from watch.base.log import Recorder, now, winpath
# 台帳の部品から、Ledger（台帳）・sha（指紋）・has_eof（終わりの印があるか）・move_done（読込済へ移す）を読み込む
from watch.base.ledger import Ledger, sha, has_eof, move_done
# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の2行を読み込む（動かすときは読み込まない）
if TYPE_CHECKING:
    # Any（どんな型でもよい）と Callable（呼べる物＝関数）の型の印
    from typing import Any, Callable
    # 見張りの設定の WatchConfig（型の注釈だけに使う）
    from watch.base.config import WatchConfig
# 記録の部品 log.py を、sysinfo という別の名前で読み込む（使用メモリを記録に出すのに使う。as は別の名前を付ける書き方）
from watch.base import log as sysinfo  # 使用メモリ（記録に出す）


# 止まった工程（記録の「今どこ」の stage）→ 記録の「工程」の欄 の対応表の始まり。ここに無い工程は「受付」にする
STEP_OF_STAGE = {
    # 文字の読み取り → 読取
    '文字の読み取り': '読取',
    # R番号の確かめ読み → 読取
    'R番号の確かめ読み': '読取',
    # 画像の取り出し → 読取
    '画像の取り出し': '読取',
    # AIでの確かめ → AI
    'AIでの確かめ': 'AI',
    # 結果を置く → 結果
    '結果を置く': '結果',
    # 名簿との照合 → 照合
    '名簿との照合': '照合',
# 対応表の閉じかっこ
}
# 処理の重さの注意のクラス IntakeHealth と、見張りのメモリの上限 MEM_LIMIT_MB を intake_health.py から読み込む（行末のとおり、秒・メモリの注意は 2026-10-19 に intake_health.py へ移した。MEM_LIMIT_MB はこのファイルの中では使わないが、前と同じ watch.intake.MEM_LIMIT_MB の名前でも読める。noqa: F401 は「読み込んだのに使っていない」の注意を出さない、書き方を調べる道具への印）
from watch.intake_health import IntakeHealth, MEM_LIMIT_MB  # noqa: F401  秒・メモリの注意（2026-10-19 intake_health.py へ移した）

# 台帳の状態の文「PDFが壊れている可能性」を名前 BROKEN で1か所に置く（書くときと、起動のときに台帳から読み直すときに同じ文を使う。2026-11-04）
BROKEN = 'PDFが壊れている可能性'  # 2026-11-04 台帳の状態の文（書くときと、起動のときに読み直すときの1か所）
```

【クラス Intake と、その関数 __init__】（34〜63行目）

```python
# 未分類フォルダを見るクラス Intake の始まり（クラス：値と関数をひとまとめにした型）。( ) の中の IntakeHealth を受け継ぐ（受け継ぐ：IntakeHealth の関数 _check_slow・check_memory を、Intake の関数として使えるようにすること）
class Intake(IntakeHealth):
    # クラスの説明の1行目。書き終わったPDFを1本ずつ読む。寿命は起動から終わりまで
    """未分類フォルダを見て、書き終わったPDFを1本ずつ読む。寿命：起動から終わりまで（覚えた物を繰り返しのあいだ持ち続ける）
    # 説明：cfg は見張りの設定、ledger は台帳、process は PDF1本の処理（PdfProcessor.process。試験では身代わりを渡す）、rec は記録
    ・cfg：見張りの設定（フォルダの場所）。ledger：台帳。process：PDF1本の処理（PdfProcessor.process。試験では身代わり）。rec：記録
    # 説明：done_hash は読み終わった・対象外・失敗にした指紋 → 台帳の行。pending は見つけたがまだ読めていないファイル → 何回目か
    ・done_hash：読み終わった・対象外・失敗にした指紋 → 台帳の行。pending：見つけたがまだ読めていないファイル → 何回目か
    # 説明：fails は指紋 → 読み取りに失敗した回数。lastsize は終わりの印が無いPDFの前の回の大きさ。to_move は移せなかった元のPDF → 指紋
    ・fails：指紋 → 読み取りに失敗した回数。lastsize：終わりの印が無いPDFの、前の回の大きさ。to_move：移せなかった元のPDF → 指紋
    # 説明：seen は（パス, 大きさ, 更新時刻）→ 結果。同じ状態のファイルを毎回調べ直さない
    ・seen：(パス, 大きさ, 更新時刻) → 結果。同じ状態のファイルを毎回調べ直さない
    # 説明：found は見つけたPDF → 見張りが最初に見つけた時刻。読み取り開始の「見つけてから n 秒」に使い、読んだら・消えたら外す（2026-10-17 足した。読み取りに失敗してやり直す間は外さず、読み終えた・人に回した・読まずに人に回した・消えたときに外す）
    ・found：見つけたPDF → 見張りが最初に見つけた時刻（time.time の秒）。読み取り開始の「見つけてから n 秒」に使い、読んだら・消えたら外す
    # 説明：did はこの回に何か読んだか（読んだ直後は、すぐ次を見る）
    ・did：この回に何か読んだか（読んだ直後は、すぐ次を見る）
    # 説明：broken_rows は、壊れていると台帳に書いたPDFの (場所, 大きさ)。起動し直しても同じPDFの行を台帳に二重に書かないために使う（2026-11-04）
    ・broken_rows：壊れていると台帳に書いたPDFの (場所, 大きさ)（2026-11-04）"""

    # 物を作るときに1回だけ動く関数 __init__ の始まり。cfg・ledger・process（PDFの場所と指紋を受け取り、結果の辞書を返す関数）・rec を受け取る
    def __init__(self, cfg: 'WatchConfig', ledger: Ledger, process: 'Callable[[str, str], dict[str, Any]]', rec: Recorder) -> None:
        # 関数の説明の1行。部品と、繰り返しのあいだ覚える物の入れ物を用意する
        """部品と、繰り返しのあいだ覚える物の入れ物を用意する（属性の意味はクラスの説明）"""
        # 見張りの設定を覚える（self. の付いた名前は、この物が持ち続ける値）
        self.cfg = cfg
        # 記録を覚える
        self.rec = rec
        # 台帳を覚える
        self.ledger = ledger
        # PDF1本の処理の関数を覚える
        self.process = process
        # 台帳の行を全部読む（下の2つで使う。2026-11-04 2回読まないよう1回にした）
        rows = ledger.load()
        # 台帳の全部の行のうち、状態が 読取済・対象外・失敗 の行を「指紋 → その行」の辞書にする（起動の前に読んだPDFを覚える。{ … for … if … } は条件に合う物だけで辞書を作る書き方）
        self.done_hash = {r['指紋']: r for r in rows if r['状態'] in ('読取済', '対象外', '失敗')}
        # 2026-11-04 壊れていると台帳に書いたPDF（場所, 大きさ）。見張りが起動し直しても、同じPDFの行を台帳に二重に書かない
        # 台帳の「PDFが壊れている可能性」の行の (元のファイル, 大きさ) を集める（大きさは台帳の文字のまま）
        self.broken_rows = {(r['元のファイル'], r['大きさ']) for r in rows if r['状態'] == BROKEN}
        # 見つけたがまだ読めていないファイル → 何回目か。はじめは空
        self.pending = {}
        # 指紋 → 失敗した回数。はじめは空
        self.fails = {}
        # 終わりの印が無いPDF → 前の回の大きさ。はじめは空
        self.lastsize = {}
        # 移せなかった元のPDF → 指紋。はじめは空
        self.to_move = {}
        # 調べたファイルの状態（パス, 大きさ, 更新時刻）→ 結果（done・broken・fail）。はじめは空
        self.seen: dict[tuple[str, int, int], str] = {}
        # 見張りが最初に見つけた時刻（PDFのパス → time.time の秒）。はじめは空（2026-10-17 足した）
        self.found: dict[str, float] = {}
        # 開けなかったPDFの状態（パス, 大きさ, 更新時刻）の集まり（set：重なりの無い集まり）。同じ状態のファイルの「注意」は1回だけ出すため
        self.unreadable: set[tuple[str, int, int]] = set()
        # 開けなかったPDF → [最初に開けなかった時刻, 回数, 最後の理由]。はじめは空。行末のとおり、開けた（読み始めた）・消えたときの行に出す（2026-10-19）
        self.unopened: dict[str, list[Any]] = {}  # 開けなかったPDF → [最初に開けなかった時刻, 回数, 最後の理由]（開けた・消えたときの行に出す。2026-10-19）
        # 見張りの使用メモリが目安を超えているか。はじめは超えていない
        self.mem_over = False
        # この回に何か読んだか。はじめは読んでいない
        self.did = False
```

【クラス Intake の関数 _vanished（読む前に消えたPDF）】（65〜73行目）

```python
    # 関数 _vanished の始まり。消えたPDFの場所 p と、消えたと気づいた例外 e（省くと None＝例外でなく、無いのを見て気づいた）を受け取る。名前の頭の「_」は、このクラスの中だけで使う関数の目印
    def _vanished(self, p: str, e: BaseException | None = None) -> None:
        # 関数の説明の1行。見つけたが読む前に消えたPDF（誰かが動かした・消した）を、記録と台帳に残し、待ちの一覧から外す。例外 e で気づいたときは理由と道筋も残す
        """見つけたが読む前に消えたPDF（誰かが動かした・消した）を、記録と台帳に残し、待ちの一覧から外す。例外 e で気づいたときは理由と道筋も残す（2026-10-19）"""
        # 例外 e があれば「。理由: 例外の種類: 中身」の文、無ければ空の文字（A if 条件 else B は、条件が合えば A、合わなければ B）
        why = f'。理由: {type(e).__name__}: {e}' if e else ''
        # 例外 e があれば、その道筋を文字にしてつなぎ、最後の2000文字。無ければ空の文字（traceback.format_exception は、例外がどこで起きたかの道筋を文字の一覧にする関数）
        trace = ''.join(traceback.format_exception(e))[-2000:] if e else ''
        # 記録の文：「読む前にPDFが消えた（誰かが動かした・消した）。読まない」に、理由と、開けなかったことがあればその回数・分（_unopened_note）をつなぐ
        msg = f'読む前にPDFが消えた（誰かが動かした・消した）。読まない{why}{self._unopened_note(p)}'
        # 上の文を「注意」で記録に出す（対象はPDFの名前。os.path.basename は場所からファイル名だけを取る関数）。道筋は trace に入れる
        self.rec.log(msg, 区分='注意', 工程='受付', 対象=os.path.basename(p), ev='vanished', trace=trace)
        # 台帳に「読む前に消えた」の行を足す
        self.ledger.add(受付日時=now(), 元のファイル=p, 状態='読む前に消えた')
        # 待ちの一覧から外す（無くても誤りにしない。pop(キー, None) は、キーが無ければ None を返す取り出し方）
        self.pending.pop(p, None)
        # 見つけた時刻の入れ物からも外す（同じ名前で入れ直したら、見つけた時刻を数え直す。2026-10-17）
        self.found.pop(p, None)
```

【クラス Intake の関数 scan_once（未分類フォルダを1回見る）】（75〜93行目）

```python
    # 関数 scan_once の始まり。見張りの繰り返しから毎回呼ばれる
    def scan_once(self) -> None:
        # 関数の説明の1行。手で止めた（KeyboardInterrupt）・思わぬ例外は、ここでは受け止めず、呼んだ側（見張りの繰り返し）が受ける
        """未分類フォルダを1回見て、書き終わったPDFを読む。手で止めた（KeyboardInterrupt）・思わぬ例外は、呼んだ側（見張りの繰り返し）が受ける。"""
        # 生存.txt に今の時刻を書く
        self._write_alive()
        # 前の回に読込済へ移せなかったPDFを、もう一度移す
        self._retry_moves()
        # 見張りの使用メモリが目安を超えていないかを見る（受け継いだ intake_health.py の関数）
        self.check_memory()
        # 未分類フォルダの中で、前の回から状態の変わったPDFを集める（小さい順）
        cand = self._new_files()
        # 1つでもあれば
        if cand:
            # 設定の秒（既定3秒）だけ待つ。行末のメモのとおり、少しあけて大きさを見直し、書き込みの途中かどうかを見るため
            time.sleep(self.cfg.write_wait_sec)  # 書き込み途中かどうか：少しあけて（既定3秒）大きさを見直す
        # 集めたPDFを1本ずつ、場所 p・最初に見た大きさ size・状態 k に分けて繰り返す
        for p, size, k in cand:
            # 書き終わったかを見て、書き終わっていれば今の大きさを size2 に入れる
            size2 = self._finished_size(p, size, k)
            # 書き終わっていなければ（None なら）
            if size2 is None:
                # このPDFは飛ばして次へ（continue：繰り返しの残りを飛ばして次へ進む）
                continue
            # 書き終わったので、待ちの一覧から外す
            self.pending.pop(p, None)
            # 中身の指紋を計算する
            h = self._fingerprint(p, k)
            # 計算できなければ（消えた・開けない）
            if h is None:
                # このPDFは飛ばして次へ
                continue
            # 前に読んだ同じファイルなら（読込済フォルダを使わない設定で、見張りを止めて再開したとき）
            if self._same_file_again(p, h, k):
                # 何もせずに次へ
                continue
            # PDFを1本読む
            self._read(p, size2, k, h)
```

【クラス Intake の関数 _write_alive（生存.txt を書く）】（95〜98行目）

```python
    # 関数 _write_alive の始まり
    def _write_alive(self) -> None:
        # 関数の説明の1行。生存.txt に今の時刻を書く（止まったことに気づくための印）
        """生存.txt に今の時刻を書く（止まったことに気づくための印）"""
        # 台帳フォルダの 生存.txt を、書き直す形（'w'：前の中身を消して書く）で開く（with：抜けるときに必ず閉じる書き方）
        with open(os.path.join(self.cfg.book_dir, '生存.txt'), 'w', encoding='utf-8') as f:
            # 今の日時と改行を書く
            f.write(now() + '\n')
```

【クラス Intake の関数 _retry_moves（移せなかったPDFを移し直す）】（100〜104行目）

```python
    # 関数 _retry_moves の始まり
    def _retry_moves(self) -> None:
        # 関数の説明の1行。前の回に読込済へ移せなかった元のPDFを、もう一度移す
        """前の回に読込済へ移せなかった元のPDFを、もう一度移す"""
        # 移せなかったPDFと指紋の組を1つずつ見る（list(…) で先に写しを作る。回しながら辞書から外すと誤りになるため）
        for p_, h_ in list(self.to_move.items()):
            # もう一度移して、移せたら
            if move_done(p_, h_, self.cfg.done_dir, self.seen, self.rec):
                # 移せなかった一覧から外す
                self.to_move.pop(p_)
```

【クラス Intake の関数 _new_files（新しいPDFを集める）】（106〜127行目）

```python
    # 関数 _new_files の始まり。（パス, 大きさ, 状態）の組の一覧を返す
    def _new_files(self) -> list[tuple[str, int, tuple[str, int, int]]]:
        # 関数の説明の1行。前の回から状態の変わったPDFを、小さい順に返す。前の回までに見つけて、読む前に消えた物は記録に残す
        """未分類フォルダのPDFのうち、前の回から状態の変わった物を、小さい順に (パス, 大きさ, 状態) で返す。前の回までに見つけて、読む前に消えた物は記録に残す"""
        # 未分類フォルダとその下の全部のフォルダから、名前が .pdf（大文字・小文字を問わない）で終わるファイルだけを集める（星2つ（＊＊）の形と recursive=True で下のフォルダの中まで探す。[ … for … if … ] は条件に合う物だけの一覧を作る書き方）
        files = [p for p in glob.glob(os.path.join(self.cfg.in_dir, '**', '*'), recursive=True) if p.lower().endswith('.pdf') and os.path.isfile(p)]
        # 前回までに見つけて、読む前に消えたもの（開けないまま消えたPDFも。2026-10-19 前は黙っていた）
        # 前の回までに見つけて待っているファイルと、開けなかったファイルのうち待ちの一覧に無い物を、1つずつ見る（list(…) で写しを作ってから回す。中で一覧から外すため。[ … for … if … ] は条件に合う物だけの一覧を作る書き方）
        for p in list(self.pending) + [q for q in self.unopened if q not in self.pending]:
            # もう無ければ
            if not os.path.exists(p):
                # 「読む前に消えた」として記録と台帳に残す
                self._vanished(p)
        # 候補を入れる空の一覧
        cand = []
        # 見つけたPDFを1本ずつ見る
        for p in files:
            # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
            caught: list[BaseException] = []
            # 大きさと更新時刻を調べる（os.stat はファイルの様子を返す関数）。catch(…) で os.stat を包んでから p を渡して動かす書き方で、一覧を取った後に消えていた（FileNotFoundError）ときだけ受け止めて caught に足し、st は None になる（default=None）。行末のとおり、2026-10-19 に try/except をなくした
            st = catch(FileNotFoundError, caught.append, default=None)(os.stat)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。一覧を取った後に消えたPDFは飛ばす
            # 消えていたら
            if caught:
                # 下の記録を出す中でまた例外が起きたら、その道筋に受け止めた失敗の道筋をつなぐ（chained。道筋を減らさないため）
                with chained(caught[0]):
                    # 一覧を取った後に消えたPDFとして記録に出す（前は黙って飛ばしていた）
                    self._gone_after_list(p, caught[0])
                # 飛ばして次へ（continue：繰り返しの残りを飛ばして次へ進む）
                continue
            # 状態＝（パス, 大きさ, 更新時刻）。更新時刻は ns（10億分の1秒）の整数
            k = (p, st.st_size, st.st_mtime_ns)
            # 同じ状態をもう調べてあれば
            if k in self.seen:
                # 飛ばして次へ
                continue
            # 候補に（パス, 大きさ, 状態）を足す
            cand.append((p, st.st_size, k))
            # このパスを初めて見つけたときだけ、今の時刻を見つけた時刻として覚える（setdefault は、まだ無いときだけ入れる。行末のとおり、書き込みの途中で待っても最初の時刻のまま。2026-10-17）
            self.found.setdefault(p, time.time())  # 見張りが最初に見つけた時刻（書き込みの途中で待っても、最初の時刻のまま）
        # 大きさの小さい順に並べ替える（key=lambda c: c[1] は「2つ目＝大きさで比べる」の意味）。行末のメモのとおり、ページの少ないPDFを先に読み、汚い長いPDFの後ろで待たせない
        cand.sort(key=lambda c: c[1])  # 小さい（ページの少ない）PDFから先に読む：汚い長いPDFの後ろで待たせない
        # 候補の一覧を返す
        return cand
```

【クラス Intake の関数 _gone_after_list（一覧を取った後に消えたPDF）】（129〜141行目）

```python
    # 関数 _gone_after_list の始まり。p（PDFの場所）と e（消えたと分かった例外）を受け取る（2026-10-19 足した）
    def _gone_after_list(self, p: str, e: BaseException) -> None:
        # 関数の説明の1行。一覧を取った後に消えたPDFを記録に出す（前は黙って飛ばした）。前の回から待っているPDFなら「読む前に消えた」として台帳にも残す（2回出さない）
        """一覧を取った後に消えたPDFを記録に出す（2026-10-19。前は黙って飛ばした）。前の回から待っているPDFなら「読む前に消えた」として台帳にも残す（2回出さない）"""
        # 前の回から待っているPDFなら
        if p in self.pending:
            # 「読む前に消えた」として、理由と道筋付きで記録と台帳に残す（待ちの一覧からも外れる）
            self._vanished(p, e)
            # ここで終わる（下の記録は出さない＝2回出さない）
            return
        # 「注意」の記録を出す。ここから記録の中身
        self.rec.log(
            # 文：未分類フォルダの一覧を取った後、大きさを調べる前にPDFが消えた（誰かが動かした・消した）。読まずに飛ばす（また入れば次の回に読む）、理由
            f'未分類フォルダの一覧を取った後、大きさを調べる前にPDFが消えた（誰かが動かした・消した）。読まずに飛ばす（また入れば次の回に読む）。理由: {type(e).__name__}: {e}',
            # 区分は「注意」
            区分='注意',
            # 工程は「受付」
            工程='受付',
            # 対象はPDFの名前
            対象=os.path.basename(p),
            # 出来事の種類は vanished_after_list
            ev='vanished_after_list',
            # 受け止めた例外の道筋の最後の2000文字
            trace=''.join(traceback.format_exception(e))[-2000:],
        # 記録の呼び出しの閉じかっこ。台帳には書かない
        )
```

【クラス Intake の関数 _cannot_open（開けないPDF）】（143〜159行目）

```python
    # 関数 _cannot_open の始まり。p（PDFの場所）・k（状態）・e（開けなかった例外）を受け取る
    def _cannot_open(self, p: str, k: tuple[str, int, int], e: OSError) -> None:
        # 関数の説明の1行目。ほかのソフトが開いている・権限が無い等で開けないPDFを、同じ状態のファイルにつき1回だけ「注意」で記録に出す
        """開けないPDF（ほかのソフトが開いている・権限が無い等）を、同じ状態のファイルにつき1回だけ「注意」で記録に出す。
        # 説明の2行目。読んだ印は付けないので、次の回にもう一度見る（前は例外のままその回の残りのPDFを読まず、小さい順なので毎回先頭で止まりえた）
        読んだ印は付けないので、次の回にもう一度見る（2026-10-10。前は例外のままその回の残りのPDFを読まず、小さい順なので毎回先頭で止まりえた）"""
        # このPDFの開けなかった数えを取り出す。まだ無ければ [今の時刻, 0回, 空の理由] を入れてから取り出す（setdefault は、まだ無いときだけ入れる）。行末のとおり、毎回数え、開けた・消えたときにまとめて出す（2026-10-19。前は2回目からは黙っていた）
        u = self.unopened.setdefault(p, [time.time(), 0, ''])  # 毎回数え、開けた・消えたときにまとめて出す（2026-10-19 前は2回目からは黙っていた）
        # 回数を1つ増やす
        u[1] += 1
        # 最後の理由を「例外の種類: 中身」で覚える
        u[2] = f'{type(e).__name__}: {e}'
        # この状態をもう記録に出していれば
        if k in self.unreadable:
            # 何もせずに終わる
            return
        # 出した、と覚える
        self.unreadable.add(k)
        # 「注意」の記録を出す。ここから記録の中身
        self.rec.log(
            # 文：PDFを開けないので、このPDFは飛ばして次のPDFへ進む（次の回にもう一度見る）、理由、続くときの対処
            f'PDFを開けないので、このPDFは飛ばして次のPDFへ進む（次の回にもう一度見る）。理由: {type(e).__name__}: {e}。続くときの対処: PDFを開いているソフトを閉じる・ファイルの権限を確かめる',
            # 区分は「注意」
            区分='注意',
            # 工程は「受付」
            工程='受付',
            # 対象はPDFの名前
            対象=os.path.basename(p),
            # 出来事の種類は pdf_unreadable
            ev='pdf_unreadable',
            # 受け止めた例外の道筋の最後の2000文字（行末のとおり、2026-10-19 に道筋も詳しい方の記録に残すようにした）
            trace=''.join(traceback.format_exception(e))[-2000:],  # 2026-10-19 道筋も詳しい方の記録に残す
        # 記録の呼び出しの閉じかっこ
        )
```

【クラス Intake の関数 _unopened_note（開けなかった回数・分の文）】（161〜164行目）

```python
    # 関数 _unopened_note の始まり。p（PDFの場所）を受け取り、文を返す（2026-10-19 足した）
    def _unopened_note(self, p: str) -> str:
        # 関数の説明の1行。開けなかった回数・分・最後の理由の文（開けなかったことが無ければ空）。数えた分は外す
        """開けなかった回数・分・最後の理由の文（開けなかったことが無ければ空）。数えた分は外す（2026-10-19）"""
        # このPDFの開けなかった数えを取り出して、入れ物から外す（無ければ None）
        u = self.unopened.pop(p, None)
        # 数えがあれば「。前に何回・何分開けなかった（最後の理由: …）」の文を返す。分は、最初に開けなかった時刻から今までの秒を60で割り、小数1桁にする。数えが無ければ空の文字を返す
        return f'。前に{u[1]}回・{(time.time() - u[0]) / 60:.1f}分開けなかった（最後の理由: {u[2]}）' if u else ''
```

【クラス Intake の関数 _finished_size（書き終わったかを見る）】（166〜215行目）

```python
    # 関数 _finished_size の始まり。p（PDF）・size（最初に見た大きさ）・k（状態）を受け取り、書き終わっていれば今の大きさ、そうでなければ None を返す
    def _finished_size(self, p: str, size: int, k: tuple[str, int, int]) -> int | None:
        # 関数の説明の1行。書き込み途中・終わりの印が無い・壊れている・消えた・開けないときは None（記録は出す）
        """PDFが書き終わったかを見る。書き終わっていれば今の大きさを返す。書き込み途中・終わりの印が無い・壊れている・消えた・開けないときは None（記録は出す）"""
        # 受け止めた失敗を入れる空の一覧 caught を作る
        caught: list[BaseException] = []
        # 今の大きさを調べる（os.path.getsize を catch で包んでから p を渡して動かす）。消えていた（FileNotFoundError）ときだけ受け止めて caught に足し、size2 は None になる。行末のとおり、消えたら下で記録する
        size2 = catch(FileNotFoundError, caught.append, default=None)(os.path.getsize)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。消えたら下で記録
        # 消えていたら
        if caught:
            # 下の記録を出す中でまた例外が起きたら、その道筋に受け止めた失敗の道筋をつなぐ
            with chained(caught[0]):
                # 「読む前に消えた」として、理由と道筋付きで残す
                self._vanished(p, caught[0])
            # None を返す
            return None
        # このPDFを待つのが何回目か（前の回までの数＋1。まだ無ければ 0＋1）
        n = self.pending.get(p, 0) + 1
        # 待っている間に大きさが変わった、または大きさが 0 なら（まだ書いている）
        if size2 != size or size == 0:
            # 何回目かを覚える
            self.pending[p] = n
            # 「書き込んでいる途中なので、書き終わるのを待つ（何回目）」を記録に出す
            self.rec.log(f'PDFを書き込んでいる途中なので、書き終わるのを待つ（{n}回目）', 工程='受付', 対象=os.path.basename(p), ev='wait_write', n=n)
            # None を返す（次の回にまた見る）
            return None
        # 受け止めた失敗の一覧を、空に戻す
        caught = []
        # 終わりの印（%%EOF）があるかを調べる（has_eof を catch で包んでから p を渡して動かす）。ファイルの操作の失敗（OSError。消えた FileNotFoundError も、その仲間）を受け止めて caught に足し、eof は None になる。行末のとおり、消えた・開けないは下で分ける
        eof = catch(OSError, caught.append, default=None)(has_eof)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。消えた・開けないは下で分ける
        # 失敗を受け止めていれば
        if caught:
            # 消えていたら「読む前に消えた」、開けないなら「開けない」として記録に出す（_open_failed）
            self._open_failed(p, k, caught[0])
            # None を返す（開けないときは次の回にまた見る）
            return None
        # 終わりの印が無ければ
        if not eof:
            # 前の回の大きさと違えば
            if self.lastsize.get(p) != size2:
                # 待つ回数を1から数え直す（行末のメモのとおり、大きさが変わった＝まだ書いている）
                n = 1  # 前の回から大きさが変わった＝まだ書いている。数え直す
            # 今の大きさを覚える
            self.lastsize[p] = size2
            # まだ決まりの回数（既定3回）に届いていなければ
            if n < self.cfg.eof_tries:
                # 何回目かを覚える
                self.pending[p] = n
                # 「終わりの印が無いので、書き終わるのを待つ（何回目。何回目で人に回す）」を「注意」で記録に出す
                self.rec.log(f'PDFの終わりの印が無いので、書き終わるのを待つ（{n}回目。{self.cfg.eof_tries}回目で人に回す）', 区分='注意', 工程='受付', 対象=os.path.basename(p), ev='wait_eof', n=n)
                # None を返す
                return None
            # 決まりの回数に届いた：待ちの一覧から外す
            self.pending.pop(p, None)
            # 見つけた時刻の入れ物からも外す（行末のとおり、読まずに人に回すので、同じ名前で入れ直したら数え直す。2026-10-17）
            self.found.pop(p, None)  # 読まずに人に回す：同じ名前で入れ直したら、見つけた時刻を数え直す
            # このファイルの状態に「壊れている」の印を付ける（同じ状態のうちは、もう見ない）
            self.seen[k] = 'broken'
            # 前の起動で壊れていると台帳に書いたPDFと同じ場所・同じ大きさなら（見張りが起動し直した後など）
            if (p, str(size2)) in self.broken_rows:
                # 2026-11-04 前の起動で壊れていると台帳に書いたPDFと同じ場所・同じ大きさ（見張りが起動し直した後など）。終わりの印の確かめは今までどおりして、台帳には書き足さない
                # 「注意」の1行を出す（台帳には書き足さないこと・現場の対処を書く）
                self.rec.log(
                    # 記録の文。前に台帳に書いたPDFと同じなので書き足さないこと・対処（スキャンし直して入れ直す）と、開けなかった回数の文
                    f'前に壊れていると台帳に書いたPDFと同じ（同じ場所・同じ大きさ）。読まずに人に回したまま、台帳には書き足さない。対処: スキャンし直して入れ直す{self._unopened_note(p)}',
                    # 区分は注意（人が見る物だが、台帳にはもう書いてある）
                    区分='注意',
                    # 工程は受付
                    工程='受付',
                    # 対象はPDFの名前
                    対象=os.path.basename(p),
                    # 出来事の種類は broken_again
                    ev='broken_again',
                # 記録の呼び出しの閉じかっこ
                )
                # 読まずに終わる（None を返す）
                return None
            # 壊れていると台帳に書くPDFの (場所, 大きさ) を覚える（同じ起動の中でも二重に書かない）
            self.broken_rows.add((p, str(size2)))
            # 「異常」の記録を出す。ここから記録の中身
            self.rec.log(
                # 文：PDFが壊れている（終わりの印が無いまま大きさが変わらない）、読まずに人に回す、対処はスキャンし直して入れ直す。開けなかったことがあれば、その回数・分もつなぐ（_unopened_note。2026-10-19）
                f'PDFが壊れている（終わりの印が無いまま大きさが変わらない）。読まずに人に回す。対処: スキャンし直して入れ直す{self._unopened_note(p)}',
                # 区分は「異常」
                区分='異常',
                # 工程は「受付」
                工程='受付',
                # 対象はPDFの名前
                対象=os.path.basename(p),
                # 出来事の種類は broken_pdf
                ev='broken_pdf',
            # 記録の呼び出しの閉じかっこ
            )
            # 台帳に「PDFが壊れている可能性」の行を足す（メモは「終わりの印(%%EOF)が無い。スキャンし直してください」）
            self.ledger.add(受付日時=now(), 元のファイル=p, 大きさ=size2, 状態=BROKEN, メモ='終わりの印(%%EOF)が無い。スキャンし直してください')
            # None を返す
            return None
        # 書き終わっている：今の大きさを返す
        return size2
```

【クラス Intake の関数 _fingerprint（指紋を計算する）】（217〜224行目）

```python
    # 関数 _fingerprint の始まり。p（PDF）と k（状態）を受け取り、指紋の文字か None を返す
    def _fingerprint(self, p: str, k: tuple[str, int, int]) -> str | None:
        # 関数の説明の1行。消えた・開けないときは None（記録は出す）
        """PDFの中身の指紋を返す。消えた・開けないときは None（記録は出す）"""
        # 受け止めた失敗を入れる空の一覧 caught を作る
        caught: list[BaseException] = []
        # 中身の指紋を計算する（sha を catch で包んでから p を渡して動かす）。ファイルの操作の失敗（OSError）を受け止めて caught に足し、h は None になる。行末のとおり、消えた・開けないは下で分ける
        h = catch(OSError, caught.append, default=None)(sha)(p)  # 2026-10-19 try/except をなくす（精髄 04 I15）。消えた・開けないは下で分ける
        # 失敗が無ければ
        if not caught:
            # 指紋を返す
            return h
        # 消えていたら「読む前に消えた」、開けないなら「開けない」として記録に出す
        self._open_failed(p, k, caught[0])
        # None を返す
        return None
```

【クラス Intake の関数 _open_failed（開いて調べるときの失敗を分ける）】（226〜232行目）

```python
    # 関数 _open_failed の始まり。p（PDF）・k（状態）・e（受け止めた例外）を受け取る（2026-10-19 足した）
    def _open_failed(self, p: str, k: tuple[str, int, int], e: BaseException) -> None:
        # 関数の説明の1行。PDFを開いて調べる（終わりの印・指紋）ときの失敗を、消えていたら「読む前に消えた」、ほかは「開けない」として記録に出す
        """PDFを開いて調べる（終わりの印・指紋）ときの失敗を、消えていたら「読む前に消えた」、ほかは「開けない」として記録に出す（2026-10-19 try/except をなくす）"""
        # 下の記録を出す中でまた例外が起きたら、その道筋に e の道筋をつなぐ（chained）
        with chained(e):
            # 消えていた（FileNotFoundError）なら（isinstance：その種類の物かを調べる関数）
            if isinstance(e, FileNotFoundError):
                # 「読む前に消えた」として、理由と道筋付きで記録と台帳に残す
                self._vanished(p, e)
            # そのほかのファイルの操作の失敗（OSError：ほかのソフトが開いている・権限が無い等）なら
            elif isinstance(e, OSError):
                # 開けないPDFとして「注意」を出す（同じ状態なら1回だけ。回数は毎回数える）
                self._cannot_open(p, k, e)
```

【クラス Intake の関数 _same_file_again（前に読んだ同じファイルか）】（234〜248行目）

```python
    # 関数 _same_file_again の始まり。p（PDF）・h（指紋）・k（状態）を受け取り、何もしないなら True を返す
    def _same_file_again(self, p: str, h: str, k: tuple[str, int, int]) -> bool:
        # 関数の説明の1行。前に読んだ同じファイル（読込済フォルダを使わない設定で、見張りを止めて再開したとき）なら True
        """前に読んだ同じファイル（読込済フォルダを使わない設定で、見張りを止めて再開したとき）なら True（何もしない）。"""
        # 同じ指紋を前に読んでいて、そのときの元のファイルの場所も同じで、読込済フォルダを使わない設定なら
        if h in self.done_hash and self.done_hash[h].get('元のファイル') == p and not self.cfg.done_dir:
            # この状態に「済み」の印を付ける
            self.seen[k] = 'done'
            # 読まないので、見つけた時刻の入れ物から外す（2026-10-17）
            self.found.pop(p, None)
            # 直した日付と理由のコメント（前は開けなかった数えを黙って捨てていた。読まないので開けた行が無く、ここで出してから外す。2026-10-20）
            # 2026-10-20 前は開けなかった数えを黙って捨てていた。読まないので開けた行が無く、ここで回数・分・最後の理由を出してから外す
            # 開けなかった回数・分・最後の理由の文を取り出し、数えを外す（開けなかったことが無ければ空の文）
            note = self._unopened_note(p)
            # 開けなかったことがあったときだけ
            if note:
                # 「前に開けなかったPDFが開けたが、前に読んだ同じファイルなので読まない」に回数・分・最後の理由を足して、正常の1行で出す（ev unopened_done）
                self.rec.log(f'前に開けなかったPDFが開けたが、前に読んだ同じファイル（読込済フォルダを使わない設定）なので読まない{note}', 工程='受付', 対象=os.path.basename(p), ev='unopened_done')
            # True を返す（何もしない）。行末のメモも同じ意味
            return True  # 読込済フォルダを使わない設定で、見張りを止めて再開したとき：前に読んだ同じファイル。何もしない
        # 同じ指紋を前に読んでいれば（場所が違う・読込済フォルダを使う設定のとき）
        if h in self.done_hash:
            # 同じ中身のPDFがまた入った：もう一度読んで結果を出し直す（何回でも試験できるように。2026-10-05。
            # 前は読まずに読込済へ移していた）
            # 「前に読んだPDFと同じ中身。もう一度読んで結果を出し直す」を記録に出す
            self.rec.log('前に読んだPDFと同じ中身。もう一度読んで結果を出し直す', 工程='受付', 対象=os.path.basename(p), ev='same_again')
        # False を返す（読む）
        return False
```

【クラス Intake の関数 _read（PDFを1本読む）】（250〜278行目）

```python
    # 関数 _read の始まり。p（PDF）・size2（大きさ）・k（状態）・h（指紋）を受け取る
    def _read(self, p: str, size2: int, k: tuple[str, int, int], h: str) -> None:
        # 関数の説明の1行。開始を記録に出し、PDF1本の処理を呼び、失敗なら _failed、読めたら _finished
        """PDFを1本読む：開始を記録に出し、PDF1本の処理を呼び、失敗なら _failed、読めたら _finished"""
        # 記録の「今どこ」を、このPDFの名前・ページ無し・工程「受付」にする
        self.rec.where.update(file=os.path.basename(p), page='', stage='受付')
        # ファイルの更新日時。状態の3つ目（更新時刻の ns）を 1e9（10億）で割って秒にし、日時に直す（エクスプローラーで写すと元のまま残るので、置かれた時刻とは限らない）
        mt_ = datetime.datetime.fromtimestamp(k[2] / 1e9)  # ファイルの更新日時
        # 2026-10-17 取手 15:35：更新日時はエクスプローラーで写しても元のまま（FAX が届いた時刻）残り、見張りが止まらずに動いていたのに
        # 「608.7秒待った」と出た。待った秒は、見張りが最初に見つけた時刻から数える（更新日時は別に出す）
        # 今の時刻（秒）
        t_ = time.time()
        # 見張りが最初に見つけた時刻を取り出す（見つけた記録が無ければ今）。行末のとおり、ここでは入れ物から外さない：読み取りに失敗してやり直すときも、最初に見つけた時刻から数えるため。外すのは読み終えた時（_finished）と、人に回した時（_failed）（2026-10-17）
        f_ = self.found.get(p, t_)  # 見張りが最初に見つけた時刻（見つけた記録が無ければ今）。読み取りの失敗のやり直しでも最初の時刻から数えるので、外すのは読み終えた・人に回した時（2026-10-17）
        # 見つけた時刻を「年-月-日 時:分:秒」の文字にする
        seen_ = f'{datetime.datetime.fromtimestamp(f_):%Y-%m-%d %H:%M:%S}'
        # 「読み取り開始」の記録を出す。ここから記録の中身
        self.rec.log(
            # 文：見張りが見つけた時刻・見つけてから何秒（今の時刻との差）・ファイルの更新日時・大きさ（KB）・指紋の先頭8文字
            f'読み取り開始（見張りが見つけた時刻 {seen_}・見つけてから {t_ - f_:.1f}秒・ファイルの更新日時 {mt_:%Y-%m-%d %H:%M:%S}・大きさ {size2 / 1024:.0f}KB・指紋 {h[:8]}）'
            # 開けなかったことがあれば「。前に何回・何分開けなかった（最後の理由）」をつなぐ（行末のとおり、2026-10-19）
            + self._unopened_note(p),  # 開けなかった回数・分（2026-10-19）
            # 工程は「受付」
            工程='受付',
            # 出来事の種類は read_start
            ev='read_start',
            # プログラムが読む記録に、大きさも入れる
            size=size2,
            # ファイルの更新日時も入れる（欄の名前 placed は前のまま。読む側を壊さない）
            placed=f'{mt_:%Y-%m-%d %H:%M:%S}',
            # 見張りが見つけた時刻も入れる（2026-10-17）
            found=seen_,
            # 見つけてからの秒（小数1桁に丸める）も入れる（2026-10-17）
            wait_sec=round(t_ - f_, 1),
            # 指紋の先頭8文字も入れる
            sha8=h[:8],
        # 記録の呼び出しの閉じかっこ
        )
        # 「この回に何か読んだ」の印を付ける
        self.did = True
        # 受け止めた失敗を入れる空の一覧 caught を作る
        caught: list[BaseException] = []  # 共通の catch は受けた例外を BaseException として渡す（2026-10-19 型の検査に合わせた）
        # ここから下の1行の、思わぬ失敗（Exception：ほとんどすべての例外の親）を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方。行末のとおり、失敗はこのPDFだけ数えて見張りは続ける（手で止めた KeyboardInterrupt は受け止めず、見張りの繰り返しへ上がる）
        with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。失敗はこのPDFだけ数えて見張りは続ける
            # PDF1本の処理を呼び、結果の辞書を res に入れる
            res = self.process(p, h)
        # 失敗を受け止めていれば
        if caught:
            # 下の記録を出す中でまた例外が起きたら、その道筋に読み取りの失敗の道筋をつなぐ（chained）
            with chained(caught[0]):
                # 失敗の後始末をする
                self._failed(p, size2, k, h, caught[0])
            # ここで終わる
            return
        # 読めたので、終わりの後始末をする（行末の pyright: ignore[…] は、型を調べる道具 pyright へ「res が作られていないかもしれない」の注意を出さない印。失敗のときは上で戻るので、ここでは必ず作られている）
        self._finished(p, size2, k, h, res)  # pyright: ignore[reportPossiblyUnboundVariable]  失敗のときは上で戻る
```

【クラス Intake の関数 _failed（読み取りに失敗したPDF）】（280〜304行目）

```python
    # 関数 _failed の始まり。p・size2・k・h と、起きた例外 e を受け取る
    def _failed(self, p: str, size2: int, k: tuple[str, int, int], h: str, e: BaseException) -> None:
        # 関数の説明の1行。失敗の回数を数えて記録に出し、決まりの回数に届いたら台帳に「失敗」と書いて人に回す
        """読み取りに失敗したPDF：失敗の回数を数えて記録に出し、決まりの回数に届いたら台帳に「失敗」と書いて人に回す"""
        # この指紋の失敗の回数を1つ増やす（まだ無ければ 0 から）
        self.fails[h] = self.fails.get(h, 0) + 1
        # 「異常」の記録を出す。ここから記録の中身
        self.rec.log(
            # 文の前半：読み取りに失敗した（何回目）、止まった工程、エラー
            f'読み取りに失敗した（{self.fails[h]}回目）。止まった工程: {self.rec.where["stage"] or "-"}。エラー: {type(e).__name__}: {e}。'
            # 文の後半を、下の条件で選んでつなぐ
            + (
                # 決まりの回数に届いたとき：何回失敗したので、このPDFは人が紙を見て打つ、見張りは続ける、対処
                f'{self.cfg.fail_tries}回失敗したので、このPDFは人が紙を見て打つ。見張りは続ける。対処: PDFを開いて中身を見る・スキャンし直す'
                # （条件）失敗の回数が決まりの回数（既定3回）以上なら、上の文を選ぶ
                if self.fails[h] >= self.cfg.fail_tries
                # そうでなければ「次の回にもう一度読む。見張りは続ける」（A if 条件 else B は、条件が合えば A、合わなければ B）
                else '次の回にもう一度読む。見張りは続ける'
            # 文の後半の閉じかっこ
            ),
            # 区分は「異常」
            区分='異常',
            # 工程は、止まった工程を対応表で直した物（無ければ「受付」）
            工程=STEP_OF_STAGE.get(self.rec.where['stage'], '受付'),
            # ページは、止まったときのページ
            ページ=self.rec.where['page'],
            # 出来事の種類は read_fail
            ev='read_fail',
            # プログラムが読む記録に、失敗の回数も入れる
            n=self.fails[h],
            # 止まった工程（日本語のまま）も入れる
            stage=self.rec.where['stage'],
            # 詳しいエラー（どこで起きたかの道筋）の最後の2000文字も入れる。行末のとおり、2026-10-19 から例外を受け止めた外で呼ぶので、受け止めた例外 e から道筋を作る（前の traceback.format_exc と同じ文になる）
            trace=''.join(traceback.format_exception(e))[-2000:],  # 2026-10-19 例外を受けた外で呼ぶので、例外から道筋を出す（前の format_exc と同じ文）
        # 記録の呼び出しの閉じかっこ
        )
        # 区切りの線を出す（PDF1本の処理の終わり）
        self.rec.sep()
        # 記録の「今どこ」を空に戻す
        self.rec.where.update(file='', page='', stage='')
        # 失敗の回数が決まりの回数に届いていれば
        if self.fails[h] >= self.cfg.fail_tries:
            # 見つけた時刻の入れ物から外す（行末のとおり、人に回したので、同じ名前で入れ直したら数え直す。2026-10-17）
            self.found.pop(p, None)  # 人に回した：同じ名前で入れ直したら、見つけた時刻を数え直す
            # この状態に「失敗」の印を付ける（同じ状態のうちは、もう読まない）
            self.seen[k] = 'fail'
            # この指紋を「済み」として覚える
            self.done_hash[h] = dict(元のファイル=p)
            # 台帳に「失敗」の行を足す（メモは例外の文の先頭200文字）
            self.ledger.add(受付日時=now(), 元のファイル=p, 大きさ=size2, 指紋=h, 状態='失敗', メモ=str(e)[:200])
```

【クラス Intake の関数 _finished（読み終えたPDF）】（306〜345行目）

```python
    # 関数 _finished の始まり。p・size2・k・h と、PDF1本の処理の結果 res を受け取る
    def _finished(self, p: str, size2: int, k: tuple[str, int, int], h: str, res: 'dict[str, Any]') -> None:
        # 関数の説明の1行。元のPDFを読込済へ移し、台帳に1行足し、終わりの行（と、秒・メモリが目安を超えたときの「注意」）を記録に出す
        """読み終えたPDF：元のPDFを読込済へ移し、台帳に1行足し、終わりの行（と、秒・メモリが目安を超えたときの「注意」）を記録に出す"""
        # この状態に「済み」の印を付ける
        self.seen[k] = 'done'
        # 読み終えたので、見つけた時刻の入れ物から外す（2026-10-17）
        self.found.pop(p, None)  # 読み終えた
        # この指紋を「済み」として、元のファイルと結果ファイルの場所を覚える
        self.done_hash[h] = dict(元のファイル=p, 結果ファイル=res.get('結果ファイル', ''))
        # 元のPDFを読込済へ移す。移せなければ
        if not move_done(p, h, self.cfg.done_dir, self.seen, self.rec):
            # 次の回にもう一度移すため覚えておく
            self.to_move[p] = h
        # 台帳に1行足す（受付日時・元のファイル・大きさ・指紋と、結果の辞書の中身。頭の星2つ（＊＊）の res は辞書の中身を「名前=値」の引数に広げる書き方。列に無い名前は台帳では使われない）
        self.ledger.add(受付日時=now(), 元のファイル=p, 大きさ=size2, 指紋=h, **res)
        # 要確認の数（無ければ 0）を整数にする
        ng_ = int(res.get('要確認') or 0)
        # 見張りの使用メモリ（GB）を used_ に入れる。分からないときは None。行末のメモのとおり、分からないときは理由も文に載せる（2026-10-19。前は「不明」だけ）
        used_ = sysinfo.mem_used_gb()  # 分からないときは理由（sysinfo.WHY['VmRSS']）も文に載せる（2026-10-19 前は「不明」だけ）
        # 記録の文に出す使用メモリの字 mem_。gb は「1.2GB」の形（分からなければ「不明」）。分からない（used_ が None）ときだけ、後ろに「（分からない理由: …）」を付ける。理由は、log.py がメモリを読めなかったときに覚えた WHY['VmRSS']（覚えていなければ「-」。get(キー, 既定) は、キーが無いとき既定を返す取り出し方）
        mem_ = sysinfo.gb(used_) + (f'（分からない理由: {sysinfo.WHY.get("VmRSS", "-")}）' if used_ is None else '')
        # 状態が「読取済」なら
        if res['状態'] == '読取済':
            # 終わりの文を組み立てる。ここから文の中身（( ) の中で文字を並べると1つにつながる）
            msg_ = (
                # 何ページ何人 → 確定何人・人が確かめる何人／何秒
                f'読み取り終了: {res.get("ページ数")}ページ {res.get("行数")}人 → 確定{res.get("確定")}人・人が確かめる{ng_}人／{res["所要秒"]}秒'
                # 1ページ目まで何秒／結果のファイル（Windows の書き方）と、読み取れないページがあればその知らせ（無ければ何もつながない）と、見張りの使用メモリ（上の mem_）を1行でつなぐ
                f'（1ページ目まで{res.get("_first", "-")}秒）／結果: {winpath(res.get("結果ファイル", ""))}' + (f'／{res["_memo2"]}' if res.get('_memo2') else '') + f'／使用メモリ {mem_}'
            # 文の閉じかっこ
            )
        # 状態が「対象外」（仮メンではない紙）なら
        elif res['状態'] == '対象外':
            # 「仮メンではない紙（理由）。結果は作らない／何ページ何秒」
            msg_ = f'読み取り終了: 仮メンではない紙（{res.get("メモ", "")}）。結果は作らない／{res.get("ページ数")}ページ {res["所要秒"]}秒'
        # それ以外（仮メンらしいが選手を1人も読めない）なら
        else:
            # 「選手を1人も読めない。人が紙を見て打つ／何ページ何秒」
            msg_ = f'読み取り終了: 仮メンらしいが選手を1人も読めない。人が紙を見て打つ／{res.get("ページ数")}ページ {res["所要秒"]}秒'
        # 「読み取り終了」の記録を出す。ここから記録の中身
        self.rec.log(
            # 上で作った文
            msg_,
            # 区分：要確認がある・読み取れないページがある・読取済でも対象外でもない、のどれかなら「注意」、そうでなければ「正常」
            区分='注意' if ng_ or res.get('_memo2') or res['状態'] not in ('読取済', '対象外') else '正常',
            # 工程は「完了」
            工程='完了',
            # 出来事の種類は read_end
            ev='read_end',
            # プログラムが読む記録に、状態を入れる
            state=res['状態'],
            # ページ数
            pages=res.get('ページ数'),
            # 行数（無ければ 0）
            rows=res.get('行数', 0),
            # 確定の数
            ok=res.get('確定', 0),
            # 要確認の数
            check=ng_,
            # 所要秒（小数の数に直す）
            sec=float(res['所要秒']),
            # 1ページ目までの秒
            first=res.get('_first', ''),
            # 結果ファイルの場所
            out=res.get('結果ファイル', ''),
            # 画像の取り出し方
            how=res.get('_how', ''),
            # 見張りの使用メモリ（GB。上で調べた used_ を使う。分からなければ 0）
            used_gb=round(used_ or 0, 1),
        # 記録の呼び出しの閉じかっこ
        )
        # PDF1本の秒が目安を超えていないかを見る（受け継いだ intake_health.py の関数）
        self._check_slow(float(res['所要秒']))
        # 見張りの使用メモリが目安を超えていないかを見る（受け継いだ intake_health.py の関数）
        self.check_memory()
        # 区切りの線を出す
        self.rec.sep()
        # 記録の「今どこ」を空に戻す
        self.rec.where.update(file='', page='', stage='')
```

====

## (6) karimen/watch/process_pdf.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

PDFを1本読む「作業係」です。受付係（intake.py）から「このPDFを読んで」と渡されると、次の順で進めます。

・元のPDFの写しを受付控えフォルダ（日付ごと）に取り、写しの指紋が元と同じかを確かめる
・写しからページの画像を取り出す
・1ページずつ：文字を読む → 見出しのR番号を読み直して確かめる → 名簿と照らし合わせる（照合） → ページごとの記録を出す → そこまでの結果で CSV を書き直して読取結果フォルダに置く
・最後のページを照合した後に1回だけ：要確認の行をAIで確かめ、確定にした行を CSV に書き戻してから置く（2026-10-28 から。前は1ページごとに AI で確かめていた）
・ページごとの記録（「確定何人・人が確かめる何人・何秒」の行、人が確かめる行の1行ずつの文、R番号の確かめ待ちが後ろのページの照合で決まった・決まらなかったときの行）は、このファイルでは書かず、page_log.py の関数を呼んで出す。この記録の関数（page_report・row_check・settle_report）は 2026-10-19 にこのファイルから page_log.py へ移した（失敗の受け止めの記録を足すと、このファイルが350行を超えるため）。中身の説明は (14) karimen/watch/page_log.py の節にある
・ページの画像を取り出した後と、1ページ読み終えるたびに、読めなかった画像（ファイルが読めない・中身が空・画像にできない）があれば、画像の場所ごとに1行、何回読めなかったか・理由を「注意」で記録に出す（出来事の種類 image_unread。2026-10-19。前は画面にしか出ず、記録では黙って画像なしで続けていた）。読めなかった画像は、画像を読む部品（common/image_io.py）が覚えておき、このファイルが取り出して記録に出す
・最後に、台帳に書く結果（状態・ページ数・行数・確定・要確認・秒・結果ファイルなど）を返す

1ページ読むごとに結果を置き直すので、10枚のPDFでも1枚目の結果はすぐに置かれます（後ろのページが残っている間は、CSV の「状態」の列が「読み取り中(k/N)」、最後のページの後は「完了」）。

結果の CSV を Excel などで開いていて置けないときは、1秒あけて3回までやり直し、それでもだめなら同じ名前のまま、見張りの次の回に置き直します。やり直しの途中で置けたときも、何回失敗したかと最後の理由を記録に出します。次の回からの置き直しでも置けなかった回数は、毎回は記録に出さずに数えておき、置けたとき・置き直しをやめたときの記録に書き足します（2026-10-19。前はどちらも黙っていた）。AIの確かめで思わぬ失敗があっても、そのページは機械の読みのまま置いて読み取りを続けます。

2026-10-19 から、失敗の受け止めは try / except でなく、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物）で行います。受け止めた失敗は、何をしていて・どこで・なぜ（理由）・どう続けたか・続くときに現場がすること（対処）を記録の文に書き、どこで起きたかの道筋（trace）を、プログラムが読む記録（記録_日付.jsonl）に残します。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数

| 名前 | 値 | 意味 |
|:--|:--|:--|
| RESULT_WRITE_RETRIES | 3 | 結果の CSV を置けないときの、やり直しの回数（最初の1回のほかに） |
| RESULT_WRITE_WAIT_SEC | 1.0 | やり直すまで待つ秒 |

関数（クラスの外）
・write_csv(rows_csv, out)：結果の CSV を「一時ファイル（out.tmp）に写す → 置き替える」の順で置く。置けなければ OSError
・race_no_note は 2026-10-17 に check_text.py へ移した（中身は前のまま）。このファイルの中ではもう使わない（使うのは page_log.py）が、試験（tests/test_pdf_paths.py）が process_pdf.race_no_note の名前で呼ぶので、読み込みだけ残している

【クラス PdfProcessor】寿命：起動から終わりまで（startup.py の prepare_parts が1つ作る）

| 持つ物 | 中身 |
|:--|:--|
| cfg | 見張りの設定（受付控え・作業フォルダ・読取結果フォルダ） |
| pages・header・judge・ai | 読み取り（PageReader）・見出しの読み直し（HeaderReader）・照合の入口（Judge）・AIの確かめ（AiChecker） |
| rec | 記録（where に今のページと工程を書く） |
| pending_out | 置けなかった結果の CSV（置く先 → 置く元の result.csv）。retry_pending が置き直す |
| pending_fails | 次の回からの置き直しでも置けなかった回数と最後の理由（置く先 → (回数, 理由)）。置けた・やめたときの記録に書き足して外す（2026-10-19） |

| 関数 | すること | 副作用 |
|:--|:--|:--|
| ailog(m) | AIの確かめの知らせを記録に出す（区分・ev は知らせに付いた値） | 記録だけ |
| place_result(src, out) | 結果の CSV を置く。置けないときは1秒あけて3回までやり直す。置けたかを返す | 一度も置けなければ pending_out に残し、「注意」（ev=result_busy。試した回数・最後の理由・道筋）を置く先ごとに1回。やり直しの途中で置けたときは「注意」（ev=result_retried。失敗した回数・最後の理由・道筋。2026-10-19）。前に置けなかった置く先に置けたときは ev=result_placed_later |
| _pending_note(out) | 置き直しでも置けなかった回数と最後の理由の文を返す（無ければ空。2026-10-19） | pending_fails からその置く先を外す |
| retry_pending() | 置けなかった結果を置き直す（見張りが毎回呼ぶ） | 置けたら pending_out から外し、ev=result_placed_later（それまでに置けなかった回数と理由を足す）。まだ置けなければ記録に出さず、pending_fails の回数を1つ足して最後の理由を入れ替える。置く元が無ければ置き直しをやめ、「注意」（ev=result_pending_gone。それまでに置けなかった回数と理由を足す） |
| _image_notes(page) | 読めなかった画像を、common/image_io.py の take_not_read で取り出し、画像の場所ごとに1行「注意」（ev=image_unread。回数・場所・理由。jsonl には path と n）で記録に出す（2026-10-19） | image_io の読めなかった画像の控えを空にする。記録 |
| process(path, h) | PDF1本を読み、台帳に書く結果の辞書を返す | 受付控えに写しを置く。画像を取り出した後（ページは空）と、1ページ読み終えるたび（ページ k/N）に _image_notes を呼ぶ（2026-10-19）。作業フォルダの古い p*.json・result.csv* を消す。結果の CSV を置く。rec.where を変える。PDF1本の間だけ、記録に出したページの控え seen を持ち、page_log.py の page_report・settle_report・note_bad_total に渡す（2026-10-17。note_bad_total は 2026-10-19）。ページの記録には、照合の入口がページごとに覚えた整理番号の照らした数（judge.mediation_pages）も渡し、紙1本の最後のページの後に、照合を飛ばしたページを mediation_log.skipped で記録に出す（2026-10-22 あっせんの表で整理番号を照らすため） |

ページごとの記録の page_report・row_check・settle_report は、2026-10-19 に PdfProcessor の関数から page_log.py の関数（記録 rec を引数で受け取る形）へ移した。process は page_log.page_report(self.rec, …) のように、自分の記録を渡して呼ぶ。

【失敗の受け止め方（2026-10-19 から catch）】
・形は startup.py の節の「失敗の受け止め方」と同じ：受け止めた失敗を入れる空の一覧 caught を作り、with catch(種類, caught.append): の中で失敗しうる処理をする。指定した種類の失敗が起きたら、そこで処理を抜けて一覧に入る（ほかの種類は受け止めず外へ上がる）。その後の if caught: の中は with chained(…): で包み、この中でまた例外が起きたら、その道筋に最初の失敗の道筋をつなぐ
・place_result・retry_pending：結果の CSV を置けない失敗（OSError）だけを受け止める。catch を関数の飾りとして使い、write_csv に受け止めの仕掛けを付けてから呼ぶ（失敗したら caught に入り、外へは上がらない）
・process の前の結果の CSV を読む所：開けない・文字の形・CSV の形の失敗（OSError・ValueError・csv.Error）を受け止め、「注意」（ev=prev_result_unreadable。前の結果の場所・理由・道筋）を出して、この結果は指紋付きの別名で置く
・process のAIの確かめ：どんな失敗でも（Exception）受け止め、「異常」（ev=ai_error。理由・対処・道筋）を出して、そのページは機械の読みのまま続ける
・受け止めない物：写しの指紋が元と違う（RuntimeError）・画像を取り出せない・ページを読めないなど、上のほかの失敗は外へ上がり、intake.py がそのPDFの失敗として扱う

【process の流れの中の工程の名前】
rec.where['stage'] に入る名前は、画像の取り出し → 文字の読み取り → R番号の確かめ読み → 名簿との照合 → AIでの確かめ → 結果を置く → 後片付け。失敗したとき、intake.py の _failed がこの名前を記録の「止まった工程」に出す

【process が返す結果の辞書】

| 場合 | 状態 | 主な中身 |
|:--|:--|:--|
| 全部のページで登録番号が見つからない | 対象外 | メモ「登録番号＋期が見つからない」 |
| 照合の行が1つも無い | 対象外 | メモ「仮メンの行が取れない（あっせん表など）」 |
| 選手を読めた行がある | 読取済 | 行数・確定・要確認・所要秒・結果ファイル・受付控え・メモ（読み取れないページ・画像の取り出し方・1ページ目までの秒） |
| 行はあるが選手を1人も読めない | 仮メンらしいが読めない | 同上 |

_first・_how・_memo2 の3つは記録の文に使うだけで、台帳の列には無いので台帳には入らない（Ledger.add は台帳の列の名前だけを使う）。

### コードの全部の行（上から順に）

このファイルの 334行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み・定数）】（1〜41行目）

```python
# ファイルの説明の1行目。PDFを1本読む（受付控えへ写す→ページを読む→見出しの読み直し→照合→AIの確かめ→結果を置く）。2026-10-08 に見張りから分け、2026-10-10 に PdfProcessor にまとめた
"""PDFを1本読む（受付控えへ写す→ページを読む→見出しの読み直し→照合→AIの確かめ→結果を置く）（2026-10-08 構成の作り直しで見張りから分けた。2026-10-10 PdfProcessor にまとめた）。
# 説明の2行目。ページごとの記録（page_report・row_check・settle_report）は 2026-10-19 に page_log.py へ移した
ページごとの記録（page_report・row_check・settle_report）は 2026-10-19 に watch/page_log.py へ移した
# 説明の3行目。読み取りと照合の部品は、起動の準備（startup.py）が作って PdfProcessor に渡す
読み取りと照合の部品は、起動の準備（watch/startup.py）が作って PdfProcessor に渡す
# 説明の4行目。ここから、2026-10-10 に開発の基準と照らして直したことの一覧
2026-10-10 開発の基準との照合で直したこと
# 直したこと：AIの確かめが例外になっても、そのページは機械の読みのまま置いて続ける（前は PDF1本ごと失敗した）
・AIの確かめが例外になっても、そのページは機械の読みのまま置いて続ける（「異常」と呼び出しの道筋を記録。前は PDF1本ごと失敗した）
# 直したこと：照合は Judge.run で呼び、Tesseract の失敗は Judge.take_tess_fails で受け取る
・照合は Judge.run（引数の形を組み立てずに呼ぶ口）で呼び、Tesseract の失敗は Judge.take_tess_fails で受け取る
# 直したこと：AIの記録の区分は、文の言葉でなく値（AiNote）で受け取る
・AIの記録の区分は、文の言葉でなく値（judge/ai/check.py の AiNote）で受け取る
# 直したこと：結果の CSV を置けないときは、1秒あけて3回までやり直し、だめなら同じ名前のまま次の回に置き直す（別名は使わない）
・結果の CSV を置けない（ほかのソフトで開いている）ときは、1秒あけて3回までやり直し、だめなら同じ名前のまま次の回に置き直す（別名は使わない）"""

# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印（import：別の部品をこのファイルで使えるようにすること）
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の6行を読み込む（行末のメモのとおり、動かすときは読み込まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # Any（どんな型でもよい）の型の印
    from typing import Any
    # ページ全体を読む PageReader（型の注釈だけに使う）
    from ocr.pages import PageReader
    # 見出しのR番号を読み直す HeaderReader（型の注釈だけに使う）
    from ocr.header_race import HeaderReader
    # 照合の入口 Judge（型の注釈だけに使う）
    from judge.result import Judge
    # AIの確かめ AiChecker（型の注釈だけに使う）
    from judge.ai.check import AiChecker
    # 見張りの設定 WatchConfig（型の注釈だけに使う）
    from watch.base.config import WatchConfig

# os（ファイルやフォルダの場所を扱う部品）を読み込む
import os
# re（正規表現：文字の形の決まりで探す仕組み）の部品を読み込む
import re
# csv（CSV を読み書きする部品）を読み込む
import csv
# glob（「*」などの形でファイルを探す部品）を読み込む
import glob
# time（時刻を数える・待つ部品）を読み込む
import time
# shutil（ファイルを写す部品）を読み込む
import shutil
# datetime（日付と時刻を扱う部品）を読み込む
import datetime
# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む
import traceback
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19）
from common.catch import catch, chained
# 記録の Recorder と、場所を Windows の書き方に直す winpath を読み込む
from watch.base.log import Recorder, winpath
# 指紋を計算する sha を読み込む
from watch.base.ledger import sha
# PDF1本の間だけ覚える物の入れ物 PdfJob を読み込む（行末のメモのとおり、PDF ごとに新しく作る）
from common.job import PdfJob  # PDF1本の間だけ覚える物（PDF ごとに新しく作る）
# 一時ファイルに書いてから置き替える仕掛け write_then_replace を読み込む（書きかけのファイルを置かないため）
from common.fileio import write_then_replace
# 画像を読み書きする部品 common/image_io.py を読み込む（中の物を image_io.名前 で呼ぶ）。行末のとおり、読めなかった画像を取り出して、ページの記録に載せるのに使う（2026-10-19）
from common import image_io  # 読めなかった画像を取り出してページの記録に載せる（2026-10-19）
# ページごとの記録のファイル page_log.py を読み込む（中の関数を page_log.名前 で呼ぶ）。行末のとおり、2026-10-19 に PdfProcessor の page_report・row_check・settle_report をそこへ移した
from watch import page_log  # ページごとの記録（2026-10-19 PdfProcessor の page_report・row_check・settle_report を移した）
# 整理番号のマスタと照らせなかったページを記録に出す mediation_log.py を読み込む（2026-10-22 あっせんの表で整理番号を照らすため）
from watch import mediation_log  # 整理番号のマスタ（あっせんの表）と照らせなかったページの記録（2026-10-22）
# R番号の決まり方の文を作る race_no_note を、check_text.py から読み込む。このファイルの中では使わないが、行末のとおり、試験が process_pdf から読むので残している（2026-10-17 にこのファイルから check_text.py へ移した）。noqa: F401 は「読み込んだのにこのファイルで使っていない」の注意を出さない、書き方を調べる道具への印
from watch.check_text import race_no_note  # noqa: F401  R番号の決まり方の文（試験が process_pdf から読む。2026-10-17 check_text.py へ移した）
# 車番の決まらなかった読み落としの行かを見分ける missed を、check_text.py から読み込む。PDF1本の結果の人数で、その行を人が確かめるに数えるのに使う（2026-10-20）
from watch.check_text import missed  # 車番の決まらなかった読み落としの行か（人が確かめるに数える。2026-10-20）


# 結果の CSV を置けないときに、やり直す回数（最初の1回のほかに3回）
RESULT_WRITE_RETRIES = 3
# 結果の CSV を置き直すまで待つ秒（1秒。Excel などで開いているとき、閉じられるのを少し待つ）
RESULT_WRITE_WAIT_SEC = 1.0
```

【関数 write_csv（結果の CSV を置く）】（44〜47行目）

```python
# 関数 write_csv の始まり。rows_csv（作った結果の CSV）と out（置く先）を受け取る
def write_csv(rows_csv: str, out: str) -> None:
    # 関数の説明の1行。一時ファイル→名前変更の順で置くので、書きかけを置かない
    """結果のCSVを置く（一時ファイル→名前変更。書きかけを置かない）"""
    # 置く先の名前に .tmp を付けた一時ファイルの場所を tmp として受け取る。with を抜けると、一時ファイルを置く先の名前に置き替える（置き替えに失敗すると OSError）
    with write_then_replace(out) as tmp:
        # 作った結果の CSV を一時ファイルへ写す
        shutil.copy(rows_csv, tmp)
```

【関数 race_no_note（R番号がどう決まったかの文）】
2026-10-17 に check_text.py へ移した。解説は (7) karimen/watch/check_text.py の節にある。このファイルは上の読み込みで、試験が前と同じ名前（process_pdf.race_no_note）で呼べるようにしているだけで、中では使わない（ページの記録で使うのは page_log.py）。

【関数 page_report・row_check・settle_report（ページごとの記録）】
2026-10-19 に page_log.py へ移した（PdfProcessor の関数から、記録 rec を引数で受け取る関数に変えた）。解説は (14) karimen/watch/page_log.py の節にある。このファイルの process は、page_log.page_report・page_log.settle_report・page_log.note_bad_total の名前で呼ぶ。

【クラス PdfProcessor と、その関数 __init__】（50〜67行目）

```python
# PDF1本を読むクラス PdfProcessor の始まり（クラス：値と関数をひとまとめにした型）
class PdfProcessor:
    # クラスの説明の1行目。受付控えに写す→ページごとに読み取り・見出しの読み直し・照合→結果を置く。AIの確かめは紙1本の最後のページで1回（2026-10-28 から）。寿命は起動から終わりまで
    """PDF1本を読む（受付控えに写す→ページごとに読み取り・見出しの読み直し・照合→結果を置く。AIの確かめは紙1本の最後のページで1回。2026-10-28）。寿命：起動から終わりまで
    # 説明：cfg は見張りの設定（受付控え・作業フォルダ・読取結果フォルダ）
    ・cfg：見張りの設定（受付控え・作業フォルダ・読取結果フォルダ）
    # 説明：pages・header・judge・ai は、起動の準備で作った読み取り・見出しの読み直し・照合の入口・AIの確かめの部品
    ・pages・header・judge・ai：読み取り（PageReader）・見出しの読み直し（HeaderReader）・照合の入口（Judge）・AIの確かめ（AiChecker）。起動の準備で作った物
    # 説明：rec は記録（今どのページのどの工程かも持つ）
    ・rec：記録（今どのページのどの工程かも持つ）
    # 説明：pending_out は置けなかった結果の CSV（置く先 → 置く元）。retry_pending が次の回に同じ名前で置き直す
    ・pending_out：置けなかった結果の CSV（置く先 → 置く元の結果の CSV の場所）。retry_pending が次の回に同じ名前で置き直す（2026-10-10）
    # 説明：pending_fails は置き直しでも置けなかった回数と最後の理由（置く先 → (回数, 理由)）。置けた・やめたときの記録に出す（前は毎回黙っていた）
    ・pending_fails：置き直しでも置けなかった回数と最後の理由（置く先 → (回数, 理由)）。置けた・やめたときの記録に出す（2026-10-19 前は毎回黙っていた）"""

    # 物を作るときに1回だけ動く関数 __init__ の始まり。設定・4つの部品・記録を受け取る
    def __init__(self, cfg: 'WatchConfig', pages: 'PageReader', header: 'HeaderReader', judge: 'Judge', ai: 'AiChecker', rec: Recorder) -> None:
        # 関数の説明の1行。起動の準備が1回だけ作った部品を受け取って覚える
        """起動の準備（watch/startup.py）が1回だけ作った読み取り・照合・AIの部品を受け取って覚える"""
        # 見張りの設定を覚える（self. の付いた名前は、この物が持ち続ける値）
        self.cfg = cfg
        # 記録を覚える
        self.rec = rec
        # ページを読む部品を覚える
        self.pages = pages
        # 見出しを読み直す部品を覚える
        self.header = header
        # 照合の入口を覚える
        self.judge = judge
        # AIの確かめの部品を覚える
        self.ai = ai
        # 置けなかった結果の CSV の入れ物。はじめは空
        self.pending_out: dict[str, str] = {}
        # 置き直しでも置けなかった回数と最後の理由の入れ物（置く先 → (回数, 理由) の組。tuple[int, str] は「整数と文字の組」の型）。はじめは空（2026-10-19）
        self.pending_fails: dict[str, tuple[int, str]] = {}
```

【クラス PdfProcessor の関数 ailog（AIの確かめの記録）】（69〜88行目）

```python
    # 関数 ailog の始まり。AIの確かめが出す知らせ m を受け取る（AIの確かめの部品に、記録を書く関数として渡す）
    def ailog(self, m: object) -> None:
        # 関数の説明の1行目。区分（正常・注意）と記録の種類（ev）は、AIの確かめが文に付けた値（AiNote の kubun・ev）を使う
        """AIの確かめ（judge/ai/check.py）の記録を書く。区分（正常・注意）と記録の種類（ev）は、AIの確かめが文に付けた値（AiNote の kubun・ev）を使う。
        # 説明の2行目。値の無い文は「正常」・ev='ai'（前は文の中の言葉で区分を決めていた）
        値の無い文は「正常」・ev='ai'（2026-10-10 開発の基準との照合で直した。前は文の中の言葉（人に回す・上限など）で区分を決めていた）"""
        # 知らせに kubun の値があればそれを、無ければ「正常」を区分にする（getattr(物, 名前, 既定) は、その名前の値が無ければ既定を返す取り出し方）
        kubun = getattr(m, 'kubun', '正常')
        # 知らせに ev の値があればそれを、無ければ 'ai' を出来事の種類にする
        ev = getattr(m, 'ev', 'ai')
        # 知らせを文字にして、前後の空白を取る
        m = str(m).strip()
        # プログラムが読む記録だけに足す値の入れ物（空の辞書）
        extra: dict[str, Any] = {}
        # 文の中に「AIに何行を送った」があるかを探す（re.search は正規表現で探す関数。\d+ は数字1つ以上、( ) は取り出す所）
        hit = re.search(r'AIに(\d+)行を送った', m)
        # あれば
        if hit:
            # 送った行の数を整数にして入れる（hit[1] は1つ目の ( ) で取り出した文字）
            extra['ai_rows'] = int(hit[1])
        # AIに送れなかった問い合わせの種類ごとの最後のエラーの文があれば
        if self.ai.fail_detail:
            # 原因の切り分けのため、その写しを入れる
            extra['fail_detail'] = dict(self.ai.fail_detail)
        # 記録を1件出す。ここから記録の中身
        self.rec.log(
            # 文
            m,
            # 区分は上で決めた物
            区分=kubun,
            # 工程は「AI」
            工程='AI',
            # ページは今のページ
            ページ=self.rec.where['page'],
            # 出来事の種類は上で決めた物
            ev=ev,
            # 足す値をまとめて渡す（頭の星2つ（＊＊）は辞書の中身を「名前=値」の引数に広げる書き方）
            **extra,
        # 記録の呼び出しの閉じかっこ
        )
```

【クラス PdfProcessor の関数 place_result（結果の CSV を置く）】（90〜135行目）

```python
    # 関数 place_result の始まり。src（作った結果の CSV）と out（置く先）を受け取り、置けたかを返す
    def place_result(self, src: str, out: str) -> bool:
        # 関数の説明の1行目。置けないときは1秒あけて3回までやり直す
        """結果の CSV（src）を置く先（out）に置く。置けない（ほかのソフトで開いている等）ときは RESULT_WRITE_WAIT_SEC 秒あけて RESULT_WRITE_RETRIES 回までやり直し、
        # 説明の2行目。それでもだめなら pending_out に残して「注意」を1回出す（次の回に retry_pending が同じ名前で置き直す。別名は使わない）
        それでもだめなら pending_out に残して「注意」を1回出す（次の回に retry_pending が同じ名前で置き直す。別名は使わない）。置けたかを返す
        # 説明の3行目。前は置けないと例外になり、3回で PDF の全員を人が打つ扱いになった
        （2026-10-10。前は置けないと例外になり、3回で PDF の全員を人が打つ扱いになった）"""
        # 置けなかった理由を入れる文字。はじめは空
        why = ''
        # やり直しの間に置けなかった失敗を入れる空の一覧（BaseException：すべての例外の親）。行末のとおり、やり直しで置けたときも回数と理由を記録に出すために貯める（2026-10-19。前は黙っていた）
        fails: list[BaseException] = []  # やり直しの間に置けなかった例外（2026-10-19 try/except をなくす。やり直しで置けたときも回数と理由を記録に出す。前は黙っていた）
        # n を 0 から 3 まで（最初の1回と、やり直し3回）繰り返す
        for n in range(RESULT_WRITE_RETRIES + 1):
            # この1回で受け止めた失敗を入れる空の一覧 caught を作る
            caught: list[BaseException] = []
            # 結果の CSV を置く。catch を関数の飾りとして使う書き方：catch(OSError, caught.append) に write_csv を渡すと、置けない失敗（OSError：開いているファイルは置き替えられない PermissionError など）を受け止めて caught に足す仕掛けを付けた write_csv ができ、それを (src, out) で呼ぶ。行末のとおり、2026-10-19 に try/except をなくした
            catch(OSError, caught.append)(write_csv)(src, out)  # 2026-10-19 try/except をなくす（精髄 04 I15）。置けなければ caught に入る
            # 失敗を受け止めていなければ（置けた）
            if not caught:
                # 繰り返しを抜ける（break）。抜けたときは下の else を通らない
                break
            # 置けなかった失敗を、やり直しの間の一覧に足す
            fails.append(caught[0])
            # 理由（失敗の種類と中身）を覚える
            why = f'{type(caught[0]).__name__}: {caught[0]}'
            # まだやり直しが残っていれば
            if n < RESULT_WRITE_RETRIES:
                # 1秒待つ
                time.sleep(RESULT_WRITE_WAIT_SEC)
        # 繰り返しを break で抜けずに最後まで回った（一度も置けなかった）ときだけ、ここに来る（for … else の書き方）
        else:
            # この中でまた例外が起きたら、その道筋に最後に置けなかった失敗の道筋をつなぐ（fails[-1] は一覧の最後の物）
            with chained(fails[-1]):
                # この置く先をまだ「置けない」と記録に出していなければ（同じ置く先は1回だけ出す）
                if out not in self.pending_out:
                    # 「注意」の記録を出す。ここから記録の中身
                    self.rec.log(
                        # 文の前半：結果の CSV を置けなかった（ほかのソフトで開いている）、閉じれば次の回に置き直す、何回試し、何秒ずつ待ったか（:g は、1.0 を「1」のように余計な0を付けずに書く形）
                        f'結果の CSV を置けなかった（ほかのソフトで開いている）。閉じれば次の回に置き直す。{len(fails)}回試し、{RESULT_WRITE_WAIT_SEC:g}秒ずつ待った。'
                        # 文の後半：置く先、理由
                        f'置く先: {winpath(out)}。理由: {why}',
                        # 区分は「注意」
                        区分='注意',
                        # 工程は「結果」
                        工程='結果',
                        # 出来事の種類は result_busy
                        ev='result_busy',
                        # 置く先も入れる
                        out=out,
                        # 理由も入れる
                        why=why,
                        # 試した回数も入れる（2026-10-19）
                        tries=len(fails),
                        # 最後に置けなかった失敗の道筋を文字にしてつなぎ、最後の2000文字を入れる（traceback.format_exception は、例外がどこで起きたかの道筋を文字の一覧にする関数）
                        trace=''.join(traceback.format_exception(fails[-1]))[-2000:],
                    # 記録の呼び出しの閉じかっこ
                    )
                # 置く先と置く元を覚える（次の回に置き直す）
                self.pending_out[out] = src
            # 置けなかったので False を返す
            return False
        # 置けたが、その前にやり直しで置けなかったことがあれば（2026-10-19）
        if fails:
            # この中でまた例外が起きたら、その道筋に最後に置けなかった失敗の道筋をつなぐ
            with chained(fails[-1]):
                # 「注意」の記録を出す。ここから記録の中身
                self.rec.log(
                    # 文：結果の CSV を置くのに何回失敗し、何秒ずつ待ってやり直して置けた（ほかのソフトが開いていた恐れ）、置く先、最後の理由
                    f'結果の CSV を置くのに{len(fails)}回失敗し、{RESULT_WRITE_WAIT_SEC:g}秒ずつ待ってやり直して置けた（ほかのソフトが開いていた恐れ）。置く先: {winpath(out)}。最後の理由: {why}',
                    # 区分は「注意」
                    区分='注意',
                    # 工程は「結果」
                    工程='結果',
                    # 出来事の種類は result_retried
                    ev='result_retried',
                    # 置く先も入れる
                    out=out,
                    # 最後の理由も入れる
                    why=why,
                    # 失敗した回数も入れる
                    tries=len(fails),
                    # 最後に置けなかった失敗の道筋の、最後の2000文字
                    trace=''.join(traceback.format_exception(fails[-1]))[-2000:],
                # 記録の呼び出しの閉じかっこ
                )
        # 前に置けなかった置く先なら（覚えていた物を外し、外せたら）
        if self.pending_out.pop(out, None) is not None:
            # 「前に置けなかった結果の CSV を置いた」に、置き直しでも置けなかった回数と最後の理由の文（下の _pending_note）をつなげて記録に出す
            self.rec.log(f'前に置けなかった結果の CSV を置いた: {winpath(out)}{self._pending_note(out)}', 工程='結果', ev='result_placed_later', out=out)
        # 置けたので True を返す
        return True
```

【クラス PdfProcessor の関数 _pending_note（置き直しでも置けなかった回数の文。2026-10-19 足した）】（137〜140行目）

```python
    # 関数 _pending_note の始まり。out（置く先）を受け取り、文を返す（名前の頭の「_」は、このクラスの中だけで使う印）
    def _pending_note(self, out: str) -> str:
        # 関数の説明の1行。置き直しでも置けなかった回数と最後の理由の文（無ければ空）。数えた分は外す
        """置き直しでも置けなかった回数と最後の理由の文（無ければ空）。数えた分は外す（2026-10-19）"""
        # この置く先の (回数, 最後の理由) を pending_fails から取り出して外す。無ければ (0, 空) にする（pop(名前, 既定) は、取り出して外し、無ければ既定を返す）
        n, why = self.pending_fails.pop(out, (0, ''))
        # 回数が1以上なら「（それまでに置き直しで何回置けなかった。最後の理由: …）」を、0なら空を返す
        return f'（それまでに置き直しで{n}回置けなかった。最後の理由: {why}）' if n else ''
```

【クラス PdfProcessor の関数 retry_pending（置けなかった結果を置き直す）】（142〜163行目）

```python
    # 関数 retry_pending の始まり。見張りの繰り返しから毎回呼ばれる
    def retry_pending(self) -> None:
        # 関数の説明の1行。前に置けなかった結果の CSV を、同じ名前で置き直す。置けたら「正常」を記録して外す
        """前に置けなかった結果の CSV（pending_out）を、同じ名前で置き直す（見張りが毎回呼ぶ）。置けたら「正常」を記録して外す。"""
        # 覚えている（置く先, 置く元）を1つずつ見る（list(…) で写しを作ってから回す。中で外すため）
        for out, src in list(self.pending_out.items()):
            # 置く元がもう無ければ（同じPDFを読み直して作り直した等）
            if not os.path.exists(src):
                # 覚えていた物から外す
                self.pending_out.pop(out)
                # 「注意」の記録を出す。ここから記録の中身
                self.rec.log(
                    # 文の前半：置く元が無くなったので、置き直しをやめた（同じPDFを読み直したときは、その結果が置かれる）
                    f'置けなかった結果の CSV の元が無くなったので、置き直しをやめた（同じPDFを読み直したときは、その結果が置かれる）。'
                    # 文の後半：置く先、元、それまでに置き直しで置けなかった回数と最後の理由の文（上の _pending_note。2026-10-19）
                    f'置く先: {winpath(out)}。元: {winpath(src)}{self._pending_note(out)}',
                    # 区分は「注意」
                    区分='注意',
                    # 工程は「結果」
                    工程='結果',
                    # 対象は置く先のファイル名
                    対象=os.path.basename(out),
                    # 出来事の種類は result_pending_gone
                    ev='result_pending_gone',
                    # 置く先も入れる
                    out=out,
                # 記録の呼び出しの閉じかっこ
                )
                # 次へ（continue：繰り返しの残りを飛ばして次へ進む）
                continue
            # 受け止めた失敗を入れる空の一覧 caught を作る
            caught: list[BaseException] = []
            # 置き直す（待たずに1回だけ）。place_result と同じく catch を関数の飾りとして使い、置けない失敗（OSError）を受け止めて caught に足す。行末のとおり、まだ置けなければ数えて次の回へ（毎回は記録に出さない）
            catch(OSError, caught.append)(write_csv)(src, out)  # 2026-10-19 try/except をなくす（精髄 04 I15）。まだ置けなければ数えて次の回（毎回は出さない）
            # まだ置けなければ
            if caught:
                # この置く先の置けなかった回数を1つ足し、最後の理由を今の失敗の種類と中身に入れ替える（はじめての置く先は (0, 空) から数える）。記録には出さない（「置けなかった」は最初の1回だけ出している。回数は置けた・やめたときに書く）
                self.pending_fails[out] = (self.pending_fails.get(out, (0, ''))[0] + 1, f'{type(caught[0]).__name__}: {caught[0]}')
                # 次へ
                continue
            # 置けたので、覚えていた物から外す
            self.pending_out.pop(out)
            # 「前に置けなかった結果の CSV を置いた」に、それまでに置き直しで置けなかった回数と最後の理由の文（_pending_note）をつなげて記録に出す
            self.rec.log(f'前に置けなかった結果の CSV を置いた: {winpath(out)}{self._pending_note(out)}', 工程='結果', 対象=os.path.basename(out), ev='result_placed_later', out=out)
```

【クラス PdfProcessor の関数 _image_notes（読めなかった画像を記録に出す。2026-10-19 足した）】（165〜176行目）

```python
    # 関数 _image_notes の始まり。page（記録に出すページ。「3/12」の形。画像を取り出す間の分は空の文字）を受け取る。返す値は無い（名前の頭の「_」は、このクラスの中だけで使う印）
    def _image_notes(self, page: str) -> None:
        # 関数の説明の1行。読めなかった画像（common/image_io.py が数えた物）を、場所ごとに1行「注意」で記録に出す。前は黙って画像なしで続けていた
        """読めなかった画像（common/image_io.py が数えた物）を、場所ごとに1行「注意」で記録に出す（2026-10-19。前は黙って画像なしで続けていた）"""
        # image_io.take_not_read で、前に取り出してから読めなかった画像を「場所 → (最後の理由, 回数)」の辞書で受け取り（受け取ると image_io の中の控えは空になる）、場所ごとに path・why・n に入れて繰り返す（items() は辞書の「キーと値の組」を1つずつ取り出す書き方。( ) の中の2つは値の組をほどいて入れる書き方）
        for path, (why, n) in image_io.take_not_read().items():
            # 記録を1件出す。ここから記録の中身
            self.rec.log(
                # 文：「画像が読めない（何回）: 場所（Windows の書き方）。理由: …。呼んだ処理は画像なしで続けた。例外の道筋は台帳フォルダの 詳しい記録_日付.log」。同じ画像を切り抜きごとに読み直すので、回数でまとめる
                f'画像が読めない（{n}回）: {winpath(path)}。理由: {why}。呼んだ処理は画像なしで続けた。例外の道筋は台帳フォルダの 詳しい記録_日付.log',
                # 区分は「注意」（読み取りは続けるが、人が気づけるようにする）
                区分='注意',
                # 工程は「読取」
                工程='読取',
                # ページは受け取った page（画像を取り出す間の分は空）
                ページ=page,
                # 出来事の種類は image_unread（画像が読めない）
                ev='image_unread',
                # プログラムが読む記録に、読めなかった画像の場所を path として入れる
                path=path,
                # 同じく、読めなかった回数を n として入れる
                n=n,
            # 記録の呼び出しの閉じかっこ
            )
```

【クラス PdfProcessor の関数 process（PDFを1本読む：受付控えと準備）】（178〜227行目）

```python
    # 関数 process の始まり。path（元のPDF）と h（指紋）を受け取り、台帳に書く結果の辞書を返す
    def process(self, path: str, h: str) -> dict[str, Any]:
        # 関数の説明の1行目。1ページ読むごとに、そこまでの結果で CSV を書き直す（10枚のPDFでも1枚目の結果をすぐ置く）
        """1つのPDFを読む。1ページ読むごとに、そこまでの結果でCSVを書き直す（10枚のPDFでも1枚目の結果をすぐ置く）。
        # 説明の2行目。CSV の「状態」の列：読み取り中(k/N)＝まだ後ろのページがある／完了
        CSVの「状態」列：読み取り中(k/N)＝まだ後ろのページがある（後のページとの照合で判定が変わることがある。AIの確かめもまだ）／完了
        # 説明の3行目。AIの確かめは最後のページで1回だけ呼ぶ（2026-10-28。途中のページの答えは最後の照合で使い直すだけで、待ちだけが延びていた）
        AIの確かめは最後のページ（状態が完了の照合の後）で1回だけ呼ぶ（2026-10-28。途中のページの答えは最後の照合で使い直すだけで、待ちだけが延びていた）
        # 説明の4行目。ページの照合の失敗（page_error）は、このPDFの処理の中で1ページにつき1回だけ記録に出す（照合は控えから出したページの失敗も毎回返すため）
        ページの照合の失敗（page_error）は、このPDFの処理の中で1ページにつき1回だけ記録に出す（照合は控えから出したページの失敗も毎回返す）"""
        # 元のPDFの名前から .pdf を外した物を stem に入れる
        stem = os.path.splitext(os.path.basename(path))[0]
        # 作業の名前＝「元の名前__指紋の先頭8文字」
        key = f'{stem}__{h[:8]}'
        # 今日の日付を8桁の文字にする
        day = datetime.date.today().strftime('%Y%m%d')
        # 受付控えフォルダの中に今日の日付のフォルダを作る（もうあっても誤りにしない）
        os.makedirs(os.path.join(self.cfg.recv_dir, day), exist_ok=True)
        # 写しの場所＝その中の「作業の名前.pdf」
        copy = os.path.join(self.cfg.recv_dir, day, key + '.pdf')
        # 元のPDFを写す（copy2 は更新時刻なども一緒に写す関数）
        shutil.copy2(path, copy)
        # 写しの指紋が元の指紋と違えば
        if sha(copy) != h:
            # 「写しの中身が元と違う」の例外を投げる（呼んだ側が読み取りの失敗として数える）
            raise RuntimeError('写しの中身が元と違う（コピー中に元が変わった）')
        # 読み始めの時刻を t に入れる
        t = time.time()
        # 作業フォルダの中の、このPDFの所の場所
        cdir = os.path.join(self.cfg.cache_dir, key)
        # 無ければ作る
        os.makedirs(cdir, exist_ok=True)
        # 前に同じPDFを読んだ作業フォルダが残っていたら、古いページの読み（p*.json）と結果を消す。残すと1ページ目の照合で古い全ページを照合して
        # AIにもまとめて送り、1ページ目の結果が遅れる（2026-10-04 武雄：10/2の読みが残っていて1ページ目まで37.2秒。AIの答えの控え ai_cache.json は残す）
        # 前に残ったページの読み（p で始まる .json）と結果（result.csv で始まる物）を探して1つずつ（2つの一覧を + でつなぐ）
        for f_ in glob.glob(os.path.join(cdir, 'p*.json')) + glob.glob(os.path.join(cdir, 'result.csv*')):
            # 消す（AIの答えの控え ai_cache.json は消さない）
            os.remove(f_)
        # このPDFの間だけ覚える物の入れ物を新しく作る（前のPDFの物は持ち越さない）
        job = PdfJob()  # このPDFの間だけ覚える物（向きをそろえた画像・AIの答えが返らなかった問い合わせ・Tesseract の失敗を数えた切り抜き）。前のPDFの物は持ち越さない
        # 記録の「今どこ」の工程を「画像の取り出し」にする
        self.rec.where['stage'] = '画像の取り出し'
        # 写しのPDFからページの画像を取り出す。（ページ名とグレーの画像の組の一覧, 取り出し方）が返る。2つ目の引数は作業フォルダの名前と作業の名前をつないだ物（rstrip('/') は最後の「/」を取る）
        pages, how = self.pages.load_pages(copy, os.path.basename(self.cfg.cache_dir.rstrip('/')) + '_' + key)
        # PDFを画像にする間に読めなかった画像（行末のとおり、描き直した画像など）があれば、場所ごとに「注意」で記録に出す（_image_notes。ページはまだ無いので空の文字。2026-10-19）
        self._image_notes('')  # PDF を画像にする間に読めなかった画像（描き直した画像など）
        # 結果の CSV の置く先＝読取結果フォルダの「元の名前.csv」
        out = os.path.join(self.cfg.out_dir, stem + '.csv')
        # 同じ名前の結果がもうあれば
        if os.path.exists(out):
            # 同じ名前の結果がすでにある：同じ中身のPDFの結果（途中で見張りを止めて「読み取り中」のまま残った分など）なら同じ名前に上書きする。
            # 中身が違うPDFのときだけ指紋を付けて別名にする（2026-10-05 佐世保：読んでいる途中で見張りを起動し直し、1ページだけの結果が元の名前に残り、
            # 全ページの結果が指紋付きの別名に出た）
            # 前の結果の元ファイルの名前 prev を空に、受け止めた失敗を入れる一覧 caught を空にする（2つを一度に入れる書き方）
            prev, caught = '', []
            # ここから下の1行の、開けない（OSError）・文字の形（ValueError）・CSV の形（csv.Error）の失敗を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方。行末のとおり、読めなければ prev は空のまま（2026-10-19 に try/except をなくした）
            with catch((OSError, ValueError, csv.Error), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。読めなければ prev は空のまま
                # その CSV の1行目の「元ファイル」の列を取り出す（行が無ければ空の辞書 → 空の文字。next(…, {}) は1つ目を取り出し、無ければ { } にする書き方）
                prev = next(csv.DictReader(open(out, encoding='utf-8-sig')), {}).get('元ファイル', '')
            # 読めなかった（失敗を受け止めた）ときは
            if caught:
                # この中でまた例外が起きたら、その道筋に読めなかった失敗の道筋をつなぐ
                with chained(caught[0]):
                    # 「注意」の記録を出す。ここから記録の中身
                    self.rec.log(
                        # 文：同じ名前の前の結果の CSV が読めないので、この結果は指紋付きの別名で置く、前の結果の場所、理由（2026-10-19 に前の結果の場所を足した）
                        f'同じ名前の前の結果のCSVが読めないので、この結果は指紋付きの別名で置く。前の結果: {winpath(out)}。理由: {type(caught[0]).__name__}: {caught[0]}',
                        # 区分は「注意」
                        区分='注意',
                        # 工程は「結果」
                        工程='結果',
                        # 出来事の種類は prev_result_unreadable
                        ev='prev_result_unreadable',
                        # 置く先も入れる
                        out=out,
                        # 読めなかった失敗の道筋を文字にしてつなぎ、最後の2000文字を入れる（2026-10-19）
                        trace=''.join(traceback.format_exception(caught[0]))[-2000:],
                    # 記録の呼び出しの閉じかっこ
                    )
            # 前の結果の元ファイルが、今回の写しの名前と違えば（中身が違うPDF）
            if prev != key + '.pdf':
                # 置く先を「元の名前__指紋8文字.csv」の別名にする
                out = os.path.join(self.cfg.out_dir, key + '.csv')
        # 照合が書く結果の CSV の場所（作業フォルダの中の result.csv）
        tmp = os.path.join(cdir, 'result.csv')
        # ページごとの目印（登録番号の数）を入れる一覧
        anchors = []
        # 結果の行の一覧。はじめは空
        rows = []
        # 1ページ目の結果を置いた秒。はじめは無し
        first = None
        # 記録に出したページの控え（ページ → 出したときのページ番号・確定の数・確かめ待ちで行を出さなかった車番）を空で作る。行末のとおり、後ろのページの照合で確定の数が変わったら記録に出すのに使う。PDF1本の間だけ持つ（2026-10-17）
        seen: dict[str, Any] = {}  # 記録に出したページの確定の数（後ろのページの照合で変わったら出す。2026-10-17）
        # 記録に出したページの失敗（PDF, ページ）の集まりを空で作る（行末のとおり。同じページの失敗を2回出さないため）
        err_logged: set[tuple[str, str]] = set()  # 記録に出したページの失敗 (PDF, ページ)。同じページの失敗は、PDF1本の処理の中で1回だけ出す（2026-10-10）
        # 全部のページ数
        N = len(pages)
```

【クラス PdfProcessor の関数 process（1ページずつ読む繰り返し）】（228〜303行目）

```python
        # ページを1つずつ、何ページ目 k（1から数える）・ページの名前 name・画像 g に分けて繰り返す（enumerate(…, 1) は1から番号を付けて回す書き方）。行末のメモのとおり、次のページを裏で同時に読む形は速くならなかったので使わない
        for k, (name, g) in enumerate(pages, 1):  # 次のページを裏で同時に読む形は、CPUの取り合いで速くならず1ページ目が遅れた（2026-10-02実測）ため使わない
            # このページの読み始めの時刻
            tp = time.time()
            # 記録の「今どこ」のページを「k/N」にする
            self.rec.where['page'] = f'{k}/{N}'
            # 工程を「文字の読み取り」にする
            self.rec.where['stage'] = '文字の読み取り'
            # ページの文字を読み、ページの読み（ページ名.json）を作業フォルダに置き、目印の数を一覧に足す
            anchors.append(self.pages.ocr_image(job, g, name, cdir, copy))
            # 読み取りの終わりの時刻
            t1_ = time.time()
            # 工程を「R番号の確かめ読み」にする
            self.rec.where['stage'] = 'R番号の確かめ読み'
            # 見出しのR番号を読み直し、このページの読みに書き足す（画面には何も出さない）
            self.header.run_dir(job, cdir, only=name, quiet=True)
            # 確かめ読みの終わりの時刻
            t2_ = time.time()
            # 照合・AIの終わりの時刻を、まず確かめ読みの終わりと同じにしておく（照合を飛ばしたページでも秒を数えられるように）
            t3_ = t4_ = t2_
            # このページに目印（登録番号）が1つも無ければ
            if anchors[-1] == 0:
                # 記録を出す。ここから記録の中身
                self.rec.log(
                    # 文：登録番号が見つからないページ（成績表など出走表ではない紙か、汚れて読めない紙）・何秒
                    f'登録番号が見つからないページ（成績表など出走表ではない紙か、汚れて読めない紙）・{time.time() - tp:.1f}秒',
                    # 工程は「読取」
                    工程='読取',
                    # ページは「k/N」の形
                    ページ=f'{k}/{N}',
                    # 出来事の種類は page_noanchor
                    ev='page_noanchor',
                    # 秒も入れる
                    sec=round(time.time() - tp, 2),
                # 記録の呼び出しの閉じかっこ
                )
            # ここまでの全部のページで目印が0なら
            if sum(anchors) == 0:
                # 照合をせずに次のページへ
                continue
            # 工程を「名簿との照合」にする
            self.rec.where['stage'] = '名簿との照合'
            # 照合の失敗の一覧を空にする
            self.judge.errors.clear()
            # 照合を動かし、ここまでの全部のページの結果を result.csv に書いて、行の一覧を受け取る。状態の列は、最後のページでなければ「読み取り中(k/N)」、最後なら「完了」。True は画面に途中の表示を出さない印
            rows = self.judge.run([cdir], tmp, f'読み取り中({k}/{N})' if k < N else '完了', True, job)
            # 照合の終わりの時刻
            t3_ = time.time()
            # Tesseract（整理番号の3人目の読み手）の失敗の回数（理由 → 回数）を受け取る（受け取ると中の数は空になる）
            tf_ = self.judge.take_tess_fails()
            # 失敗があれば（行末のメモのとおり、読めなかったのではなく、読み手そのものが失敗した）
            if tf_:  # 整理番号の3人目の読み手（Tesseract）が失敗した（読めなかったのではない）
                # 「異常」の記録を出す。ここから記録の中身
                self.rec.log(
                    # 文の前半：Tesseract が失敗した（読み取りは続ける。その行はAIか人に回る）
                    '整理番号の3人目の読み手（Tesseract）が失敗した（読み取りは続ける。その行はAIか人に回る）。'
                    # 理由ごとの回数を「理由何回」の形で「・」でつなぐ
                    + '・'.join(f'{k_}{v_}回' for k_, v_ in sorted(tf_.items()))
                    # 文の後半：対処（パソコンが混んでいないか・Tesseract の入れ直しを確かめる）
                    + '。対処: 続くときは、パソコンが混んでいないか・Tesseract の入れ直しを確かめる',
                    # 区分は「異常」
                    区分='異常',
                    # 工程は「照合」
                    工程='照合',
                    # ページは「k/N」の形
                    ページ=f'{k}/{N}',
                    # 出来事の種類は tess_fail
                    ev='tess_fail',
                    # 理由ごとの回数も入れる
                    fails=tf_,
                    # 道筋も入れる。行末のとおり、そのページで最初に例外で失敗した1件の道筋（照合の入口 judge が take_tess_fails と同時に入れ替える。getattr の既定 '' は、その値が無いときの空の文字。2026-10-19）
                    trace=getattr(self.judge, 'tess_fail_trace', ''),  # そのページで最初に例外で失敗した1件の道筋（judge/result.py が take_tess_fails と同時に入れ替える。2026-10-19）
                # 記録の呼び出しの閉じかっこ
                )
            # 照合で失敗したページを1つずつ（PDF・ページ・エラーの文・詳しいエラー）に分けて見る
            for pdf_, pg_, e_, tb_ in self.judge.errors:
                # 2026-10-10：照合は控えから出したページの失敗も返すので、このPDFの処理で記録に出したページは飛ばす（同じページの失敗は1回だけ出す）
                # このPDFの処理で、もうこのページの失敗を記録に出していれば
                if (pdf_, pg_) in err_logged:
                    # 出さずに次の失敗へ
                    continue
                # このページを「記録に出した」に入れる
                err_logged.add((pdf_, pg_))
                # 「このページの照合で失敗した（このページは人が紙を見て打つ。ほかのページは続ける）」を「異常」で記録に出し、詳しいエラーを trace に入れる
                self.rec.log(f'このページの照合で失敗した（このページは人が紙を見て打つ。ほかのページは続ける）。エラー: {e_}', 区分='異常', 工程='照合', ページ=f'{k}/{N}', ev='page_error', trace=tb_)
            # 工程を「AIでの確かめ」にする
            self.rec.where['stage'] = 'AIでの確かめ'
            # 結果の行があり、最後のページ（k が N。照合の状態が完了）のときだけ。行末のとおり、2026-10-28 から途中のページでは AI を呼ばない（仮メン入力は完了の結果しか読まず、ページごとに AI の返事を待つと汚い紙で1枚6〜8秒延びた）
            if rows and k == N:  # 2026-10-28 AIの確かめは最後のページで1回だけ（仮メン入力は状態が完了の結果しか読まない。ページごとに待つと汚い紙で1枚6〜8秒延びた）
                # 受け止めた失敗を入れる空の一覧 ai_caught を作る（Exception：ほとんどすべての例外の親）
                ai_caught: list[BaseException] = []  # 共通の catch は受けた例外を BaseException として渡す（2026-10-19 型の検査に合わせた）
                # ここから下の字下げした行の失敗を、どんな種類でも（Exception）受け止めて ai_caught に足す。行末のとおり、2026-10-19 に try/except をなくした。道筋は受け止めた例外から作る（前の traceback.format_exc と同じ文になる）
                with catch(Exception, ai_caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。道筋は受けた例外から出す（前の format_exc と同じ文）
                    # 要確認の行だけAIで確かめ、機械と一致した行を確定にして result.csv に書き戻す。何か書き換えたら（返り値が 0 でなければ）
                    if self.ai.run(tmp, cdir, job, self.ailog):  # 要確認の行だけAIで確かめ、機械と一致した行を確定にする（結果を置く前に済ませる）
                        # 書き戻した result.csv を読み直して、行の一覧を入れ替える
                        rows = list(csv.DictReader(open(tmp, encoding='utf-8-sig')))
                # AIの確かめで思わぬ失敗を受け止めていても、PDF1本を失敗にしない（行末のメモ）
                if ai_caught:  # AIの確かめの失敗で、PDF1本を失敗にしない（2026-10-10 開発の基準との照合で直した）。道筋は trace に残す
                    # 受け止めた失敗を e と呼ぶ
                    e = ai_caught[0]
                    # 行末のとおり、この中で記録や結果の読み直しで別の例外が起きても、その道筋に AI の失敗 e の道筋をつなぐ
                    with chained(e):  # 記録や結果の読み直しで別の例外が起きても、道筋に AI の失敗をつなぐ（2026-10-19）
                        # 「異常」の記録を出す。ここから記録の中身
                        self.rec.log(
                            # 文：AIでの確かめで失敗した（このページは機械の読みのまま置き、読み取りは続ける）、エラー
                            f'AIでの確かめで失敗した（このページは機械の読みのまま置き、読み取りは続ける。要確認の行は人が確かめる）。エラー: {type(e).__name__}: {e}。'
                            # 続き：対処（AI使用量.json と ai_cache.json が開けるかを確かめる）
                            '対処: 続くときは、台帳フォルダの AI使用量.json と、作業フォルダの AIの答えの控え（ai_cache.json）が開けるかを確かめる',
                            # 区分は「異常」
                            区分='異常',
                            # 工程は「AI」
                            工程='AI',
                            # ページは「k/N」の形
                            ページ=f'{k}/{N}',
                            # 出来事の種類は ai_error
                            ev='ai_error',
                            # 詳しいエラー（どこで起きたかの道筋）の全部。traceback.format_exception は、例外がどこで起きたかの道筋を文字の一覧にする関数で、それをつないで1つの文字にする
                            trace=''.join(traceback.format_exception(e)),
                        # 記録の呼び出しの閉じかっこ
                        )
                        # result.csv を読み直して、行の一覧を入れ替える（AIが書き戻した後の失敗なら、その結果が入っている）
                        rows = list(csv.DictReader(open(tmp, encoding='utf-8-sig')))
            # AIの終わりの時刻
            t4_ = time.time()
            # このページの読み・R番号の確かめ読み・AIの切り抜きで読めなかった画像があれば、このページ（k/N）の「注意」として場所ごとに記録に出す（_image_notes。2026-10-19）
            self._image_notes(f'{k}/{N}')  # このページの読み・確かめ読み・AI の切り抜きで読めなかった画像
            # このページに目印があるか、結果にこのページの行があれば（行末のメモのとおり、目印が無いページでも「人が打つ」の行を置いたときは記録に出す）
            if anchors[-1] or any(r.get('ページ') == name for r in rows):  # 登録番号が無いページも、結果に「人が打つ」の行を置いたときは記録に出す
                # このページを整理番号のマスタと照らした数を、照合の控え judge.mediation_pages（（ファイル, ページ）→ 数）から探す。照らしていなければ None（2026-10-22 あっせんの表で整理番号を照らすため）
                md_ = next((v for (_, p_), v in self.judge.mediation_pages.items() if p_ == name), None)  # このページを整理番号のマスタと照らした数（2026-10-22）
                # AI を使う設定か（AI の確かめの部品の enabled。身代わりの部品で持たないときは False）。途中のページで AI に送る行を確かめ待ちに数えるのに使う（2026-10-28）
                ai_on = getattr(self.ai, 'enabled', False)  # AI を使う設定か（途中のページで AI に送る行を確かめ待ちに数える。2026-10-28）
                # このページの記録を出す（page_log.py の page_report。記録 self.rec を最初に渡す。2026-10-19 にこのクラスから移した）。工程ごとの秒（読み取り・見出し・照合・AI）と、記録に出したページの控え seen と、照らした数 md_（2026-10-22）と、AI を使う設定か ai_on（2026-10-28）も渡す
                page_log.page_report(self.rec, k, N, name, rows, cdir, time.time() - tp, dict(読み取り=t1_ - tp, 見出し=t2_ - t1_, 照合=t3_ - t2_, AI=t4_ - t3_), seen, md_, ai_on)
            # 結果の行があれば（2026-10-17）
            if rows:
                # 前に記録に出したページの確定の数が、このページまでの照合で変わったかを見て記録に出す（page_log.py の settle_report。最後のページでは、決まらなかった確かめ待ちも出す）
                page_log.settle_report(self.rec, k, N, rows, seen)
            # 結果の行があり、紙1本の最後のページなら（2026-10-22）
            if rows and k == N:  # 紙1本の終わりに、整理番号の照合を飛ばしたページを場・日付・訳ごとに1行（2026-10-22）
                # 整理番号の照合を飛ばしたページを、場・日付・訳ごとに1行ずつ記録に出す（mediation_log.py の skipped）
                mediation_log.skipped(self.rec, N, self.judge.mediation_pages)
                # R番号の確かめ待ちのページを予定表と照らした結果を、1ページ1行ずつ記録に出す（mediation_log.py の schedule_pages。行末のとおり 2026-10-26）
                mediation_log.schedule_pages(self.rec, N, self.judge.schedule_pages)  # R番号を予定表と照らしたページを1行ずつ（2026-10-26）
            # 結果の行があれば
            if rows:
                # 工程を「結果を置く」にする
                self.rec.where['stage'] = '結果を置く'
                # 結果の CSV を置き、置けて、まだ1ページ目の結果を置いていなければ
                if self.place_result(tmp, out) and first is None:
                    # 読み始めから今までの秒を、1ページ目の秒として覚える
                    first = time.time() - t
                    # 「1ページ目の結果を置いた（読み始めから何秒）」を記録に出す
                    self.rec.log(f'1ページ目の結果を置いた（読み始めから{first:.1f}秒）: {winpath(out)}', 工程='結果', ページ=f'{k}/{N}', ev='first_result', sec=round(first, 2), out=out)
```

【クラス PdfProcessor の関数 process（後片付けと結果の辞書）】（304〜333行目）

```python
        # ページを全部読み終えたら、行の場所の控え（result.csv.rows.json）が読めなかったページが2ページ以上あれば、その数を1行記録に出す（page_log.py の note_bad_total。行末のとおり、2026-10-19 に足した）
        page_log.note_bad_total(self.rec, seen, N)  # 行の場所の控えが読めなかったページの数（2ページ以上のとき。2026-10-19）
        # 工程を「後片付け」にする
        self.rec.where['stage'] = '後片付け'
        # 裏で保存している画像を書き終えるまで待つ
        job.flush()
        # 全部のページで目印が0なら（仮メンではない紙）
        if sum(anchors) == 0:
            # 「対象外」の結果を返す（メモは「登録番号＋期が見つからない」）
            return dict(状態='対象外', ページ数=N, 所要秒=f'{time.time() - t:.1f}', 受付控え=copy, メモ='登録番号＋期が見つからない')
        # 結果の行が1つも無ければ
        if not rows:
            # 「対象外」の結果を返す（メモは「仮メンの行が取れない（あっせん表など）」）
            return dict(状態='対象外', ページ数=N, 所要秒=f'{time.time() - t:.1f}', 受付控え=copy, メモ='仮メンの行が取れない（あっせん表など）')
        # 選手を読み取れなかったページの見分け方の説明（下の2行のコメント）。2026-10-20 取手 10/20 14:34 の5R で、読み落とした7番車の行（車番が空）だけで
        # ページ全体を「読み取れないページ」に入れ、人が確かめるに数えていなかったため、読み落としの行はページに入れず人数に数える
        # 車番が空の読み落としの行（「選手の行を読み取れなかった（人が紙を見て打つ）」）を集める（人が確かめるに数える）
        miss = [r for r in rows if missed(r)]
        # 車番が無く、読み落としの行でもない行のページ（ページ全体を読み取れなかったページ）を、重なりなく名前の順に集める
        bad_pages = sorted({r['ページ'] for r in rows if not r.get('車番') and not missed(r)})
        # 車番がある行だけを集める
        real = [r for r in rows if r.get('車番')]
        # その中で判定が「確定」で始まる行の数
        ok = sum(1 for r in real if r['判定'].startswith('確定'))
        # 選手を読めた行があれば状態は「読取済」、無ければ「仮メンらしいが読めない」
        st = '読取済' if real else '仮メンらしいが読めない'
        # 読み取れないページがあれば、そのページの一覧をメモにする
        memo = ('読み取れないページ（人が打つ）: ' + ','.join(bad_pages)) if bad_pages else ''
        # メモに、画像の取り出し方と、1ページ目までの秒（置けていれば）をつなぐ
        memo += f' 画像の取り出し:{how} 1ページ目まで{first:.1f}秒' if first is not None else f' 画像の取り出し:{how}'
        # 結果の辞書を返す。ここから中身（台帳の列の名前と同じ名前。_ で始まる物は記録の文だけに使う）
        return dict(
            # 状態
            状態=st,
            # ページ数
            ページ数=N,
            # 行数（選手を読めた行の数＋車番の決まらなかった読み落としの行の数。2026-10-20 に読み落としの行を足した）
            行数=len(real) + len(miss),
            # 確定の数
            確定=ok,
            # 要確認の数（確定でない行＋読み落としの行。人が確かめる数として読み取り終了の行と台帳に出る）
            要確認=len(real) - ok + len(miss),
            # 所要秒（読み始めからの秒。小数1桁の文字）
            所要秒=f'{time.time() - t:.1f}',
            # 結果ファイルの場所
            結果ファイル=out,
            # 受付控え（写し）の場所
            受付控え=copy,
            # メモ（前後の空白を取った物）
            メモ=memo.strip(),
            # 1ページ目までの秒（無ければ「-」）
            _first=f'{first:.1f}' if first is not None else '-',
            # 画像の取り出し方
            _how=how,
            # 読み取れないページの知らせ（無ければ空）
            _memo2=('読み取れないページ（人が打つ）: ' + ','.join(bad_pages)) if bad_pages else '',
        # 辞書の閉じかっこ
        )
```

## (7) karimen/watch/check_text.py

［コード・試験・記録で確かめた］（2026-10-19 の直しの分は、コードと試験 tests/test_watch_catch_logs.py の test_unreadable_controls_are_logged_with_trace・test_note_bad_total_counts_pages で確かめた）

### 何のためのファイルか（素人向け）

記録（記録_日付.txt）の「人が確かめる」の文を作る「文の係」です（2026-10-17 に足した）。前の文は、行の理由の言葉（「先頭の行の抜けの疑い」など）を並べるだけで、紙のどこを見ればよいか分かりませんでした。

文には、次の4つを入れます。
・紙のどこ：何時着の何ページ目・何R・何番車・どの欄（例「16:31着の5ページ目・10R」。時刻は FAX の PDF の名前から取る）
・機械が何と読んだか：例「7番目の行の車番を「2」と読んだ」「整理番号を1回目は「69」、2回目は読めなかった」
・なぜ人に回したか：例「1番車の選手の行（レース名のすぐ下）を読み落とした疑い。レース名の下から1番車の行まで、選手1人分の行の1.60倍のすき間があった」
・人は紙の何を見ればよいか：例「紙の1番車の選手が、結果の先頭にいるかを見る」「紙の整理番号の欄を見る」

文はページで1行の物と、行ごとの物に分けます。
・ページで1行：先頭の行の抜けの疑い・車番の並びが紙と合わない・先頭の行の抜けの疑いを外した（照合の4段目が、車番が1から順に紙で読めたので外したページ）
・行ごと（人が確かめる行）：誰か（何R何番車・名前・整理番号・登録番号）と、その行だけの理由。ページの理由は「ページの理由は上の行」とだけ書く

R番号を後ろのページの並びで決めるのを待っている行（確かめ待ち）は、途中のページでは「確定0人・確かめ待ち7人（R番号を前後のページの並び・発走時刻・AIで決める。PDFを読み終えたら決まる）・人が確かめる0人」と書き、人が確かめる行の文は出しません。後ろのページの照合で前のページの確定が増えたら「R番号を「前後のページと並びが合う」で決めた → 7人確定」、減ったら「前に確定とした2人を人へ戻した（理由）」の1行を出します。最後のページを読んだ後も決まらない行は「R番号を前後のページの並び・発走時刻・AIでも決められなかった → 3人を人へ。紙のレース番号（何R）を見る」と、その行を出します。その中にR番号を1か2と読んで決まらなかった行があれば、続けて「紙が10R・11R・12Rで頭の「1」が薄いときは、ペンで濃くしてからスキャンし直して入れ直す」を足します（2026-10-19）。行の理由が「R番号が読めない」のときも、人が確かめる行の文に「紙のレース番号（何R）を見る」と同じペンの文を足します（2026-10-19）。

このファイルは文を作るだけで、記録には書きません。記録に書くのは page_log.py です（2026-10-19 に process_pdf.py から移した。process_pdf.py が page_log.py を呼ぶ）。R番号がどう決まったかの文（race_no_note）も、文を作る関数なので 2026-10-17 に process_pdf.py から移しました（process_pdf.py が350行を超えないようにするため）。

控え（ページの読みの ページ名.json と、行の場所の result.csv.rows.json）が読めなかったときは、このファイルは文を中身なしで作るだけでなく、読めなかった例外を呼ぶ側へ渡します。呼ぶ側の page_log.py が、理由・道筋（trace）・対処を「注意」で記録に出します（2026-10-19。前は、ページ名.json が読めないときは文に失敗の種類の名前だけを書き、理由と道筋は残らなかった）。2026-10-19 から、失敗の受け止めは try / except でなく、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物）で行います。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数（読み込んでから終わりまで。書き換えない）

| 名前 | 中身 | 使う所 |
|:--|:--|:--|
| WAIT | 'R番号の確認待ち'。R番号の確かめ待ちの理由の頭（judge/file_race.py の PEND・match/page_race.py の RACE_WAIT_RNONE も同じ頭） | waiting |
| ONE_OR_TWO | 'R番号の確認待ち(1か2)'。機械がR番号を1か2と読んだ確かめ待ちの理由（match/page_race.py。紙が11R・12Rで頭の「1」を読み落とした恐れがある。2026-10-19） | settle |
| NO_RACE | 'R番号が読めない'。match/page_race.py の理由（紙が10Rで頭の「1」が薄いと、残った「0」はレース番号に使わないのでここに入る。2026-10-19） | row_text |
| PEN_ONE | '紙が10R・11R・12Rで頭の「1」が薄いときは、ペンで濃くしてからスキャンし直して入れ直す'。現場の手の文（2026-10-19 決めた。場を問わない） | row_text・settle |
| CAR_READ | 理由「車番の読みNと並び順Kが違う」の正規表現 | page_lines・row_text |
| SEIRI | 理由「整理番号が怪しい（…）」の正規表現（かっこの中は「;」でつながる） | reasons・seiri_text・row_text |
| MD_NG | 理由「あっせんの表と整理番号が違う（読み〇・表では〇）」の正規表現（2026-10-22 あっせんの表で整理番号を照らすため） | row_text |
| MD_ALT | 理由「整理番号は表では〇（機械の別の読みと同じ）」の正規表現（2026-10-22） | row_text |
| ARRIVED | FAX の PDF の名前の「_年_月_日_時_分_秒_」から時・分を取る正規表現 | where |
| SEIRI_LOOK | '紙の整理番号の欄を見る（丸などの書き込みで読み違えることがある）'（2026-10-22 名前を付けた。文は前のまま） | seiri_text・row_text |

読み込む物：common/catch.py の catch（失敗の受け止め）、match/page_race.py の HEAD_ROW_FLAG・HEAD_GAP・RACE_WAIT_SPLIT・SPLIT_FROM、match/page_rows.py の CAR_ORDER_FLAG、judge/ai/settings.py の RACE_AI_NG、judge/mediation_check.py の REASON_NG・REASON_ALT（理由の文と物差しを、照合と同じ1か所から使う）

関数（どれも、このファイルの中に値を覚えない。副作用は settle が seen の確定の数を書き替えることだけ）

| 関数 | すること | 呼ばれる所 |
|:--|:--|:--|
| race_no_note(cdir, name, R, errs=None) | そのページのR番号がどう決まったかの文。作業フォルダのページの読み（ページ名.json）の race_no を読むだけ（2026-10-17 process_pdf.py から移した）。読めなければ（OSError・ValueError）文に失敗の種類の名前を書き、errs を渡されていれば例外を errs に足す（2026-10-19） | page_log.py の page_report（errs の例外ごとに「注意」ev=race_note_bad を出す） |
| notes(cdir, errs=None) | 作業フォルダの result.csv.rows.json を読み、(ページ, 車番) → その行の控えの辞書（head・headoff など）の表と、読めなかった訳（読めれば空）を返す。読めなければ（OSError・ValueError）、errs を渡されていれば例外を errs に足す（2026-10-19） | page_log.py の page_report |
| key(r) | 行の (ページ, 車番) を文字でそろえて返す（照合が返した行は車番が数、CSV を読み直した行は文字のため） | page_lines・settle・page_report |
| where(r, k) | 「16:31着の5ページ目」の文 | page_lines・settle |
| race(r) | 「10R」か「R不明」 | page_lines・row_text・settle |
| reasons(r) | 行の理由を1つずつの一覧に分ける（「整理番号が怪しい（…;…）」の中の「;」では割らない） | page_lines・row_text・waiting・settle |
| page_lines(real, note, k) | ページで1行の文（区分, 文）の一覧：先頭の行の抜けの疑い（注意）・車番の並び（注意）・疑いを外した（正常） | page_report（ev=page_check） |
| head_why(h) | 疑いの中身（「すき間1.60」か「見出しの字…」）を紙の言葉の文にする。行の間隔が決まらず倍数の無い「すき間」だけのときは、数を書かない（2026-10-17 版 5a1f333） | page_lines |
| seiri_text(r, page_rows, why) | 「整理番号が怪しい（…）」を、何と読んだか・紙の何を見るかの文にする | row_text |
| row_text(r, page_rows) | 「人が確かめる行: 10R 3番車 選手名（整理番号…・登録番号…）：理由の文」 | page_log.py の row_check（ev=row_check） |
| waiting(r) | 理由が全部「R番号の確認待ち…」の行か（真偽） | page_report・settle |
| counts(ok, ng, wait) | ページの1行目の人数の文（確かめ待ちがあれば、確かめ待ちを分けて書く） | page_report |
| settle(rows, seen, k, N) | 前に記録に出したページの、後ろのページの照合での変わり目の文の一覧（確定が増えた・減った・最後のページの後も決まらない・Rは決まったがほかの理由で人へ）。seen の確定の数を今の数に書き替える | page_log.py の settle_report |

文に使う材料
・結果の CSV の行（理由・判定・R・車番・整理番号・登録番号・選手名・元ファイル・R番号の決め方）
・行の場所の控え result.csv.rows.json（judge/result.py が書く）の head（先頭の行の抜けの疑いの中身）と headoff（疑いを外した訳）。page と car で、結果の行と突き合わせる。読めなければ表は空で、文は中身なしで作り、page_log.py が記録に「注意」（ev=note_bad。理由・道筋・対処）を PDF1本で1回出す。読めなかったページが2ページ以上あれば、PDF の終わりにそのページの数を1行（ev=note_bad_total）出す（2026-10-19）

【気になる点】
［コード・試験・記録で確かめた］
・場所：page_report（2026-10-19 から page_log.py。前は process_pdf.py）の、ページの1行目の区分
　・直した（2026-10-17 版 5a1f333）：前は「区分='注意' if ng else '正常'」で、ng（確定でない行の数）に確かめ待ちの行も入っていたので、確かめ待ちだけのページは文が「…人が確かめる0人」でも区分が「注意」になっていた。今は「区分='注意' if ng - len(wait) else '正常'」で、確かめ待ちだけのページは「正常」。最後のページでは確かめ待ちを分けない（wait が空）ので、前と同じく確定でない行があれば「注意」
・場所：page_lines の先頭の行の抜けの疑いの文（head_why(b.get("head", ""))）
　・今こう：行の場所の控えが読めないか、控えの行に head が無いと、中身の無い文「1番車の選手の行（レース名のすぐ下）を読み落とした疑い」になる
　・評価：読めないときは page_log.py が「注意」（ev=note_bad）を出すので、黙って中身が抜けることは無い（2026-10-17 版 7803dec から。2026-10-19 から道筋も残し、2ページ以上なら ev=note_bad_total でページの数も出す）

### コードの全部の行（上から順に）

このファイルの 297行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行は、そのまま残している。

【ファイルの頭（説明・読み込み・定数）】（1〜33行目）

```python
# ファイルの説明の1行目。記録_日付.txt の「人が確かめる」の文を作るファイル。前は行の理由の言葉を並べるだけで、紙のどこを見ればよいか分からなかった（2026-10-17）
"""記録（記録_日付.txt）の「人が確かめる」の文を作る（2026-10-17。前は行の理由の言葉を並べるだけで、紙のどこを見ればよいか分からなかった）。
# 説明の2行目。文に入れる4つ：紙のどこ（何時着の何ページ目・何R・何番車・どの欄）・機械が何と読んだか・なぜ人に回したか・人は紙の何を見ればよいか
・文には、紙のどこ（何時着の何ページ目・何R・何番車・どの欄）・機械が何と読んだか・なぜ人に回したか・人は紙の何を見ればよいか、を入れる
# 説明の3行目。途中の段階（R番号の確かめ待ち）の文には、まだ決まっていないことと、いつ決まるかを書く
・途中の段階（R番号の確かめ待ち）の文には、まだ決まっていないこと・いつ決まるかを書く
# 説明の4行目。材料は結果の CSV の行と、行の場所の控え（result.csv.rows.json）にある疑いの中身（head・headoff）。このファイルは文を作るだけ。説明の文には「書くのは process_pdf.py」とあるが、2026-10-19 から記録に書くのは page_log.py（process_pdf.py が呼ぶ）。行の終わりの """ で説明の文が閉じる
・材料は結果の CSV の行と、行の場所（result.csv.rows.json）にある疑いの中身（head・headoff）。文を作るだけで、記録には書かない（書くのは watch/process_pdf.py）"""

# os（ファイルやフォルダの場所を扱う部品）を読み込む
import os
# re（正規表現：文字の形の決まりで探す仕組み）の部品を読み込む
import re
# json（JSON の文字を読み書きする部品）を読み込む
import json
# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印
from typing import TYPE_CHECKING
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）を、common/catch.py から読み込む（2026-10-19）
from common.catch import catch

# 照合の2段目のファイルから、ページの理由「先頭の行の抜けの疑い」の文 HEAD_ROW_FLAG と、すき間の物差し HEAD_GAP（1.5）と、手がかりが割れたページの確かめ待ちの理由の文 RACE_WAIT_SPLIT・割れたページに前から付く理由の頭 SPLIT_FROM（2026-10-22）を読み込む（同じ文・同じ値を1か所で持つため）
from match.page_race import HEAD_ROW_FLAG, HEAD_GAP, RACE_WAIT_SPLIT, SPLIT_FROM
# 照合の3段目のファイルから、ページの理由「車番の並びが紙と合わない」の文 CAR_ORDER_FLAG を読み込む
from match.page_rows import CAR_ORDER_FLAG
# AI の設定のファイルから、レース番号を AI で決められなかった行の理由の頭の文 RACE_AI_NG（「R番号が機械とAIで食い違う(」）を読み込む（行末のとおり、2026-10-22 に、この文をこのファイルに直に書くのをやめ、同じ文を1か所で持つようにした）
from judge.ai.settings import RACE_AI_NG  # レース番号を AI で決められなかった行の理由の頭（2026-10-22 直書きをやめた）
# AI の確かめの行の部品から、AI の答えが予定表の R と違って R番号を空けた行の理由の頭の文 RACE_AI_MS_NG（「R番号がAIと予定表で食い違う(AI」）を読み込む（2026-10-28）
from judge.ai.rows import RACE_AI_MS_NG  # AI の答えが予定表の R と違って R番号を空けた行の理由の頭（2026-10-28）
# あっせんの表で整理番号を照らす段（judge/mediation_check.py）から、行の理由の頭の2つを読み込む：表と合わない行の REASON_NG と、機械の別の読みが表と同じ行の REASON_ALT（2026-10-22 あっせんの表で整理番号を照らすため）
from judge.mediation_check import REASON_NG, REASON_ALT  # 整理番号がマスタ（あっせんの表）と合わない行・機械の別の読みが表と同じ行の理由の頭（2026-10-22）

# 型を調べる道具が読むときだけ、下の1行を読み込む（動かすときは読み込まない）
if TYPE_CHECKING:
    # Any（どんな型でもよい）の型の印
    from typing import Any

# R番号の確かめ待ちの理由の頭の文「R番号の確認待ち」に名前を付ける（行末のとおり、確かめ待ちの理由はどれもこの頭で始まる。例「R番号の確認待ち(手がかり1つ)」）
WAIT = 'R番号の確認待ち'  # R番号の確かめ待ちの理由の頭（judge/file_race.py の PEND・match/page_race.py の RACE_WAIT_RNONE と同じ頭）
# 理由「場名が読めない」に名前を付ける（行末のとおり、judge/file_race.py の _fill_place が付ける。後ろのページで決まりうるので、R番号と同じく最後のページまで確かめ待ちにする。2026-10-20）
VENUE_NG = '場名が読めない'  # judge/file_race.py の _fill_place が付ける理由。後ろのページで決まりうるので、R番号と同じく最後のページまで確かめ待ち（2026-10-20）
# 確かめ待ちの理由「R番号の確認待ち(1か2)」に名前を付ける（行末のとおり、機械が R番号を1か2と読んだ確かめ待ち。紙が11R・12Rで頭の「1」を読み落とした恐れがある）
ONE_OR_TWO = WAIT + '(1か2)'  # 機械が R番号を1か2と読んだ確かめ待ち（match/page_race.py。紙が11R・12Rで頭の「1」を読み落とした恐れがある）
# 理由「R番号が読めない」に名前を付ける（行末のとおり、紙が10Rで頭の「1」が薄いと、残った「0」はレース番号に使わないので、この理由になる）
NO_RACE = 'R番号が読めない'  # match/page_race.py の理由（紙が10Rで頭の「1」が薄いと、残った「0」はレース番号に使わないのでここに入る）
# 現場の手の文に名前を付ける（行末のとおり、頭の「1」が薄い紙は現場がペンで濃くする。2026-10-19 に決めた。場を問わない）
PEN_ONE = '紙が10R・11R・12Rで頭の「1」が薄いときは、ペンで濃くしてからスキャンし直して入れ直す'  # 頭の「1」が薄い紙は現場がペンで濃くする（2026-10-19 決めた。場を問わない）
# 理由「車番の読みNと並び順Kが違う」の形の正規表現。1つ目の ( ) が読んだ車番（1字）、2つ目が並び順（何番目の行か）
CAR_READ = re.compile(r'車番の読み(\d)と並び順(\d+)が違う')
# 理由「整理番号が怪しい（…）」の形の正規表現。( ) の中が、かっこの中の理由（行末のとおり、いくつかの理由が「;」でつながる）。.*? は「なるべく短く」
SEIRI = re.compile(r'整理番号が怪しい（(.*?)）')  # 中の理由は「;」でつながる（judge/verdict.py）
# 理由「（REASON_NG の文）（読み〇・表では〇）」の形の正規表現。1つ目の ( ) が読んだ整理番号（読めなければ空）、2つ目が表の整理番号。re.escape は文の中の記号を「その字そのもの」として扱う書き方（2026-10-22 あっせんの表で整理番号を照らすため）
MD_NG = re.compile(re.escape(REASON_NG) + r'（読み(\d*)・表では(\d+)）')  # 整理番号がマスタと合わない行の理由（judge/mediation_check.py。2026-10-22）
# 理由「（REASON_ALT の文）〇（機械の別の読みと同じ）」の形の正規表現。( ) が、表と同じだった機械の別の読みの番号（2026-10-22）
MD_ALT = re.compile(re.escape(REASON_ALT) + r'(\d+)（機械の別の読みと同じ）')  # 読みは表と違うが機械の別の読みが表と同じ行の理由（同上）
# FAX の PDF の名前（例「_2026_10_17_16_31_05_212284.pdf」）から届いた時刻を取り出す正規表現。「_年_月_日_時_分_秒_」のうち、1つ目の ( ) が時、2つ目が分
ARRIVED = re.compile(r'_\d{4}_\d{2}_\d{2}_(\d{2})_(\d{2})_\d{2}_')  # FAX の PDF の名前の届いた時刻
# 割れたページを AI でも決められなかった理由（judge/ai/race_split.py の _apply_split が付ける「R番号が機械とAIで食い違う(7か1/1)」の形。2026-10-22）
# 割れたページを AI でも決められなかった理由の形の正規表現。頭は読み込んだ RACE_AI_NG の文で、re.escape で「(」などを文字そのものとして探す形に直してからつなぐ。続く1つ目の ( ) が候補1、2つ目が候補2（「か」でつながるのは割れの理由だけ。今の4つの食い違いは「(1/2)」の形）
SPLIT_NG = re.compile(re.escape(RACE_AI_NG) + r'(\d+)か(\d+)/')
# 人が整理番号の欄を見る文「紙の整理番号の欄を見る（丸などの書き込みで読み違えることがある）」に名前を付ける。seiri_text と、あっせんの表と合わない行の文で同じ文を使う（2026-10-22 名前を付けた。文は前のまま）
SEIRI_LOOK = '紙の整理番号の欄を見る（丸などの書き込みで読み違えることがある）'  # 整理番号の欄を見る文（seiri_text と整理番号のマスタの文で同じ。2026-10-22 名前を付けた。文は前のまま）
# 読み落とした選手の分だけ照合が足す行の理由の頭の文「選手の行を読み取れなかった」に名前を付ける（行末のとおり、judge/verdict.py が「…（人が紙を見て打つ）」の形で付ける。2026-10-20）
MISSED = '選手の行を読み取れなかった'  # judge/verdict.py が読み落とした選手の分だけ足す行の理由の頭（「…（人が紙を見て打つ）」）
# AI の確かめ待ちの行が待っている物の文「AIで機械の読みを確かめる」に名前を付ける（行末のとおり、AI は紙1本の最後のページで1回。2026-10-28）
AI_WAIT = 'AIで機械の読みを確かめる'  # AI の確かめ待ちの行が待っている物の文（AI は紙1本の最後のページで1回。2026-10-28）
```

【関数 race_no_note（R番号がどう決まったかの文。2026-10-17 process_pdf.py から移した）】（36〜56行目）

```python
# 関数 race_no_note の始まり。cdir（作業フォルダの中のこのPDFの所）・name（ページの名前）・R（決まったR番号）と、控えが読めなかった例外を足す一覧 errs（省くと None＝足さない。2026-10-19 足した）を受け取り、文を返す（2026-10-17 に process_pdf.py から移した）
def race_no_note(cdir: str, name: str, R: str, errs: 'list[BaseException] | None' = None) -> str:
    # 関数の説明の1行目。確かめ読みは、見出しの「Rの左」の数字を HeaderReader が読み直した物
    """そのページのR番号が、どう決まったかを素人の言葉で返す（確かめ読み＝ocr/header_race.py の HeaderReader の「Rの左」の読み直し）。
    # 説明の2行目。控え（ページ名.json）が読めなかったときは、その例外を errs に足す。呼ぶ側（page_log.py の page_report）が理由と道筋を記録に出す（2026-10-19。前は黙って、文に失敗の種類の名前だけを書いていた）
    控え（ページ名.json）が読めなかったときは、その例外を errs に足す（呼ぶ側が理由と道筋を記録に出す。2026-10-19 黙って文に型の名前だけ書いていた）"""
    # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
    caught: list[BaseException] = []
    # 確かめ読みは、はじめ分からない（None）にしておく
    rn = None
    # ここから下の1行の、ファイルが無い・開けない（OSError）・JSON が壊れている（ValueError）の2種類の失敗を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方。行末のとおり、控えが無い・壊れているときは rn を None のままにする
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。控えが無い・壊れているときは rn を None のまま
        # そのページの読み（ページ名.json）を開いて JSON として読み、確かめ読みの結果（race_no。無ければ空の一覧）を取り出す
        rn = json.load(open(os.path.join(cdir, name + '.json'))).get('race_no', [])
    # 失敗を受け止めていれば
    if caught:
        # 理由として、失敗の種類の名前を覚える
        why = type(caught[0]).__name__
        # 例外を足す一覧を渡されていれば
        if errs is not None:
            # 受け止めた例外をその一覧に足す（呼ぶ側が理由と道筋を記録に出す）
            errs.append(caught[0])
    # R番号が決まっていなければ
    if not R:
        # 「R番号が決まらない（人が確かめる）」を返す
        return 'R番号が決まらない（人が確かめる）'
    # 確かめ読みが分からなければ
    if rn is None:
        # 「見出しの読みで決めた（確かめ読みの控えが読めない: 理由）」を返す。行末の pyright: ignore は、型を調べる道具 pyright へ「why が作られていないかもしれない」の注意を出さない印（控えが読めずに rn が None のままのときは、上で why が作られている）
        return f'R番号は見出しの読みで決めた（確かめ読みの控えが読めない: {why}）'  # pyright: ignore[reportPossiblyUnboundVariable]
    # 確かめ読みで取れた番号を、頭の 0 を外して集まりにする（{ … for … } は重なりの無い集まりを作る書き方）
    nos = {x['no'].lstrip('0') for x in rn}
    # 決まったR番号が確かめ読みにあり、確かめ読みの番号が1つだけなら
    if R in nos and len(nos) == 1:
        # 「見出しの読みと確かめ読みが一致」を返す
        return 'R番号は見出しの読みと確かめ読みが一致'
    # 確かめ読みに番号があれば（違う番号、または2つ以上）
    if nos:
        # 「何Rに決めた（確かめ読みは 何・何）」を返す
        return f'R番号は{R}Rに決めた（確かめ読みは{"・".join(sorted(nos))}）'
    # 確かめ読みで数字が取れなかったときの文を返す
    return 'R番号は見出しの読みで決めた（確かめ読みでは数字が取れなかった）'
```

【関数 notes（行の場所の控えから、疑いの中身の表を読む）】（59〜75行目）

```python
# 関数 notes の始まり。cdir（作業フォルダの中のこのPDFの所）と、読めなかった例外を足す一覧 errs（省くと None＝足さない。2026-10-19 足した）と、読んだ一覧をそのまま足す入れ物 raw（省くと None＝足さない。2026-10-20 足した）を受け取り、(表, 読めなかった訳) の2つ組を返す。表は「(ページ, 車番) → .rows.json の1行の辞書」
def notes(cdir: str, errs: 'list[BaseException] | None' = None, raw: 'list[dict[str, Any]] | None' = None) -> 'tuple[dict[tuple[str, str], dict[str, Any]], str]':
    # 関数の説明の1行目。result.csv.rows.json から、(ページ, 車番) → 疑いの中身（head・headoff）を読む
    """作業フォルダの result.csv.rows.json から、(ページ, 車番) → 疑いの中身（head・headoff）を読む。返り値：(表, 読めなかった訳)。
    # 説明の2行目。読めなければ空の表と訳を返す。文は中身なしで作り、呼ぶ側（page_log.py の page_report）が記録に「注意」を出す（前は黙って空にしていた）
    読めなければ空の表と訳を返す（文は中身なしで作り、呼ぶ側が記録に「注意」を出す。2026-10-17 前は黙って空にしていた）。
    # 説明の3行目。読めなかった例外は errs に足す。呼ぶ側が道筋を記録に残す（2026-10-19）
    読めなかった例外は errs に足す（呼ぶ側が道筋を記録に残す。2026-10-19）。
    # 説明の4行目。raw を渡すと、読んだ一覧をそのまま足す。車番が空の読み落としの行は、表の鍵 (ページ, '') が重なるので、紙の何番目の行かは一覧の方から見る（2026-10-20）
    raw を渡すと、読んだ行の場所の一覧をそのまま足す（車番が空の読み落としの行は表の鍵が重なるので、紙の何番目の行かは一覧から見る。2026-10-20）。
    # 説明の5行目。開き方（文字コードを指定しない）は、書く側（judge/result.py）と AI の確かめ（judge/ai/rows.py）にそろえた
    開き方は、書く側（judge/result.py）と AI の確かめ（judge/ai/rows.py）と同じく、文字コードを指定しない"""
    # 行の場所の控えの場所（作業フォルダの result.csv.rows.json。照合の入口 judge/result.py が、結果の CSV の名前に .rows.json を付けて書く）
    path = os.path.join(cdir, 'result.csv.rows.json')
    # 受け止めた失敗を入れる空の一覧 caught を作る
    caught: list[BaseException] = []
    # ここから下の、ファイルが無い・開けない（OSError）・JSON が壊れている（ValueError）の2種類の失敗を受け止めて caught に足す。行末のとおり、読めなければ下へ抜ける（読めれば中の return で表を返して終わる）
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）。読めなければ下へ抜ける
        # 控えを開く（with を抜けると閉じる）
        with open(path) as f:
            # 控えの中身（行の場所の辞書の一覧）を読む
            bs = json.load(f)
            # 一覧を足す入れ物を渡されていれば
            if raw is not None:
                # 読んだ一覧をそのまま足す（呼ぶ側が読み落としの行の場所を見る）
                raw.extend(bs)
            # 1行ずつ「(page, car を文字にした物) → その行の辞書」の表にして、読めなかった訳は空の文字にして返す（車番は数で書かれていることがあるので str で文字にそろえ、結果の CSV の車番の文字と引き合わせる）
            return {(b.get('page', ''), str(b.get('car', ''))): b for b in bs}, ''
    # ここに来るのは読めなかったときだけ。例外を足す一覧を渡されていれば
    if errs is not None:
        # 受け止めた例外をその一覧に足す（呼ぶ側が道筋を記録に残す）
        errs.append(caught[0])
    # 空の表と、読めなかった訳（失敗の種類と中身）を返す
    return {}, f'{type(caught[0]).__name__}: {caught[0]}'
```

【関数 key（行の (ページ, 車番) を文字でそろえる）】（78〜81行目）

```python
# 関数 key の始まり。r（行）を受け取り、(ページ, 車番) の2つ組を文字で返す（2026-10-17 足した）
def key(r: 'dict[str, Any]') -> 'tuple[str, str]':
    # 関数の説明の1行目。見張りに渡る行は照合が返した物そのままなので車番が数、AI の確かめで結果の CSV を読み直した行は車番が文字
    """行の (ページ, 車番) を文字でそろえる。見張りに渡る行は照合が返した物そのままで車番が数、AI の確かめで結果を読み直した行は文字（2026-10-17
    # 説明の2行目。数のまま控えの表を引いて当たらず、「疑いを外した」の1行が見張りの記録に出なかったので、文字にそろえる。行の終わりの """ で説明の文が閉じる
    数のまま引いて、控えの表に当たらず「疑いを外した」の1行が見張りの記録に出なかった）"""
    # ページの名前と、車番を str で文字にした物を返す（無ければ空の文字）
    return r.get('ページ', ''), str(r.get('車番', ''))
```

【関数 where・race（紙のどこ・何Rの文）】（84〜92行目）

```python
# 関数 where の始まり。r（行）と k（何ページ目）を受け取り、紙のどこかの文を返す
def where(r: 'dict[str, Any]', k: int) -> str:
    # 関数の説明の1行。「16:31着の5ページ目」の形。FAX の名前の形でなければ「5ページ目」だけ
    """紙のどこか：「16:31着の5ページ目」（FAX の名前でなければ「5ページ目」）"""
    # 行の「元ファイル」（受付控えの写しの名前）から、届いた時刻を探す
    m = ARRIVED.search(r.get('元ファイル', ''))
    # 見つかれば「時:分着の」を頭に付け、後ろに「kページ目」を付けて返す
    return (f'{m.group(1)}:{m.group(2)}着の' if m else '') + f'{k}ページ目'


# 関数 race の始まり。r（行）を受け取り、レースの文を返す
def race(r: 'dict[str, Any]') -> str:
    # 関数の説明の1行
    """「10R」（R番号が決まっていなければ「R不明」）"""
    # R番号があれば「10R」の形、無ければ「R不明」を返す
    return f"{r['R']}R" if r.get('R') else 'R不明'
```

【関数 reasons（行の理由を1つずつに分ける）】（95〜101行目）

```python
# 関数 reasons の始まり。r（行）を受け取り、理由の一覧を返す
def reasons(r: 'dict[str, Any]') -> list[str]:
    # 関数の説明の1行。理由の列は「;」区切りだが、「整理番号が怪しい（…;…）」のかっこの中の「;」では割らない
    """行の理由を1つずつに分ける（「整理番号が怪しい（…;…）」は中の「;」で割らない）"""
    # 行の理由の列を取り出す（無ければ空の文字）
    t = r.get('理由', '')
    # 「整理番号が怪しい（…）」を探す
    m = SEIRI.search(t)
    # あれば、それを丸ごと1つ目の理由にする。無ければ空の一覧
    out = [m.group(0)] if m else []
    # あれば、それを取り除いた残りの文字。無ければ理由の列のまま
    rest = SEIRI.sub('', t) if m else t
    # 1つ目の理由に、残りを「;」で割って空の物を除いた一覧をつないで返す
    return out + [x for x in rest.split(';') if x]
```

【関数 page_lines（ページで1行の文）】（104〜123行目）

```python
# 関数 page_lines の始まり。real（ページの選手を読み取れた行）・note（notes が返した表）・k（何ページ目）を受け取り、（区分, 文）の一覧を返す
def page_lines(real: 'list[dict[str, Any]]', note: 'dict[tuple[str, str], dict[str, Any]]', k: int) -> 'list[tuple[str, str]]':
    # 関数の説明の1行。ページで1行に書く文は3つ：先頭の行の抜けの疑い・車番の並び・疑いを外したこと
    """ページで1行の文（区分, 文）。先頭の行の抜けの疑い・車番の並び・疑いを外したこと"""
    # 行が無ければ
    if not real:
        # 空の一覧を返す
        return []
    # ページの1つ目の行（紙のどこ・何R を書くのに使う）
    r0 = real[0]
    # 文の頭「16:31着の5ページ目・10R」を作る
    head = f'{where(r0, k)}・{race(r0)}'
    # ページの人数
    n = len(real)
    # 返す文の一覧。はじめは空
    out = []
    # ページの全部の行の理由を、重なりなく1つの集まりにする
    flags = {x for r in real for x in reasons(r)}
    # 疑いの中身のある行の、控えの辞書を1つ探す：行を順に見て、(ページ, 車番) の控え（key で文字にそろえて引く）に head（疑いの中身）があれば、その辞書。無ければ空の辞書（next(…, {}) は1つ目を取り出し、無ければ { } にする書き方）
    b = next((note.get(key(r), {}) for r in real if note.get(key(r), {}).get('head')), {})
    # ページの理由に「先頭の行の抜けの疑い」があれば
    if HEAD_ROW_FLAG in flags:
        # 「注意」の文を足す：「16:31着の5ページ目・10R の7人を人へ：疑いの中身の文（head_why）。紙の1番車の選手が、結果の先頭にいるかを見る」
        out.append(('注意', f'{head} の{n}人を人へ：{head_why(b.get("head", ""))}。紙の1番車の選手が、結果の先頭にいるかを見る'))
    # ページの理由に「車番の並びが紙と合わない」があれば
    if CAR_ORDER_FLAG in flags:
        # 全部の行の理由から「車番の読みNと並び順Kが違う」を全部集める（finditer は合う所を全部、1つずつ返す）
        bad = [m for r in real for m in CAR_READ.finditer(r.get('理由', ''))]
        # 「K番目の行の車番を「N」と読んだ」を「、」でつなぐ。1つも無ければ「車番の読みが並び順と合わない」
        said = '、'.join(f'{m.group(2)}番目の行の車番を「{m.group(1)}」と読んだ' for m in bad) or '車番の読みが並び順と合わない'
        # 「注意」の文を足す：「…の7人を人へ：7番目の行の車番を「2」と読んだ。行を読み落としたか、車番の欄の読み違い。紙の車番の欄と、結果の人数を見る」
        out.append(('注意', f'{head} の{n}人を人へ：{said}。行を読み落としたか、車番の欄の読み違い。紙の車番の欄と、結果の人数を見る'))
    # 疑いを外した訳を1つ探す：行を順に見て、(ページ, 車番) の控え（key で引く）に headoff があれば、その文。無ければ空の文字
    off = next((note.get(key(r), {}).get('headoff', '') for r in real if note.get(key(r), {}).get('headoff')), '')
    # 外した訳があれば（照合の4段目が先頭の行の抜けの疑いを外したページ）
    if off:
        # 「正常」の文を足す：「16:31着の5ページ目・10R：先頭の行の抜けの疑いを外した（車番1〜7を紙で並び順どおりに読めた）」
        out.append(('正常', f'{head}：先頭の行の抜けの疑いを外した（{off}）'))
    # 文の一覧を返す
    return out
```

【関数 missed（車番の決まらなかった読み落としの行か。2026-10-20 足した）】（126〜129行目）

```python
# 関数 missed の始まり。r（行）を受け取り、車番の決まらなかった読み落としの行なら真を返す
def missed(r: 'dict[str, Any]') -> bool:
    # 関数の説明の1行目。2026-10-20 取手 10/20 14:34 の5R で、7番車の行を読み落とし、照合がこの行を足したのに、車番が空なので数えられなかったことを書く
    """車番の決まらなかった「選手の行を読み取れなかった（人が紙を見て打つ）」行か（2026-10-20 取手 10/20 14:34 の5R：7番車の行を読み落とし、
    # 説明の2行目。ページの行にも読み取り終了の行にも「人が確かめる0人」と出た。ページ全体が読めない行（「このページの選手を読み取れない」）は入らない
    この行が足されたのに、車番が空なのでページの行にも読み取り終了の行にも「人が確かめる0人」と出た）。ページ全体が読めない行は入らない"""
    # 車番が空で、理由が「選手の行を読み取れなかった」で始まる行なら真（理由が無い行は空の文字として見る）
    return not r.get('車番') and (r.get('理由') or '').startswith(MISSED)
```

【関数 _mid（行の場所の箱の縦の真ん中。2026-10-20 足した）】（132〜135行目）

```python
# 関数 _mid の始まり。b（行の場所の控えの1行）を受け取り、箱の縦の真ん中を数で返す（箱が無ければ None）
def _mid(b: 'dict[str, Any]') -> float | None:
    # 関数の説明の1行
    """行の場所の箱の縦の真ん中（箱が無ければ None）"""
    # 箱（左・上・右・下の4つの数）を取り出す。無い・空なら空の一覧にする
    box = b.get('box') or []
    # 4つそろっていれば、上と下の真ん中を返し、そろっていなければ None を返す（ページ全体が読めない行は箱が空）
    return (box[1] + box[3]) / 2 if len(box) == 4 else None
```

【関数 missed_line（車番の決まらなかった読み落としの行の文。2026-10-20 足した）】（138〜155行目）

```python
# 関数 missed_line の始まり。real（車番のある行）・miss（車番の決まらなかった読み落としの行）・raw（行の場所の控えの一覧）・k（何ページ目か）を受け取り、記録の1行の文を返す
def missed_line(real: 'list[dict[str, Any]]', miss: 'list[dict[str, Any]]', raw: 'list[dict[str, Any]]', k: int) -> str:
    # 関数の説明の1行目。ページの行の直後に「注意」で出す1行で、紙の上から何番目の行か・読めた行のどこかを、控えの縦の位置で書く
    """車番の決まらなかった読み落としの行の文（ページの行の直後に「注意」で1行。2026-10-20）。紙の表の上から何番目の行か・読めた行のどこかを、
    # 説明の2行目。読み落としより下の行は結果の車番が1つずつずれていることがあるので、車番の番号では場所を書かない
    行の場所の控え（raw）の縦の位置で書く。読み落としより下の行は結果の車番が1つずつずれていることがあるので、車番では書かず、読めた行の何行目かで書く。
    # 説明の3行目。控えが無い・数が合わないときは場所を書かない
    控えが無い・数が合わないときは場所を書かず、紙の何を見るかだけ書く"""
    # ページの最初の行（何時着・何R を書くのに使う）
    r0 = real[0]
    # このページの名前（例「p01」）
    page = r0.get('ページ', '')
    # 控えのうち、このページで車番のある行の縦の真ん中を、上から順に並べる（箱の無い行は外す）
    got = sorted(y for b in raw if b.get('page') == page and str(b.get('car', '')) and (y := _mid(b)) is not None)
    # 控えのうち、このページで車番の空の行（読み落としの行）の縦の真ん中を、上から順に並べる
    ys = sorted(y for b in raw if b.get('page') == page and not str(b.get('car', '')) and (y := _mid(b)) is not None)
    # 場所の文を入れる空の一覧
    spots = []
    # 読み落としの行の数と控えの数が合い、車番のある行の控えもあるときだけ、上から1つずつ見る（合わなければ何もしない）
    for y in ys if len(ys) == len(miss) and got else []:
        # その高さより上にある、読めた行の数
        up = sum(1 for yy in got if yy < y)
        # 読めた行の間なら「読めた行の n行目と n+1行目の間」、上に読めた行があって下に無ければ「表のいちばん下」、上に無ければ「表のいちばん上」
        side = f'読めた行の{up}行目と{up + 1}行目の間' if 0 < up < len(got) else ('表のいちばん下' if up else '表のいちばん上')
        # 紙の表の上から何番目の行か（上の読めた行の数＋前に数えた読み落としの数＋1）と、その場所を足す
        spots.append(f'上から{up + len(spots) + 1}番目の行（{side}）')
    # 場所の文を「・」でつなぐ。1つも無ければ「紙の何番目の行かは分からない（結果に無い選手を紙で探す）」
    at = '・'.join(spots) or '紙の何番目の行かは分からない（結果に無い選手を紙で探す）'
    # 文を返す。例「14:34着の1ページ目・5R の7人のうち1人は、選手の行を読み取れなかった（どの車番か決められない）→ 人へ：上から7番目の行（表のいちばん下）。紙のその行の車番・整理番号・選手名を見て、人が打つ」
    return (
        # 1つ目の部分：紙のどこ・何人のうち何人・場所
        f'{where(r0, k)}・{race(r0)} の{len(real) + len(miss)}人のうち{len(miss)}人は、選手の行を読み取れなかった（どの車番か決められない）→ 人へ：{at}。'
        # 2つ目の部分：紙の何を見るか
        '紙のその行の車番・整理番号・選手名を見て、人が打つ'
    # かっこの閉じ（2つの文字列はつながって1つの文になる）
    )
```

【関数 head_why（先頭の行の抜けの疑いの中身を、紙の言葉にする）】（158〜167行目）

```python
# 関数 head_why の始まり。h（疑いの中身）を受け取り、紙の言葉の文を返す
def head_why(h: str) -> str:
    # 関数の説明の1行。中身は照合の2段目の head_note で、「すき間…」か「見出しの字…」
    """先頭の行の抜けの疑いの中身（match/page_race.py の head_note：「すき間1.6」か「見出しの字…」）を、紙の言葉の文にする"""
    # 「すき間」で始まれば（1番の行の上が空きすぎていた）
    if h.startswith('すき間'):
        # 倍数の部分の文を作る：「すき間」の後ろに倍数があれば「、選手1人分の行の1.60倍の」、無ければ「の」だけ（行末のとおり、行の間隔が決まらず倍数が無いときは数を書かない。2026-10-17。h[3:] は頭の3字「すき間」を除いた倍数）
        n = f'、選手1人分の行の{h[3:]}倍の' if h[3:] else 'の'  # 倍数が無い（行の間隔が決まらなかった）ときは数を書かない
        # 「1番車の選手の行（レース名のすぐ下）を読み落とした疑い。レース名の下から1番車の行まで、選手1人分の行の1.60倍のすき間があった（1.5倍を超えると疑う）」を返す（倍数が無ければ「…1番車の行までのすき間があった…」）
        return f'1番車の選手の行（レース名のすぐ下）を読み落とした疑い。レース名の下から1番車の行まで{n}すき間があった（{HEAD_GAP}倍を超えると疑う）'
    # 「見出しの字」で始まれば（見出しの中に選手の行の物らしい字があった）
    if h.startswith('見出しの字'):
        # その字の中の5桁（前が数字でない）を探す
        m = re.search(r'(?<!\d)(\d{5})', h)
        # 5桁があれば「名簿の登録番号と同じ数字「15159」」、無ければ「年齢の形の字（NN才）」（2段目は5桁か NN才 のどちらかで疑う）
        what = f'名簿の登録番号と同じ数字「{m.group(1)}」' if m else '年齢の形の字（NN才）'
        # 「レース名の欄の中に…があった（読んだ字「…」。FAXの送り元の行などのことがある）。1番車の行をレース名の欄と取り違えた疑い」を返す。h[5:] は頭の5字「見出しの字」を除いた、読んだ字
        return f'レース名の欄の中に{what}があった（読んだ字「{h[5:]}」。FAXの送り元の行などのことがある）。1番車の行をレース名の欄と取り違えた疑い'
    # 中身が無い・どちらでもないときの文を返す（控えが読めなかったときなど）
    return '1番車の選手の行（レース名のすぐ下）を読み落とした疑い'
```

【関数 seiri_text（整理番号が怪しいときの文）】（170〜188行目）

```python
# 関数 seiri_text の始まり。r（行）・page_rows（そのページの行の全部）・why（「整理番号が怪しい（…）」の理由）を受け取り、文を返す
def seiri_text(r: 'dict[str, Any]', page_rows: 'list[dict[str, Any]]', why: str) -> str:
    # 関数の説明の1行
    """「整理番号が怪しい（…）」を、何と読んだか・紙の何を見るかの文にする"""
    # この行の整理番号（無ければ空）
    s = r.get('整理番号', '')
    # 文のかけらを入れる一覧。はじめは空
    parts = []
    # かっこの中の理由を「;」で割り、空でない物を1つずつ見る。行末の pyright: ignore は型を調べる道具への印（呼ぶ側が SEIRI に当たる理由だけを渡すので、探した結果は必ずある）
    for x in (y for y in SEIRI.search(why).group(1).split(';') if y):  # pyright: ignore[reportOptionalMemberAccess]  呼ぶ側で SEIRI に当たる理由だけを渡す
        # 「整理番号の2回の読みが違う(1回目/2回目)」なら（:= は、合ったかを m に入れながら使う書き方。\d* は数字0字以上）
        if m := re.fullmatch(r'整理番号の2回の読みが違う\((\d*)/(\d*)\)', x):
            # 「整理番号を1回目は「69」、2回目は「96」と読んだ」の形にする（1回目が空なら「読めず」、2回目が空なら「2回目は読めなかった」）
            parts.append(f'整理番号を1回目は「{m.group(1) or "読めず"}」、2回目は' + (f'「{m.group(2)}」と読んだ' if m.group(2) else '読めなかった'))
        # そうでなく「整理番号が重複」なら
        elif x == '整理番号が重複':
            # 同じページで、この行でなく、同じ整理番号の行の数を数える
            others = sum(1 for o in page_rows if o is not r and o.get('整理番号') == s)
            # 数があれば「同じページに「69」がもう1人いる」、無ければ「同じページに同じ整理番号の人がいる」
            parts.append(f'同じページに「{s}」がもう{others}人いる' if others else '同じページに同じ整理番号の人がいる')
        # そうでなく「整理番号の桁落ちの疑い(読み/読み直し)」なら
        elif m := re.fullmatch(r'整理番号の桁落ちの疑い\((\d*)/(\d*)\)', x):
            # 「整理番号を「7」と読んだが、欄だけを読み直すと「17」（桁が落ちた疑い）」の形にする
            parts.append(f'整理番号を「{m.group(1)}」と読んだが、欄だけを読み直すと「{m.group(2)}」（桁が落ちた疑い）')
        # そうでなく「整理番号の枠の読み直し(読み)」なら
        elif m := re.fullmatch(r'整理番号の枠の読み直し\((\d*)\)', x):
            # 「欄だけを読み直すと「…」」の形にする
            parts.append(f'欄だけを読み直すと「{m.group(1)}」')
        # そうでなく「整理番号の位置がほかの行とずれる」なら
        elif x == '整理番号の位置がほかの行とずれる':
            # 隣の欄の数字を拾った恐れの文にする
            parts.append('整理番号として拾った数字の位置が、ほかの行とずれている（隣の欄の数字を拾った恐れ）')
        # どれでもなければ
        else:
            # 理由の言葉をそのまま使う
            parts.append(x)
    # かけらを「。」でつなぎ、最後に整理番号の欄を見る文 SEIRI_LOOK（「紙の整理番号の欄を見る（丸などの書き込みで読み違えることがある）」。2026-10-22 から名前で書く）を付けて返す
    return '。'.join(parts) + '。' + SEIRI_LOOK
```

【関数 row_text（人が確かめる行の文）】（191〜215行目）

```python
# 関数 row_text の始まり。r（人が確かめる行）・page_rows（そのページの行の全部）を受け取り、文を返す
def row_text(r: 'dict[str, Any]', page_rows: 'list[dict[str, Any]]') -> str:
    # 関数の説明の1行。ページで1行に書いた理由（先頭の行・車番の並び）は、行ごとの文では「上の行」とだけ書く
    """人が確かめる行の文。ページで1行に書いた理由（先頭の行・車番の並び）は「上の行」とだけ書く"""
    # 誰か：「10R 3番車 選手名（整理番号…・登録番号…）」。名前・番号が無ければ「名前読めず」「読めず」
    who = f"{race(r)} {r.get('車番')}番車 {r.get('選手名') or '名前読めず'}（整理番号{r.get('整理番号') or '読めず'}・登録番号{r.get('登録番号') or '読めず'}）"
    # この行の理由の一覧
    rs = reasons(r)
    # ページの理由（先頭の行の抜けの疑い・車番の並びが紙と合わない・車番の読みNと並び順Kが違う）を集める
    page_level = [x for x in rs if x in (HEAD_ROW_FLAG, CAR_ORDER_FLAG) or CAR_READ.fullmatch(x)]
    # それ以外の、この行だけの理由を集める
    own = [x for x in rs if x not in page_level]
    # 文のかけらを入れる一覧。はじめは空
    txt = []
    # この行だけの理由を1つずつ見る
    for x in own:
        # この理由が「整理番号が表と合わない」か「機械の別の読みが表と同じ」かを、上の2つの正規表現で見る（どちらでもなければ None。2026-10-22 あっせんの表で整理番号を照らすため）
        md_, alt_ = MD_NG.fullmatch(x), MD_ALT.fullmatch(x)  # 整理番号がマスタと合わない・機械の別の読みが表と同じ（2026-10-22。整理番号の欄の文と同じ形で、紙の整理番号の欄を見ると書く）
        # 理由ごとに人が確かめる文を1つ選んで足す（かっこの中の if … else … を上から順に見る）
        txt.append(
            # 「整理番号が怪しい（…）」なら seiri_text の文
            seiri_text(r, page_rows, x)
            # （上の条件）理由が「整理番号が怪しい（…）」の形なら
            if SEIRI.fullmatch(x)
            # 表と合わない行なら「整理番号〇が、表のこの選手の整理番号〇と合わない（整理番号の読み違いか選手変更）。（整理番号の欄を見る文）」
            else f'整理番号{md_.group(1)}が、表のこの選手の整理番号{md_.group(2)}と合わない（整理番号の読み違いか選手変更）。{SEIRI_LOOK}'
            # （上の条件）表と合わない行なら
            if md_
            # 機械の別の読みが表と同じ行なら「整理番号を〇と読んだが、機械の別の読み（欄だけの読み直しか、桁落ちの疑いの長いほう）は〇で、表のこの選手の整理番号〇と同じ。（整理番号の欄を見る文）」。読めなければ「読めず」
            else f"整理番号を{r.get('整理番号') or '読めず'}と読んだが、機械の別の読み（欄だけの読み直しか、桁落ちの疑いの長いほう）は{alt_.group(1)}で、"
            # （上の文の続き。1行が長いので2つに分けた）「表のこの選手の整理番号〇と同じ。」と、紙の整理番号の欄を見る文
            f'表のこの選手の整理番号{alt_.group(1)}と同じ。{SEIRI_LOOK}'
            # （上の条件）機械の別の読みが表と同じ行なら
            if alt_
            # 2026-10-26 何が起きたかを書く（和歌山 10/26 11:00 着の7R：きれいな紙で「R番号が読めない」とだけ出て、現場がなぜ人に回ったか分からなかった）
            # 「R番号が読めない」なら「（理由）（見出しの何Rを機械が拾えず、前後のページの並び・発走時刻からも決められなかった）。紙の見出しの何Rを見て打つ。（ペンの文）」（2026-10-19。2026-10-26 何が起きたかを足した）
            else f'{x}（見出しの「何R」の数字を機械が拾えず、同じFAXの前後のページの並び・発走時刻からも決められなかった）。紙の見出しの何Rを見て打つ。{PEN_ONE}'
            # （上の条件）理由が「R番号が読めない」なら
            if x == NO_RACE
            # ほかは理由の言葉のまま
            else x
        # 足す文を選ぶかっこの終わり
        )
    # ページの理由があれば
    if page_level:
        # 「ページの理由は上の行」を足す（理由の中身は page_lines の文に書いてある）
        txt.append('ページの理由は上の行')
    # 「人が確かめる行: 誰か：かけらを「。」でつないだ物」を返す。かけらが無ければ「-」
    return f"人が確かめる行: {who}：{'。'.join(txt) or '-'}"
```

【関数 waiting・wait_what・counts（確かめ待ちの見分け・待っている物の文・人数の文）】（218〜253行目）

```python
# 関数 waiting の始まり。r（行）を受け取り、確かめ待ちだけの行かを真偽で返す
def waiting(r: 'dict[str, Any]') -> bool:
    # 関数の説明の1行目。R番号か場名の確かめ待ちだけで、後ろのページの照合や AI で決まりうる行か（場名は 2026-10-20 に足した）
    """R番号か場名の確かめ待ちだけで要確認の行か（後ろのページの照合や AI で決まりうる。場名は2026-10-20 に足した）。
    # 説明の2行目。確認待ち(割れ)の行は、前からの「手がかりが食い違う」の理由と一緒に付くので、その理由も確かめ待ちに数える（2026-10-22）
    確認待ち(割れ)の行は、前からの「手がかりが食い違う」の理由と一緒に付くので、その理由は確かめ待ちに数える。AI でも決められなかった後も
    # 説明の3行目。AI でも決められなかった後も、最後の文で何と何に割れたかを書くため、割れのまま来た行として扱う
    割れのまま最後のページまで来た行として扱う（最後の文で、何と何に割れたかを書くため。2026-10-22）"""
    # この行の理由の一覧
    rs = reasons(r)
    # 理由に「R番号の確認待ち(割れ)」があるか、割れたページを AI でも決められなかった理由があれば（2026-10-22）
    if RACE_WAIT_SPLIT in rs or any(SPLIT_NG.match(x) for x in rs):
        # 「手がかりが食い違う(…)」と AI でも決められなかった理由を外す。外して何も残らなければ「R番号の確認待ち(割れ)」だけの行とみなす
        rs = [x for x in rs if not x.startswith(SPLIT_FROM) and not SPLIT_NG.match(x)] or [RACE_WAIT_SPLIT]
    # 理由が1つ以上あり、全部が「R番号の確認待ち」で始まるか「場名が読めない」なら True
    return bool(rs) and all(x.startswith(WAIT) or x == VENUE_NG for x in rs)


# 関数 race_or_venue_wait の始まり。x（理由の1つ）を受け取り、R番号か場名の確かめ待ちの理由かを True／False で返す（2026-10-28 足した）
def race_or_venue_wait(x: str) -> bool:
    # 関数の説明の1行。AI・予定表と食い違って R番号を空けた理由と、割れの手がかりの理由も入れる（ほかの理由と一緒に付いた行を見分けるため）
    """理由 x が R番号か場名の確かめ待ちか、AI・予定表と食い違って R番号を空けた理由か（割れの手がかりの理由を含む。ほかの理由と一緒に付いた行を見分けるため。2026-10-28）"""
    # 「R番号の確認待ち」で始まるか、「場名が読めない」か、割れの手がかりの理由（SPLIT_FROM で始まる）か、AI か予定表と食い違った理由（RACE_AI_NG・RACE_AI_MS_NG で始まる。割れの SPLIT_NG の形もここに入る）なら True
    return x.startswith(WAIT) or x == VENUE_NG or x.startswith(SPLIT_FROM) or x.startswith((RACE_AI_NG, RACE_AI_MS_NG))


# 関数 split_what の始まり。rows（行の一覧）を受け取り、割れたまま決まらなかった行の、何と何に割れたかの文を返す（割れていなければ空。2026-10-22 足した）
def split_what(rows: 'list[dict[str, Any]]') -> str:
    # 関数の説明の1行
    """割れたまま決まらなかった行の、何と何に割れたかの文（紙面の言葉。割れていなければ空。2026-10-22）"""
    # 行を1つずつ
    for r in rows:
        # その行の理由を1つずつ
        for x in reasons(r):
            # AI でも決められなかった理由「R番号が機械とAIで食い違う(7か1/…)」の形か
            m = SPLIT_NG.match(x)
            # その形なら2つの候補、「手がかりが食い違う(7,1,7)」の形なら重なりを1つにして数の順に並べた候補、どちらでもなければ空の一覧
            got = [m.group(1), m.group(2)] if m else sorted(set(x[len(SPLIT_FROM) :].rstrip(')').split(',')), key=int) if x.startswith(SPLIT_FROM) else []
            # 候補がちょうど2つなら
            if len(got) == 2:
                # 「（見出しのレース番号を、機械が7Rと1Rの2通りに読んだ）」の形の文を返す
                return f'（見出しのレース番号を、機械が{got[0]}Rと{got[1]}Rの2通りに読んだ）'
    # 割れた行が無ければ空を返す
    return ''


# 関数 wait_what の始まり。wait（確かめ待ちの行の一覧）を受け取り、待っている物の文を返す（2026-10-20 足した）
def wait_what(wait: 'list[dict[str, Any]]') -> str:
    # 関数の説明の1行目。場名が読めない行があれば場名も書き、R番号だけなら前からの文のまま
    """確かめ待ちの行が待っている物の文（場名が読めない行があれば場名も書く。R番号だけなら前からの文のまま）。
    # 説明の2行目。AI の確かめ待ちの行（R番号も場名も決まっている行）があれば「AIで機械の読みを確かめる」を足す（2026-10-28）
    AI の確かめ待ちの行（R番号も場名も決まっている行）があれば「AIで機械の読みを確かめる」を足す（2026-10-28）"""
    # R番号か場名の確かめ待ちではない行（AI の確かめ待ちの行）を集める
    ai_ = [r for r in wait if not waiting(r)]
    # wait を、R番号か場名の確かめ待ちの行だけにする
    wait = [r for r in wait if waiting(r)]
    # R番号を待つときの文（前からの文）
    r_ = 'R番号を前後のページの並び・発走時刻・AIで決める'
    # R番号か場名の確かめ待ちの行が無く、AI の確かめ待ちの行だけなら
    if not wait and ai_:
        # 「AIで機械の読みを確かめる」だけを返す
        return AI_WAIT
    # 場名が読めない行が1つも無ければ
    if not any(VENUE_NG in reasons(r) for r in wait):
        # R番号の文を w_ に入れる
        w_ = r_
    # どの行も理由が「場名が読めない」だけなら
    elif all(reasons(r) == [VENUE_NG] for r in wait):
        # 場名を待つ文を w_ に入れる
        w_ = '場名を同じ送り元の後ろのページで決める'
    # そうでなければ
    else:
        # 場名と R番号の両方を待つ文を w_ に入れる
        w_ = '場名を同じ送り元の後ろのページで、' + r_
    # w_ を返す。AI の確かめ待ちの行もあれば「。ほかはAIで機械の読みを確かめる」を後ろに足す
    return w_ + ('。ほかは' + AI_WAIT if ai_ else '')


# 関数 counts の始まり。ok（確定の数）・ng（確定でない数）・wait（確かめ待ちの数）・what（待っている物の文。省くと R番号の文）を受け取り、ページの1行目の人数の文を返す
def counts(ok: int, ng: int, wait: int, what: str = 'R番号を前後のページの並び・発走時刻・AIで決める') -> str:
    # 関数の説明の1行。確かめ待ちは、最後のページまでは「人が確かめる」に数えない
    """ページの1行目の人数の文。確かめ待ち（R番号を後ろのページで決める）は、最後のページまでは人が確かめるに数えない"""
    # 確かめ待ちが無ければ
    if not wait:
        # 「確定5人・人が確かめる2人」を返す（前と同じ形）
        return f'確定{ok}人・人が確かめる{ng}人'
    # 確かめ待ちがあれば「確定0人・確かめ待ち7人（待っている物の文。PDFを読み終えたら決まる）・人が確かめる0人」の形を返す（人が確かめるは、確定でない数から確かめ待ちを引いた数）
    return f'確定{ok}人・確かめ待ち{wait}人（{what}。PDFを読み終えたら決まる）・人が確かめる{ng - wait}人'
```

【関数 settle（前のページの決まり方の変わり目の文）】（256〜297行目）

```python
# 関数 settle の始まり。rows（ここまでの結果の行の全部）・seen（記録に出したページの控え）・k（今読んだページの番号）・N（全部のページ数）を受け取り、変わり目の文の一覧を返す
def settle(rows: 'list[dict[str, Any]]', seen: 'dict[str, Any]', k: int, N: int) -> 'list[tuple[str, str, int, str, list[dict[str, Any]], list[dict[str, Any]]]]':
    # 関数の説明の1行目。seen は「ページ → 出したときのページ番号・確定の数・確かめ待ちで行を出さなかった車番」。そのページの、後ろのページの照合での変わり目の文を作る
    """前に記録に出したページ（seen：ページ → 出した時のページ番号・確定の数・確かめ待ちで行を出さなかった車番）の、後ろのページの照合での変わり目の文。
    # 説明の2行目。返す1つは（区分, 文, そのページの番号, ev, 人が確かめる行として続けて出す行, そのページの行）。seen の確定の数は書き換える
    返り値：(区分, 文, そのページの番号, ev, 人が確かめる行として続けて出す行, そのページの行) のリスト。seen の確定の数は書き換える。
    # 説明の3行目。確定が増えたときの文。場名が読めなかったページは、何を何に決めたかを書く（2026-10-20）
    ・確定が増えた：「…：R番号を「決め方」で決めた → n人確定」。場名が読めなかったページは「…：場名を高知、R番号を6Rに決めた（決め方）→ n人確定」（2026-10-20）
    # 説明の4行目。確定が減ったとき（前後のページの並びが合わない・AIと食い違って R を空けた）の文
    ・確定が減った（並びが合わない・AIと食い違ってRを空けた）：「…：前に確定とした n人を人へ戻した（理由）」
    # 説明の5行目。最後のページの後、まだ確かめ待ちの行の文と、その行
    ・最後のページの後：まだR番号の確かめ待ちの行は「R番号を前後のページの並び・発走時刻・AIでも決められなかった → n人を人へ。紙のレース番号（何R）を見る」と、その行。
      # 説明の6行目。R番号を1か2と読んで決まらなかった紙には、頭の「1」が薄い10R〜12Rならペンで濃くして入れ直す、を足す（2026-10-19）
      R番号を1か2と読んで決まらなかった紙には、頭の「1」が薄い10R〜12Rならペンで濃くして入れ直す、を足す（2026-10-19）。
      # 説明の7行目。確かめ待ちで行を出さなかったが、ほかの理由で人へ回った行は、その行だけ出す。ページを読んだ時に出した行は、もう出さない。行の終わりの """ で説明の文が閉じる
      確かめ待ちで行を出さなかったが、ほかの理由で人へ回った行は、その行だけ出す。ページを読んだ時に出した行は、もう出さない"""
    # 返す文の一覧。はじめは空
    out = []
    # 控えのページを1つずつ見る（name はページの名前、s_ は控えの辞書）
    for name, s_ in seen.items():
        # 名前が「_」で始まる物は、ページではなく控えの印なので
        if name.startswith('_'):
            # 飛ばす（行末のとおり、_note_bad など）
            continue  # 控えの印（_note_bad など）
        # ここまでの結果の行のうち、このページの、選手を読み取れた行を集める
        real = [r for r in rows if r.get('ページ') == name and r.get('車番')]
        # 行が無いか、今読んだページそのものなら（今のページは page_report が出したばかり）
        if not real or s_['k'] == k:
            # 飛ばす
            continue
        # 今の確定の数を数える
        ok = sum(1 for r in real if r['判定'].startswith('確定'))
        # 文の頭「19:29着の1ページ目・5R」を作る（ページ番号は、記録に出したときの番号）
        head = f"{where(real[0], s_['k'])}・{race(real[0])}"
        # このページで AI の確かめ待ちにして行を出さなかった車番の集まり（控えに無ければ空。2026-10-28）
        aiw = s_.get('aiw', set())  # AI の確かめ待ちで行を出さなかった車番（2026-10-28）
        # AI の確かめで確定になった行（裏付けに AI一致）のうち、ページの時点で確かめ待ちにした行（R番号の確かめ待ちから AI 待ちに変わった行も入る）
        # 今は確定で、裏付けに「AI一致」があり、ページの時点で確かめ待ちにした車番の行の数（AI の確かめで確定になった人数）
        nai = sum(1 for r in real if r['判定'].startswith('確定') and 'AI一致' in (r.get('裏付け') or '') and key(r)[1] in s_['waited'])
        # 確定が増えていて、増えた分が AI の確かめで確定になった人数を超えなければ（行末のとおり、R番号の決め方の欄は前から入っていることがあるので使わない。2026-10-28）
        if ok > s_['ok'] and nai and ok - nai <= s_['ok']:  # 増えたのは AI の確かめの分だけ（R番号の決め方の欄は前から入っていることがあるので使わない。2026-10-28）
            # 「正常」の文を足す：「…・2R：最後のページの後のAIの確かめで3人を確定 → 7人確定」。出来事の種類は page_settled、続けて出す行は無し
            out.append(('正常', f'{head}：最後のページの後のAIの確かめで{nai}人を確定 → {ok}人確定', s_['k'], 'page_settled', [], real))
        # そうでなく、確定が前に出したときより増えていれば
        elif ok > s_['ok']:
            # R番号の決め方（「前後のページと並びが合う」など）を集めて「・」でつなぐ。無ければ「後ろのページの照合」
            how = '・'.join(sorted({r['R番号の決め方'] for r in real if r.get('R番号の決め方')})) or '後ろのページの照合'
            # 同じ回に AI の確かめでも確定になった人がいれば「・AIの確かめでn人」、いなければ空（行末のとおり、かぎかっこの外に書く。2026-10-28）
            by_ai = f'・AIの確かめで{nai}人' if nai else ''  # 同じ回に AI の確かめでも確定になった人数（かぎかっこの外に書く。2026-10-28）
            # 場名が読めず確かめ待ちにしたページ（控えの place が空）で、今は場名が入っていれば。行末のとおり、何を何に決めたかを書く（2026-10-20）
            if s_.get('place') == '' and real[0].get('場'):  # 場名が読めず確かめ待ちにしたページ：何を何に決めたかを書く（2026-10-20）
                # 「正常」の文を足す：「…：場名を高知、R番号を6Rに決めた（前後のページと並びが合う）・AIの確かめで1人→ 7人確定」（AI の分が無ければ「・AIの…」は付かない）。出来事の種類は page_settled、続けて出す行は無し
                out.append(('正常', f"{head}：場名を{real[0]['場']}、R番号を{race(real[0])}に決めた（{how}）{by_ai}→ {ok}人確定", s_['k'], 'page_settled', [], real))
            # そうでなければ（R番号だけを待っていたページ）
            else:
                # 「正常」の文を足す：「…・5R：R番号を「前後のページと並びが合う」で決めた・AIの確かめで1人 → 7人確定」（AI の分が無ければ前と同じ文）。出来事の種類は page_settled、続けて出す行は無し
                out.append(('正常', f'{head}：R番号を「{how}」で決めた{by_ai} → {ok}人確定', s_['k'], 'page_settled', [], real))
        # そうでなく、確定が減っていれば
        elif ok < s_['ok']:
            # 戻した訳を探す：確定でない行の理由のうち「R番号」を含む物の1つ目。無ければ「後ろのページの照合」
            why = next((x for r in real if not r['判定'].startswith('確定') for x in reasons(r) if 'R番号' in x), '') or '後ろのページの照合'
            # 「注意」の文を足す：「…・5R：前に確定とした2人を人へ戻した（R番号の手がかりが食い違う(5,6)）」。出来事の種類は page_settled
            out.append(('注意', f'{head}：前に確定とした{s_["ok"] - ok}人を人へ戻した（{why}）', s_['k'], 'page_settled', [], real))
        # 控えの確定の数を今の数に書き換える（次に比べるときは、ここから）
        s_['ok'] = ok
        # 最後のページを読んだ後で、このページに確かめ待ちで行を出さなかった車番があれば
        if k == N and s_.get('waited'):
            # 確定でなく、確かめ待ちで行を出さなかった車番（key で文字にそろえて比べる）の行を集める（ページを読んだ時に「人が確かめる行」を出した行は入らない）
            left = [r for r in real if not r['判定'].startswith('確定') and key(r)[1] in s_['waited']]
            # R番号か場名がまだ決まらない行（ほかの理由も重なった行と、最後の AI・予定表と食い違って R番号を空けた行を含む。2026-10-28）
            # その中で、まだ理由が確かめ待ちだけの行か、R番号か場名の確かめ待ち・AI か予定表と食い違った理由（race_or_venue_wait）がまだ1つでも残る行
            still = [r for r in left if waiting(r) or any(race_or_venue_wait(x) for x in reasons(r))]
            # その中に、場名が読めない行が1つでもあれば（場名が読めないまま最後のページまで来た。行末のとおり 2026-10-20）
            if still and any(VENUE_NG in reasons(r) for r in still):  # 場名が読めないまま最後のページまで来た（2026-10-20）
                # 「注意」の文を足す：「…：場名を同じ送り元の後ろのページの照合でも決められなかった → 7人を人へ。紙の見出しの場名を見る」。続けて、その行を人が確かめる行として出す
                out.append(('注意', f'{head}：場名を同じ送り元の後ろのページの照合でも決められなかった → {len(still)}人を人へ。紙の見出しの場名を見る', s_['k'], 'page_check', still, real))
            # そうでなく、まだ確かめ待ちの行があれば（R番号が決まらなかった）
            elif still:
                # その中に、理由に「R番号の確認待ち(1か2)」がある行が1つでもあれば、「。（ペンの文）」を pen に入れる。無ければ空（行末のとおり、1か2で決まらない紙は、頭の「1」が薄い11R・12Rのことがある。any は「1つでも当てはまれば True」の関数）
                pen = f'。{PEN_ONE}' if any(ONE_OR_TWO in reasons(r) for r in still) else ''  # 1か2で決まらない紙は、頭の「1」が薄い11R・12Rのことがある（2026-10-19）
                # 手がかりが割れたまま決まらなかった紙なら、何と何に割れたかの文を sp に入れる。割れていなければ空（2026-10-22）
                sp = split_what(still)  # 割れたまま決まらなかった紙は、何と何に割れたかを書く（2026-10-22）
                # 「注意」の文を足す。1行に収まらないので、かっこの中を次の行に分けて書く（ruff format の形。中身は分ける前と同じ）
                out.append(
                    # 足す中身：「…：R番号を前後のページの並び・発走時刻・AIでも決められなかった → 3人を人へ。紙のレース番号（何R）を見る」と、続けて sp（割れの文）と pen。続けて、その行を人が確かめる行として出す
                    ('注意', f'{head}：R番号を前後のページの並び・発走時刻・AIでも決められなかった → {len(still)}人を人へ。紙のレース番号（何R）を見る{sp}{pen}', s_['k'], 'page_check', still, real)
                # かっこを閉じる
                )
            # AI の確かめ待ちだった行で、AI でも確定にならなかった行を集める（行末のとおり 2026-10-28）
            ai_left = [r for r in left if r not in still and key(r)[1] in aiw]  # AI の確かめ待ちだった行で、AI でも確定にならなかった行（2026-10-28）
            # あれば
            if ai_left:
                # 「注意」の文を足す：「…：AIの確かめで確定にならなかった（AIの答えが合わない・上限などで送れなかった）→ 2人を人へ」。続けて、その行を人が確かめる行として出す
                out.append(('注意', f'{head}：AIの確かめで確定にならなかった（AIの答えが合わない・上限などで送れなかった）→ {len(ai_left)}人を人へ', s_['k'], 'page_check', ai_left, real))
            # 確かめ待ちではなくなったが（R番号は決まった）、確定でない行（ほかの理由で人へ回った行。AI の確かめ待ちだった行は上で出したので外す）
            other = [r for r in left if r not in still and key(r)[1] not in aiw]
            # あれば
            if other:
                # 「注意」の文を足す：「…：R番号は決まったが、ほかの理由で2人を人へ」（場名も待っていたページは「場名・R番号は決まったが」）。続けて、その行を人が確かめる行として出す
                out.append(('注意', f"{head}：{'場名・R番号' if s_.get('place') == '' else 'R番号'}は決まったが、ほかの理由で{len(other)}人を人へ", s_['k'], 'page_check', other, real))
    # 文の一覧を返す
    return out
```

====

## (8) karimen/watch/base/__init__.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

「このフォルダは見張りの流れを支える土台」という説明の1行だけが書いてあります。土台には、設定（config.py）・記録（log.py）・台帳（ledger.py）・名簿の毎日の作り直し（roster_daily.py）の4つが入っています。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

・定数・クラス・関数は無い。説明の文（docstring）だけ
・副作用は無い
・土台のファイルが動くときに読み込むのは、Python と loguru の部品、土台の中の log.py、共通の common/logsetup.py と common/catch.py（2026-10-19 から）だけ。型の注釈のためだけに common・data・judge の型を読む行はあるが、動かすときは読み込まない。流れの部品（loop・startup・intake・process_pdf）はどれも読み込まない（各ファイルの import の行で確かめた）

### コードの全部の行（上から順に）

このファイルの 1行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの全部（説明の1行だけ）】（1行目）

```python
# フォルダの説明の文だけの1行。見張りの流れを支える土台で、設定（config）・記録（log）・台帳（ledger）・名簿の毎日の作り直し（roster_daily）の4つが入る
"""見張りの流れを支える土台（2026-10-09 watch/ から分けた）：見張りの設定（config）・記録（log）・台帳（ledger）・名簿の毎日の作り直し（roster_daily）"""
```

====

## (9) karimen/watch/base/config.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

見張りの「設定のまとめ役」です。設定.json に書いたフォルダの場所・間隔・名簿の場所と毎日の更新時刻・待ちと回数・注意の目安・見張りが自分で起動し直すメモリの目安（2026-11-04）を、起動のときに1回だけ読み取って1つの箱（WatchConfig）にまとめ、見張りの部品へ渡します。作った後は書き換えられません。

あわせて、起動のときに、結果などを書き込むフォルダが本当にあって書けるかを、小さなファイルを書いて消して確かめます。無い・書けないときは、どのフォルダか・理由・直し方を出して、見張りを始めずに止めます。未分類フォルダだけは、無くても作りません（場所の打ち間違いを黙って作ると、PDFが来ないまま見張り続けるため）。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数
・NEEDED_DIRS：設定.json に必ず書くフォルダの4項目（未分類フォルダ・読取結果フォルダ・受付控えフォルダ・台帳フォルダ）
・OPTIONAL：書かなくてよい9項目（設定.json の項目名 → 欄の名前。2026-11-04「見張りの起動し直し_MB」を足した）

【クラス WatchConfig】寿命：起動から終わりまで（入口 watcher.py が from_settings で1回だけ作る。frozen=True なので書き換えられない）

| 欄 | 設定.json の項目 | 書かないとき | 意味 |
|:--|:--|:--|:--|
| here | なし（入口が渡す） | 必ず渡す | プログラムの置き場（karimen） |
| conf_path | なし（入口が渡す） | 必ず渡す | 設定.json の場所 |
| in_dir | 未分類フォルダ | 止める | 見張る所 |
| out_dir | 読取結果フォルダ | 止める | 結果の CSV を置く所 |
| recv_dir | 受付控えフォルダ | 止める | 読む前のPDFの写し |
| book_dir | 台帳フォルダ | 止める | 台帳・記録・AI使用量・生存.txt |
| done_dir | 読込済フォルダ | 空（移さない） | 読み終わった元のPDFの移し先 |
| cache_dir | 作業フォルダ | here の中の cache | ページの読みと画像 |
| ledger_file | なし | 台帳フォルダの 台帳.csv | 台帳の場所 |
| interval | 見張りの間隔_秒 | 5 | 見張りの間隔の秒 |
| roster_file | Settings の名簿の場所 | Settings が確かめる | 名簿.csv |
| roster_time | 名簿_毎日の更新時刻 | 05:00 | 名簿を作り直す時刻 |
| write_wait_sec | 見張りの書き込み待ち_秒 | 3.0 | 書き込み途中かを見るまで待つ秒 |
| eof_tries | 見張りの終わりの印の待ち_回数 | 3 | 終わりの印が無いとき、何回目で人に回すか |
| fail_tries | 見張りの読み直し_回数 | 3 | 何回失敗したら人に回すか |
| after_read_sec | 見張りの読んだ直後の間隔_秒 | 1.0 | 読んだ直後に次を見るまでの秒 |
| roster_retry_sec | 名簿が読めないときの作り直しの間隔_秒 | 60.0 | 名簿が読めないときの作り直しの間隔 |
| roster_old_days | 名簿が古いと知らせる日数 | 3.0 | 何日より古い名簿に「注意」を出すか |
| mem_warn_mb | 見張りのメモリの注意_MB | 3600.0 | 使用メモリの「注意」の目安 |
| slow_pdf_sec | 1本の時間の注意_秒 | 300.0 | 1本の秒の「注意」の目安 |
| recycle_mb | 見張りの起動し直し_MB | 2048.0 | 手が空いた回に使用メモリがこれを超えていたら、見張りが自分で終わり、起動.bat が起動し直す。0 なら起動し直さない（2026-11-04） |

関数
・from_settings(s, here, conf_path)（クラスメソッド）：Settings から WatchConfig を作って返す。4項目が無ければ SystemExit（文つき）。副作用なし
・make_dirs()：未分類・読取結果・受付控え・台帳・作業の5つ（と、設定したときだけ読込済）について、無ければ作り（未分類は作らない）、試しのファイルを書いて消す。未分類にも書けるかを見るのは、読み終わったPDFを移すのに要るため。未分類フォルダが無い・どれかに書けないときは SystemExit（文つき。入口の stop_reasons が画面に出して終了コード1）。書けないの見分けは、2026-10-19 から try / except でなく common/catch.py の catch で OSError だけを受け止めて行う（ほかの種類の失敗は受け止めず外へ上がる）。止める例外には from e で元の失敗の道筋をつなぐ。止める理由の文を作る所は with chained(e): で包む（2026-10-19。文を作る中で別の例外が起きても、その道筋に元の失敗 e の道筋をつなぐ）

### コードの全部の行（上から順に）

このファイルの 107行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み）】（1〜12行目）

```python
# ファイルの説明の文（docstring：「"""」で囲んだ説明の文字。動きには関わらない）の1行目。このファイルは見張りの設定（フォルダの場所・間隔・名簿の場所と毎日の更新時刻）を1か所に置く
"""見張りの設定（フォルダの場所・見張りの間隔・名簿の場所と毎日の更新時刻）を1か所に置く（2026-10-10。前は watch/base/env.py のモジュールの変数）。
# 説明の2行目。入口の watcher.py が設定.json から1回だけ作って見張りの部品へ渡し、作った後は書き換えない決まり。行末の「"""」で説明が閉じる
・入口（watcher.py）が設定.json（common/config.py の Settings）から1回だけ作り、見張りの部品へ渡す。作った後は書き換えない"""

# dataclasses（値を入れる箱のクラスを短く書ける、Python に初めから入っている部品）を読み込む（import：別のファイルの部品を、このファイルで使えるようにすること）
import dataclasses
# os（ファイルやフォルダの場所を扱う、初めから入っている部品）を読み込む
import os
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19。フォルダに書けるかの確かめで使う）
from common.catch import catch, chained
# 同じ土台の log.py から winpath（WSL の場所を Windows の書き方に直す関数）を読み込む。止まる理由に出す場所を、エクスプローラーで探せる形にするため
from watch.base.log import winpath
# TYPE_CHECKING を読み込む。型を調べる道具（pyright）が読むときだけ True、実際に動かすときは False になる印
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の2行を読み込む（動かすときは読み込まないので、時間も読み込みの順番の問題も生じない）
if TYPE_CHECKING:
    # Any（どんな型でもよい、という型の印）を読み込む（型の注釈だけに使う）
    from typing import Any
    # 設定.json を読んで確かめる Settings クラスを読み込む（型の注釈だけに使う）
    from common.config import Settings
```

【定数（必ず要るフォルダ・書かなくてよい項目）】（15〜26行目）

```python
# 設定.json に必ず書くフォルダの4項目の名前。（ ）で並べた物はタプル（あとから変えられない並び）
NEEDED_DIRS = ('未分類フォルダ', '読取結果フォルダ', '受付控えフォルダ', '台帳フォルダ')
# 書かなくてよい項目の対応表の始まり。{ } は辞書（キー → 値の組の集まり）。キーは設定.json の項目名、値は WatchConfig の欄の名前
OPTIONAL = {
    # 「見張りの書き込み待ち_秒」は欄 write_wait_sec に入る
    '見張りの書き込み待ち_秒': 'write_wait_sec',
    # 「見張りの終わりの印の待ち_回数」は欄 eof_tries に入る
    '見張りの終わりの印の待ち_回数': 'eof_tries',
    # 「見張りの読み直し_回数」は欄 fail_tries に入る
    '見張りの読み直し_回数': 'fail_tries',
    # 「見張りの読んだ直後の間隔_秒」は欄 after_read_sec に入る
    '見張りの読んだ直後の間隔_秒': 'after_read_sec',
    # 「名簿が読めないときの作り直しの間隔_秒」は欄 roster_retry_sec に入る
    '名簿が読めないときの作り直しの間隔_秒': 'roster_retry_sec',
    # 「名簿が古いと知らせる日数」は欄 roster_old_days に入る
    '名簿が古いと知らせる日数': 'roster_old_days',
    # 「見張りのメモリの注意_MB」は欄 mem_warn_mb に入る
    '見張りのメモリの注意_MB': 'mem_warn_mb',
    # 「1本の時間の注意_秒」は欄 slow_pdf_sec に入る
    '1本の時間の注意_秒': 'slow_pdf_sec',
    # 「見張りの起動し直し_MB」は欄 recycle_mb に入る（2026-11-04 足した。手が空いた回にメモリがこれを超えたら、見張りが自分で終わって起動し直すため）
    '見張りの起動し直し_MB': 'recycle_mb',
# 対応表の閉じかっこ（全部で9項目）
}
```

【クラス WatchConfig（欄）】（29〜58行目）

```python
# 下のクラスを dataclass にする印（「@」で始まる行はデコレーター：関数やクラスに機能を足す書き方）。欄を並べるだけで、物を作る関数などが自動で用意される。frozen=True は、作った後に欄を書き換えると例外になる設定
@dataclasses.dataclass(frozen=True)
# 見張りの設定のクラス WatchConfig の始まり（クラス：値と関数をひとまとめにした型）
class WatchConfig:
    # クラスの説明の1行。寿命は起動から終わりまで
    """見張りの設定。寿命：起動から終わりまで"""

    # 欄 here（文字）：プログラムの置き場（karimen のフォルダ）。行末の「#」から後ろはコードの中のメモ
    here: str  # プログラムの置き場（karimen）
    # 欄 conf_path：設定.json の場所。起動の bat が渡したままで、名簿づくりにもそのまま渡す
    conf_path: str  # 設定.json の場所（起動の bat が渡したまま。名簿づくりにもそのまま渡す）
    # 欄 in_dir：未分類フォルダ（見張る所）
    in_dir: str  # 未分類フォルダ（見張る所）
    # 欄 out_dir：読取結果フォルダ（結果の CSV を置く所）
    out_dir: str  # 読取結果フォルダ
    # 欄 recv_dir：受付控えフォルダ（読む前のPDFの写しを置く所）
    recv_dir: str  # 受付控えフォルダ（読む前の PDF の写し）
    # 欄 book_dir：台帳フォルダ（台帳・記録・AI使用量・生存.txt を置く所）
    book_dir: str  # 台帳フォルダ（台帳・記録・AI使用量・生存.txt）
    # 欄 done_dir：読込済フォルダ（読み終わった元のPDFの移し先）。空の文字なら移さない
    done_dir: str  # 読込済フォルダ（読み終わった元の PDF の移し先。空なら移さない）
    # 欄 cache_dir：作業フォルダ（ページの読みと画像を置く所）
    cache_dir: str  # 作業フォルダ（ページの読みと画像）
    # 欄 ledger_file：台帳.csv の場所
    ledger_file: str  # 台帳.csv
    # 欄 interval：見張りの間隔の秒（float：小数も入る数）
    interval: float  # 見張りの間隔の秒
    # 欄 roster_file：名簿.csv の場所
    roster_file: str  # 名簿.csv
    # 欄 roster_time：名簿を毎日作り直す時刻（「05:00」のような 時:分 の文字）
    roster_time: str  # 名簿の毎日の更新時刻（HH:MM）
    # 運用で変えうる待ちと回数（設定.json に書けば変えられる。書かなければ下の既定の値。2026-10-10 コードの直書きから出した。値は前と同じ）
    # 欄 write_wait_sec：PDFが書き込みの途中かを見るため、大きさを見直すまで待つ秒。既定は 3.0 秒（設定.json の「見張りの書き込み待ち_秒」で変えられる）
    write_wait_sec: float = 3.0
    # 欄 eof_tries：PDFの終わりの印が無いとき、何回目で壊れているとして人に回すか。既定は3回（int：整数）
    eof_tries: int = 3
    # 欄 fail_tries：読み取りに何回失敗したら人に回すか。既定は3回
    fail_tries: int = 3
    # 欄 after_read_sec：何か読んだ直後に、次を見るまで待つ秒。既定は1秒
    after_read_sec: float = 1.0
    # 欄 roster_retry_sec：名簿が読めないとき、作り直す間隔の秒。既定は60秒
    roster_retry_sec: float = 60.0
    # 欄 roster_old_days：名簿が何日より古いと「注意」を出すか。既定は3日
    roster_old_days: float = 3.0
    # しきい値の「注意」（2026-10-10 足した。既定は決めた値）
    # 欄 mem_warn_mb：見張りの使用メモリがこれ（MB）を超えたら「注意」。既定は 3600MB（上限 4,500MB の8割）
    mem_warn_mb: float = 3600.0
    # 欄 slow_pdf_sec：PDF1本の読み取りの秒がこれを超えたら「注意」。既定は300秒
    slow_pdf_sec: float = 300.0
    # 2026-11-04 手が空いた回に使用メモリがこの MB を超えていたら、見張りが自分で終わり、起動.bat が起動し直す（0 なら起動し直さない）。
    # 紙を読むたびにメモリが積み上がり減らないため（11/4 の記録で 1.3GB→3.2GB、50分読まなくても 3.1GB のまま）。
    # 2048 にする訳：これまでで最悪の紙（四日市 13 ページ）でも1本で約1.6GB 増えるので、2.0GB から読んでも上限 4,500MB まで余裕が残る
    # 欄 recycle_mb：手が空いた回に、見張りの使用メモリがこれ（MB）を超えていたら、見張りが自分で終わって起動し直す。既定は 2048MB。0 にすると起動し直さない（設定.json の「見張りの起動し直し_MB」で変えられる）
    recycle_mb: float = 2048.0
```

【クラス WatchConfig の関数 from_settings（設定.json から作る）】（60〜85行目）

```python
    # 下の関数をクラスメソッドにする印（物を作る前に、クラスそのものから呼べる関数。1つ目の引数 cls はクラス自身）
    @classmethod
    # 関数 from_settings の始まり。s（設定.json を読んだ Settings）・here（プログラムの置き場）・conf_path（設定.json の場所）を受け取り、WatchConfig を1つ作って返す
    def from_settings(cls, s: 'Settings', here: str, conf_path: str) -> 'WatchConfig':
        # 関数の説明の1行目。必ず要るフォルダの4項目が無いときは、足りない項目と直し方を出して止める（前は KeyError で直し方が出なかった）
        """設定.json の中身から作る。必ず要るフォルダの4項目が無いときは、足りない項目と直し方を出して止める（2026-10-10。前は KeyError で直し方が出なかった）。
        # 説明の2行目。書かなくてよい項目は、書いてあれば使い、無ければ欄の既定の値を使う（既定の値をここに2回書かない）
        書かなくてよい待ちと回数の項目（OPTIONAL）は、書いてあれば使い、無ければ上の欄の既定の値（既定の値はここに2回書かない。2026-10-10 前は欄と読む所の2か所に同じ値を書いていた）"""
        # 設定.json の中身そのまま（辞書）を c に入れる
        c = s.raw
        # 4項目のうち、書いていない・空の物の名前を集めた一覧を作る（[ … for … if … ] は、条件に合う物だけを並べた一覧を1行で作る書き方。内包表記という）
        miss = [k for k in NEEDED_DIRS if not c.get(k)]
        # 足りない項目が1つでもあれば
        if miss:
            # 足りない項目を「・」でつなぎ、直し方と一緒に出して見張りを止める（raise：例外を投げる。SystemExit は、受け止めなければ Python がそのままプログラムを終える例外。入口 watcher.py の stop_reasons がこの文を画面に出す）
            raise SystemExit(f'設定.json（{conf_path}）に項目が無い: {"・".join(miss)}。対処: 設定.json に足す（項目の説明は README の「設定.json の全項目」）')
        # このクラスの欄を「欄の名前 → 欄の情報（既定の値など）」の辞書にする（{ … for … } は辞書を1行で作る内包表記）
        fields = {f.name: f for f in dataclasses.fields(cls)}
        # OPTIONAL の項目のうち設定.json に書いてある物だけを、欄の既定の値と同じ形（秒は小数・回数は整数）に直して「欄の名前 → 値」の辞書にする。type(既定の値)(書いた値) は、既定の値の型で書いた値を作り直す書き方
        opt: dict[str, Any] = {name: type(fields[name].default)(c[key]) for key, name in OPTIONAL.items() if key in c}
        # 台帳フォルダの場所を book に入れる（台帳.csv の場所を作るのにも使う）
        book = c['台帳フォルダ']
        # ここから WatchConfig を作って返す（cls(…) は、このクラスの物を1つ作る呼び出し）
        return cls(
            # プログラムの置き場は受け取ったまま
            here=here,
            # 設定.json の場所も受け取ったまま
            conf_path=conf_path,
            # 未分類フォルダは設定.json の値
            in_dir=c['未分類フォルダ'],
            # 読取結果フォルダは設定.json の値
            out_dir=c['読取結果フォルダ'],
            # 受付控えフォルダは設定.json の値
            recv_dir=c['受付控えフォルダ'],
            # 台帳フォルダは上で取り出した book
            book_dir=book,
            # 読込済フォルダ。書いていなければ空の文字（移さない）。get(キー, 既定) は、キーが無いとき既定を返す取り出し方
            done_dir=c.get('読込済フォルダ', ''),
            # 作業フォルダ。書いていなければ、プログラムの置き場の中の cache
            cache_dir=c.get('作業フォルダ', os.path.join(here, 'cache')),
            # 台帳.csv の場所は、台帳フォルダの中の 台帳.csv（os.path.join は場所をつなぐ関数）
            ledger_file=os.path.join(book, '台帳.csv'),
            # 見張りの間隔の秒。書いていなければ5秒。float(…) で小数の数に直す
            interval=float(c.get('見張りの間隔_秒', 5)),
            # 名簿.csv の場所は、Settings が確かめた値（設定.json の必須の項目）
            roster_file=s.roster_file,
            # 名簿の毎日の更新時刻。書いていなければ 05:00。str(…) で文字に直す
            roster_time=str(c.get('名簿_毎日の更新時刻', '05:00')),
            # 上で作った「書いてあった待ちと回数」をまとめて渡す（頭の星2つ（＊＊）は、辞書の中身を「名前=値」の引数に広げる書き方）。書いていない欄は既定の値のまま
            **opt,
        # WatchConfig を作る呼び出しの閉じかっこ
        )
```

【クラス WatchConfig の関数 make_dirs（フォルダの用意と、書けるかの確かめ）】（87〜107行目）

```python
    # 関数 make_dirs の始まり（self は、作った WatchConfig 自身）。返す値は無い（None）
    def make_dirs(self) -> None:
        # 関数の説明の1行。無ければ作り、小さなファイルを書いて消して、書けるかを確かめる
        """書き込むフォルダを用意し（無ければ作る）、小さなファイルを書いて消して、書けるかを確かめる（2026-10-10）。"""
        # 未分類フォルダが無ければ
        if not os.path.isdir(self.in_dir):
            # 場所を Windows の書き方にして、直し方と一緒に出して止める。未分類フォルダは作らない（打ち間違いの場所を黙って作ると、PDFが来ないまま見張り続けるため）
            raise SystemExit(f'未分類フォルダが無い: {winpath(self.in_dir)}。対処: 設定.json の「未分類フォルダ」の場所を確かめる（見張りはこのフォルダを作らない）')
        # 確かめるフォルダを（名前, 場所）の組で並べ、1つずつ name と d に入れて繰り返す。並びは 未分類・読取結果・受付控え・台帳・作業 の5つ
        for name, d in (('未分類フォルダ', self.in_dir), ('読取結果フォルダ', self.out_dir), ('受付控えフォルダ', self.recv_dir), ('台帳フォルダ', self.book_dir), ('作業フォルダ', self.cache_dir)) + (
            # 読込済フォルダを設定したときだけ6つ目として足す（書いていなければ空の組を足す＝何も足さない。A if 条件 else B は、条件が合えば A、合わなければ B）
            (('読込済フォルダ', self.done_dir),) if self.done_dir else ()
        # 並びの閉じかっこと、繰り返しの中身の始まりの「:」
        ):
            # 試しに書くファイルの場所。名前は「.書けるかの確かめ_処理の番号.tmp」（.pdf でないので見張りは拾わない。os.getpid() は、いま動いているプログラムの番号）
            probe = os.path.join(d, f'.書けるかの確かめ_{os.getpid()}.tmp')
            # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
            caught: list[BaseException] = []
            # ここから下の4行の、作れない・書けない・消せない（OSError：ファイルやフォルダの操作の失敗）失敗を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方。失敗した行より後ろは動かずに抜ける（行末のとおり、2026-10-19 に try/except をなくした）
            with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                # フォルダが無ければ作る（exist_ok=True は「もうあっても誤りにしない」）。未分類フォルダは上で「ある」と確かめ済みなので、作られることはない
                os.makedirs(d, exist_ok=True)
                # 試しのファイルを書く形（'w'）で開く（with：抜けるときに必ずファイルを閉じる書き方）
                with open(probe, 'w', encoding='utf-8') as f:
                    # 中身に「書けるかの確かめ（…すぐ消す）」の1文を書く
                    f.write('書けるかの確かめ（見張りの起動のとき。すぐ消す）')
                # 書けたらすぐ消す
                os.remove(probe)
            # 受け止めた失敗があれば（一覧が空でなければ）
            if caught:
                # 最初に受け止めた失敗を e に入れる
                e = caught[0]
                # 下の止める理由の文を作る中で別の例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ（chained。2026-10-19 足した。下の from e で e がつながったときは、もうつながっているので何も足さない）
                with chained(e):
                    # 見張りを止める。ここから止める理由の文
                    raise SystemExit(
                        # どのフォルダか（Windows の書き方）と、失敗の種類と中身（f'…{ }…' は、{ } の中の値を埋め込む文字の書き方）
                        f'{name}に書けない: {winpath(d)}（{type(e).__name__}: {e}）。'
                        # 対処：フォルダがあるか・読み取り専用でないか・ほかのソフトが開いていないかを確かめ、場所が違うなら設定.json の項目を直す
                        f'対処: フォルダがあるか・読み取り専用になっていないか・ほかのソフトが開いたままでないかを確かめる。場所が違うなら設定.json の「{name}」を直す'
                    # 閉じかっこ。from e で元の例外をつなげて残す
                    ) from e
```

====

## (10) karimen/watch/base/log.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

見張りの「記録係」です。見張りの部品は、何かあるたびにここの Recorder.log を呼び、同じ中身を3か所に書きます。

| 出し先 | 形 | だれが読むか |
|:--|:--|:--|
| 画面 | 人が読む記録と同じ1行 | 見張りの画面を見ている人 |
| 記録_日付.txt（台帳フォルダ） | 1行1件「日時 \| 区分 \| 工程 \| 対象 \| 内容」。BOM 付き・Windows の改行（メモ帳・Excel で化けない） | 現場の人・管理する人 |
| 記録_日付.jsonl（台帳フォルダ） | 1行1件の JSON。英字の名前、日本語は \uXXXX の形。出来事の種類（ev）と数値、失敗のときは詳しいエラー（trace） | プログラム・開発する人 |

区分は 正常・注意（人が確かめる・待つ・やり直す）・異常（失敗・止まった）の3つです。

上の3か所とは別に、2026-10-19 から「詳しい記録」（台帳フォルダの 詳しい記録_日付.log）も用意します。ここには Recorder.log の行は入らず、照合などの部品が画面に出す表示と、受け止めた失敗の理由・例外の道筋（どの部品のどの行で起きたか）が、細かい物（DEBUG）から入ります。障害を切り分けるときに開く物です。人が読む記録・プログラムが読む記録・画面の出方は前と同じです。

そのほかに、次のこともここで行います。
・Python の例外にならない落ち方をしたときの記録（落ちたときの記録_日付.txt）を開く。毎日、名簿の作り直しの時刻に今日の名前で開き直す
・古い記録（残す日数、既定7日より前の物）を消す。名前の日付で数え、今日の分と、いま開いている落ちたときの記録は消さない。消せなかった物は理由と対処を「注意」で出す。記録の名前の形なのに日付として読めない物は、消さずに残して「注意」で出す（2026-10-19）
・障害の切り分けに使う情報を調べる：プログラムの版・パソコンの空きメモリ・見張りが使っているメモリ・前回どう止まったか（2026-11-04 から、見張りがメモリのために自分で終わって起動し直したことも見分ける）。版やメモリが分からないときは、なぜ分からないかを画面と詳しい記録に出す（メモリは最初の1回だけ。2026-10-19）

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数

| 名前 | 中身 |
|:--|:--|
| SETTINGS | 記録の設定ファイル karimen/settings/logging.json の場所 |
| SINK_KEYS | 記録のファイルの設定に書く4項目（ファイル・文字コード・改行・切り替え）と、その型（どれも文字） |
| DETAIL_KEYS | 詳しい記録の設定に書く6項目（SINK_KEYS の4つ＋細かさ・形式）と、その型（どれも文字）。2026-10-19 |
| OLD_LOGS | 古くなったら消す記録の名前の形（記録_日付.txt・.jsonl、名簿づくり_日付.txt、落ちたときの記録_日付.txt、詳しい記録_日付.log） |
| RECYCLED | 前回の止まり方の文「メモリが多いので起動し直した」（2026-11-04）。prev_stop が、記録の最後の出来事が watch_recycle のときに返す。loop.py（起動のときの名簿の作り直しを飛ばすか）と startup.py（起動の記録の「前回はメモリが多いので起動し直した」の行）が、この文と比べる |
| LEVEL | 区分の日本語 → 英字（ok・warn・error） |
| STEP | 工程の日本語 → 英字（start・roster・receive・read・match・ai・result・move・done・watch・stop） |
| WHY | 版（'version'）・メモリ（'MemAvailable'・'VmRSS'）が分からなかった最後の理由を入れる辞書。version と _meminfo が書く（2026-10-19。今の karimen の中に、このファイルの外から WHY を読む所は無い） |
| _MEM_TOLD | メモリが分からないことを1回知らせた項目の名前の集まり。2回目からは知らせない（2026-10-19） |

関数（クラスの外）

| 関数 | すること | 副作用 |
|:--|:--|:--|
| _check(c, path) | 記録の設定ファイルの書き間違いを集め、あれば1行で止める（SystemExit）。詳しい記録の「細かさ」が loguru に無い名前のときも止める | なし |
| now() | 今の日時を YYYY-MM-DD HH:MM:SS で返す | なし |
| winpath(p) | /mnt/c/… を C:\… に直す | なし |
| _one(s) | 記録の欄に入れる文字にする（改行と「 \| 」を置き換える） | なし |
| version(here) | Git の版の番号（7桁）。分からなければ None | git を1回動かす（5秒で打ち切り）。分からなければ理由を WHY に入れ、「注意」の表示（warning）を画面と詳しい記録に出す |
| _meminfo(key, path) | /proc の特別なファイルから1項目を GB で読む | 読めない・項目が無ければ理由を WHY に入れ、項目ごとに最初の1回だけ「注意」の表示（warning）を画面と詳しい記録に出す |
| mem_avail_gb() | パソコンの空きメモリ（GB） | なし |
| mem_used_gb() | 見張りが使っているメモリ（GB） | なし |
| gb(v) | 「3.2GB」か「不明」の文字にする | なし |
| prev_stop(book) | 前回の止まり方と、最後に動いていた時刻を返す。止まり方は、記録の最後の出来事が watch_stop なら「手で止めた」、watch_crash なら「例外で止まった」、venue_bad なら「起動の確かめで止めた」、watch_recycle なら RECYCLED（「メモリが多いので起動し直した」。2026-11-04 足した）、それ以外は「記録なし」。読めなければ「記録が読めない（失敗の種類: 中身。ファイルの名前）」を返す | なし（読むだけ） |

【クラス Recorder】寿命：起動から終わりまで（loop.py の Watcher.run が setup で1つ作り、記録を書く部品へ渡す）

| 持つ物 | 中身 |
|:--|:--|
| book_dir | 台帳フォルダ（記録の置き場） |
| keep_days | 記録を残す日数（logging.json の「残す日数」） |
| where | 今どこ（file＝PDFの名前・page＝ページ・stage＝工程）。対象を省いた記録は file を対象にする |
| crash_file・crash_path | いま開いている「落ちたときの記録」のファイルと場所 |

| 関数 | すること | 副作用 |
|:--|:--|:--|
| setup(book_dir, path)（クラスメソッド） | logging.json を読んで確かめ、loguru の出し先を入れ替えて Recorder を返す | loguru の出し先をこのプロセス全体で入れ替える（詳しい記録_日付.log も出し先に入る）。標準の logging も loguru へ流す |
| log(msg, 区分, 工程, 対象, ページ, ev, trace, 足す値…) | 記録を1件、画面・txt・jsonl に書く | 記録のファイルに書き足す |
| sep() | 区切りの線を画面と txt に出す | 同上 |
| open_crash_file(today) | 落ちたときの記録を今日の名前で開き直す | ファイルを開き、faulthandler の行き先を替え、前のファイルを閉じる |
| cleanup(today) | 古い記録を消し、消した名前の一覧を返す | ファイルを消す。消した（ev=log_cleanup）・消せなかった（ev=log_cleanup_fail。理由・対処と、jsonl の trace に例外の道筋）・名前の日付が読めないので残した（ev=log_cleanup_odd）を記録に出す |

【loguru の出し先の振り分け】
各行に印 kind を付けて、出し先を分けている。txt＝画面と記録_日付.txt、jsonl＝記録_日付.jsonl、空＝部品の表示と受け止めた失敗（画面には「道具の画面」の細かさ（既定 INFO）と形で出し、2026-10-19 からは 詳しい記録_日付.log にも「詳しい記録」の細かさ（既定 DEBUG）から出す。記録_日付.txt・.jsonl には入れない）。印の既定の値は空。

【失敗の受け止め方（2026-10-19）】
・このファイルは try / except を使わず、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止め、ほかの種類は受け止めず外へ上がる）で受け止める。形は、空の一覧 caught を作り、with catch(種類, caught.append): の中で失敗しうる処理をし、その後 if caught: で中身を見る
・受け止めた後の記録を出す所は with chained(e): で包む。chained は、その中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ物（common/catch.py）

### コードの全部の行（上から順に）

このファイルの 326行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み・定数）】（1〜34行目）

```python
# ファイルの説明の1行目。見張りの記録（記録_日付.txt と 記録_日付.jsonl）を書くファイル
"""見張りの記録（記録_日付.txt と 記録_日付.jsonl）を書く（2026-10-08 構成の作り直しで見張りから分けた）。
# 説明の2行目。書き出しは loguru（記録を書き出す部品）。出し先・文字コード・改行・切り替えは settings/logging.json で決める
・書き出しは loguru（2026-10-08）。出し先・文字コード・改行・切り替えは settings/logging.json で決める
# 説明の3行目。記録の中身と形（1行1件「日時 | 区分 | 工程 | 対象 | 内容」、BOM 付き・Windows の改行、jsonl は英字と \uXXXX の形）は前と同じ
・記録の中身と形（1行1件「日時 | 区分 | 工程 | 対象 | 内容」、BOM付き・Windowsの改行、jsonl は英字と \\uXXXX）は前と同じ
# 説明の4行目。例外の詳しい表示（diagnose・backtrace）は使わない。Python 3.14 で表示が崩れる不具合を避け、変数の中身が記録に漏れないようにするため
・loguru の設定：例外の詳しい表示（diagnose・backtrace）は使わない（Python 3.14 で表示が崩れる不具合 loguru#1435 を避け、
  # 説明の5行目。出し先ごとの振り分けに使う印 kind は、既定の値を入れておく（無いとその行が捨てられる）
  変数の中身が記録に漏れないようにするため）。出し先ごとの振り分けに使う extra の kind は、既定の値を入れておく（無いとその行が捨てられる）"""

# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の1行を読み込む（行末のメモのとおり、動かすときは読み込まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # Any（どんな型でもよい）と TextIO（文字を書くファイル）の型の印を読み込む
    from typing import Any, TextIO

# os（ファイルやフォルダの場所を扱う部品）を読み込む
import os
# re（正規表現：文字の形の決まりで探す・調べる仕組み）の部品を読み込む
import re
# sys（画面への出口など、Python そのものを扱う部品）を読み込む
import sys
# json（JSON：{ "名前": 値 } の形の文字を読み書きする部品）を読み込む
import json
# glob（「*」などの形でファイルを探す部品）を読み込む
import glob
# datetime（日付と時刻を扱う部品）を読み込む
import datetime
# faulthandler（Python の例外にならない落ち方をしたとき、どこで落ちたかをファイルに書く部品）を読み込む
import faulthandler
# subprocess（別のプログラムを動かす部品）を読み込む
import subprocess
# contextlib（with で使う仕掛けを作る、初めから入っている部品）を読み込む。ここでは「何もしない仕掛け」nullcontext を使う（2026-10-19）
import contextlib
# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む（2026-10-19。消せなかった古い記録の道筋を記録に残すため）
import traceback
# loguru の logger（記録を出す道具）を読み込む
from loguru import logger
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19）
from common.catch import catch, chained
# 共通の部品から、標準の logging（Python に初めからある記録の仕組み）を loguru へ流す仕掛け2つを読み込む
from common.logsetup import InterceptHandler, route_std_logging

# 記録の設定ファイル settings/logging.json の場所。このファイルの場所から3つ上（karimen）の settings の中（os.path.dirname は1つ上のフォルダを返す関数。abspath は絶対の場所にする関数）
SETTINGS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'settings', 'logging.json')  # karimen/settings（watch/base から2つ上）


# 記録の出し先の設定に書く項目と、その値の型（4つとも文字）
SINK_KEYS = {'ファイル': str, '文字コード': str, '改行': str, '切り替え': str}
# 詳しい記録の設定に書く項目と、その値の型。SINK_KEYS の4つに、細かさ・形式（どちらも文字）を足した物（頭の星2つ（＊＊）は、辞書の中身を別の辞書の中に広げる書き方。行末のとおり 2026-10-19 に足した）
DETAIL_KEYS = {**SINK_KEYS, '細かさ': str, '形式': str}  # 2026-10-19 詳しい記録（ファイルの項目に、細かさと形式を足す）
# 古くなったら消す記録の名前（完全に一致する物だけ。2026-10-19 詳しい記録_日付.log を足した）
# 古くなったら消す記録の名前の形（正規表現）。記録_8桁の日付.txt か .jsonl、名簿づくり_日付.txt、落ちたときの記録_日付.txt、詳しい記録_日付.log の4つ。\d{8} は数字8つ、( ) は後で取り出す所。re.compile は形を先に用意しておく関数
OLD_LOGS = re.compile(r'(記録_(\d{8})\.(txt|jsonl)|名簿づくり_(\d{8})\.txt|落ちたときの記録_(\d{8})\.txt|詳しい記録_(\d{8})\.log)')
# 2026-11-04 前回の止まり方の文（見張りが手の空いた回にメモリのために自分で終わった）。prev_stop が返し、watch/loop.py・watch/startup.py が比べる
# 定数 RECYCLED。前回の止まり方「メモリが多いので起動し直した」の文。下の prev_stop が返し、loop.py（名簿の作り直しを飛ばすか）と startup.py（起動の記録の行）が、この同じ文と比べる（文を1か所に置くため）
RECYCLED = 'メモリが多いので起動し直した'
```

【関数 _check（記録の設定ファイルの書き間違いを確かめる）】（37〜67行目）

```python
# 関数 _check の始まり。c（設定ファイルの中身の辞書）と path（その場所）を受け取る。名前の頭の「_」はこのファイルの中だけで使う目印
def _check(c: dict[str, Any], path: str) -> None:
    # 関数の説明の1行。知らない項目・足りない項目・値の形の誤りを、起動のときに日本語の1行で止める
    """設定ファイルの書き間違いを、起動のときに日本語の1行で止める（知らない項目・足りない項目・値の形の誤り）"""
    # 設定ファイルの一番上に書いてよい項目の名前の集まり（{ } に名前だけ並べた物は集合：重なりの無い集まり）
    top = {'説明', '画面', '人が読む記録', 'プログラムが読む記録', '詳しい記録', '残す日数', '残す日数の説明', '道具の画面', 'ほかの道具が読む出力'}
    # 知らない項目と、足りない項目（説明・残す日数の説明は書かなくてよいので除く）の誤りの文を集めた一覧を作る（[ … for … if … ] は条件に合う物だけを並べた一覧を作る書き方）
    bad = [f'知らない項目「{k}」' for k in c if k not in top] + [f'項目「{k}」が無い' for k in top - {'説明', '残す日数の説明'} if k not in c]
    # 「残す日数」の値を取り出す（無ければ None）
    d_ = c.get('残す日数')
    # 整数でない、true/false（Python では True が整数の仲間なので、別に外す）、1より小さいときは
    if not isinstance(d_, int) or isinstance(d_, bool) or d_ < 1:
        # 誤りの一覧に「「残す日数」は1以上の整数」を足す（{d_!r} は値をそのままの書き方で埋め込む）
        bad.append(f'「残す日数」は1以上の整数（{d_!r}）')
    # （項目, 書く名前と型の表）の3組について繰り返す。人が読む記録・プログラムが読む記録は SINK_KEYS の4つ、詳しい記録は DETAIL_KEYS の6つ（2026-10-19 詳しい記録を足した）
    for key, keys in (('人が読む記録', SINK_KEYS), ('プログラムが読む記録', SINK_KEYS), ('詳しい記録', DETAIL_KEYS)):
        # その項目の中の「名前 → 値」を1つずつ見る（項目が無ければ空の辞書として扱う）
        for k, v in (c.get(key) or {}).items():
            # 詳しい記録の中の「説明」は、書いてよい説明の文なので
            if k == '説明' and key == '詳しい記録':
                # 確かめずに次の名前へ（continue：繰り返しの残りを飛ばして次へ進む）
                continue
            # その項目の表に無い名前なら
            if k not in keys:
                # 知らない項目の誤りを足す
                bad.append(f'{key} に知らない項目「{k}」')
            # 値が決まった型（文字）でない、または true/false なら
            elif not isinstance(v, keys[k]) or isinstance(v, bool):
                # 値の形の誤りを足す
                bad.append(f'{key} の「{k}」の値の形が違う（{v!r}）')
        # 表の名前のうち、書いていない物の誤りを足す（+= は一覧の後ろにつなげる書き方）
        bad += [f'{key} に項目「{k}」が無い' for k in keys if k not in (c.get(key) or {})]
    # 詳しい記録の「細かさ」の値を取り出す（項目が無ければ None）
    lv = (c.get('詳しい記録') or {}).get('細かさ')
    # 細かさが文字なら、loguru に同じ名前の細かさがあるかを確かめる。行末のとおり、無い名前なら出し先を作るときの例外にせず、起動のときに止める
    if isinstance(lv, str):  # 2026-10-19 細かさの名前が loguru に無ければ、起動のときに止める（出し先を作るときの例外にしない）
        # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
        caught: list[BaseException] = []
        # 下の1行の、値の誤り（ValueError）を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方
        with catch(ValueError, caught.append):
            # loguru に、その名前の細かさを聞く（無い名前なら ValueError になる）
            logger.level(lv)
        # 受け止めた失敗があれば（無い名前だったら）
        if caught:
            # 「細かさが loguru の細かさの名前でない（例 "DEBUG"）」の誤りを足す
            bad.append(f'詳しい記録 の「細かさ」が loguru の細かさの名前でない（{lv!r}。例 "DEBUG"）')
    # 「画面」の「出す」が true か false でなければ
    if not isinstance((c.get('画面') or {}).get('出す'), bool):
        # その誤りを足す
        bad.append('画面 の「出す」は true か false')
    # 道具の画面・ほかの道具が読む出力の2つについて繰り返す
    for sec in ('道具の画面', 'ほかの道具が読む出力'):
        # 「細かさ」「形式」の2つについて繰り返す
        for k in ('細かさ', '形式'):
            # 文字でなければ
            if not isinstance((c.get(sec) or {}).get(k), str):
                # 「文字で書く（例 "INFO"）」の誤りを足す
                bad.append(f'{sec} の「{k}」は文字（例 "INFO"）')
    # 誤りが1つでもあれば
    if bad:
        # 全部を「／」でつないだ1行で止める（SystemExit：受け止めなければプログラムを終える例外）
        raise SystemExit(f'記録の設定ファイルの書き間違い（{path}）: ' + '／'.join(bad))
```

【関数 now（今の日時）】（70〜72行目）

```python
# 関数 now の始まり。今の日時を文字で返す
def now() -> str:
    # 関数の説明の1行。形は YYYY-MM-DD HH:MM:SS。パソコンの時計（日本時間）
    """今の日時を記録の形（YYYY-MM-DD HH:MM:SS、パソコンの時計＝日本時間）で返す"""
    # 今の日時を「2026-10-10 05:00:00」の形の文字にして返す（strftime は日時を決まった形の文字にする関数）
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
```

【記録の形の決まり（設計のメモ）と、区分・工程の英字の対応表】（75〜82行目）

```python
# 記録（2026-10-06：プログラムが読めて、文字化けせず、素人が見てもすぐ分かり、障害を切り分けられること）
# ・人が読む記録 記録_日付.txt：1行1件「日時 | 区分 | 工程 | 対象 | 内容」。区分は 正常／注意（人が確かめる・待つ・やり直す）／異常（失敗・止まった）。
#   異常のときは、内容に「何が起きたか・どうなったか（読み取りは続くか）・対処」を書く。
#   文字化け対策：UTF-8のBOM付き（Windowsのメモ帳・PowerShell・Excelでも読める）、改行はWindowsの形（CRLF）
# ・プログラムが読む記録 記録_日付.jsonl：同じ内容を1行1件のJSONで。名前は英字、日本語は \\uXXXX の形（どの道具で開いても化けない）。
#   time / level(ok・warn・error) / step / file / page / msg / ev（出来事の種類）と数値。失敗のときは詳しいエラー（trace）も入れる
# 記録の区分の日本語 → プログラムが読む記録の英字（正常＝ok・注意＝warn・異常＝error）の対応表
LEVEL = {'正常': 'ok', '注意': 'warn', '異常': 'error'}
# 工程の日本語 → 英字の対応表（起動＝start・名簿＝roster・受付＝receive など11個）
STEP = {'起動': 'start', '名簿': 'roster', '受付': 'receive', '読取': 'read', '照合': 'match', 'AI': 'ai', '結果': 'result', '移動': 'move', '完了': 'done', '見張り': 'watch', '終了': 'stop'}
```

【関数 winpath（WSL の場所を Windows の書き方に直す）】（85〜90行目）

```python
# 関数 winpath の始まり。場所 p を受け取り、直した文字を返す
def winpath(p: str) -> str:
    # 関数の説明の1行。/mnt/c/... を C:\... に直す（素人がエクスプローラーで探せるように）
    """WSLの場所（/mnt/c/...）を、Windowsの場所（C:\\...）に直す（素人がエクスプローラーで探せるように）"""
    # 文字に直しておく（文字でない物が来ても動くように）
    p = str(p)
    # 「/mnt/」で始まり、長さが7文字以上で、ドライブの1文字（p[5]）のすぐ後ろ（p[6:7]：7文字目だけを取る書き方）が「/」なら。空の文字も並べてあるが、長さが7文字以上なので実際には「/」のときだけ合う
    if p.startswith('/mnt/') and len(p) > 6 and p[6:7] in ('/', ''):
        # ドライブの1文字を大文字にして「:\」を付け、残りの「/」を「\」に置き換えて返す
        return p[5].upper() + ':\\' + p[7:].replace('/', '\\')
    # そうでなければ、そのまま返す
    return p
```

【関数 _one（記録の1行の欄に入れる文字にする）】（93〜95行目）

```python
# 関数 _one の始まり。何かを受け取り、記録の欄に入れる文字を返す
def _one(s: object) -> str:
    # 関数の説明の1行。改行を「 ／ 」に、欄の区切りと同じ「 | 」を「 / 」に置き換え、1行1件の形を崩さない
    """記録の1行の欄に入れる文字にする（改行を「 ／ 」に、欄の区切りと同じ「 | 」を「 / 」に置き換え、1行1件の形を崩さない）"""
    # 文字に直し、\r（改行の一部）を空白に、\n（改行）を「 ／ 」に、「 | 」を「 / 」に置き換え、前後の空白を取って返す
    return str(s).replace('\r', ' ').replace('\n', ' ／ ').replace(' | ', ' / ').strip()
```

【クラス Recorder（記録を書く）と、その関数 __init__】（98〜111行目）

```python
# 記録を書くクラス Recorder の始まり
class Recorder:
    # クラスの説明の1行目。寿命は起動から終わりまで。見張りが1つ作り、記録を書く部品へ渡す
    """見張りの記録を書く。寿命：起動から終わりまで（見張りが1つ作り、記録を書く部品へ渡す）
    # 説明：book_dir は台帳フォルダ（記録の置き場）、keep_days は記録を残す日数
    ・book_dir：台帳フォルダ（記録の置き場）。keep_days：記録を残す日数（settings/logging.json の「残す日数」）
    # 説明：where は今どのPDFの何ページ目の、どの工程か。失敗したとき、どこで止まったかを記録に出すため
    ・where：今どのPDFの何ページ目の、どの工程か（file・page・stage）。失敗したとき、どこで止まったかを記録に出すため。
      # 説明の続き：対象を書かない行は、where の file（今読んでいるPDFの名前）を対象にする
      対象を書かない行は、ここの file（今読んでいるPDFの名前）を対象にする
    # 説明の最後の行。書き出し先（loguru）の用意は setup で1回だけ行う
    書き出し先（loguru）の用意は setup で1回だけ行う"""

    # 物を作るときに1回だけ動く関数 __init__ の始まり。book_dir（記録の置き場）と keep_days（残す日数。省くと7日）を受け取る
    def __init__(self, book_dir: str, keep_days: int = 7) -> None:
        # 関数の説明の1行。記録の置き場と残す日数を覚える（出し先の用意は setup が行う）
        """記録の置き場と残す日数を覚える（出し先の用意は setup が行う）"""
        # 記録の置き場を覚える
        self.book_dir = book_dir
        # 残す日数を覚える
        self.keep_days = keep_days
        # 「今どこ」の入れ物。PDFの名前・ページ・工程の3つ。はじめは全部空（dict(名前=値) は辞書を作る書き方）
        self.where = dict(file='', page='', stage='')
        # いま開いている「落ちたときの記録」のファイル。はじめは無し（None）
        self.crash_file: TextIO | None = None
        # その場所。はじめは空の文字
        self.crash_path = ''
```

【クラス Recorder の関数 setup（記録の出し先を用意する）】（113〜156行目）

```python
    # 下の関数をクラスメソッドにする印（物を作る前に、クラスそのものから呼べる関数）
    @classmethod
    # 関数 setup の始まり。book_dir（台帳フォルダ）と path（記録の設定ファイル。省くと settings/logging.json）を受け取り、Recorder を1つ作って返す
    def setup(cls, book_dir: str, path: str = SETTINGS) -> 'Recorder':
        # 関数の説明の1行目。見張りの起動の最初に1回呼ぶ
        """記録の出し先を、settings/logging.json のとおりに用意する（見張りの起動の最初に1回呼ぶ）。
        # 説明の2行目。画面には人が読む記録と同じ行を出す。人が読む記録・プログラムが読む記録は、台帳フォルダの日付ごとのファイル
        画面：人が読む記録と同じ行を出す。人が読む記録・プログラムが読む記録：台帳フォルダ（book_dir）の日付ごとのファイル"""
        # 記録の設定ファイルを開いて JSON として読み、辞書を c に入れる
        c = json.load(open(path, encoding='utf-8'))
        # 書き間違いが無いかを確かめる（あれば止まる）
        _check(c, path)
        # どの出し先にも共通の設定。文は中身だけ（{message}）、例外の詳しい表示は使わない
        common = dict(format='{message}', backtrace=False, diagnose=False)
        # 出し先の設定を入れる空の一覧
        hs = []
        # 設定で画面に出すことにしていれば
        if c['画面']['出す']:
            # 画面（標準出力：ふつうの文字の出口）を出し先に足す。色は付けない。印 kind が 'txt' の行だけ出す（filter に渡す lambda は、1行ごとに出すかを決める名前の無い短い関数）。頭の星2つ（＊＊）は辞書の中身を引数に広げる書き方
            hs.append(dict(sink=sys.stdout, colorize=False, filter=lambda r: r['extra']['kind'] == 'txt', **common))
        # （印, 設定の項目）の2組、txt＝人が読む記録・jsonl＝プログラムが読む記録について繰り返す
        for kind, key in (('txt', '人が読む記録'), ('jsonl', 'プログラムが読む記録')):
            # その項目の設定（ファイル・文字コード・改行・切り替え）を取り出す
            s_ = c[key]
            # 出し先の設定を1つ足す。ここから中身
            hs.append(
                # 出し先の設定を辞書で作る
                dict(
                    # ファイルの場所＝台帳フォルダの中の、設定のファイル名（{time:YYYYMMDD} は loguru が書いた日の日付に置き換える）
                    sink=os.path.join(book_dir, s_['ファイル']),
                    # 印 kind がこの出し先の印と同じ行だけ出す（k=kind は、繰り返しのそのときの印を関数に固定しておく書き方）
                    filter=(lambda r, k=kind: r['extra']['kind'] == k),
                    # 文字コード（人が読む記録は BOM 付きの utf-8-sig、プログラムが読む記録は ascii）
                    encoding=s_['文字コード'],
                    # 改行（人が読む記録は Windows の形 \r\n）
                    newline=s_['改行'],
                    # 切り替え（00:00＝毎日0時に新しい日付のファイルにする）
                    rotation=s_['切り替え'],
                    # ファイルは最初の1行を書くときに開く（delay=True）
                    delay=True,
                    # 共通の設定も足す
                    **common,
                # 辞書の閉じかっこ
                )
            # append の閉じかっこ。行末のメモのとおり、古い記録は loguru に消させず、下の cleanup が消す
            )  # 古い記録は loguru に消させない（0時の後の最初の1行でしか動かない・Windowsで消す途中に落ちる不具合がある）。下の cleanup が消す
        # 「道具の画面」の設定を取り出す
        tool = c['道具の画面']
        # 部品の表示（印 kind が空の行。照合などが logger で出した物・標準の logging の RapidOCR など）を、画面に「道具の画面」の細かさと形式で出す出し先を足す。この出し先は画面だけで、記録_日付.txt・.jsonl には入れない（ファイルへは、下の詳しい記録の出し先が書く）
        hs.append(dict(sink=sys.stdout, level=tool['細かさ'], format=tool['形式'], colorize=False, filter=lambda r: r['extra']['kind'] == '', backtrace=False, diagnose=False))
        # 2026-10-19 詳しい記録：部品の表示と受け止めた失敗（kind が空の行）を、DEBUG から例外の道筋つきで台帳フォルダに書く（変数の中身は出さない）
        # 「詳しい記録」の設定（ファイル・文字コード・改行・切り替え・細かさ・形式）を取り出す
        dt = c['詳しい記録']
        # 詳しい記録の出し先を1つ足す。ここから中身
        hs.append(
            # 出し先の設定を辞書で作る
            dict(
                # ファイルの場所＝台帳フォルダの中の、設定のファイル名（既定は 詳しい記録_{time:YYYYMMDD}.log。{time:YYYYMMDD} は書いた日の日付に置き換わる）
                sink=os.path.join(book_dir, dt['ファイル']),
                # この細かさ以上の行だけ書く（既定は DEBUG：画面に出ない細かい行も書く）
                level=dt['細かさ'],
                # 1行の形（既定は「時刻 | 細かさ | 部品の名前:関数:行 | 文」）
                format=dt['形式'],
                # 印 kind が空の行（部品の表示と受け止めた失敗）だけ書く。Recorder.log の行（txt・jsonl）は入らない
                filter=lambda r: r['extra']['kind'] == '',
                # 文字コード（既定は BOM 付きの utf-8-sig）
                encoding=dt['文字コード'],
                # 改行（既定は Windows の形 \r\n）
                newline=dt['改行'],
                # 切り替え（既定は 00:00＝毎日0時に新しい日付のファイルにする）
                rotation=dt['切り替え'],
                # ファイルは最初の1行を書くときに開く
                delay=True,
                # 例外の詳しい表示（呼び出しの外側までたどる表示）は使わない
                backtrace=False,
                # 例外のときの変数の中身は出さない
                diagnose=False,
            # 辞書の閉じかっこ
            )
        # append の閉じかっこ
        )
        # loguru の出し先を、上で作った一覧に入れ替える。印 kind の既定の値は空（無いとその行が捨てられるため）
        logger.configure(handlers=hs, extra={'kind': ''})
        # 標準の logging も loguru へ流す（上の部品の表示の出し先と、詳しい記録に出る）
        route_std_logging(InterceptHandler())
        # 残す日数を設定ファイルの値にして Recorder を作って返す
        return cls(book_dir, c['残す日数'])
```

【クラス Recorder の関数 log（記録を1件書く）】（158〜168行目）

```python
    # 関数 log の始まり。msg（文）・区分（省くと正常）・工程（省くと見張り）・対象（省くと今のPDF）・ページ・ev（出来事の種類）・trace（詳しいエラー）と、星2つ（＊＊）付きの data（プログラムが読む記録に足す値をいくつでも）を受け取る
    def log(self, msg: object, 区分: str = '正常', 工程: str = '見張り', 対象: str | None = None, ページ: str = '', ev: str = '', trace: str = '', **data: Any) -> None:
        # 関数の説明の1行。対象を省くと今読んでいるPDFの名前。ページは「3/12」の形
        """記録を1件書く。対象を省くと今読んでいるPDFの名前。ページは「3/12」の形"""
        # 今の日時を t に入れる（2つの記録で同じ時刻を使うため）
        t = now()
        # 対象を渡されていなければ（None なら）、今読んでいるPDFの名前を対象にする（A if 条件 else B は、条件が合えば A、違えば B）
        対象 = self.where['file'] if 対象 is None else 対象
        # 「どこ」の欄：対象かページがあれば「対象 3/12ページ」の形、どちらも無ければ「-」
        where = _one(対象) + (f' {ページ}ページ' if ページ else '') if 対象 or ページ else '-'
        # 人が読む記録の1行を「日時 | 区分 | 工程 | どこ | 文」の形で作る
        line = f'{t} | {区分} | {工程} | {where} | {_one(msg)}'
        # 印 kind を 'txt' にして出す（画面と人が読む記録に出る。bind は行に印を付ける loguru の関数）。行末のメモのとおり、書けないときも読み取りは続く
        logger.bind(kind='txt').info(line)  # 画面と人が読む記録（書けないときは loguru が画面のエラー出力に知らせ、読み取りは続く）
        # プログラムが読む記録の1件を辞書で作る。区分・工程は英字に直し（対応表に無ければ日本語のまま）、data の値も足す
        rec = dict(time=t, level=LEVEL.get(区分, 区分), step=STEP.get(工程, 工程), file=対象 or '', page=ページ, msg=str(msg).strip(), ev=ev, **data)
        # 詳しいエラーを渡されたときだけ
        if trace:
            # trace の項目を足す
            rec['trace'] = trace
        # JSON の1行にして（日本語は \uXXXX の形）、印 kind を 'jsonl' にして出す（プログラムが読む記録に出る）
        logger.bind(kind='jsonl').info(json.dumps(rec, ensure_ascii=True))  # プログラムが読む記録
```

【クラス Recorder の関数 sep（区切りの線）】（170〜172行目）

```python
    # 関数 sep の始まり
    def sep(self) -> None:
        # 関数の説明の1行。PDF1本の処理が終わるたびに区切りの線を出す。人が読む記録だけ
        """PDF1本の処理が終わるたびに区切りの線を出す（2026-10-05：どこからどこまでが1回分か探さずに分かるように）。人が読む記録だけ"""
        # 「─」を100個並べた線を、印 'txt' で出す（文字 * 数 は、その文字を数だけ並べる書き方）
        logger.bind(kind='txt').info('─' * 100)
```

【クラス Recorder の関数 open_crash_file（落ちたときの記録を開き直す）】（174〜185行目）

```python
    # 関数 open_crash_file の始まり。today（今日の日付。試験のときだけ渡す。省くと今日）を受け取る
    def open_crash_file(self, today: datetime.date | None = None) -> None:
        # 関数の説明の1行目。Python の例外にならない落ち方の記録を、今日の日付の名前で開き直す
        """部品の中で落ちたとき（Python の例外にならない落ち方）の記録を、今日の日付の名前（落ちたときの記録_日付.txt）で開き直す。
        # 説明の2行目。起動のときと、毎日の名簿の作り直しの時刻に呼ぶ（前は起動した日の名前で1回開くだけだった）
        起動のときと、毎日の名簿の作り直しの時刻に呼ぶ（2026-10-10。前は起動した日の名前で1回開くだけで、長く動かすと
        # 説明の3行目。前は、残す日数を過ぎた開いたままのファイルを、古い記録を消す処理が消しにいっていた。同じ日の名前がもう開いていれば何もしない
        「残す日数」を過ぎた開いたままのファイルを、古い記録を消す処理が消しにいっていた）。同じ日の名前がもう開いていれば何もしない。"""
        # 開く場所＝台帳フォルダの中の「落ちたときの記録_8桁の日付.txt」（:%Y%m%d は日付を8桁の数字にする書き方）
        path = os.path.join(self.book_dir, f'落ちたときの記録_{today or datetime.date.today():%Y%m%d}.txt')
        # いま開いている物と同じ場所なら
        if path == self.crash_path:
            # 何もせずに終わる
            return
        # 足す形（'a'）で開く
        f = open(path, 'a', encoding='utf-8')
        # 落ちたときの記録の行き先を、このファイルにする
        faulthandler.enable(f)
        # 前のファイルを old に取っておき、新しいファイルとその場所を覚える（付け替えてから閉じるので、行き先が無くなる間が無い）
        old, self.crash_file, self.crash_path = self.crash_file, f, path
        # 前のファイルがあれば
        if old is not None:
            # 閉じる
            old.close()
```

【クラス Recorder の関数 cleanup（古い記録を消す）】（187〜240行目）

```python
    # 関数 cleanup の始まり。today（試験のときだけ渡す）を受け取り、消したファイル名の一覧を返す
    def cleanup(self, today: datetime.date | None = None) -> list[str]:
        # 関数の説明の1行目。台帳フォルダの中で、名前が OLD_LOGS の形に完全に一致し
        """古い記録を消す（2026-10-08：記録は7日残す）。台帳フォルダの中で、名前が OLD_LOGS の形に完全に一致し、ファイル名の日付が
        # 説明の2行目。ファイル名の日付が「今日 − 残す日数」より前の物だけを消す（更新日時は使わない）。台帳・結果・受付控え・AI使用量・生存.txt は消さない
        「今日 − 残す日数」より前の物だけを消す（更新日時は使わない。今日の分は必ず残す）。台帳・結果・受付控え・AI使用量・生存.txt は消さない。
        # 説明の3行目。いま開いている落ちたときの記録は消さない
        いま開いている落ちたときの記録（crash_path）は消さない（2026-10-10）。
        # 説明の4行目。消したら記録に1行、消せなかったら「注意」を1行出して次回に回す（見張りは止めない）
        消したら記録に1行、消せなかったら「注意」を1行出して次回に回す（見張りは止めない）。消した名前の一覧を返す"""
        # 台帳フォルダと残す日数を短い名前に入れる
        book, days = self.book_dir, self.keep_days
        # 今日の日付（渡されていなければ本当の今日）
        today = today or datetime.date.today()
        # 消す境目の日＝今日から残す日数を引いた日（timedelta は日数の差を表す型）
        limit = today - datetime.timedelta(days=days)
        # 消した物・消せなかった物・名前の日付が読めない物・消せなかったときの例外の道筋を入れる空の一覧4つ
        gone, ng, odd, traces = [], [], [], []
        # 台帳フォルダの中のファイルの名前を、名前の順に1つずつ見る
        for f in sorted(os.listdir(book)):
            # 名前が古い記録の形に完全に一致するかを調べる（fullmatch は全体が形に合うときだけ結果を返す）
            m = OLD_LOGS.fullmatch(f)
            # 合わなければ
            if not m:
                # 次のファイルへ（continue：繰り返しの残りを飛ばして次へ進む）
                continue
            # 取り出した4か所（記録・名簿づくり・落ちたときの記録・詳しい記録の日付）のうち、空でない最初の物を日付の文字にする（next( … for … if … ) は条件に合う最初の1つを取り出す書き方）
            ds = next(g for g in (m.group(2), m.group(4), m.group(5), m.group(6)) if g)
            # 受け止めた失敗を入れる空の一覧 caught を作る（このファイル1つ分。下の2か所の受け止めで使う）
            caught: list[BaseException] = []
            # 下の1行の、値の誤り（ValueError）を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方（行末のとおり、2026-10-19 に try/except をなくした）
            with catch(ValueError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                # 8桁の文字を日付に直す（strptime は決まった形の文字を日時に直す関数）
                d = datetime.datetime.strptime(ds, '%Y%m%d').date()
            # ありえない日付（13月など）で直せなかったら
            if caught:
                # 日付が読めない一覧に「名前（失敗の中身）」を足す。行末のとおり、前は黙って飛ばしていた。下で「注意」の1行にまとめて出す
                odd.append(f'{f}（{caught[0]}）')  # 2026-10-19 前は黙って飛ばしていた。下で注意の1行にまとめる
                # そのファイルは消さずに次へ
                continue
            # 境目の日以後、または今日以後なら（今日の分は必ず残す）
            if d >= limit or d >= today:
                # 消さずに次へ
                continue
            # いま開いている落ちたときの記録なら
            if os.path.join(book, f) == self.crash_path:
                # 消さずに次へ
                continue
            # 下の2行の、ファイル操作の失敗（OSError）を受け止めて、同じ一覧 caught に足す（上で日付が読めたので、ここに来たときの caught は空）。消せなければ、消した一覧には足さずに抜ける
            with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                # ファイルを消す
                os.remove(os.path.join(book, f))
                # 消した一覧に名前を足す
                gone.append(f)
            # 消せなかったら
            if caught:
                # 最初に受け止めた失敗を e に入れる
                e = caught[0]
                # 下の2行を chained の仕掛けの中で動かす。この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ
                with chained(e):
                    # 消せなかった一覧に「名前（失敗の種類: 中身）」を足す。行末のとおり、前は種類の名前だけだった
                    ng.append(f'{f}（{type(e).__name__}: {e}）')  # 2026-10-19 型の名前だけだったのを、理由の文まで出す
                    # 例外の道筋（どの行で起きたか）を文字にして、道筋の一覧に足す（traceback.format_exception は例外の道筋を行ごとの文字の一覧にする関数。''.join でつなげて1つの文字にする）
                    traces.append(''.join(traceback.format_exception(e)))
        # 1つでも消していれば
        if gone:
            # 「古い記録を消した（何日より前の何件）: 名前の一覧」を記録に出す
            self.log(f'古い記録を消した（{days}日より前の{len(gone)}件）: ' + '、'.join(gone), 工程='見張り', 対象='', ev='log_cleanup', files=gone)
        # 1つでも消せなかった物があれば
        if ng:
            # 「消せなかった（次回にもう一度消す）」を「注意」で記録に出す。ここから記録の中身
            self.log(
                # 文：消せなかった名前（と理由）の一覧と、続くときの対処（そのファイルを開いているソフトを閉じる）
                '古い記録を消せなかった（次回にもう一度消す）: ' + '、'.join(ng) + '。続くときの対処: そのファイルを開いているソフト（メモ帳・Excel など）を閉じる',
                # 区分は「注意」
                区分='注意',
                # 工程は「見張り」
                工程='見張り',
                # 対象は空（PDFの話ではないので）
                対象='',
                # 出来事の種類は log_cleanup_fail
                ev='log_cleanup_fail',
                # プログラムが読む記録に、消せなかった物の一覧も入れる
                files=ng,
                # プログラムが読む記録の trace に、消せなかったファイルごとの例外の道筋を改行でつないで入れる
                trace='\n'.join(traces),
            # 記録の呼び出しの閉じかっこ
            )
        # 名前の日付が読めない物があれば。行末のとおり、消す対象か決められないので消さずに残し、そのことを記録に出す
        if odd:  # 2026-10-19 記録の名前の形なのに日付として読めない物は、消す対象か決められないので消さずに残し、そのことを記録に出す
            # 「注意」で記録に出す。ここから記録の中身
            self.log(
                # 文：日付が読めないので残した名前の一覧と、対処（手で名前を付けたファイルなら、台帳フォルダから別の場所へ移す）
                '古い記録の名前の日付が読めないので、消さずに残した: ' + '、'.join(odd) + '。対処: 手で名前を付けたファイルなら、台帳フォルダから別の場所へ移す',
                # 区分は「注意」
                区分='注意',
                # 工程は「見張り」
                工程='見張り',
                # 対象は空
                対象='',
                # 出来事の種類は log_cleanup_odd
                ev='log_cleanup_odd',
                # プログラムが読む記録に、残した物の一覧も入れる
                files=odd,
            # 記録の呼び出しの閉じかっこ
            )
        # 消した名前の一覧を返す
        return gone
```

【環境の情報を読む関数（設計のメモ）と関数 version（プログラムの版）】（243〜268行目）

```python
# ===== 障害の切り分けに使う、動いている環境の情報（2026-10-08 記録を詳しくするために足した）
# ・version：プログラムの版（Git の記録の番号の先頭7桁）。どの版で読んだかを記録に残す
# ・mem_avail_gb：パソコンの空きメモリ（GB）。mem_used_gb：見張りの処理が今使っているメモリ（GB）
# ・prev_stop：前回の見張りが、記録に「止めた」を残して止まったかどうか（画面を閉じた・止める合図のときは残る。落ちた・パソコンを落とした・メモリの上限で止められたときは残らない）
# Linux（WSL）の決まった場所から読む。読めないとき（Windows で直接動かす等）は None を返し、記録には「不明」と出す


# 関数 version の始まり。プログラムの置き場 here を受け取り、版の番号（7文字）か None を返す
def version(here: str) -> str | None:
    # 関数の説明の1行。Git の記録の番号の先頭7桁。分からなければ None
    """プログラムの置き場の Git の記録の番号（先頭7桁）。分からなければ None"""
    # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
    caught: list[BaseException] = []
    # git の答えを入れる r。はじめは None（無し）。git を動かせなかったときも r という名前が必ずある形にするため
    r = None
    # 下の1行の、git が無い・動かせない（OSError）・5秒を超えた等（subprocess.SubprocessError：別のプログラムを動かすときの失敗の親）を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方（行末のとおり、2026-10-19 に try/except をなくした）
    with catch((OSError, subprocess.SubprocessError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # git に「この置き場の今の版の番号を7桁で」と聞く（subprocess.run は別のプログラムを動かして終わるのを待つ関数）。出力を受け取り、文字で受け、5秒で打ち切る
        r = subprocess.run(['git', '-C', here, 'rev-parse', '--short=7', 'HEAD'], capture_output=True, text=True, timeout=5)
    # git が動いて、答えが空でなければ
    if r is not None and r.stdout.strip():
        # 答えの前後の空白を取って返す
        return r.stdout.strip()
    # 2026-10-19 前は黙って「版 不明」にしていた（git が無い・待ちきれない・Git の置き場でない）。なぜ分からないかを画面に出し、WHY に覚える
    # 知らせの後ろに付ける文を note に入れる：記録の版は「不明」になる・読み取りは続ける・対処（プログラムの置き場を git の置き場のまま使う）
    note = '記録の版は「不明」になる。読み取りは続ける。対処: 版を記録に残したいときは、プログラムの置き場を git の置き場のまま使う'
    # git を動かせなかった（失敗を受け止めた）ときは
    if caught:
        # 最初に受け止めた失敗を e に入れる
        e = caught[0]
        # 下の2行を chained の仕掛けの中で動かす。この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ
        with chained(e):
            # 分からなかった理由「git で 置き場 の版を聞けなかった: 失敗の種類: 中身」を WHY の 'version' に覚える
            WHY['version'] = f'git で {here} の版を聞けなかった: {type(e).__name__}: {e}'
            # 「プログラムの版が分からない（理由）。note の文」を、細かさ warning（注意）で出す。logger.opt(exception=e) は、その行に例外 e の道筋を付けて出す書き方。印 kind が空の行なので、画面（道具の画面）と詳しい記録に出る
            logger.opt(exception=e).warning(f'プログラムの版が分からない（{WHY["version"]}）。{note}')
    # git は動いたが、答えが空だった（Git の置き場でない等）ときは
    elif r is not None:
        # 分からなかった理由「git が版を返さなかった（終了コード 番号: git が出した誤りの文）」を WHY の 'version' に覚える（returncode は終わったときの番号。stderr は誤りの文の出口）
        WHY['version'] = f'git が版を返さなかった（終了コード {r.returncode}: {r.stderr.strip()}）'
        # 「プログラムの版が分からない（理由）。note の文」を、細かさ warning で出す（例外は無いので道筋は付けない）
        logger.warning(f'プログラムの版が分からない（{WHY["version"]}）。{note}')
    # None を返す（記録には「不明」と出る）
    return None
```

【分からなかった理由 WHY と、知らせ済みの印 _MEM_TOLD】（271〜272行目）

```python
# 版・メモリが分からなかった最後の理由を入れる辞書 WHY。キーは 'version'（版）・'MemAvailable'・'VmRSS'（メモリ）。行末のメモのとおり、呼ぶ側が記録に載せるために置いた（今の karimen の中に、このファイルの外から WHY を読む所は無い）
WHY: dict[str, str] = {}  # 2026-10-19 版（'version'）・メモリ（'MemAvailable'・'VmRSS'）が分からなかった最後の理由（呼ぶ側が記録に載せるため）
# メモリが分からないことを、もう知らせた項目の名前の集まり（set：重なりの無い集まり）。PDF ごとに呼ばれるので、2回目からは知らせない
_MEM_TOLD: set[str] = set()  # 2026-10-19 読めなかったことを1回知らせた項目（PDF ごとに呼ばれるので、2回目からは出さない）
```

【関数 _meminfo（メモリの数を読む）】（275〜288行目）

```python
# 関数 _meminfo の始まり。key（項目の名前）と path（読むファイル。省くと /proc/meminfo）を受け取り、GB の数か None を返す
def _meminfo(key: str, path: str = '/proc/meminfo') -> float | None:
    # 関数の説明の1行。/proc/meminfo（Linux がパソコンのメモリの様子を書いている特別なファイル）の1項目を GB で返す。読めない・項目が無いときは None
    """/proc/meminfo の1項目（MemAvailable など）を GB で返す。読めない・項目が無いときは None（記録には「不明」と出る）"""
    # 受け止めた失敗を入れる空の一覧 caught を作る
    caught: list[BaseException] = []
    # 下の3行の、ファイルが読めない（OSError）失敗を受け止めて caught に足す（行末のとおり、2026-10-19 に try/except をなくした）
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # ファイルを1行ずつ読む
        for ln in open(path, encoding='ascii'):
            # その行が「項目の名前:」で始まれば
            if ln.startswith(key + ':'):
                # 空白で区切った2つ目（kB の数）を整数にし、1024 で2回割って GB にして返す
                return int(ln.split()[1]) / 1024 / 1024  # kB → GB
    # 2026-10-19 前は黙って「不明」にしていた。理由を WHY に覚え、最初の1回だけ画面に出す（項目が無いときも同じ）
    # ここに来たのは、読めなかったか、最後まで項目が見つからなかったとき。読めなかったなら「場所 を読めなかった: 失敗の種類: 中身」、見つからなかったなら「場所 に項目 名前 が無い」を、WHY のその項目の名前に覚える
    WHY[key] = f'{path} を読めなかった: {type(caught[0]).__name__}: {caught[0]}' if caught else f'{path} に項目 {key} が無い'
    # その項目をまだ知らせていなければ
    if key not in _MEM_TOLD:
        # 知らせた印を付ける（2回目からは知らせない）
        _MEM_TOLD.add(key)
        # 読めなかったときは chained の仕掛け（この中でまた例外が起きたら、最初の失敗の道筋をつなぐ）、見つからなかったときは何もしない仕掛け（contextlib.nullcontext）の中で、下の1行を動かす
        with chained(caught[0]) if caught else contextlib.nullcontext():
            # 「メモリの量（項目）が分からない（理由）。記録のメモリは「不明」になる（このあとは知らせない）。読み取りは続ける」を、細かさ warning で出す。読めなかったときは例外の道筋も付ける（logger.opt(exception=…) に None を渡すと付けない）。画面（道具の画面）と詳しい記録に出る
            logger.opt(exception=caught[0] if caught else None).warning(f'メモリの量（{key}）が分からない（{WHY[key]}）。記録のメモリは「不明」になる（このあとは知らせない）。読み取りは続ける')
    # None を返す
    return None
```

【関数 mem_avail_gb（パソコンの空きメモリ）】（291〜293行目）

```python
# 関数 mem_avail_gb の始まり。GB の数か None を返す
def mem_avail_gb() -> float | None:
    # 関数の説明の1行。パソコンの空きメモリ（GB）
    """パソコンの空きメモリ（GB）"""
    # /proc/meminfo の MemAvailable（使える空きメモリ）を読んで返す
    return _meminfo('MemAvailable')
```

【関数 mem_used_gb（見張りが使っているメモリ）】（296〜298行目）

```python
# 関数 mem_used_gb の始まり
def mem_used_gb() -> float | None:
    # 関数の説明の1行。見張りの処理が今使っているメモリ（GB）
    """見張りの処理が今使っているメモリ（GB）"""
    # /proc/self/status（いま動いているこのプログラム自身の様子を書いた特別なファイル）の VmRSS（実際に使っているメモリ）を読んで返す
    return _meminfo('VmRSS', '/proc/self/status')
```

【関数 gb（記録に出す形）】（301〜303行目）

```python
# 関数 gb の始まり。数か None を受け取り、文字を返す
def gb(v: float | None) -> str:
    # 関数の説明の1行。小数1桁の GB。分からなければ「不明」
    """記録に出す形（小数1桁のGB。分からなければ「不明」）"""
    # 数なら「3.2GB」の形（:.1f は小数1桁）、None なら「不明」を返す
    return f'{v:.1f}GB' if v is not None else '不明'
```

【関数 prev_stop（前回の止まり方）】（306〜326行目）

```python
# 関数 prev_stop の始まり。台帳フォルダ book を受け取り、（止まり方, 最後に動いていた時刻）の組か None を返す
def prev_stop(book: str) -> tuple[str, str] | None:
    # 関数の説明の1行目。前回の記録が無ければ None
    """前回の止まり方。(止まり方, 最後に動いていた時刻) を返す。前回の記録が無ければ None
    # 説明の2行目。いちばん新しい記録_日付.jsonl の最後の出来事が「見張りを止めた」なら '手で止めた'
    止まり方：いちばん新しい記録_日付.jsonl の最後の出来事が「見張りを止めた」（Ctrl+C・画面を閉じる・止める合図）なら '手で止めた'、
    # 説明の3行目。それ以外（記録を残さずに止まった：パソコンを落とした・メモリの上限で止められた等）なら '記録なし'
    それ以外（記録を残さずに止まった：パソコンを落とした・メモリの上限で止められた等）なら '記録なし'、"""
    # 生存.txt（見張りが毎回、今の時刻を書くファイル）の場所
    alive = os.path.join(book, '生存.txt')
    # 台帳フォルダの中の 記録_*.jsonl を全部探し、名前の順に並べる（名前に日付が入っているので、最後がいちばん新しい）
    logs = sorted(glob.glob(os.path.join(book, '記録_*.jsonl')))
    # 生存.txt が無い、またはプログラムが読む記録が1つも無ければ
    if not os.path.exists(alive) or not logs:
        # 前回は無いとして None を返す
        return None
    # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
    caught: list[BaseException] = []
    # 最後に動いていた時刻と出来事の種類を、先に空の文字で用意しておく（読む途中で失敗しても名前が必ずある形にするため）
    last_alive, ev = '', ''
    # 下の3行の、読めない（OSError）・JSON が壊れている（ValueError）失敗を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方（行末のとおり、2026-10-19 に try/except をなくした）
    with catch((OSError, ValueError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 生存.txt を読み、最後に動いていた時刻を取り出す
        last_alive = open(alive, encoding='utf-8').read().strip()
        # いちばん新しい記録を読み、空でない行だけの一覧にする
        tail = [ln for ln in open(logs[-1], encoding='ascii').read().splitlines() if ln.strip()]
        # その最後の行を JSON として読み、出来事の種類（ev）を取り出す。行が無ければ空
        ev = json.loads(tail[-1]).get('ev') if tail else ''
    # 受け止めた失敗があれば
    if caught:
        # 最初に受け止めた失敗を e に入れる
        e = caught[0]
        # 2026-10-19 型の名前だけだったのを、理由の文とどのファイルかまで返す（起動の記録の「前回の止まり方」に出る）
        # 「記録が読めない（失敗の種類: 中身。生存.txt・記録_日付.jsonl の名前）」と、空の時刻を返す（os.path.basename は場所からファイルの名前だけを取り出す関数）
        return f'記録が読めない（{type(e).__name__}: {e}。{os.path.basename(alive)}・{os.path.basename(logs[-1])}）', ''
    # 2026-11-04 見張りが自分で起動し直したとき（watch_recycle）も見分ける。足さないと「記録を残さずに止まった」と誤った注意が出る
    # 最後の出来事の種類 → 止まり方の対応表 stops。watch_stop は「手で止めた」、watch_crash は「例外で止まった」、venue_bad は「起動の確かめで止めた」、watch_recycle は上の RECYCLED（「メモリが多いので起動し直した」。2026-11-04 足した）
    stops = {'watch_stop': '手で止めた', 'watch_crash': '例外で止まった', 'venue_bad': '起動の確かめで止めた', 'watch_recycle': RECYCLED}
    # 最後の出来事を表で引いた止まり方（表に無ければ「記録なし」）を、最後に動いていた時刻と一緒に返す（get(キー, 既定) は、キーが無いとき既定を返す取り出し方）
    return stops.get(ev, '記録なし'), last_alive
```

====

## (11) karimen/watch/base/ledger.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

見張りの「帳簿係」です。4つのことを受け持ちます。

・台帳（台帳フォルダの 台帳.csv）に、PDFを1本読むたびに1行足す。ほかのソフト（Excel など）が台帳を開いていて書けないときは、1秒あけて3回まで書き直し、それでもだめなら行をメモリに貯めて読み取りを続け、次の回に書き足す（行の順は変わらない）。書けないときは、理由・台帳の場所・対処（開いているソフトを閉じる）を「注意」で1回出す。書き足せたら、それまでに書けなかった回数も記録に出す。1回目で書けずにやり直しで書けたときも、そのことを書けなかった回数と一緒に「注意」で記録に出す（2026-10-19。前は黙っていた）
・PDFの指紋（中身から計算した短い値）を計算する。同じ中身のPDFがまた入ったことを見分けるのに使う
・PDFの終わりの印（%%EOF）があるかを見る。無ければ書き込みの途中か、壊れたPDF
・読み終わった元のPDFを、読込済フォルダの今日の日付のフォルダへ移す。同じ名前があれば、上書きせずに指紋（と番号）を付けた名前にする。移せないときは、理由（失敗の種類と中身）・移す先・対処を「注意」で出す

台帳の列（左から13列）：受付日時・元のファイル・大きさ・指紋・状態・ページ数・行数・確定・要確認・所要秒・結果ファイル・受付控え・メモ

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数
・WRITE_TRIES：3（台帳に1行足すときに試す回数）
・WRITE_GAP_SEC：1.0（試しの間に待つ秒）
・COLS：台帳の13列の名前

【クラス Ledger】寿命：起動から終わりまで（loop.py の Watcher.run が1つ作る）

| 持つ物 | 中身 |
|:--|:--|
| path | 台帳.csv の場所 |
| rec | 記録（試験では無くてよい） |
| pending | 書けなかった行の一覧 |
| told | 「書けない」を記録に出したか（書けない間は1回だけ出す。書けたら戻す） |
| fails | 書けなかった回数（書けたときに記録に出して 0 に戻す。2026-10-19） |

| 関数 | すること | 副作用 |
|:--|:--|:--|
| __init__(path, rec) | 覚えるだけ（ファイルは1行目を書くときに作る） | なし |
| _write(rows) | 行をまとめて足す。新しく作るときだけ BOM 付きで見出しの行も書く | 台帳.csv に書き足す。書けなければ OSError |
| _try(rows, tries) | 書けるまで tries 回試す。書けたかを返す。書けないの見分けは common/catch.py の catch で OSError だけを受け止めて行う（2026-10-19） | 書けないたびに fails を1つ増やす。全部だめなら「注意」（ev=ledger_busy。理由・台帳の場所・対処と、jsonl の trace に例外の道筋）を1回 |
| add(列の名前=値, …) | 1行を書けていない行の最後に足し、全部を3回まで試して書く | pending を変える |
| flush_pending(tries) | 書けていない行を書き足す（見張りの毎回の繰り返しでは1回だけ試す） | 書けたら、前に「注意」を出していれば「書き足した」（ev=ledger_flushed）を、出していないが書けなかった回があれば「1回目で書けず、やり直して書けた」（ev=ledger_retry_ok。区分は「注意」。2026-10-19）を、書けなかった回数（fails）と一緒に記録し、pending・told・fails を戻す |
| load() | 台帳の全部の行を返す（無ければ空） | なし（読むだけ） |

関数（クラスの外）
・sha(p)：SHA-256 の16進64文字の指紋。1MB ずつ読む。副作用なし
・has_eof(p)：最後の2048バイトに %%EOF があるか。副作用なし
・move_done(path, h, done_dir, seen, rec)：読込済へ移す。移せたか（読込済を使わない設定・元が無いときも True）を返す。副作用は、今日の日付のフォルダの作成・PDFの移動・seen から移したPDFの印を消す・記録（ev=moved・move_fail。move_fail には理由・移す先と、jsonl の dst と trace に移す先と例外の道筋）。移せないの見分けは、2026-10-19 から try / except でなく common/catch.py の catch で、どんな種類の失敗（Exception）も受け止めて行う

【失敗の受け止め方（2026-10-19）】
・このファイルは try / except を使わず、common/catch.py の catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止め、ほかの種類は受け止めず外へ上がる）で受け止める。形は、空の一覧 caught を作り、with catch(種類, caught.append): の中で失敗しうる処理をし、その後 if caught: で中身を見る
・受け止めた後の記録を出す所は with chained(e): で包む。chained は、その中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ物（common/catch.py）

### コードの全部の行（上から順に）

このファイルの 153行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み・定数）】（1〜15行目）

```python
# ファイルの説明の1行。台帳（台帳.csv）・PDFの指紋と書き終わりの確かめ・読み終わったPDFの移動の4つを受け持つ
"""台帳（台帳.csv）・PDFの指紋と書き終わりの確かめ・読み終わったPDFの移動（2026-10-08 構成の作り直しで見張りから分けた。2026-10-10 台帳を Ledger にまとめた）"""

# os（ファイルやフォルダの場所を扱う部品）を読み込む（import：別の部品をこのファイルで使えるようにすること）
import os
# csv（CSV のファイルを読み書きする部品）を読み込む
import csv
# time（待つ・時刻を数える部品）を読み込む
import time
# hashlib（ファイルの指紋＝ハッシュを計算する部品）を読み込む
import hashlib
# shutil（ファイルを写す・移す部品）を読み込む
import shutil
# datetime（日付と時刻を扱う部品）を読み込む
import datetime
# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む（2026-10-19。記録の trace に道筋を残すため）
import traceback
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）と、受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19）
from common.catch import catch, chained
# 同じ土台の log.py から、記録を書く Recorder と、場所を Windows の書き方に直す winpath を読み込む
from watch.base.log import Recorder, winpath

# 台帳に書けないとき（Excel で開いている等）、何回まで書き直すか（3回）
WRITE_TRIES = 3
# 書き直すまで待つ秒（1秒）
WRITE_GAP_SEC = 1.0
# 台帳.csv の列の名前を左から順に13個並べた一覧（[ ] はリスト：順番のある並び）。この順で列が並ぶ
COLS = ['受付日時', '元のファイル', '大きさ', '指紋', '状態', 'ページ数', '行数', '確定', '要確認', '所要秒', '結果ファイル', '受付控え', 'メモ']
```

【クラス Ledger（台帳）と、その関数 __init__】（18〜27行目）

```python
# 台帳のクラス Ledger の始まり（クラス：値と関数をひとまとめにした型）
class Ledger:
    # クラスの説明の1行。PDFを1本読むたびに1行足す。寿命は起動から終わりまで
    """台帳（台帳.csv）。1本のPDFを読むたびに1行足す。寿命：起動から終わりまで"""

    # 物を作るときに1回だけ動く関数 __init__ の始まり。path（台帳.csv の場所）と rec（記録。試験では無くてよいので、既定は None＝無し）を受け取る
    def __init__(self, path: str, rec: Recorder | None = None) -> None:
        # 関数の説明の1行。台帳.csv の場所を覚えるだけで、ファイルは1行目を書くときに作る
        """台帳.csv の場所を覚える（ファイルは1行目を書くときに作る）"""
        # 台帳.csv の場所を覚える（self. の付いた名前は、この物が持ち続ける値）
        self.path = path
        # 記録を書く部品を覚える
        self.rec = rec
        # 書けなかった行を貯めておく空の一覧（1行は「列の名前 → 値」の辞書）
        self.pending: list[dict[str, object]] = []
        # 「書けない」と記録に出したかの印。はじめは出していない（False）
        self.told = False
        # 書けなかった回数。はじめは 0。行末のとおり、「注意」を出してから書き足せるまでに書けなかった回数を数え、書き足した記録にまとめて出す
        self.fails = 0  # 2026-10-19 「注意」を出してから書き足せるまでに、書けなかった回数（書き足した記録にまとめて出す）
```

【クラス Ledger の関数 _write（台帳に行を書く）】（29〜35行目）

```python
    # 関数 _write の始まり。rows（書く行の一覧）を受け取る。名前の頭の「_」は、このクラスの中だけで使う関数という目印
    def _write(self, rows: list[dict[str, object]]) -> None:
        # 関数の説明の1行。ファイルが無ければ見出しの行も書く。見出しのときは BOM（ファイルの頭の目印。Excel で日本語が化けない）を付け、足すときは付けない。書けなければ OSError（ファイル操作の失敗の例外）になる
        """台帳に行をまとめて足す。ファイルが無ければ見出しの行も書く（BOM 付き。足すときは BOM を付けない）。書けなければ OSError"""
        # 台帳.csv がまだ無いかを new に入れる（無ければ True）
        new = not os.path.exists(self.path)
        # 台帳.csv を「足す形」（'a'：今の中身の後ろに書き足す）で開く。新しく作るときだけ文字の形を BOM 付き（utf-8-sig）にする。newline='' は CSV の改行を Python に任せない決まりの書き方（with：抜けるときに必ず閉じる）
        with open(self.path, 'a', encoding='utf-8-sig' if new else 'utf-8', newline='') as f:
            # 列の名前（COLS）の順で、辞書の1行を CSV の1行に直して書く道具を用意する
            w = csv.DictWriter(f, fieldnames=COLS)
            # 新しく作ったときだけ見出しの行（列の名前）を書く（A and B は、A が True のときだけ B を動かす書き方。行末の pyright: ignore は型を調べる道具への印）
            new and w.writeheader()  # pyright: ignore[reportUnusedExpression]  新しく作ったときだけ見出しの行を書く（書き方は元のまま）
            # 行をまとめて書く
            w.writerows(rows)
```

【クラス Ledger の関数 _try（書けるまで数回やり直す）】（37〜64行目）

```python
    # 関数 _try の始まり。rows（書く行）と tries（試す回数）を受け取り、書けたかを True / False で返す
    def _try(self, rows: list[dict[str, object]], tries: int) -> bool:
        # 関数の説明の1行目。書けなければ WRITE_GAP_SEC（1秒）あけて、tries 回までやり直す
        """rows を書く。書けなければ WRITE_GAP_SEC あけて tries 回までやり直す。書けたら True。
        # 説明の2行目。ほかのソフト（Excel など）が台帳.csv を開いていると書けない（前は例外のまま見張りの中のエラーになり、その行は台帳に残らなかった）
        ほかのソフト（Excel など）が台帳.csv を開いていると書けない（2026-10-10。前は例外のまま見張りの中のエラーになり、その行は台帳に残らなかった）"""
        # 最後に起きた失敗を入れておく入れ物。はじめは None（無し）（BaseException：すべての例外の親）
        err: BaseException | None = None
        # n を 0 から tries−1 まで1つずつ増やして繰り返す
        for n in range(tries):
            # 受け止めた失敗を入れる空の一覧 caught を、試すたびに新しく作る
            caught: list[BaseException] = []
            # 下の2行の、書けなかった（OSError：ファイル操作の失敗）失敗を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方（行末のとおり、2026-10-19 に try/except をなくした）
            with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                # 行を書く
                self._write(rows)
                # 書けたら True を返して終わる
                return True
            # 書けなかった（失敗を受け止めた）ときは
            if caught:
                # 最後の失敗として覚える
                err = caught[0]
                # 書けなかった回数を1つ増やす
                self.fails += 1
                # まだ次の試しが残っていれば
                if n + 1 < tries:
                    # 1秒待つ（time.sleep(秒)：その秒だけ止まって待つ）
                    time.sleep(WRITE_GAP_SEC)
        # 全部だめだったとき、記録の部品があり、まだ「書けない」と出しておらず、覚えた失敗があれば
        if self.rec is not None and not self.told and err is not None:
            # 下の記録を chained の仕掛けの中で動かす。この中でまた例外が起きたら、その道筋に最初の失敗 err の道筋をつなぐ。行末のとおり、jsonl の trace に例外の道筋も残すようにした（前は型と文だけ）
            with chained(err):  # 2026-10-19 jsonl の trace に例外の道筋も残す（前は型と文だけ）
                # 出した印を付ける（書けない間は1回だけ出すため）
                self.told = True
                # 「注意」の記録を1件出す。ここから記録の中身
                self.rec.log(
                    # 文の前半：台帳.csv に書けなかった、閉じれば次の回に書き足す、書けていない行の数、理由（失敗の種類と中身）。行の終わりで次の行の文字とつながる
                    f'台帳.csv に書けなかった（ほかのソフトで開いている）。閉じれば次の回に書き足す（書けていない行 {len(rows)}行）。理由: {type(err).__name__}: {err}。'
                    # 文の後半：台帳.csv の場所（Windows の書き方）と、続くときの対処（台帳.csv を開いているソフトを閉じる）
                    f'場所: {winpath(self.path)}。続くときの対処: 台帳.csv を開いているソフト（Excel など）を閉じる',
                    # 区分は「注意」
                    区分='注意',
                    # 工程は「結果」
                    工程='結果',
                    # 対象（どのPDFか）は空。台帳全体の話なので
                    対象='',
                    # 出来事の種類（プログラムが読む記録の ev）は ledger_busy
                    ev='ledger_busy',
                    # プログラムが読む記録に、書けていない行の数も入れる
                    rows=len(rows),
                    # プログラムが読む記録の trace に、最後の失敗の道筋（どの行で起きたか）を入れる（traceback.format_exception は例外の道筋を行ごとの文字の一覧にする関数。''.join でつなげて1つの文字にする）
                    trace=''.join(traceback.format_exception(err)),
                # 記録の呼び出しの閉じかっこ
                )
        # 書けなかったので False を返す
        return False
```

【クラス Ledger の関数 add（1行足す）】（66〜69行目）

```python
    # 関数 add の始まり。星2つ（＊＊）付きの kw は「列の名前=値」の形の引数をいくつでも受け取り、辞書にまとめる書き方
    def add(self, **kw: object) -> None:
        # 関数の説明の1行。無い列は空。前に書けなかった行があれば、先に書き足す（行の順は前のまま）
        """台帳に1行足す。kw は列の名前（COLS）と値。無い列は空。前に書けなかった行があれば、先に書き足す（行の順は前のまま）。"""
        # COLS の13列それぞれについて、渡された値（無ければ空の文字）を入れた1行を作り、書けていない行の一覧の最後に足す（{ … for … } は辞書を1行で作る書き方）
        self.pending.append({k: kw.get(k, '') for k in COLS})
        # 書けていない行を全部、最大3回（WRITE_TRIES）試して書く
        self.flush_pending(WRITE_TRIES)
```

【クラス Ledger の関数 flush_pending（書けなかった行を書き足す）】（71〜93行目）

```python
    # 関数 flush_pending の始まり。tries（試す回数）を省くと1回だけ
    def flush_pending(self, tries: int = 1) -> None:
        # 関数の説明の1行。見張りの毎回の繰り返しで呼ぶときは、待たずに1回だけ試す。書けていない行が無ければ何もしない
        """書けなかった行（pending）を台帳に書き足す。見張りの毎回の繰り返しで呼ぶ（そのときは待たずに1回だけ試す）。無ければ何もしない"""
        # 書けていない行が無ければ
        if not self.pending:
            # 何もせずに終わる
            return
        # 書けていない行の一覧を rows に入れる
        rows = self.pending
        # 書けなければ（_try が False なら）
        if not self._try(rows, tries):
            # そのまま終わる（行は貯めたまま。次の回にまた試す）
            return
        # 書けた。前に「書けない」と記録に出していて、記録の部品があれば
        if self.told and self.rec is not None:
            # 2026-10-19 「注意」の後に黙ってやり直していた回数を、書き足せたときにまとめて出す
            # 記録を1件出す。ここから記録の中身
            self.rec.log(
                # 「台帳.csv に書けなかった行を書き足した（何行。それまでに書けなかった回数 何回）」を、工程「結果」・対象は空・出来事の種類 ledger_flushed で出す。プログラムが読む記録には行の数（rows）と書けなかった回数（fails）も入れる
                f'台帳.csv に書けなかった行を書き足した（{len(rows)}行。それまでに書けなかった回数 {self.fails}回）', 工程='結果', 対象='', ev='ledger_flushed', rows=len(rows), fails=self.fails
            # 記録の呼び出しの閉じかっこ
            )
        # 「注意」は出していないが、書けなかった回があり（1回目で書けず、やり直しで書けた）、記録の部品があれば。行末のとおり、前は黙っていた（elif：上の if が合わなかったときだけ見る条件）
        elif self.fails and self.rec is not None:  # 2026-10-19 前は黙っていた：1回目で書けず、やり直しで書けたとき
            # 記録を1件出す。ここから記録の中身（2026-10-19 区分を「注意」にした。前は区分を省いて「正常」だった）
            self.rec.log(
                # 文は「台帳.csv に1回目で書けず、やり直して書けた（何行。書けなかった回数 何回）」
                f'台帳.csv に1回目で書けず、やり直して書けた（{len(rows)}行。書けなかった回数 {self.fails}回）',
                # 区分は「注意」（書けたが、台帳を開いているソフトなどで1回目に書けなかったことを、人が気づけるようにする）
                区分='注意',
                # 工程は「結果」
                工程='結果',
                # 対象（PDFの名前）は空。台帳の話で、1本のPDFの話ではないため
                対象='',
                # 出来事の種類は ledger_retry_ok
                ev='ledger_retry_ok',
                # プログラムが読む記録に、書いた行の数を rows として入れる
                rows=len(rows),
                # 同じく、書けなかった回数を fails として入れる
                fails=self.fails,
            # 記録の呼び出しの閉じかっこ
            )
        # 書けていない行を空にし、「書けない」の印と書けなかった回数も戻す（a, b, c = x, y, z は3つを同時に入れる書き方）
        self.pending, self.told, self.fails = [], False, 0
```

【クラス Ledger の関数 load（台帳を読む）】（95〜99行目）

```python
    # 関数 load の始まり。台帳の全部の行を、「列の名前 → 値」の辞書の一覧で返す
    def load(self) -> list[dict[str, str]]:
        # 関数の説明の1行。起動のとき、前に読んだPDFの指紋を覚えるために使う。台帳が無ければ空
        """台帳の全部の行を読んで返す（起動のとき、読んだPDFの指紋を覚えるため）。台帳が無ければ空"""
        # 台帳.csv が無ければ
        if not os.path.exists(self.path):
            # 空の一覧を返す
            return []
        # 台帳.csv を BOM 付きの形で開き、全部の行を辞書にして一覧で返す（csv.DictReader は1行目を列の名前として読む道具）
        return list(csv.DictReader(open(self.path, encoding='utf-8-sig')))
```

【関数 sha（ファイルの指紋）】（102〜108行目）

```python
# 関数 sha の始まり。ファイルの場所 p を受け取り、指紋の文字を返す
def sha(p: str) -> str:
    # 関数の説明の1行。指紋は SHA-256（中身から計算する決まった計算のやり方）の16進64文字。同じ中身のPDFを見分けるのに使う。1MB ずつ読むので大きなPDFでもメモリを食わない
    """ファイルの中身の指紋（SHA-256 の16進64文字）を返す。同じ中身のPDFを見分けるのに使う（1MB ずつ読むので大きなPDFでもメモリを食わない）"""
    # SHA-256 の計算の道具を用意する
    h = hashlib.sha256()
    # ファイルを中身そのまま（'rb'：バイトのまま読む形）で開く
    with open(p, 'rb') as f:
        # 1MB（1 << 20 は 2 の20乗＝1,048,576 バイト）ずつ読み、読む物が無くなる（空のバイト b'' が返る）まで繰り返す（iter(関数, 終わりの値) は、終わりの値が出るまで関数を呼び続ける書き方。lambda は名前の無い短い関数）
        for b in iter(lambda: f.read(1 << 20), b''):
            # 読んだ分を計算に足す
            h.update(b)
    # 計算した指紋を16進の文字で返す
    return h.hexdigest()
```

【関数 has_eof（PDFの終わりの印があるか）】（111〜117行目）

```python
# 関数 has_eof の始まり。ファイルの場所 p を受け取り、True / False を返す
def has_eof(p: str) -> bool:
    # 関数の説明の1行。PDFの終わりの印（%%EOF）が、ファイルの最後の2048バイトの中にあるか。無ければ書き込みの途中か壊れたPDF
    """PDFの終わりの印（%%EOF）が、ファイルの最後の2048バイトの中にあるかを返す。無ければ書き込みの途中か壊れたPDF"""
    # ファイルを中身そのまま（バイト）で開く
    with open(p, 'rb') as f:
        # 読む位置をファイルの最後へ動かす（seek(0, 2) の 2 は「最後から数える」）
        f.seek(0, 2)
        # 今の位置＝ファイルの大きさ（バイト）を n に入れる
        n = f.tell()
        # 読む位置を「最後から2048バイト前」へ動かす。ファイルが2048バイトより小さければ頭（0）から
        f.seek(max(0, n - 2048))
        # そこから最後まで読み、その中に %%EOF があるかを返す
        return b'%%EOF' in f.read()
```

【関数 move_done（読み終わったPDFを読込済へ移す）】（120〜153行目）

```python
# 関数 move_done の始まり。path（元のPDF）・h（指紋）・done_dir（読込済フォルダ）・seen（見張りが調べたファイルの状態）・rec（記録）を受け取り、移せたかを返す
def move_done(path: str, h: str, done_dir: str, seen: dict[tuple[str, int, int], str], rec: Recorder) -> bool:
    # 関数の説明の1行目。同じ名前があれば指紋を付ける。移せなければ False（次の回にもう一度）
    """読み終わった元のPDFを読込済フォルダ（done_dir）へ移す。同じ名前があれば指紋を付ける。移せなければ False（次の回にもう一度）。
    # 説明の2行目。seen は見張りが調べたファイルの状態で、移したファイルの印をここから消す
    seen：見張りが調べたファイルの状態（移したファイルの印を消す）。rec：記録"""
    # 読込済フォルダを設定していない、または元のPDFがもう無いときは
    if not done_dir or not os.path.exists(path):
        # 移す物が無いので「済んだ」として True を返す
        return True
    # 今日の日付を「20261010」のような8桁の文字にする
    day = datetime.date.today().strftime('%Y%m%d')
    # 読込済フォルダの中の、今日の日付のフォルダの場所
    dd = os.path.join(done_dir, day)
    # そのフォルダが無ければ作る（exist_ok=True は、もうあっても誤りにしない）
    os.makedirs(dd, exist_ok=True)
    # 移す先＝今日のフォルダの中の、元と同じ名前
    dst = os.path.join(dd, os.path.basename(path))
    # 元の名前を「拡張子の前（stem_）」に分け、番号 n_ を1から数え始める（os.path.splitext は名前と .pdf を分ける関数）
    stem_, n_ = os.path.splitext(os.path.basename(path))[0], 1
    # 移す先に同じ名前がある間は繰り返す。行末のメモのとおり、同じPDFを何回入れても上書きしない
    while os.path.exists(dst):  # 同じPDFを何回入れても上書きしない（2回目は指紋付き、3回目からは番号も付ける）
        # 名前を「元の名前__指紋の先頭8文字.pdf」にする。2回目からは、さらに「_番号」も付ける（h[:8] は文字の先頭8文字を取る書き方）
        dst = os.path.join(dd, f'{stem_}__{h[:8]}' + (f'_{n_}' if n_ > 1 else '') + '.pdf')
        # 番号を1つ増やす
        n_ += 1
    # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
    caught: list[BaseException] = []
    # 下の5行の、どんな失敗でも（Exception：ほとんどすべての例外の親）受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方。失敗した行より後ろは動かずに抜ける（行末のとおり、2026-10-19 に try/except をなくした）
    with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 元のPDFを移す先へ移す
        shutil.move(path, dst)
        # 「元のPDFを読込済へ移した」と移した先を記録に出す（工程は「移動」、対象は元のPDFの名前）
        rec.log(f'元のPDFを読込済へ移した: {winpath(dst)}', 工程='移動', 対象=os.path.basename(path), ev='moved', dst=dst)
        # 移したファイルの「見た」印を消す。消さないと、同じPDF（同じ名前・大きさ・更新時刻）を入れ直したときに素通りして未分類に残る（2026-10-05 の試験で見つけた）
        # seen のキー（パス, 大きさ, 更新時刻）のうち、パスが移したPDFの物を全部取り出して1つずつ（[ … for … if … ] で先に一覧にしてから回す。回しながら消すと誤りになるため）
        for k_ in [k_ for k_ in seen if k_[0] == path]:
            # その印を消す
            seen.pop(k_)
        # 移せたので True を返す
        return True
    # 受け止めた失敗があれば（移せなかったら）
    if caught:
        # 最初に受け止めた失敗を e に入れる
        e = caught[0]
        # 下の記録を chained の仕掛けの中で動かす。この中でまた例外が起きたら、その道筋に最初の失敗 e の道筋をつなぐ。行末のとおり、理由に失敗の種類と移す先を足し、jsonl の trace に道筋も残すようにした（前は文だけ）
        with chained(e):  # 2026-10-19 理由に例外の型と移す先を足し、jsonl の trace に例外の道筋も残す（前は文だけ）
            # 「注意」の記録を出す。ここから記録の中身
            rec.log(
                # 文：移せなかった（結果は置いた。次の回にもう一度移す）、理由（失敗の種類と中身）、移す先（Windows の書き方）、続くときの対処はPDFを開いているソフトを閉じる
                f'元のPDFを読込済へ移せなかった（結果は置いた。次の回にもう一度移す）。理由: {type(e).__name__}: {e}。移す先: {winpath(dst)}。続くときの対処: PDFを開いているソフトを閉じる',
                # 区分は「注意」
                区分='注意',
                # 工程は「移動」
                工程='移動',
                # 対象は元のPDFの名前
                対象=os.path.basename(path),
                # 出来事の種類は move_fail
                ev='move_fail',
                # プログラムが読む記録に、移す先の場所も入れる
                dst=dst,
                # プログラムが読む記録の trace に、失敗の道筋（どの行で起きたか）を入れる（traceback.format_exception は例外の道筋を行ごとの文字の一覧にする関数。''.join でつなげて1つの文字にする）
                trace=''.join(traceback.format_exception(e)),
            # 記録の呼び出しの閉じかっこ
            )
        # 移せなかったので False を返す（呼んだ側が覚えておき、次の回にもう一度移す）
        return False
```

====

## (12) karimen/watch/base/roster_daily.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

選手名簿の「毎朝の入れ替え係」です。見張りがくり返しの頭で毎回 tick を呼ぶと、次のことをします。

・毎日決まった時刻（既定 05:00）を過ぎたら、名簿づくり（data/make_roster.py）を別の処理として裏で動かす。読み取りは止めない。同じ時刻に、落ちたときの記録を今日の名前で開き直し、古い記録を消す
・名簿づくりが終わったら、結果（作った・材料が新しくないので前のまま・失敗）を記録に出す
・名簿.csv が置き換わっていたら読み直して入れ替える。読めなければ前の名簿のまま使い、「注意」を出す
・名簿.csv が無くなっていたら、1日1回「注意」を出す
・名簿が古すぎる（既定3日より前に作った）ときは、1日1回「注意」を出す（新しい選手が名簿に無いと、その行は人に回るため）

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

【クラス RosterDaily】寿命：起動から終わりまで（loop.py の Watcher.run が1つ作り、startup.py の prepare_roster にも渡す）

| 持つ物 | 中身 |
|:--|:--|
| cfg・rec | 見張りの設定（名簿の場所・毎日の更新時刻・台帳フォルダ）と記録 |
| job | 動いている名簿づくり（処理, 記録ファイル）。無ければ None |
| sched | 名簿づくりを始めた日（その日の定時の分は済み） |
| bad | 読めなかった名簿の更新時刻（同じ名簿の「読めない」を2回出さない） |
| old | 名簿が古いと出した日 |
| gone | 名簿のファイルが無いと出した日 |
| started | 最後に名簿づくりを始めた時刻（かかった秒を数える） |

| 関数 | すること | 副作用 |
|:--|:--|:--|
| start() | 名簿づくりを別の処理として始める（終わりは待たない） | 名簿づくり_日付.txt を開いて出力をそこへ。別の処理を1つ起こす |
| finish(job) | 終了コードで結果を記録に出す（0＝作った ev=roster_made、3＝前のまま ev=roster_same、それ以外＝失敗 ev=roster_fail） | 記録ファイルを閉じる |
| note(roster)（スタティックメソッド） | 「選手何人・現役何人・日時に作成」の文を返す | なし |
| tick(roster, judge) | 毎回の確かめ（上の一覧のとおり） | 名簿の読み直し、照合の控えを空にする（judge.forget）、記録、古い記録の削除。整理番号のマスタ（あっせんの表）のファイルが置き換わっていれば読み直して記録（mediation_log.reload_if_changed。読めなかったファイルの更新時刻は med_bad に覚え、知らせは1回だけ。2026-10-22） |

関数（クラスの外）
・count(path)：作り直した名簿.csv の（選手の人数, 現役の人数, 数えられなかった理由）を返す。名簿づくりの記録に人数を出すためだけに数える。副作用なし。開けない・読めない・CSV の形が崩れているときは、2026-10-19 から try / except でなく common/catch.py の catch でその3種類だけを受け止め、0人・0人と理由を返す

### コードの全部の行（上から順に）

このファイルの 140行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み）】（1〜20行目）

```python
# ファイルの説明の1行目。選手名簿の毎日の作り直し（2026-10-09 に loop.py から分け、2026-10-10 に RosterDaily にまとめた）
"""選手名簿の毎日の作り直し（2026-10-09 見張りの起動と繰り返し（watch/loop.py）から分けた。2026-10-10 RosterDaily にまとめた）。
# 説明の2行目。名簿づくり data/make_roster.py を別の処理として動かし、終わったら読み直す。古すぎる名簿は記録に出す
名簿づくり data/make_roster.py を別の処理として動かし、終わったら読み直す。古すぎる名簿は記録に出す"""

# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の4行を読み込む（行末のメモのとおり、動かすときは読み込まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # TextIO（文字を書くファイル）の型の印
    from typing import TextIO
    # 名簿のクラス Roster（型の注釈だけに使う）
    from data.roster import Roster
    # 照合の入口のクラス Judge（型の注釈だけに使う）
    from judge.result import Judge
    # 見張りの設定のクラス WatchConfig（型の注釈だけに使う）
    from watch.base.config import WatchConfig

# os（ファイルやフォルダの場所を扱う部品）を読み込む（import：別の部品をこのファイルで使えるようにすること）
import os
# csv（CSV を読み書きする部品）を読み込む
import csv
# sys（いま動いている Python の場所などを扱う部品）を読み込む
import sys
# time（待つ・時刻を数える部品）を読み込む
import time
# datetime（日付と時刻を扱う部品）を読み込む
import datetime
# subprocess（別のプログラムを動かす部品）を読み込む
import subprocess
# 失敗を受け止める catch（loguru の logger.catch を、記録の細かさ0で包んだ物。指定した種類の失敗だけを受け止める）を、common/catch.py から読み込む（2026-10-19。名簿の人数を数える count で使う）
from common.catch import catch
# 同じ土台の log.py から、記録を書く Recorder と、場所を Windows の書き方に直す winpath を読み込む
from watch.base.log import Recorder, winpath
# 整理番号のマスタ（あっせんの表）の読み直しを記録に出す mediation_log.py を読み込む（2026-10-22 あっせんの表で整理番号を照らすため）
from watch import mediation_log  # 整理番号のマスタ（あっせんの表）の読み直しの記録（2026-10-22）
```

【クラス RosterDaily（名簿の毎日の作り直し）と、その関数 __init__】（23〜42行目）

```python
# 名簿の毎日の作り直しのクラス RosterDaily の始まり（クラス：値と関数をひとまとめにした型）
class RosterDaily:
    # クラスの説明の1行目。名簿づくりを別の処理として動かし、終わったら読み直す。寿命は起動から終わりまで
    """選手名簿の毎日の作り直し（名簿づくり data/make_roster.py を別の処理として動かし、終わったら読み直す）。寿命：起動から終わりまで
    # 説明：cfg は見張りの設定（名簿の場所・毎日の更新時刻・台帳フォルダ）。rec は記録（古い記録は名簿の作り直しと同じ時刻に消す）
    ・cfg：見張りの設定（名簿の場所・毎日の更新時刻・台帳フォルダ）。rec：記録（古い記録は名簿の作り直しと同じ時刻に消す）
    # 説明：job は動いている名簿づくり（処理, 記録ファイル）の組。無ければ None
    ・job：動いている名簿づくり (処理, 記録ファイル)。無ければ None
    # 説明：sched は名簿づくりを始めた日（その日の定時の分は済み）
    ・sched：名簿づくりを始めた日（その日の定時の分は済み）
    # 説明：bad は読めなかった名簿の更新時刻（同じ名簿の「読めない」を2回出さない）
    ・bad：読めなかった名簿の更新時刻（同じ名簿の読めない知らせを2回出さない）
    # 説明：old は名簿が古いと記録に出した日（1日1回だけ出す）。「"""」で説明が閉じる
    ・old：名簿が古いと記録に出した日（1日1回だけ出す）"""

    # 物を作るときに1回だけ動く関数 __init__ の始まり。cfg（見張りの設定）と rec（記録）を受け取る
    def __init__(self, cfg: 'WatchConfig', rec: Recorder) -> None:
        # 関数の説明の1行。設定と記録を覚え、名簿づくりの段取りの印を空にする
        """設定と記録を覚え、名簿づくりの段取りの印を空にする（属性の意味はクラスの説明）"""
        # 見張りの設定を覚える（self. の付いた名前は、この物が持ち続ける値）
        self.cfg = cfg
        # 記録を覚える
        self.rec = rec
        # 動いている名簿づくり。はじめは無し（None）。型は（動いている処理, 記録ファイル）の組
        self.job: tuple[subprocess.Popen[bytes], TextIO] | None = None
        # 名簿づくりを始めた日。はじめは無し
        self.sched: datetime.date | None = None
        # 読めなかった名簿の更新時刻。はじめは 0
        self.bad = 0.0
        # 名簿が古いと記録に出した日。はじめは無し
        self.old: datetime.date | None = None
        # 名簿のファイルが見つからないと記録に出した日。はじめは無し（1日1回だけ出すため）
        self.gone: datetime.date | None = None
        # 最後に名簿づくりを始めた時刻（秒）。はじめは 0。終わったときに、かかった秒を数えるのに使う
        self.started = 0.0
        # 読めなかった整理番号のマスタのファイルの更新時刻の控え（場所 → 時刻）。同じファイルが読めない知らせを2回出さないため（2026-10-22）
        self.med_bad: dict[str, float] = {}  # 読めなかった整理番号のマスタの更新時刻（同じファイルの読めない知らせを2回出さない。2026-10-22）
        # あっせんの表が無い・古いと記録に出した日（1日1回だけ出すため。2026-10-26）
        self.med_old: datetime.date | None = None  # 整理番号のマスタが無い・古いと記録に出した日（1日1回だけ出す。2026-10-26）
```

【クラス RosterDaily の関数 start（名簿づくりを始める）】（44〜48行目）

```python
    # 関数 start の始まり。（動いている処理, 記録ファイル）の組を返す
    def start(self) -> 'tuple[subprocess.Popen[bytes], TextIO]':
        # 関数の説明の1行。名簿づくりを別の処理として始める。終わるのは待たない
        """名簿づくり（data/make_roster.py）を別の処理として始める。終わるのは待たない。(処理, 記録ファイル) を返す"""
        # 台帳フォルダの中の「名簿づくり_今日の日付.txt」を足す形（'a'）で開く。名簿づくりの画面の出力をここに書く
        lf = open(os.path.join(self.cfg.book_dir, f'名簿づくり_{datetime.date.today():%Y%m%d}.txt'), 'a', encoding='utf-8')
        # 始めた時刻を覚える（time.time() は今の時刻を秒の数で返す）
        self.started = time.time()
        # 名簿づくりを別の処理として動かし（subprocess.Popen は別のプログラムを始めて、終わるのを待たない関数）、その処理と記録ファイルを返す。動かすのは今と同じ Python（sys.executable）で「-m data.make_roster 設定.json の場所」。出力とエラーの出力は両方とも記録ファイルへ。動かす場所はプログラムの置き場
        return subprocess.Popen([sys.executable, '-m', 'data.make_roster', self.cfg.conf_path], stdout=lf, stderr=subprocess.STDOUT, cwd=self.cfg.here), lf
```

【クラス RosterDaily の関数 finish（終わった名簿づくりの結果を記録に出す）】（50〜78行目）

```python
    # 関数 finish の始まり。job（終わった名簿づくりの組）を受け取る
    def finish(self, job: 'tuple[subprocess.Popen[bytes], TextIO]') -> None:
        # 関数の説明の1行。終わった名簿づくりの結果を記録に出す
        """終わった名簿づくりの結果を記録に出す"""
        # 名簿づくりの終了コード（0＝作った・3＝材料が新しくない・それ以外＝失敗。data/make_roster.py の決まり）を rc に入れる
        rc = job[0].returncode
        # 記録ファイルを閉じる
        job[1].close()
        # かかった秒（始めた時刻から今まで）を小数1桁に丸める
        sec = round(time.time() - self.started, 1)
        # 終了コードが 0（名簿を作った）なら
        if rc == 0:
            # 作った名簿.csv の人数を数える（選手の人数, 現役の人数, 数えられなかった理由）
            n, act, why = count(self.cfg.roster_file)
            # 「正常」の記録を1件出す。ここから記録の中身
            self.rec.log(
                # 数えられたら「名簿を作り直した（選手何人・現役何人・何秒）」、数えられなければ「名簿を作り直した（何秒。人数は数えられなかった: 理由）」
                f'名簿を作り直した（選手{n}人・現役{act}人・{sec:.1f}秒）' if why is None else f'名簿を作り直した（{sec:.1f}秒。人数は数えられなかった: {why}）',
                # 工程は「名簿」
                工程='名簿',
                # 対象は空（PDFの話ではないので）
                対象='',
                # 出来事の種類は roster_made
                ev='roster_made',
                # プログラムが読む記録に、終了コードも入れる
                rc=rc,
                # 選手の人数も入れる
                rows=n,
                # 現役の人数も入れる
                active=act,
                # かかった秒も入れる
                sec=sec,
            # 記録の呼び出しの閉じかっこ
            )
        # 終了コードが 3（材料が新しくない）なら
        elif rc == 3:
            # 「名簿の材料が新しくないので、名簿は前のまま使う（問題なし）」を「正常」で記録に出す
            self.rec.log(f'名簿の材料が新しくないので、名簿は前のまま使う（問題なし・{sec:.1f}秒）', 工程='名簿', 対象='', ev='roster_same', rc=rc, sec=sec)
        # それ以外（失敗）なら
        else:
            # 「異常」の記録を1件出す。ここから記録の中身
            self.rec.log(
                # 文：名簿づくりに失敗した、名簿は前のまま使う（読み取りは続ける）、対処は「名簿づくり_日付.txt」を見る（場所は Windows の書き方）
                f'名簿づくりに失敗した（{sec:.1f}秒）。名簿は前のまま使う（読み取りは続ける）。対処: {winpath(self.cfg.book_dir)}\\名簿づくり_{datetime.date.today():%Y%m%d}.txt を見る',
                # 区分は「異常」
                区分='異常',
                # 工程は「名簿」
                工程='名簿',
                # 対象は空
                対象='',
                # 出来事の種類は roster_fail
                ev='roster_fail',
                # 終了コードも入れる
                rc=rc,
                # かかった秒も入れる
                sec=sec,
            # 記録の呼び出しの閉じかっこ
            )
```

【クラス RosterDaily の関数 note（名簿の要約）】（80〜83行目）

```python
    # 下の関数をスタティックメソッドにする印（物の持つ値を使わない関数。self を受け取らない）
    @staticmethod
    # 関数 note の始まり。roster（名簿）を受け取り、要約の文字を返す
    def note(roster: 'Roster') -> str:
        # 関数の説明の1行。選手の人数・現役の人数・作成日時
        """記録に出す名簿の要約（選手の人数・現役の人数・作成日時）"""
        # 「選手何人・現役何人・2026-10-10 05:00に作成」の形の文字を返す。作成日時は、名簿.csv の更新時刻（秒の数）を日時に直した物
        return f'選手{roster.rows}人・現役{roster.n_active}人・{datetime.datetime.fromtimestamp(roster.mtime):%Y-%m-%d %H:%M}に作成'
```

【クラス RosterDaily の関数 tick（毎回の見張りの頭で呼ぶ）】（85〜127行目）

```python
    # 関数 tick の始まり。roster（名簿）と judge（照合の入口）を受け取る
    def tick(self, roster: 'Roster', judge: 'Judge') -> None:
        # 関数の説明の1行。名簿づくりの終わりを拾う・定時に名簿づくりを始める（落ちたときの記録の開き直しと古い記録の片付けも）・置き換わった名簿を読み直す・古すぎる名簿を記録に出す
        """毎回の見張りの頭で呼ぶ：名簿づくりの終わりを拾う・定時に名簿づくりを始める（落ちたときの記録の開き直しと古い記録の片付けも）・置き換わった名簿を読み直す・古すぎる名簿を記録に出す"""
        # 名簿づくりが動いていて、もう終わっていれば（poll() は終わっていれば終了コード、まだなら None を返す）
        if self.job and self.job[0].poll() is not None:
            # 結果を記録に出す
            self.finish(self.job)
            # 動いている名簿づくりを「無し」に戻す
            self.job = None
        # 今日の日付を today に入れる
        today = datetime.date.today()
        # 名簿づくりが動いておらず、今日の分をまだ始めておらず、今の時刻（時:分 の文字）が毎日の更新時刻以後なら（「05:00」のような同じ形の文字は、そのまま大小を比べられる）
        if self.job is None and self.sched != today and datetime.datetime.now().strftime('%H:%M') >= self.cfg.roster_time:
            # 名簿づくりを始める（終わるのは待たない）
            self.job = self.start()
            # 今日の分は始めた、と覚える
            self.sched = today
            # 落ちたときの記録を今日の名前で開き直す（行末のメモのとおり、開いたままの古いファイルを下の片付けが消しにいかないように）
            self.rec.open_crash_file()  # 落ちたときの記録を今日の名前で開き直す（2026-10-10。開いたままの古いファイルを、下の片付けが消しにいかないように）
            # 古い記録を消す（名簿の作り直しと同じ時刻）
            self.rec.cleanup()  # 古い記録を消す（名簿の作り直しと同じ時刻）
        # 名簿.csv が無く、今日まだそれを記録に出していなければ
        if not os.path.exists(self.cfg.roster_file) and self.gone != today:
            # 今日出した、と覚える
            self.gone = today
            # 「注意」の記録を1件出す。ここから記録の中身
            self.rec.log(
                # 文：名簿のファイルが見つからないので、前に読んだ名簿のまま使う、対処は名簿づくりの記録と名簿のフォルダを見る
                f'名簿のファイルが見つからないので、前に読んだ名簿のまま使う: {winpath(self.cfg.roster_file)}。対処: 名簿づくりの記録（名簿づくり_日付.txt）と、名簿のフォルダを見る',
                # 区分は「注意」
                区分='注意',
                # 工程は「名簿」
                工程='名簿',
                # 対象は空
                対象='',
                # 出来事の種類は roster_gone
                ev='roster_gone',
            # 記録の呼び出しの閉じかっこ
            )
        # 名簿.csv が前に読んだ後で置き換わっていれば（更新時刻が違えば）
        if roster.changed(self.cfg.roster_file):
            # 今の名簿.csv の更新時刻を mt に入れる
            mt = os.path.getmtime(self.cfg.roster_file)
            # 名簿を読み直し、読めたら
            if roster.reload(self.cfg.roster_file):
                # 照合の途中の結果の控えを空にする（名簿を入れ替えたので）
                judge.forget()  # 照合の途中の結果の控えを空にする（名簿を入れ替えたので）
                # 「新しい名簿に入れ替えた（要約）」を記録に出す
                self.rec.log(f'新しい名簿に入れ替えた（{self.note(roster)}）', 工程='名簿', 対象='', ev='roster_reload')
            # 読めなかったとき、この更新時刻の名簿をまだ「読めない」と出していなければ
            elif mt != self.bad:
                # この更新時刻を覚える（同じ名簿で2回出さない）
                self.bad = mt
                # 「新しい名簿が読めないので、前の名簿のまま使う。理由」を「注意」で記録に出す
                self.rec.log(f'新しい名簿が読めないので、前の名簿のまま使う。理由: {roster.error}', 区分='注意', 工程='名簿', 対象='', ev='roster_reload_fail')
        # 名簿と同じく、整理番号のマスタのファイルが置き換わっていれば読み直し、読めた・読めないを記録に出す（mediation_log.py。2026-10-22 あっせんの表で整理番号を照らすため）
        mediation_log.reload_if_changed(self.rec, judge.mediation, self.med_bad)  # 名簿と同じく、置き換わった整理番号のマスタを読み直す（2026-10-22）
        # 2026-10-26 置き換わった DB の予定表も読み直す（毎朝の名簿づくりがバックアップから作り直す。起動のときの名簿づくりの後もここで拾う）
        # 置き換わった DB の予定表を読み直す（mediation_log.py の schedule_reload_if_changed。行のすぐ上のとおり 2026-10-26）
        mediation_log.schedule_reload_if_changed(self.rec, judge)
        # 今日まだ出しておらず、名簿づくり（バックアップからのあっせんの書き出しも作る）が動いていなければ（起動の日は、書き出しが終わってから見る。2026-10-26）
        if self.med_old != today and self.job is None:  # 名簿づくり（あっせんの書き出しも作る）が終わってから、無い・古いを1日1回知らせる（2026-10-26）
            # 今日は出した、と覚える
            self.med_old = today
            # あっせんの表が無い・名簿と同じ日数より古ければ「注意」で1行出す（mediation_log.py の stale）
            mediation_log.stale(self.rec, judge.mediation, self.cfg.roster_old_days, time.time())
        # 今日まだ出しておらず、名簿の作成から「名簿が古いと知らせる日数」（1日＝86400秒）より長くたっていれば
        if self.old != today and time.time() - roster.mtime > self.cfg.roster_old_days * 86400:
            # 今日出した、と覚える
            self.old = today
            # 「注意」の記録を1件出す。ここから記録の中身
            self.rec.log(
                # 文：名簿が何日以上古い（要約）、新しい選手が名簿に無いと人に回る、対処は名簿づくりの記録を見る（:g は 3.0 を「3」と出す書き方）
                f'名簿が{self.cfg.roster_old_days:g}日以上古い（{self.note(roster)}）。新しい選手が名簿に無いと人に回る。対処: 名簿づくりの記録（名簿づくり_日付.txt）を見る',
                # 区分は「注意」
                区分='注意',
                # 工程は「名簿」
                工程='名簿',
                # 対象は空
                対象='',
                # 出来事の種類は roster_old
                ev='roster_old',
            # 記録の呼び出しの閉じかっこ
            )
```

【関数 count（作り直した名簿の人数を数える）】（130〜140行目）

```python
# 関数 count の始まり。名簿.csv の場所を受け取り、（選手の人数, 現役の人数, 数えられなかった理由）を返す
def count(path: str) -> tuple[int, int, str | None]:
    # 関数の説明の1行。数えられたら理由は None
    """作り直した名簿.csv の (選手の人数, 現役の人数, 数えられなかった理由) を返す。数えられたら理由は None。"""
    # 受け止めた失敗を入れる空の一覧 caught を作る（BaseException：すべての例外の親）
    caught: list[BaseException] = []
    # 名簿の行の一覧 rows を、先に空の一覧で用意しておく（読む途中で失敗しても rows という名前が必ずある形にするため）
    rows: list[dict[str, str]] = []
    # ここから下の2行の、開けない（OSError）・文字の形が読めない（ValueError）・CSV の形が崩れている（csv.Error）の3種類の失敗を受け止めて caught に足す。with は、下の字下げした行を、catch の仕掛けの中で動かす書き方（行末のとおり、2026-10-19 に try/except をなくした）
    with catch((OSError, ValueError, csv.Error), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 名簿.csv を BOM 付きの形で開く（with：抜けるときに必ず閉じる書き方）
        with open(path, encoding='utf-8-sig', newline='') as f:
            # 全部の行を「列の名前 → 値」の辞書にして一覧にする
            rows = list(csv.DictReader(f))
    # 受け止めた失敗があれば（一覧が空でなければ）
    if caught:
        # 最初に受け止めた失敗を e に入れる
        e = caught[0]
        # 0人・0人と、理由（失敗の種類と中身）を返す
        return 0, 0, f'{type(e).__name__}: {e}'
    # 行の数、「現役」の列が 1 の行の数、理由なし（None）を返す（True を足し算すると1として数えられるので、sum で数を数えられる。現役の数え方は data/roster.py と同じ）
    return len(rows), sum((r.get('現役') or '').strip() == '1' for r in rows), None
```

====

## (13) karimen/watch/intake_health.py

［コード・試験で確かめた］（移す前の intake.py（版 70f4c8c）の _check_slow・check_memory と、このファイルの2つの関数が一字一句同じことを、git で比べて確かめた。動きの試験は tests/test_intake.py の test_q3_slow_pdf_warns・test_q3_memory_warns_once_per_crossing）

### 何のためのファイルか（素人向け）

見張りの「体調の見張り係」です。PDFを1本読み終えたとき（と、未分類フォルダを1回見るたび）に、次の2つが目安を超えていないかを見て、超えていれば記録に「注意」を出します。

・PDF1本の読み取りにかかった秒：設定.json の「1本の時間の注意_秒」（既定300秒）を超えたら「注意」。対処として、ほかの重い処理が動いていないか・空きメモリを確かめ、記録_日付.jsonl を開発者に渡す、と書く
・見張りの使用メモリ：設定.json の「見張りのメモリの注意_MB」（既定3600MB）を超えたら「注意」。上限（4500MB。超えると見張りが止められる）も文に出す。2026-11-04 から、見張りは手が空いた回に「見張りの起動し直し_MB」（既定2048MB）を超えていれば自分で起動し直すので、文にはそのことと、それでも続くときの対処（PDFを読んでいない間に、画面を閉じて起動.bat で起動し直し、記録_日付.jsonl を開発者に渡す）を書く（前は、人に起動し直しを頼む文だった）。超えている間は1回だけ出し、目安以下に戻ったら、また超えたときに出す

2026-11-04 から、見張りが自分で終わって起動し直してよいかを決める関数 recycle_why もここに置いています。起動し直すのは、使用メモリが「見張りの起動し直し_MB」を超えたうえで、止めても置けない物が残らない回（何も読んでいない・書き込み途中や開けなかったPDFが無い・読込済へ移せていないPDFが無い・台帳に書けていない行が無い・置けていない結果が無い・名簿の作り直しが走っていない）だけです。紙を読むたびにメモリが積み上がって減らず、長く回すと上限に届くためです。

中身は前は intake.py にありました。2026-10-19 に、intake.py の try / except をなくして記録を足すと intake.py が350行を超えるため、中身を変えずにこのファイルへ移しました。intake.py の Intake がここの IntakeHealth を受け継いで（受け継ぐ：ほかのクラスの関数を、自分の関数として使えるようにすること）、今までどおり self._check_slow・self.check_memory の名前で呼びます。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数

| 名前 | 中身 | 使う所 |
|:--|:--|:--|
| MEM_LIMIT_MB | 4500。見張りのメモリの上限（MB）。起動.bat が見張りを動かすときの safe.sh の上限 4500M と同じ値（tests/e2e.py の行末のメモ「本番の起動.bat と同じ safe.sh 4500M」）。記録の文に出すだけ。intake.py も読み込んでいる | check_memory |

関数（クラスの外。2026-11-04 足した）

| 関数 | 入力 → 出力 | 副作用 |
|:--|:--|:--|
| recycle_why(ws, ledger, proc, daily, used_gb, limit_mb) | 未分類を見る物（Intake）・台帳（Ledger）・PDF1本を読む物（PdfProcessor）・名簿の毎日の作り直し（RosterDaily）・今の使用メモリ（GB か None）・目安（MB）→ 起動し直してよければ「メモリが多いので起動し直す（nMB・目安 nMB）」の文、だめなら None | なし（見るだけ）。目安が 0・使用メモリが分からない・目安以下なら None。ws.did（この回に読んだ）・ws.pending（書き込み途中かを確かめているPDF）・ws.to_move（読込済へ移せていないPDF）・ws.unopened（開けなかったPDF）・ledger.pending（台帳に書けていない行）・proc.pending_out（置けていない結果）・daily.job（名簿の作り直しが走っている）のどれかがあれば None。loop.py の Watcher.run が繰り返しの1回ごとに、待つ前に呼ぶ |

【クラス IntakeHealth】このクラスだけで物は作らない。intake.py の Intake が受け継ぎ、寿命は Intake と同じ（起動から終わりまで）

| 持つ物 | 中身 |
|:--|:--|
| cfg・rec・mem_over | 型の注釈だけ。値は受け継いだ Intake が持つ（cfg：見張りの設定。rec：記録。mem_over：使用メモリが目安を超えていると、もう出したか。Intake の __init__ で False にする） |

| 関数 | すること | 副作用 |
|:--|:--|:--|
| _check_slow(sec) | PDF1本の秒が目安（cfg.slow_pdf_sec）を超えたら「注意」（ev=slow_pdf。秒と目安も入れる）を出す | 記録だけ。Intake._finished が読み終えるたびに呼ぶ |
| check_memory() | 見張りの使用メモリ（base/log.py の mem_used_gb。/proc/self/status の VmRSS＝実際に使っているメモリ）が目安（cfg.mem_warn_mb）を超えたら「注意」（ev=mem_high。MB と目安も入れる。文には、手が空いた回に cfg.recycle_mb を超えていれば自分で起動し直すことと、続くときの対処を書く。2026-11-04）を出す。使用メモリが分からないときは何もしない | mem_over を変える（超えたら True。目安以下なら False）。Intake.scan_once が毎回（生存.txt を書き、移せなかったPDFを移し直した後）、Intake._finished が読み終えるたびに呼ぶ |

【失敗の受け止め方】
・このファイルには失敗の受け止め（catch）は無い。使用メモリが分からないときは、mem_used_gb が None を返すので、何もせずに終わる

### コードの全部の行（上から順に）

このファイルの 76行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み・定数）】（1〜15行目）

```python
# ファイルの説明の1行目。見張りの処理の重さの注意（PDF1本の秒・使用メモリ）。Intake が受け継いで使う
"""見張りの処理の重さの注意（PDF1本の秒・使用メモリ）。Intake が受け継いで使う。
# 説明の2行目。2026-10-19 に intake.py の Intake から、中身を変えずに移した（try/except をなくして記録を足すと、intake.py が350行を超えるため）。行の終わりの """ で説明の文が閉じる
2026-10-19 watch/intake.py の Intake から、中身を変えずに移した（try/except をなくして記録を足すと、intake.py が350行を超えるため）"""

# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印（import：別の部品をこのファイルで使えるようにすること）
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の6行を読み込む（行末のメモのとおり、動かすときは読み込まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # 見張りの設定の WatchConfig（型の注釈だけに使う）
    from watch.base.config import WatchConfig
    # 台帳の Ledger（型の注釈だけに使う。2026-11-04 下の recycle_why が、台帳に書けていない行を見るため）
    from watch.base.ledger import Ledger
    # 記録を書く Recorder（型の注釈だけに使う）
    from watch.base.log import Recorder
    # 名簿の毎日の作り直しの RosterDaily（型の注釈だけに使う。2026-11-04 下の recycle_why が、名簿の作り直しが走っているかを見るため）
    from watch.base.roster_daily import RosterDaily
    # 未分類フォルダを1回見る Intake（型の注釈だけに使う。2026-11-04 下の recycle_why が、読んだか・置けていないPDFを見るため）
    from watch.intake import Intake
    # PDF1本の処理の PdfProcessor（型の注釈だけに使う。2026-11-04 下の recycle_why が、置けていない結果を見るため）
    from watch.process_pdf import PdfProcessor
# 記録の部品 log.py を、sysinfo という別の名前で読み込む（使用メモリを調べるのに使う。as は別の名前を付ける書き方）
from watch.base import log as sysinfo  # 使用メモリ（記録に出す）

# 見張りのメモリの上限（MB）。起動.bat の safe.sh の 4500M と同じ値で、超えると止められる。ここでは記録の文に出すだけ
MEM_LIMIT_MB = 4500
```

【関数 recycle_why（見張りが自分で終わって起動し直してよいか。2026-11-04 足した）】（18〜30行目）

```python
# 関数 recycle_why の始まり。未分類を見る物 ws・台帳 ledger・PDF1本を読む物 proc・名簿の毎日の作り直し daily・今の使用メモリ used_gb（GB。分からなければ None）・目安 limit_mb（MB）・起動してから1本でも読んだか read_any を受け取り、起動し直してよければ訳の文、だめなら None を返す
def recycle_why(ws: 'Intake', ledger: 'Ledger', proc: 'PdfProcessor', daily: 'RosterDaily', used_gb: float | None, limit_mb: float, read_any: bool) -> str | None:
    # 関数の説明の1行。見張りが自分で終わって起動し直してよいときだけ、記録に出す訳の文を返す。だめなら None
    """見張りが自分で終わって起動し直してよいときだけ、記録に出す訳の文を返す。だめなら None（2026-11-04）"""
    # 2026-11-04 起動し直すのは、メモリが目安を超えたうえで、止めても置けない物が残らない回だけ（何も読んでいない・書き込み途中・読込済へ移せていない・
    # 開けなかったPDFが無い・台帳に書けていない行が無い・置けていない結果が無い・名簿の作り直しが走っていない）
    # 目安が 0（起動し直さない設定）か、使用メモリが分からないか、使用メモリ（GB を 1024 倍して MB にした物）が目安以下なら
    if not limit_mb or used_gb is None or used_gb * 1024 <= limit_mb:
        # 起動し直さない（None を返す）
        return None
    # 2026-11-04 起動してから1本も読んでいなければ起動し直さない（メモリは紙を読んで増えるので、起動し直しても減らない。
    # 起動直後のメモリが目安を超えている設定・部品のときに、何も読まない回のたびに起動し直しが続くのを止める）
    # 起動してから1本も読んでいなければ
    if not read_any:
        # 起動し直しても減らないので、起動し直さない（None を返す）
        return None
    # この回に何か読んだ・書き込み途中のPDFがある・読込済へ移せていないPDFがある・開けなかったPDFがある・台帳に書けていない行がある・置けていない結果がある・名簿の作り直しが裏で走っている、のどれかなら
    if ws.did or ws.pending or ws.to_move or ws.unopened or ledger.pending or proc.pending_out or daily.job is not None:
        # 止めると置けない物が残るので、起動し直さない（None を返す）。次の手が空いた回にもう一度見る
        return None
    # 起動し直してよい。記録に出す訳の文（今の使用メモリの MB の整数と目安）を返す。:.0f は小数を付けずに出す書き方、:g は余計な 0 を付けずに数を出す書き方
    return f'メモリが多いので起動し直す（{used_gb * 1024:.0f}MB・目安 {limit_mb:g}MB）'
```

【クラス IntakeHealth と、持つ物の型】（33〜38行目）

```python
# 処理の重さの注意のクラス IntakeHealth の始まり（クラス：値と関数をひとまとめにした型）。intake.py の Intake が受け継ぐ
class IntakeHealth:
    # クラスの説明の1行。PDF1本の秒と見張りの使用メモリが目安を超えたら「注意」を出す。cfg・rec・mem_over は受け継いだ Intake が持つ
    """PDF1本の秒と見張りの使用メモリが目安を超えたら「注意」を出す。cfg・rec・mem_over は受け継いだ Intake が持つ"""

    # cfg は見張りの設定（WatchConfig）だ、という型の注釈だけ（値は入れない。値は Intake が入れる）
    cfg: 'WatchConfig'
    # rec は記録（Recorder）だ、という型の注釈だけ
    rec: 'Recorder'
    # mem_over は True か False だ、という型の注釈だけ（bool：True か False の型）
    mem_over: bool
```


【クラス IntakeHealth の関数 _check_slow（1本の時間の注意）】（40〜51行目）

```python
    # 関数 _check_slow の始まり。かかった秒 sec を受け取る。名前の頭の「_」は、クラスの中だけで使う関数の目印
    def _check_slow(self, sec: float) -> None:
        # 関数の説明の1行。PDF1本の秒が目安（設定の「1本の時間の注意_秒」）を超えたら「注意」を出す
        """PDF1本の秒が目安（設定の「1本の時間の注意_秒」）を超えたら「注意」を出す（2026-10-10）"""
        # 目安以下なら
        if sec <= self.cfg.slow_pdf_sec:
            # 何もせずに終わる
            return
        # 「注意」の記録を出す。ここから記録の中身
        self.rec.log(
            # 文：PDF1本の読み取りに何秒かかった（目安を超えた）、続くときの対処（ほかの重い処理・空きメモリを確かめ、記録_日付.jsonl を開発者に渡す）。:g は余計な 0 を付けずに数を出す書き方
            f'PDF1本の読み取りに{sec:.1f}秒かかった（目安 {self.cfg.slow_pdf_sec:g}秒を超えた）。続くときの対処: ほかの重い処理が動いていないか・空きメモリを確かめ、記録_日付.jsonl を開発者に渡す',
            # 区分は「注意」
            区分='注意',
            # 工程は「完了」
            工程='完了',
            # 出来事の種類は slow_pdf
            ev='slow_pdf',
            # かかった秒も入れる
            sec=sec,
            # 目安の秒も入れる
            limit=self.cfg.slow_pdf_sec,
        # 記録の呼び出しの閉じかっこ
        )
```

【クラス IntakeHealth の関数 check_memory（使用メモリの注意）】（53〜76行目）

```python
    # 関数 check_memory の始まり
    def check_memory(self) -> None:
        # 関数の説明の1行。見張りの使用メモリ（RSS：実際に使っているメモリ）が目安（設定の「見張りのメモリの注意_MB」）を超えたら「注意」を出す
        """見張りの処理の使用メモリ（RSS）が目安（設定の「見張りのメモリの注意_MB」）を超えたら「注意」を出す（2026-10-10）。"""
        # 見張りの使用メモリ（GB）を調べる
        gb_ = sysinfo.mem_used_gb()
        # 分からなければ
        if gb_ is None:
            # 何もせずに終わる
            return
        # MB に直す（1GB＝1024MB）
        mb = gb_ * 1024
        # 目安以下なら
        if mb <= self.cfg.mem_warn_mb:
            # 「超えていない」に戻す
            self.mem_over = False
            # 終わる
            return
        # もう「超えている」と出していれば
        if self.mem_over:
            # 出し続けずに終わる
            return
        # 「超えている」と覚える
        self.mem_over = True
        # 「注意」の記録を出す。ここから記録の中身
        self.rec.log(
            # 文：見張りの使用メモリが多い（何MB、目安、上限。上限を超えると見張りが止められる）。:, は3桁ごとの「,」を付ける書き方
            f'見張りの使用メモリが多い: {mb:.0f}MB（目安 {self.cfg.mem_warn_mb:g}MB・上限 {MEM_LIMIT_MB:,}MB。上限を超えると見張りが止められる）。'
            # 2026-11-04 手が空いた回に見張りが自分で起動し直すようにしたので、人に頼む文を、起動し直しが効いていないときの対処に直した
            # 続き：見張りは手が空いた回に、起動し直しの目安（cfg.recycle_mb）を超えていれば自分で起動し直す、と書く（( ) の中で並べた文字は1つにつながる）
            f'見張りは手が空いた回に、{self.cfg.recycle_mb:g}MB を超えていれば自分で起動し直す（設定の「見張りの起動し直し_MB」）。'
            # 続き：それでも続くときの対処は、PDFを読んでいない間に画面を閉じて起動.bat で起動し直し、記録_日付.jsonl を開発者に渡す
            '続くときの対処: PDFを読んでいない間に、画面を閉じて起動.bat で起動し直し、記録_日付.jsonl を開発者に渡す',
            # 区分は「注意」
            区分='注意',
            # 工程は「見張り」
            工程='見張り',
            # 対象は空
            対象='',
            # 出来事の種類は mem_high
            ev='mem_high',
            # 使用メモリ（MB の整数）も入れる
            mb=round(mb),
            # 目安も入れる
            limit=self.cfg.mem_warn_mb,
        # 記録の呼び出しの閉じかっこ
        )
```


## (14) karimen/watch/page_log.py

［コード・試験で確かめた］

### 何のためのファイルか（素人向け）

PDFを1ページ読むごとに、そのページで何が起きたかを記録（人が読む 記録_日付.txt と、プログラムが読む 記録_日付.jsonl）に書く「記録係」です。PDF1本の処理（process_pdf.py の process）が、1ページ読み終えるたびに呼びます。文そのもの（紙のどこ・機械が何と読んだか・なぜ・紙の何を見るか）は check_text.py が作り、このファイルはその文を記録に書きます。

書くのは次の物です。
・ページの1行目：「場 R 何人 → 確定何人・人が確かめる何人／R番号がどう決まったか／何秒（工程ごとの秒）」。R番号を後ろのページの並びで決めるのを待っている行（確かめ待ち）があれば、最後のページまでは「人が確かめる」に数えず「確かめ待ち何人」と書く（2026-10-17）
・選手の行が無いページの1行と、選手を読み取れないページ（結果に「人が紙を見て打つ」の行を置いたページ）の1行
・ページで1行の理由の文（先頭の行の抜けの疑い・車番の並び・疑いを外したこと）
・人が確かめる行の1行ずつの文
・後ろのページの照合で、前に記録に出したページの確定が増えた（R番号が決まった）・減った（前に確定とした人を人へ戻した）ときの1行。最後のページの後も決まらなかった確かめ待ちの行
・作業フォルダの控え（確かめ読みの控え ページ名.json・行の場所の控え result.csv.rows.json）が読めなかったときの「注意」。理由と、続くときに現場がすること（作業フォルダを開発者に渡す）を文に書き、どこで起きたかの道筋（trace）を残す（2026-10-19。前は確かめ読みの控えが読めなくても、ページの1行目に失敗の種類の名前が出るだけだった）。行の場所の控えの「注意」はPDF1本で1回だけ出し、2ページ以上読めなかったときは、PDFの終わりに「何ページのうち何ページ」の1行を出す（2026-10-19。前は2ページ目から黙っていた）

このファイルは 2026-10-19 に process_pdf.py から分けました。前は PDF1本の処理（PdfProcessor）の中の関数 page_report・row_check・settle_report でしたが、process_pdf.py に失敗の受け止めの記録を足すと350行を超えるため、中身を変えずに、記録（rec）を引数で受け取る関数としてこのファイルへ移しました。その後、同じ日に、控えが読めなかったときの理由・対処・道筋の記録と、読めなかったページの数の1行（note_bad_total）を足しました。

### 開発者向け：中にある物（定数・クラス・関数と、それぞれの寿命・副作用）

定数・クラスは無い。関数が4つ。どれもこのファイルの中に値を覚えない（副作用は、記録を書くことと、渡された控え seen を書き替えることだけ）。

| 関数 | 入力 → 出力 | 副作用 |
|:--|:--|:--|
| page_report(rec, k, N, name, rows, cdir, sec, parts=None, seen=None, md=None) | 記録・何ページ目・全部のページ数・ページの名前・ここまでの結果の行・作業フォルダ・このページの秒・工程ごとの秒・控え・このページをあっせんの表で照らした数（2026-10-22。照らす段が無ければ None） → なし | 記録：ev=page_none（選手の行が無い）・page_unread（選手を読み取れない。注意）・page（ページの1行目）・race_note_bad（確かめ読みの控えが読めない。注意。理由・対処・道筋。2026-10-19）・note_bad（行の場所の控えが読めない。注意。理由・対処・道筋。PDF1本で1回）・page_check（ページの理由の文）・page_mediation（整理番号を表と照らした数・表に載っていない選手。mediation_log.page_lines。2026-10-22）・row_check（下の row_check を呼ぶ）。seen にこのページ（ページ番号・確定の数・確かめ待ちで行を出さなかった車番）を書き、行の場所の控えが読めなかったら _note_bad を1つ足す |
| note_bad_total(rec, seen, N) | 記録・控え・全部のページ数 → なし | seen の _note_bad が2以上なら「注意」（ev=note_bad_total。何ページのうち何ページ）を1行（2026-10-19） |
| row_check(rec, r, real, k, N) | 記録・人が確かめる行・そのページの選手を読み取れた行の全部・ページ番号・全部のページ数 → なし | 「注意」（ev=row_check。文は check_text.row_text）を1行 |
| settle_report(rec, k, N, rows, seen) | 記録・今読んだページの番号・全部のページ数・ここまでの結果の行・控え → なし | 前に出したページの確定が後ろのページの照合で増えたら・減ったら1行（ev=page_settled）。最後のページの後は、確かめ待ちで行を出さなかった行のうち、まだ決まらない行と、R は決まったがほかの理由で人へ回った行を、それぞれ1行（ev=page_check）とその行（row_check）で出す（文は check_text.settle）。seen の確定の数は check_text.settle の中で書き替わる |

【控え seen】寿命：PDF1本の間だけ（process_pdf.py の process が空で作り、page_report・settle_report・note_bad_total に渡す）
・ページの名前 → dict(k=記録に出したときのページ番号, ok=確定の数, waited=確かめ待ちで「人が確かめる行」を出さなかった車番の集まり)
・_note_bad → 行の場所の控えが読めなかったページの数（2026-10-19 から数。前は「出した」の印の True だった）。名前が「_」で始まるので、check_text.settle はページとして見ない

【失敗の受け止め方（2026-10-19）】
・このファイルでは catch を使わない。控えを読む所の受け止めは check_text.py の race_no_note・notes が行い、受け止めた例外を、渡された一覧（errs・nerrs）に足す。このファイルはその一覧を見て、理由・対処・道筋付きの「注意」を出す
・その記録を出す所は with chained(例外): で包む。この中でまた例外が起きたら、その道筋に、控えが読めなかった最初の失敗の道筋をつなぐ
・試験：tests/test_watch_catch_logs.py の test_unreadable_controls_are_logged_with_trace（控えが無い作業フォルダで、ページの1行目は前の文のまま、race_note_bad・note_bad が理由と道筋付きで出る）と test_note_bad_total_counts_pages（3ページとも読めないとき、note_bad は1回だけ、終わりに「3ページのうち3ページ」が出る）

### コードの全部の行（上から順に）

このファイルの 142行を、上から順に一字一句そのまま引用する。「#」で始まる日本語の行が解説で、そのすぐ下の行がコード。コードにもとからある「#」の行（設計のメモ）は、そのまま残している。

【ファイルの頭（説明・読み込み）】（1〜15行目）

```python
# ファイルの説明の1行目。ページごとの記録を書く（1ページの結果の行・人が確かめる行・後ろのページの照合で変わったページの行）。文は check_text.py が作る
"""ページごとの記録を書く（1ページの結果の行・人が確かめる行・後ろのページの照合で変わったページの行。文は watch/check_text.py が作る）。
# 説明の2行目。2026-10-19 に process_pdf.py の PdfProcessor から、中身を変えずに関数として移した（try/except をなくして記録を足すと、process_pdf.py が350行を超えるため）
2026-10-19 watch/process_pdf.py の PdfProcessor から、中身を変えずに関数として移した（try/except をなくして記録を足すと、process_pdf.py が350行を超えるため）"""

# TYPE_CHECKING を読み込む。型を調べる道具が読むときだけ True になる印（import：別の部品をこのファイルで使えるようにすること）
from typing import TYPE_CHECKING

# 型を調べる道具が読むときだけ、下の2行を読み込む（行末のメモのとおり、動かすときは読み込まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # Any（どんな型でもよい）の型の印
    from typing import Any
    # 記録の Recorder（型の注釈だけに使う。関数の入力の rec の型）
    from watch.base.log import Recorder

# traceback（例外がどこで起きたかの道筋を文字にする部品）を読み込む
import traceback
# 受け止めた後に起きた例外に最初の失敗の道筋をつなぐ chained を、common/catch.py から読み込む（2026-10-19）
from common.catch import chained
# 場所を Windows の書き方に直す winpath を読み込む（記録の対処の文に作業フォルダの場所を書くため）
from watch.base.log import winpath
# 人が確かめる文を作るファイル check_text.py を読み込む（中の関数を check_text.名前 で呼ぶ。行末のとおり、紙のどこ・何と読んだか・なぜ・紙の何を見るかの文。2026-10-17）
from watch import check_text  # 人が確かめる文（紙のどこ・何と読んだか・なぜ・紙の何を見るか。2026-10-17）
# R番号の決まり方の文を作る race_no_note を、check_text.py から読み込む（行末のとおり、2026-10-17 に process_pdf.py から check_text.py へ移した。中身は前のまま）
from watch.check_text import race_no_note  # R番号の決まり方の文（2026-10-17 check_text.py へ移した。中身は前のまま）
# あっせんの表で整理番号を照らした数を記録の文にする mediation_log.py を読み込む（2026-10-22 あっせんの表で整理番号を照らすため）
from watch import mediation_log  # 整理番号をマスタ（あっせんの表）と照らした数の文（2026-10-22）
# AI に送る行の決まり _eligible を、ai_target の名前で読み込む（行末のとおり、AI は最後のページで1回なので、途中のページでは AI に送る行を確かめ待ちに数える。2026-10-28）
from judge.ai.parts import _eligible as ai_target  # AI に送る行の決まり（AI は最後のページで1回なので、途中のページでは確かめ待ちに数える。2026-10-28）
```

【関数 _ai_later（最後のページの AI に送る行か）】（20〜24行目。2026-10-28 足した）

```python
# 関数 _ai_later の始まり。r（結果の1行）を受け取り、最後のページの AI の確かめに送る行かを True／False で返す
def _ai_later(r: dict[str, str]) -> bool:
    # 関数の説明の1行。R番号・場名の確かめ待ちの理由が付いていても、それが決まれば送る行なら True（2026-10-28）
    """最後のページの AI の確かめに送る行か。R番号・場名の確かめ待ちの理由が付いていても、それが決まれば送る行なら True（2026-10-28）"""
    # 行の理由のうち、R番号か場名の確かめ待ちの理由（check_text.race_or_venue_wait）を外した残りを集める
    rs = [x for x in check_text.reasons(r) if not check_text.race_or_venue_wait(x)]
    # 残りがあり、R番号が空なら仮に「0」を入れ、理由を残りだけにした写しで、AI に送る行の決まり（ai_target）に当たるかを返す
    return bool(rs) and ai_target(dict(r, R=r.get('R') or '0', 理由=';'.join(rs)))
```

【関数 page_report（1ページごとの記録）】（27〜114行目）

```python
# 関数 page_report の始まり。引数は次の行から1つずつ書く（2026-10-22 md を足して長くなったので、1行に1つずつに分けた）
def page_report(
    # rec：記録
    rec: 'Recorder',
    # k：何ページ目
    k: int,
    # N：全部のページ数
    N: int,
    # name：ページの名前
    name: str,
    # rows：ここまでの結果の行
    rows: list[dict[str, str]],
    # cdir：作業フォルダの所
    cdir: str,
    # sec：このページの秒
    sec: float,
    # parts：工程ごとの秒。省けば None
    parts: dict[str, float] | None = None,
    # seen：このPDFで記録に出したページの控え。省けば None
    seen: 'dict[str, Any] | None' = None,
    # md：このページをあっせんの表で照らした数（照らす段が無ければ None。2026-10-22 あっせんの表で整理番号を照らすため）
    md: 'dict[str, Any] | None' = None,
    # ai_wait：AI の確かめを使う設定か。省けば False（2026-10-28）
    ai_wait: bool = False,
# 引数のかっこの終わり。返す物は無い（None）
) -> None:
    # 関数の説明の1行目。そのページの結果を1行と、ページの理由の文と、人が確かめる行ごとに1行を記録に出す。seen は settle_report が使う
    """1ページ読むごとに、そのページの結果を1行（＋ページの理由の文＋人が確かめる行ごとに1行）記録に出す。seen：このPDFで出したページの確定の数（settle_report が使う）。
    # 説明の2行目。md はこのページをあっせんの表で照らした数（2026-10-22）
    md：このページを整理番号のマスタと照らした数（judge/mediation_check.py。照らす段が無ければ None。2026-10-22）
    # 説明の3行目。ai_wait は AI の確かめを使うか。AI は最後のページでまとめて確かめるので、途中のページでは AI に送る行も確かめ待ちに数える（2026-10-28）
    ai_wait：AI の確かめを使う（最後のページでまとめて確かめるので、途中のページでは AI に送る行も確かめ待ちに数える。2026-10-28）"""
    # 結果の行のうち、このページの行だけを集める
    pr = [r for r in rows if r.get('ページ') == name]
    # その中で車番がある行（選手を読み取れた行）だけを集める
    real = [r for r in pr if r.get('車番')]
    # このページの行が1つも無ければ
    if not pr:
        # 「選手の行が無いページ（結果には何も置かない）・何秒」を記録に出す
        rec.log(f'選手の行が無いページ（結果には何も置かない）・{sec:.1f}秒', 工程='読取', ページ=f'{k}/{N}', ev='page_none', sec=round(sec, 2))
        # 終わる
        return
    # 行はあるが、選手を読み取れた行が無ければ
    if not real:
        # 結果のCSVには「このページの選手を読み取れない（人が紙を見て打つ）」の行が1行入る（2026-10-06 奈良の成績表で、記録に「何もしない」と出して結果と食い違った）
        # 「このページの選手を読み取れないので、結果に「人が紙を見て打つ」の行を1行置いた・何秒」を「注意」で記録に出す。工程は「読取」、出来事の種類は page_unread、秒も入れる
        rec.log(f'このページの選手を読み取れないので、結果に「人が紙を見て打つ」の行を1行置いた・{sec:.1f}秒', 区分='注意', 工程='読取', ページ=f'{k}/{N}', ev='page_unread', sec=round(sec, 2))
        # 終わる
        return
    # 車番の決まらなかった読み落としの行（「選手の行を読み取れなかった（人が紙を見て打つ）」）を集める（check_text.missed）。行末のとおり、この行も人が打つので、人が確かめるに数える（2026-10-20 取手 10/20 14:34 の5R：7人のうち7番車の行を読み落としたのに「6人 → 人が確かめる0人」と出た）
    miss = [r for r in pr if check_text.missed(r)]  # 車番の決まらなかった読み落としの行も人が打つので、人が確かめるに数える（2026-10-20）
    # 判定が「確定」で始まる行の数を数える（sum(1 for …) は、条件に合う物の数を数える書き方）
    ok = sum(1 for r in real if r['判定'].startswith('確定'))
    # 残りが確定でない行の数（下の確かめ待ちの行も入っている）に、読み落としの行の数を足す
    ng = len(real) - ok + len(miss)
    # 開催場の名前を集めて名前の順に「・」でつなぐ。無ければ「場名なし」（A or B は、A が空なら B）
    places = '・'.join(sorted({r['場'] for r in real if r.get('場')})) or '場名なし'
    # R番号を集めて数の小さい順に並べる（key=lambda x: int(x) は「数に直して比べる」の意味）。無ければ空の文字1つの一覧
    Rs = sorted({r['R'] for r in real if r.get('R')}, key=lambda x: int(x)) or ['']
    # 「1R・2R」の形にする。無ければ「R不明」
    rtxt = '・'.join(f'{x}R' for x in Rs if x) or 'R不明'
    # R番号の決め方を集めて「・」でつなぐ
    how = '・'.join(sorted({r['R番号の決め方'] for r in real if r.get('R番号の決め方')}))
    # 確かめ読みの控え（ページ名.json）が読めなかった例外を入れる空の一覧（BaseException：すべての例外の親）。行末のとおり、前は文に失敗の種類の名前だけ書き、理由と道筋は残らなかった（2026-10-19）
    errs: list[BaseException] = []  # 確かめ読みの控えが読めなかった例外（2026-10-19 前は文に型の名前だけ書き、理由と道筋は残らなかった）
    # R番号がどう決まったかの文（check_text.py の race_no_note）。R番号が1つだけならそれを、2つ以上なら空を渡す。控えが読めなければ、その例外が errs に入る。決め方があれば（ ）で後ろにつなぐ
    note = race_no_note(cdir, name, Rs[0] if len(Rs) == 1 else '', errs) + (f'（{how}）' if how else '')
    # 工程ごとの秒を「（読み取り1.2秒・見出し0.3秒…）」の形にする。無ければ空。行末のメモのとおり、どこで時間がかかったか分かるように
    pt = ('（' + '・'.join(f'{k_}{v_:.1f}秒' for k_, v_ in parts.items()) + '）') if parts else ''  # 工程ごとの秒（どこで時間がかかったか分かるように 2026-10-08）
    # R番号か場名の確かめ待ちだけの行は、後ろのページの照合で決まりうるので、最後のページまでは「人が確かめる」に数えず、確かめ待ちと書く（2026-10-17。場名は2026-10-20）
    # AI に送る行（R番号・場名が決まれば送る行も）も、AI は最後のページで1回なので、最後のページまでは確かめ待ち（2026-10-28）
    # 確かめ待ちの行を集める：確定でなく、理由が R番号か場名の確かめ待ちだけの行（check_text.waiting。場名は 2026-10-20 から）か、AI を使う設定で最後のページの AI に送る行（_ai_later。2026-10-28）。最後のページ（k が N）では、もう後ろのページが無いので集めない（空の一覧）
    wait = [r for r in real if not r['判定'].startswith('確定') and (check_text.waiting(r) or ai_wait and _ai_later(r))] if k < N else []
    # 行の場所の控えが読めなかった例外を入れる空の一覧（2026-10-19）
    nerrs: list[BaseException] = []
    # 行の場所の控えの一覧を入れる空の一覧。読み落としの行が紙の何番目かを書くのに使う（2026-10-20。控えを読むのを、ページの行より前にした）
    raw: list[dict[str, Any]] = []  # 行の場所の控えの一覧（読み落としの行が紙の何番目かを書くため。2026-10-20）
    # 作業フォルダの行の場所の控え（result.csv.rows.json）から、(ページ, 車番) → 疑いの中身の表と、読めなかった訳（読めれば空）を受け取る。読めなければ、その例外が nerrs に入る。読めれば一覧が raw に入る
    note_, bad_ = check_text.notes(cdir, nerrs, raw)
    # このページの記録を出す。ここから記録の中身
    rec.log(
        # 文：場 R 何人（読み落としの行を含む）→ 人数の文（check_text.counts。確かめ待ちがあれば「確定n人・確かめ待ちn人（…）・人が確かめるn人」。待っている物の文は check_text.wait_what）／R番号の決まり方／何秒（工程ごとの秒）
        f'{places} {rtxt} {len(real) + len(miss)}人 → {check_text.counts(ok, ng, len(wait), check_text.wait_what(wait))}／{note}／{sec:.1f}秒{pt}',
        # 区分：確かめ待ちを除いた、確定でない行（人が確かめる行）があれば「注意」、無ければ「正常」（行末のとおり、確かめ待ちだけのページは、まだ人が確かめる行が無いので「正常」。2026-10-17）
        区分='注意' if ng - len(wait) else '正常',  # 確かめ待ちだけのページは、まだ人が確かめる行が無いので正常（2026-10-17）
        # 工程は「読取」
        工程='読取',
        # ページは「k/N」の形
        ページ=f'{k}/{N}',
        # 出来事の種類は page
        ev='page',
        # プログラムが読む記録に、場を入れる
        place=places,
        # R番号
        race=rtxt,
        # 行の数（読み落としの行を含む。2026-10-20）
        rows=len(real) + len(miss),
        # 確定の数
        ok=ok,
        # 確定でない数（確かめ待ち・読み落としの行を含む）
        check=ng,
        # 確かめ待ちの数（2026-10-17 に足した）
        wait=len(wait),
        # 車番の決まらなかった読み落としの行の数（2026-10-20 に足した）
        missed=len(miss),
        # 秒（小数2桁）
        sec=round(sec, 2),
        # 工程ごとの秒（小数2桁の辞書）
        secs={k_: round(v_, 2) for k_, v_ in (parts or {}).items()},
    # 記録の呼び出しの閉じかっこ
    )
    # 読み落としの行があれば。行末のとおり、ページの行の直後に、読み落とした行の場所と紙の何を見るかを1行出す（2026-10-20）
    if miss:  # ページの行の直後に、読み落とした行の場所と紙の何を見るかを1行（2026-10-20）
        # 文は check_text.missed_line（例「14:34着の1ページ目・5R の7人のうち1人は、選手の行を読み取れなかった（どの車番か決められない）→ 人へ：上から7番目の行（表のいちばん下）。…」）。区分は「注意」、工程は「照合」、出来事の種類は page_missed、読み落としの行の数も入れる
        rec.log(check_text.missed_line(real, miss, raw, k), 区分='注意', 工程='照合', ページ=f'{k}/{N}', ev='page_missed', missed=len(miss))
    # 確かめ読みの控えが読めなかった例外を1つずつ見る（読めていれば一覧は空なので、何もしない。2026-10-19）
    for e in errs:
        # この中でまた例外が起きたら、その道筋に読めなかった失敗 e の道筋をつなぐ
        with chained(e):
            # 「注意」の記録を出す。ここから記録の中身
            rec.log(
                # 文の前半：このページの確かめ読みの控え（ページ名.json）が読めないので、R番号の決まり方の文は確かめ読みなしで書いた（読み取り・照合は続ける）、理由（失敗の種類と中身）
                f'このページの確かめ読みの控え（{name}.json）が読めないので、R番号の決まり方の文は確かめ読みなしで書いた（読み取り・照合は続ける）。理由: {type(e).__name__}: {e}。'
                # 文の後半：対処（続くときは作業フォルダを開発者に渡す。場所は Windows の書き方）
                f'対処: 続くときは作業フォルダ {winpath(cdir)} を開発者に渡す',
                # 区分は「注意」
                区分='注意',
                # 工程は「読取」
                工程='読取',
                # ページは「k/N」の形
                ページ=f'{k}/{N}',
                # 出来事の種類は race_note_bad
                ev='race_note_bad',
                # 読めなかった失敗の道筋を文字にしてつなぎ、最後の2000文字を入れる（traceback.format_exception は、例外がどこで起きたかの道筋を文字の一覧にする関数）
                trace=''.join(traceback.format_exception(e))[-2000:],
            # 記録の呼び出しの閉じかっこ
            )
    # 控えを渡されていれば（process から呼ぶときはいつも渡す）
    if seen is not None:
        # このページを控えに書く：記録に出したときのページ番号・確定の数・確かめ待ちで「人が確かめる行」を出さなかった行の車番の集まり（車番は check_text.key で文字にそろえる）・場名（「場名なし」なら空。2026-10-20 足した）。後ろのページの照合で変わったかを settle_report が比べ、最後のページの後に決まらなかった行を出すのに使う
        seen[name] = dict(k=k, ok=ok, waited={check_text.key(r)[1] for r in wait}, place='' if places == '場名なし' else places)  # 確かめ待ちの車番・場名（最後のページの後に決まらなければ出す）
        # そのうち AI の確かめ待ち（R番号か場名の確かめ待ちではない行）の車番の集まりを控えに足す。最後のページの後に、AI で確定になったか・ならなかったかの文を settle が出すのに使う（2026-10-28）
        seen[name]['aiw'] = {check_text.key(r)[1] for r in wait if not check_text.waiting(r)}  # そのうち AI の確かめ待ちの車番（2026-10-28）
    # 読めず（控えは上で、ページの行の前に読んだ）、控えを渡されていれば
    if bad_ and seen is not None:
        # 控えの _note_bad（読めなかったページの数。はじめは0）を1つ足す。行末のとおり、2ページ目からは数えるだけで、PDF の終わりに note_bad_total が1行で出す（ページの名前と混ざらないよう「_」で始まる名前にする。2026-10-19）
        seen['_note_bad'] = seen.get('_note_bad', 0) + 1  # 読めなかったページの数（2回目からは数えて、PDF の終わりに note_bad_total が1行で出す。2026-10-19）
    # 読めず、控えを渡されていて、このPDFで読めなかったのがこのページが初めてなら（行末のとおり、詳しい行は PDF1本の中で1回だけ出す）
    if bad_ and seen is not None and seen['_note_bad'] == 1:  # 詳しい行は PDF1本の中で1回だけ出す
        # 行末のとおり、この中でまた例外が起きたら、その道筋に読めなかった失敗の道筋をつなぐ。道筋も詳しい方の記録に残す（2026-10-19）
        with chained(nerrs[0]):  # 2026-10-19 道筋も詳しい方の記録に残す
            # 「注意」の記録を出す。ここから記録の中身
            rec.log(
                # 文：行の場所の控えが読めないので、人が確かめる文を中身なしで書く（読み取りは続ける）、理由、対処（続くときは作業フォルダを開発者に渡す）
                f'行の場所の控え（result.csv.rows.json）が読めないので、人が確かめる文を中身なしで書く（読み取りは続ける）。理由: {bad_}。対処: 続くときは作業フォルダ {winpath(cdir)} を開発者に渡す',
                # 区分は「注意」
                区分='注意',
                # 工程は「照合」
                工程='照合',
                # ページは「k/N」の形
                ページ=f'{k}/{N}',
                # 出来事の種類は note_bad
                ev='note_bad',
                # 読めなかった失敗の道筋の、最後の2000文字（2026-10-19）
                trace=''.join(traceback.format_exception(nerrs[0]))[-2000:],
            # 記録の呼び出しの閉じかっこ
            )
    # ページで1行の文（先頭の行の抜けの疑い・車番の並び・疑いを外したこと）を、区分と文の組で1つずつ受け取る（文は check_text.page_lines。2026-10-17）
    for 区分, t_ in check_text.page_lines(real, note_, k):
        # その文を記録に出す。工程は「照合」、出来事の種類は page_check
        rec.log(t_, 区分=区分, 工程='照合', ページ=f'{k}/{N}', ev='page_check')
    # あっせんの表で照らした数と、表に載っていない選手の文を、mediation_log.py の page_lines で作り、1つずつ見る（2026-10-22 あっせんの表で整理番号を照らすため）
    for 区分, t_ in mediation_log.page_lines(md):  # 整理番号をマスタと照らした数・表に載っていない選手（2026-10-22）
        # その文を記録に出す。工程は「照合」、出来事の種類は page_mediation
        rec.log(t_, 区分=区分, 工程='照合', ページ=f'{k}/{N}', ev='page_mediation')
    # 選手を読み取れた行を1つずつ見る
    for r in real:
        # 判定が「確定」で始まらず（人が確かめる行）、確かめ待ちの行でもなければ
        if not r['判定'].startswith('確定') and r not in wait:
            # 人が確かめる行を1行記録に出す（下の row_check）
            row_check(rec, r, real, k, N)
```

【関数 note_bad_total（行の場所の控えが読めなかったページの数。2026-10-19 足した）】（108〜118行目）

```python
# 関数 note_bad_total の始まり。rec（記録）・seen（このPDFの控え）・N（全部のページ数）を受け取る
def note_bad_total(rec: 'Recorder', seen: 'dict[str, Any]', N: int) -> None:
    # 関数の説明の1行。PDF の終わりに、行の場所の控えが読めなかったページが2ページ以上あれば、その数を1行出す（前は2ページ目から黙っていた）
    """PDF の終わりに、行の場所の控えが読めなかったページが2ページ以上あれば、その数を1行出す（2026-10-19。前は2ページ目から黙っていた）"""
    # 控えの _note_bad（読めなかったページの数）を取り出す。無ければ0
    n = seen.get('_note_bad', 0)
    # 2ページ以上なら（1ページだけなら、page_report が出した詳しい行だけで足りる）
    if n > 1:
        # 「注意」の記録を出す。ここから記録の中身
        rec.log(
            # 文：このPDFで行の場所の控えが読めなかったのは何ページのうち何ページ、そのページの人が確かめる文は中身なしで書いた（最初のページの理由・道筋・対処は前の行）
            f'このPDFで行の場所の控え（result.csv.rows.json）が読めなかったのは{N}ページのうち{n}ページ。そのページの人が確かめる文は中身なしで書いた（最初のページの理由・道筋・対処は前の行）',
            # 区分は「注意」
            区分='注意',
            # 工程は「照合」
            工程='照合',
            # 出来事の種類は note_bad_total
            ev='note_bad_total',
            # プログラムが読む記録に、読めなかったページの数
            pages=n,
        # 記録の呼び出しの閉じかっこ
        )
```

【関数 row_check（人が確かめる行の記録）】（121〜134行目）

```python
# 関数 row_check の始まり。rec（記録）・r（人が確かめる行）・real（そのページの選手を読み取れた行の全部。整理番号の重なりを数えるのに使う）・k・N を受け取る
def row_check(rec: 'Recorder', r: dict[str, str], real: list[dict[str, str]], k: int, N: int) -> None:
    # 関数の説明の1行。文は check_text.py の row_text が作る
    """人が確かめる行を1行記録に出す（文は watch/check_text.py の row_text）"""
    # 「注意」の記録を出す。ここから記録の中身
    rec.log(
        # 文：「人が確かめる行: 10R 3番車 選手名（整理番号…・登録番号…）：理由の文」（check_text.row_text）
        check_text.row_text(r, real),
        # 区分は「注意」
        区分='注意',
        # 工程は「照合」
        工程='照合',
        # ページは「k/N」の形
        ページ=f'{k}/{N}',
        # 出来事の種類は row_check
        ev='row_check',
        # プログラムが読む記録に、R番号
        race=r.get('R', ''),
        # 車番
        car=r.get('車番', ''),
        # 整理番号
        seiri=r.get('整理番号', ''),
        # 登録番号
        reg=r.get('登録番号', ''),
        # 理由（元の形のまま）
        reason=r.get('理由', ''),
    # 記録の呼び出しの閉じかっこ
    )
```

【関数 settle_report（前のページの決まり方の変わり目の記録）】（137〜142行目）

```python
# 関数 settle_report の始まり。rec（記録）・k（今読んだページの番号）・N・rows（ここまでの結果の行の全部）・seen（記録に出したページの控え）を受け取る
def settle_report(rec: 'Recorder', k: int, N: int, rows: list[dict[str, str]], seen: 'dict[str, Any]') -> None:
    # 関数の説明の1行。前に出したページの確定の数が後ろのページの照合で変わったら1行、最後のページの後は決まらなかった確かめ待ちを出す
    """前に出したページの確定の数が後ろのページの照合で変わったら1行、最後のページの後は決まらなかった確かめ待ちを出す（文は check_text.settle）"""
    # check_text.settle が返す（区分, 文, そのページの番号 k_, 出来事の種類 ev_, 人が確かめる行として続けて出す行 left, そのページの行 real）を1つずつ見る
    for 区分, t_, k_, ev_, left, real in check_text.settle(rows, seen, k, N):
        # その文を記録に出す。ページは、そのページの番号（今読んだページではない）
        rec.log(t_, 区分=区分, 工程='照合', ページ=f'{k_}/{N}', ev=ev_)
        # 続けて出す行（最後のページの後に、確かめ待ちで行を出さなかったが確定にならなかった行など）を1つずつ
        for r in left:
            # 人が確かめる行として記録に出す（上の row_check）
            row_check(rec, r, real, k_, N)
```

====

## (15) karimen/watch/mediation_log.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
あっせんの表（整理番号のマスタ）で整理番号を照らしたことを、見張りの記録に書く文を作ります（2026-10-22 から。あっせんの表で整理番号を照らすため）。照らす処理そのものは照合の後半4（judge/mediation_check.py）です。

・起動したとき：読んだファイルと、照らす選手の数・いちばん新しい開催を1行。ファイルが無ければ「整理番号の照合は飛ばして続ける」と置き場・作り方を1行。読めなければ理由と対処を「注意」で1行
・ファイルが置き換わったとき：読み直して1行。読めなければ前の表のまま、理由と対処を「注意」で（同じファイルは1回だけ）
・ページごと：照らした人数と一致の数を1行。表に載っていない選手は、何R・何番車・登録番号と「照らせなかった」を1行ずつ
・紙1本ごと：照らせなかったページ（表が無い・その開催が取り込まれていない・場や日付が読めない）を、場・日付・訳ごとに1行
・合わなかった行そのものは、人が確かめる行（watch/check_text.py の row_text）に出ます。ここでは数だけ書きます

### 開発者向け：中にある物

| 名前 | 種類 | 中身・副作用 | 使う所 |
|--|--|--|--|
| HOW | 定数 | あっせんのファイルの作り方の文（設定.json にバックアップの場所を書いて 名簿更新.bat を押すか、DB 側の端末で 名簿書き出し_DB側.bat を動かす。2026-10-26 にバックアップの道を足した） | loaded・reload_if_changed・stale |
| DAY_SEC | 定数 | 1日の秒の数（86400） | stale |
| loaded(rec, med) | 関数 | 起動したときの1行（読めた・無い・読めない）。記録に書く | watch/startup.py の prepare_parts |
| reload_if_changed(rec, med, bad) | 関数 | ファイルが置き換わっていれば読み直して1行。読めなければ同じファイルは1回だけ「注意」。med の中身と bad（覚えた更新時刻）を書き換える | watch/base/roster_daily.py の RosterDaily.tick |
| stale(rec, med, days, now) | 関数 | 表が無い・days 日より古いときに「注意」で1行（mediation_old）。記録に書く（2026-10-26） | watch/base/roster_daily.py の RosterDaily.tick（1日1回） |
| page_lines(info) | 関数 | ページごとの（区分, 文）の一覧を返す。副作用なし | watch/page_log.py の page_report |
| skipped(rec, N, pages) | 関数 | 紙1本の終わりに、照合を飛ばしたページを場・日付・訳ごとに1行。記録に書く | watch/process_pdf.py |

どれも状態を持ちません（寿命は呼ばれている間だけ）。

### コードの全部の行と解説

【ファイルの説明・読み込み・定数（1〜25行目）】

```python
# ファイルの説明の1行目。整理番号のマスタ（あっせんの表）の記録を書く。照らすのは照合の後半4（2026-10-22 あっせんの表で整理番号を照らすため）
"""整理番号のマスタ（あっせんの表。data/mediation.py）の記録を書く（2026-10-22）。照らすのは照合の後半4（judge/mediation_check.py）。
# 2行目。起動したときに書く1行
・起動したとき：読んだファイル・照らす選手の数・いちばん新しい開催を1行。無ければ「整理番号の照合は飛ばして続ける」と置き場・作り方を1行。読めなければ理由と対処を注意で
# 3行目。ファイルが置き換わったときに書く1行
・ファイルが置き換わったとき：読み直して1行。読めなければ前の表のまま、理由と対処を注意で（同じファイルは1回だけ）
# 4行目。ページごとに書く行
・ページごと：照らした人数と一致の数を1行。表に載っていない選手は、何R・何番車・登録番号と「照らせなかった」を1行ずつ
# 5行目。紙1本ごとに書く行
・紙1本ごと：照らせなかったページ（表が無い・その開催が取り込まれていない・場や日付が読めない）を、場・日付・訳ごとに1行
# 6行目。合わなかった行は人が確かめる行に出るので、ここでは数だけ
・合わなかった行は、人が確かめる行（watch/check_text.py の row_text）に出る。ここでは数だけ書く"""

# 型ヒントのためだけの読み込みかどうかを見分ける値を読み込む
from typing import TYPE_CHECKING

# 型ヒントを調べる道具が読むときだけ（動かすときは読まない）
if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    # 「何でもよい」を表す型
    from typing import Any
    # あっせんの表の型
    from data.mediation import Mediation
    # 予定表の入れ物 Schedule を読み込む（記録の1行に、読めた数と読めなかった訳を書くため。2026-10-26）
    from data.schedule import Schedule
    # 記録を書く部品の型
    from watch.base.log import Recorder

# 日付を扱う部品 datetime を読み込む（予定表のいちばん新しいレースの日を今日と比べるため。2026-10-26）
import datetime
# ファイルの有る無しを見る部品
import os
# 場所を Windows の書き方に直す winpath を読み込む
from watch.base.log import winpath
# 照らせなかった訳のうち「照らす選手でない」「整理番号が読めない」と、「表にこの登録番号が無い」の文を読み込む
from judge.mediation_check import SKIP_NO_RIDER, SKIP_NO_SEIRI, NOT_LISTED

# あっせんのファイルの作り方の文（記録の対処に書く）
HOW = (
    # 1つ目の道（2026-10-26 から）：設定.json にバックアップの場所を書いて 名簿更新.bat を押す。見張りが起動時と毎朝、名簿と一緒に作る
    '設定.json の「名簿_DBの控えのファイル」に毎朝の DB のバックアップの場所を書いて 名簿更新.bat を押す（見張りが起動時と毎朝、名簿と一緒に作る。2026-10-26）か、'
    # 2つ目の道：DB 側の端末で bat を動かす（前からの道）
    'DB 側の端末で 名簿\\名簿書き出し_DB側.bat を動かす（名簿と一緒に、同じフォルダへ あっせん_DB書き出し.tsv を書き出す）'
# 文の終わり
)
# 1日の秒の数（あっせんの表の古さを日で数えるため。2026-10-26）
DAY_SEC = 86400
```

【関数 loaded（28〜48行目）】

```python
# loaded という関数を作る。記録 rec とあっせんの表 med を受け取る
def loaded(rec: 'Recorder', med: 'Mediation') -> None:
    # 関数の説明の文
    """起動したときの1行：読めた・無い・読めない"""
    # 照らせる表を持っていれば
    if med.ok():
        # 「読んだ」と、ファイルの場所・要約を1行（出来事の種類 mediation_loaded・行数）
        rec.log(f'整理番号のマスタ（あっせんの表）を読んだ: {winpath(med.loaded_path)}（{med.note()}）', 工程='起動', 対象='', ev='mediation_loaded', rows=med.counts.get('行', 0))
    # ファイルが無ければ
    elif not os.path.exists(med.path):
        # 記録に1行出す（かっこの中を次の行から書く）
        rec.log(
            # 「無いので整理番号の照合は飛ばして続ける」と、置き場・作り方
            f'整理番号のマスタ（あっせんの表）が無いので、整理番号の照合は飛ばして続ける（ほかの確かめは今のまま）。置き場: {winpath(med.path)}。作り方: {HOW}',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は mediation_missing
            ev='mediation_missing',
        # 記録のかっこの終わり
        )
    # ファイルはあるのに照らせる表が無ければ（読めない・照らす選手が0人）
    else:
        # 記録に1行出す
        rec.log(
            # 「読めないので整理番号の照合は飛ばして続ける」と、ファイルの場所（文の前半）
            f'整理番号のマスタ（あっせんの表）が読めないので、整理番号の照合は飛ばして続ける（ほかの確かめは今のまま）: {winpath(med.path)}。'
            # 理由（無ければ「照らす選手が0人」）と対処（文の後半）
            f'理由: {med.error or "照らす選手（正あっせんで整理番号のある選手）が0人"}。対処: {HOW}をもう一度',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 出来事の種類は mediation_bad
            ev='mediation_bad',
            # 理由も別の項目に入れる
            why=med.error,
        # 記録のかっこの終わり
        )
```

【関数 reload_if_changed（51〜66行目）】

```python
# reload_if_changed という関数を作る。記録 rec・あっせんの表 med・読めなかった更新時刻の控え bad を受け取る
def reload_if_changed(rec: 'Recorder', med: 'Mediation', bad: 'dict[str, float]') -> None:
    # 関数の説明の文。見張りの頭で毎回呼ぶ。読めなければ前の表のまま、同じファイルの知らせは1回だけ
    """ファイルが置き換わっていれば読み直して1行出す（見張りの頭で毎回呼ぶ）。読めなければ前の表のまま、同じファイルの知らせは1回だけ（bad に更新時刻を覚える）"""
    # ファイルが置き換わっていなければ
    if not med.changed():
        # 何もしない
        return
    # 読み直して、読めたら
    if med.reload():
        # 「新しい表に入れ替えた」と、場所・要約を1行（出来事の種類 mediation_reload）
        rec.log(f'新しい整理番号のマスタ（あっせんの表）に入れ替えた: {winpath(med.path)}（{med.note()}）', 工程='名簿', 対象='', ev='mediation_reload', rows=med.counts.get('行', 0))
    # 読めず、このファイル（更新時刻）の知らせをまだ出していなければ
    elif bad.get('mtime') != med.tried:  # 2026-10-22 更新時刻は読み直しの中で1回だけ取る（前の書きかけは、ここでもう1回取り、間でファイルが消えると例外になった）
        # 知らせを出したファイルの更新時刻を覚える
        bad['mtime'] = med.tried
        # 記録に1行出す
        rec.log(
            # 「読めないので前の表のまま使う」と、場所・理由・対処
            f'新しい整理番号のマスタ（あっせんの表）が読めないので、前の表のまま使う（前の表が無ければ整理番号の照合は飛ばす）: {winpath(med.path)}。理由: {med.error}。対処: {HOW}をもう一度',
            # 区分は「注意」
            区分='注意',
            # 工程は「名簿」
            工程='名簿',
            # 対象は空
            対象='',
            # 出来事の種類は mediation_reload_fail
            ev='mediation_reload_fail',
            # 理由も別の項目に入れる
            why=med.error,
        # 記録のかっこの終わり
        )
```

【関数 stale（2026-10-26）】

```python
# stale という関数を作る。記録 rec・あっせんの表 med・知らせる日数 days・今の時刻 now を受け取り、何も返さない
def stale(rec: 'Recorder', med: 'Mediation', days: float, now: float) -> None:
    # 関数の説明の文（2行）。表が無い・days 日以上古いときに注意で1行出す。呼び元は1日1回だけ呼ぶ
    """表が無い・days 日以上古いときに「注意」で1行出す（呼び元 watch/base/roster_daily.py が1日1回だけ呼ぶ。2026-10-26。
    # 前は起動の「正常」の1行と紙1本ごとの「飛ばした」だけで、10/24 22:48 から照合が飛んでいたのに、注意の区分では出なかった
    前は起動の「正常」の1行と紙1本ごとの「飛ばした」だけで、10/24 22:48 から照合が飛んでいたのに、知らせの区分では出なかった）"""
    # あっせんの表のファイルが無ければ
    if not os.path.exists(med.path):
        # 記録に1行書く（ここから下の6行で1つの呼び出し）
        rec.log(
            # 文：表が無いので照合を飛ばしている・置き場・作り方
            f'整理番号のマスタ（あっせんの表）が無いので、整理番号の照合を飛ばしている。置き場: {winpath(med.path)}。作り方: {HOW}',
            # 区分は注意
            区分='注意',
            # 工程は名簿
            工程='名簿',
            # 対象は無し（紙ではない）
            対象='',
            # 出来事の名前（記録の jsonl で探すときの印）
            ev='mediation_old',
        # 呼び出しの終わり
        )
    # ファイルはあるが、作られてから days 日より長くたっていれば
    elif now - os.path.getmtime(med.path) > days * DAY_SEC:
        # 記録に1行書く（ここから下の6行で1つの呼び出し）
        rec.log(
            # 文：表が days 日以上古い（行数・開催・作成の時刻）・新しい開催は照らせない・対処
            f'整理番号のマスタ（あっせんの表）が{days:g}日以上古い（{med.note()}）。新しい開催の整理番号は照らせず、照合を飛ばす。対処: {HOW}',
            # 区分は注意
            区分='注意',
            # 工程は名簿
            工程='名簿',
            # 対象は無し（紙ではない）
            対象='',
            # 出来事の名前
            ev='mediation_old',
        # 呼び出しの終わり
        )
```

【関数 page_lines（90〜102行目）】

```python
# page_lines という関数を作る。ページの照らした数の辞書（無ければ None）を受け取り、（区分, 文）の一覧を返す
def page_lines(info: 'dict[str, Any] | None') -> 'list[tuple[str, str]]':
    # 関数の説明の文
    """ページごとの文 (区分, 文)：照らした人数と一致の数・表に載っていない選手。照らした人も載っていない人もいなければ空"""
    # 照らす段の数が無ければ
    if not info:
        # 空の一覧を返す
        return []
    # 文の一覧を空で作る
    out = []
    # 照らした人が1人以上いれば
    if info['照らした']:
        # 合わない人がいれば「・〇人は合わない（下の人が確かめる行）」、いなければ空
        ng = f'・{info["違う"]}人は合わない（下の人が確かめる行）' if info['違う'] else ''
        # 別の読みが表と同じ人がいれば、その人数と「AIの答えが表の番号なら確定」、いなければ空
        alt = f'・{info["別の読み"]}人は読みが表と違うが機械の別の読みが表と同じ（AIの答えが表の番号なら確定）' if info['別の読み'] else ''
        # 日目と届いた日で開催の日を決めたページなら、決めた日と決め方をかっこ書きで足す文（無ければ空）
        how = f'（{info["決め方"]}）' if info.get('決め方') else ''  # 2026-10-27 日付の無い紙を日目と届いた日で照らしたとき、決めた日と決め方
        # 合わない人がいれば「注意」、いなければ「正常」で、「〇人中〇人一致」の文を足す（決め方があれば最後に付ける）
        out.append(('注意' if info['違う'] else '正常', f'整理番号を表と照らした：{info["照らした"]}人中{info["一致"]}人一致{ng}{alt}{how}'))
    # 表に載っていない選手を1人ずつ見る（R・車番・登録番号・中身）
    for R, car, reg, kind in info['載っていない']:
        # 表に無い選手なら「表に載っていない選手なので」、区分が違えば「表では〇の選手（照らす正あっせんでない）なので」
        why = '表に載っていない選手なので' if kind == NOT_LISTED else f'表では{kind}の選手（整理番号を照らす正あっせんでない）なので'
        # 「〇R 〇番車（登録番号〇）：…整理番号を照らせなかった」の文を「正常」で足す
        out.append(('正常', f'{R or "?"}R {car}番車（登録番号{reg}）：{why}整理番号を照らせなかった（確定か要確認かは今の決まりのまま）'))
    # 文の一覧を返す
    return out
```

【関数 skipped・SCHEDULE_HOW・schedule_loaded・schedule_reload_if_changed・schedule_pages（105〜174行目）】

```python
# skipped という関数を作る。記録 rec・全部のページ数 N・ページごとの照らした数の辞書 pages を受け取る
def skipped(rec: 'Recorder', N: int, pages: 'dict[tuple[str, str], dict[str, Any]]') -> None:
    # 関数の説明の文。選手が載っていない・整理番号が読めないだけのページは出さない
    """紙1本の終わりに、整理番号の照合を飛ばしたページを、場・日付・訳ごとに1行ずつ出す（選手が載っていない・整理番号が読めないだけのページは出さない）"""
    # （場, 日付, 訳）→ ページの名前の一覧、の入れ物を空で作る
    groups: dict[tuple[str, str, str], list[str]] = {}
    # ページを並べて1つずつ見る（pg はページの名前、v はそのページの数）
    for (_, pg), v in sorted(pages.items()):
        # 照らした人がいるか、照らせない人がいないか、訳が「照らす選手でない」「整理番号が読めない」なら
        if v['照らした'] or not v['照らせない'] or v['訳'] in (SKIP_NO_RIDER, SKIP_NO_SEIRI):
            # 出さずに次のページへ
            continue
        # （場, 日付, 訳）ごとにページの名前を集める（場・日付が空なら「場名なし」「日付なし」）
        groups.setdefault((v['場'] or '場名なし', v['日付'] or '日付なし', v['訳']), []).append(pg)
    # 集めた組を1つずつ見る
    for (plc, day, why), pgs in groups.items():
        # 2026-10-22 ユーザーの書いた順（場・日付／整理番号の照合を飛ばした／訳）にそろえた
        # 「場・日付（ページ）／整理番号の照合を飛ばした（ほかの確かめは今のまま）／訳」を1行（出来事の種類 mediation_skip・ページの数）
        rec.log(f'{plc}・{day}（{"・".join(pgs)}）／整理番号の照合を飛ばした（ほかの確かめは今のまま）／{why}', 工程='照合', ページ=f'{N}/{N}', ev='mediation_skip', pages=len(pgs))


# 予定表の作り方の文に名前を付ける（「DB 側で DB の予定表（表の名前 nvis_mediation_races）を書き出し、名簿と同じフォルダに 予定表_DB書き出し.csv として置く」。無い・読めない・古いときの記録の文に入れる）
SCHEDULE_HOW = 'DB 側で DB の予定表（表の名前 nvis_mediation_races）を書き出し、名簿と同じフォルダに 予定表_DB書き出し.csv として置く'


# 関数 schedule_loaded の始まり。rec（記録の係）と sched（予定表）を受け取り、何も返さない（2026-10-26 足した）
def schedule_loaded(rec: 'Recorder', sched: 'Schedule') -> None:
    # 関数の説明の文：起動したときに、予定表を読めた・無い・読めない を1行出すこと
    """起動したときの1行（予定表。2026-10-26）：読めた・無い・読めない"""
    # 予定表を読めていれば
    if sched.state == 'loaded':
        # いちばん新しいレースの日を「月/日」にする（無ければ「なし」）
        new_ = f'{sched.newest.month}/{sched.newest.day}' if sched.newest else 'なし'
        # ファイルの更新日時を「月/日 時:分」にする（無ければ「不明」）
        mt_ = sched.mtime.strftime('%m/%d %H:%M') if sched.mtime else '不明'
        # いちばん新しいレースの日が無いか、今日より前なら、書き出しが古い（今日のレースが入っていない）とする
        old_ = sched.newest is None or sched.newest < datetime.date.today()
        # 記録の1行を出す（かっこの中を次の行から書く）
        rec.log(
            # 文の1つ目：「DB の予定表を読んだ」・場所・使ったレースの数・読めない行の数
            f'DB の予定表を読んだ: {winpath(sched.path)}（{sched.counts.get("使った行", 0)}レース・読めない行{sched.counts.get("読めない行", 0)}'
            # 文の続き：いちばん新しいレースの日とファイルの更新日時
            f'・いちばん新しいレースの日 {new_}・ファイルの更新 {mt_}）'
            # 書き出しが古ければ、文の終わりに「今日のレースが入っていない（書き出しが古い）ので、今日の紙は予定表で確かめられない」と対処（作り方）を足す
            + (f'。今日のレースが入っていない（書き出しが古い）ので、今日の紙は予定表で確かめられない。対処: {SCHEDULE_HOW}' if old_ else ''),
            # 区分は、書き出しが古ければ「注意」、そうでなければ「正常」
            区分='注意' if old_ else '正常',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 記録の印は schedule_loaded
            ev='schedule_loaded',
        # かっこを閉じる
        )
    # ファイルはあるが読めなければ
    elif sched.state == 'bad':
        # 記録の1行を出す（かっこの中を次の行から書く）
        rec.log(
            # 文：DB の予定表が読めないので R番号を予定表で確かめずに続けること（AI の確かめは今のまま）・場所・理由・対処（作り方）
            f'DB の予定表が読めないので、R番号を予定表で確かめずに続ける（AI の確かめは今のまま）: {winpath(sched.path)}。理由: {sched.why}。対処: {SCHEDULE_HOW}',
            # 区分は「注意」
            区分='注意',
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 記録の印は schedule_bad
            ev='schedule_bad',
        # かっこを閉じる
        )
    # それ以外（ファイルが無い）なら
    else:
        # 記録の1行を出す（かっこの中を次の行から書く）
        rec.log(
            # 文：DB の予定表が無いので R番号を予定表で確かめずに続けること（AI の確かめは今のまま）・置き場・作り方
            f'DB の予定表が無いので、R番号を予定表で確かめずに続ける（AI の確かめは今のまま）。置き場: {winpath(sched.path)}。作り方: {SCHEDULE_HOW}',
            # 区分は「注意」（行末のとおり、本番で予定表の段が効いていないことを現場に見えるように。2026-10-26）
            区分='注意',  # 2026-10-26 本番で予定表の段が効いていないことを現場に見えるように（あっせんが無いときと同じく注意）
            # 工程は「起動」
            工程='起動',
            # 対象は空
            対象='',
            # 記録の印は schedule_missing
            ev='schedule_missing',
        # かっこを閉じる
        )


# 関数 schedule_reload_if_changed の始まり。rec（記録の係）と judge（照合の入口）を受け取り、何も返さない（2026-10-26 足した）
def schedule_reload_if_changed(rec: 'Recorder', judge: 'Any') -> None:
    # 関数の説明の文の1行目：DB の予定表のファイルが置き換わっていれば読み直し、照合の入口の予定表を入れ替えて1行出すこと（見張りの頭で毎回呼ぶ）
    """DB の予定表のファイルが置き換わっていれば読み直し、照合の入口（judge.schedule）を入れ替えて1行出す（見張りの頭で毎回呼ぶ。2026-10-26）。
    # 説明の2行目：毎朝の名簿づくりがバックアップから作り直すので、起動のときに1回読むだけでは足りないこと。読めなければ注意で1行出すこと
    名簿づくりが毎朝バックアップから作り直すので、起動のときに1回読むだけでは、その日の紙に新しい予定表が効かない。読めなければ注意で1行（前の表は使わない）"""
    # 予定表の入れ物 Schedule を読み込む（関数の中で読み込む）
    from data.schedule import Schedule

    # 予定表のファイルが置き換わっていなければ
    if not judge.schedule.changed():
        # 何もせずに戻る
        return
    # 同じ場所の予定表を読み直し、照合の入口の予定表を入れ替える
    judge.schedule = Schedule(judge.schedule.path)
    # 入れ替えた予定表を s とする
    s = judge.schedule
    # 読めていれば
    if s.state == 'loaded':
        # いちばん新しいレースの日を「月/日」にする（無ければ「なし」）
        new_ = f'{s.newest.month}/{s.newest.day}' if s.newest else 'なし'
        # 「新しい DB の予定表に入れ替えた」と、場所・使ったレースの数・いちばん新しいレースの日を、工程「名簿」・記録の印 schedule_reload で1行出す
        rec.log(f'新しい DB の予定表に入れ替えた: {winpath(s.path)}（{s.counts.get("使った行", 0)}レース・いちばん新しいレースの日 {new_}）', 工程='名簿', 対象='', ev='schedule_reload')
    # 読めなければ
    else:
        # 記録の1行を出す（かっこの中を次の行に書く）
        rec.log(
            # 「新しい DB の予定表が読めないので、R番号を予定表で確かめずに続ける」と、場所・理由・対処を、注意・工程「名簿」・記録の印 schedule_reload_fail で出す
            f'新しい DB の予定表が読めないので、R番号を予定表で確かめずに続ける: {winpath(s.path)}。理由: {s.why}。対処: {SCHEDULE_HOW}', 区分='注意', 工程='名簿', 対象='', ev='schedule_reload_fail'
        # かっこを閉じる
        )


# 関数 schedule_pages の始まり。rec（記録の係）・N（紙1本のページの数）・notes（(元ファイル, ページ) → (区分, 文)）を受け取り、何も返さない（2026-10-26 足した）
def schedule_pages(rec: 'Recorder', N: int, notes: 'dict[tuple[str, str], tuple[str, str]]') -> None:
    # 関数の説明の文：紙1本の終わりに、R番号の確かめ待ちのページを予定表と照らした結果を1ページ1行出すこと（決めた・食い違った・確かめなかった（訳））
    """紙1本の終わりに、R番号の確かめ待ちのページを予定表と照らした結果を1ページ1行（決めた・食い違った・確かめなかった（訳）。2026-10-26）"""
    # ページの順に、区分 lv と文 t を1つずつ取り出す（元ファイルの名前は使わないので _ で受ける）
    for (_, pg), (lv, t) in sorted(notes.items()):
        # 文 t を、その区分・工程「照合」・ページ（「何ページ目/全部」。ページの名前が p と数字でなければ空）・記録の印 schedule_page で1行出す
        rec.log(t, 区分=lv, 工程='照合', ページ=f'{int(pg[1:])}/{N}' if pg[1:].isdigit() else '', ev='schedule_page')
```
