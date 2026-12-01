# 02 data（karimen/data/）

このフォルダは、照合※1 の「正解の帳面」を扱う所です。選手名簿（名簿.csv）を作る係、名簿を読んで持つ係、紙から読んだ名前・級班・年齢・期を名簿と照らす係、開催場マスタ※2 を読んで場の名前と FAX の番号を引けるようにする係、の4つが入っています。読み取った紙の文字だけでは正しいか分からないので、ここの名簿・マスタと突き合わせて「確定」か「人が確かめる（要確認）」かを決める材料にします。

※1 照合：紙から読んだ選手の行を、名簿と照らし合わせて、正しい選手かを確かめること。
※2 開催場マスタ：開催場（レースを行う競輪場。例 武雄・松戸）の正式名・別の書き方・FAX の送り元の番号を並べた、人が直せる表（開催場マスタ.csv）。
※3 仮メン：レースの数日前に届く、出走予定の選手の一覧表（仮のメンバー表）。FAX で届く。このプログラムが読む紙。
※4 あっせん表：開催ごとに、どの選手を出場させるかを知らせる一覧表。選手ごとに整理番号が振られている。
※5 登録番号：選手ごとに決まった5桁の番号。選手が変わらない限り変わらない。
※6 整理番号：あっせん表で選手ごとに振られた1〜3桁の番号。現場はこの番号で入力している。
※7 級班：選手の格付け（SS・S1・S2・A1・A2・A3・L1）。
※8 期：選手が養成所を出た回。同じ期の選手は同期。
※9 現役：今も走っている選手。名簿には引退した選手も残っていて、「現役」の列が 1 か 0 かで分ける。
※10 DB（データベース）：データを表の形でためて、取り出せるようにした仕組み。名簿の元は会社の DB（MariaDB※11）にある。
※11 MariaDB：会社の DB の製品の名前。このプログラムは名簿を作るときに読むだけで、書き込まない。
※12 SQLite：1つのファイルだけで動く小さな DB。ここでは手元の控え（work.db）に使う（開発の予備だけ）。
※13 帯：紙の上の、選手1人分の横長の部分（登録番号・名前・期・級班・年齢などが並ぶ）。

［このフォルダのファイル］

| ファイル | 行数 | 何のためか（素人向け1行） |
|--|--:|--|
| __init__.py | 5 | フォルダの説明の文だけ（動く処理は無い） |
| make_roster.py | 269 | 名簿.csv を作り直す（DB → 毎朝の DB のバックアップからの書き出し（2026-10-26）→ DB 側の書き出しのファイル の順に材料を探し、人数を確かめてから置き換える） |
| names.py | 148 | 紙から読んだ名前・級班・年齢・期を名簿の1人と照らす。登録番号の1字の読み違いを直す |
| roster.py | 158 | 名簿.csv を読み、照合で使う形（現役の辞書・全員の番号・名前）にして持つ |
| venues.py | 80 | 開催場マスタ.csv を読み、書き方 → 正式名・FAX の番号 → 正式名 の表を持つ |
| mediation.py | 177 | あっせんの表（DB 側の書き出しのファイル）を読み、開催と登録番号から整理番号を引く（2026-10-22） |
| schedule.py | 89 | 予定表（DB 側の書き出しのファイル）を読み、場・日・発走時刻から R番号と車立てを引く（2026-10-26） |
| backup_dump.py | 225 | 毎朝の DB のバックアップから、選手基本情報とあっせんの表を1回で読み、DB 側の bat と同じ形の2つの書き出しを作る（2026-10-26） |

コードの中の詳しい説明文と、前に処理の行に付いていた解説のコメントは、コードから docs/関数ごとの説明_data.md に移してあります。この資料の行ごとの解説は、今のコード（版 11871ed に、2026-10-10 の「コード解説を書いて見つかった直す点」の直しを足した物）の処理を読み、その資料と照らして書いたものです。引用と解説の見方は 00_読み方とチートシート.md の (1) にあります。

［名簿の流れ］

```text
【DB 側の端末】名簿書き出し_DB側.bat → 名簿_DB書き出し.tsv（DB は読むだけ）
        │
【見張り】起動時と毎日「名簿_毎日の更新時刻」（既定 05:00）に、別の処理として動かす
        ▼
data/make_roster.py（名簿づくり）
   材料1：設定.json に「名簿_DBの接続先」があれば、DB に読むだけでつないで取り出し文を流す
   材料2：無い・失敗なら、名簿_DB書き出し.tsv が今の名簿.csv より新しければ読む
   検査：選手1000人以上・現役500人以上でなければ置き換えない
   書く：名簿.csv.tmp に書く → 読めるか確かめる → 前の名簿.csv を 名簿_前回.csv に写す → 名簿.csv に付け替える
   終了コード：0＝作り直した／3＝新しい材料が無い／1＝失敗（名簿は前のまま）
        ▼
名簿.csv（列：登録番号,選手名,生年月日,年齢,期,級班,現役）
        ▼
data/roster.py の Roster（見張りが起動から終わりまで1つ持つ。名簿.csv が置き換わったら中身だけ入れ替える）
   active（現役：登録番号 → 名前・年齢・級班・期）／everyone（全員の登録番号）／names（現役の名前）
        ▼
data/names.py（照合の中で使う）
   check_name・check_name_ki：帯の文字と名簿の1人を照らす → 合った項目（名前・級班・年齢・期）と名前の一致率
   fix_reg：登録番号の1字の読み違いを直す
   name_reasons：要確認の理由を作る

開催場マスタ.csv → data/venues.py の VenueMaster（見張りが起動のときに1回読む）
   alias（書き方 → 正式名）・faxmap（FAX の番号 → 正式名）→ 照合の2段目（match/page_race.py）が場名を決めるのに使う
```

====

## (1) karimen/data/__init__.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
「このフォルダは名簿と開催場マスタの置き場」という説明の文だけが書いてあります。中の4行は、roster.py・venues.py・names.py・make_roster.py の役目の一覧です。

### 開発者向け：中にある物
・定数・クラス・関数は無し。説明の文（docstring）だけ。読み込んでも何も起きない（副作用なし）。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから5行目までがフォルダの説明の文。名簿と開催場マスタの部品の置き場（2026-10-08 構成の作り直しで分けた）
"""名簿と開催場マスタ（2026-10-08 構成の作り直しで分けた）。
# roster.py の役目：選手名簿（名簿.csv）を読んで持つ
・roster.py：選手名簿（名簿.csv）を読んで持つ
# venues.py の役目：開催場の正式名・別の書き方・FAXの送り元の番号（開催場マスタ.csv）を持つ
・venues.py：開催場の正式名・別の書き方・FAXの送り元の番号（開催場マスタ.csv）
# names.py の役目：名簿との照らし合わせ（名前・級班・年齢・期）と、登録番号の1字の補正
・names.py：名簿との照らし合わせ（名前・級班・年齢・期）と登録番号の1字の補正
# make_roster.py の役目：名簿.csv を作る。「"""」で説明の文が終わる（このファイルには説明の文しか無い）
・make_roster.py：名簿.csv を作る"""
```


====

## (2) karimen/data/make_roster.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
選手名簿（名簿.csv）を作り直すプログラムです。見張りが起動のときと毎日決まった時刻に、別の処理として動かします。名簿更新.bat から手で動かすこともできます。

材料（名簿の元のデータ）は次の順に探します。
・(1) 設定.json に「名簿_DBの接続先」が書いてあれば、会社の DB に「読むだけ」でつなぎ、設定.json に書いた取り出し文（SELECT※）を1回流す
・(2) (1) が書いてない・失敗したときは、DB 側の端末で書き出したファイル（名簿_DB書き出し.tsv）が、今の名簿.csv より新しければ読む
・(2) の前に（2026-10-26 から）：設定.json に「名簿_DBの控えのファイル」が書いてあれば、毎朝の DB のバックアップ（O:\ の backup_nextvis_日.sql）が書き出しより新しいとき、名簿とあっせんの表の2つの書き出しを、DB 側の bat と同じ形で作り直す（部品は data/backup_dump.py。DB にはつながず、バックアップは読むだけ）
・(3) どちらも無ければ「新しい材料が無い」として、名簿は前のまま（終了コード3）

材料があれば、人数を確かめ（選手1000人以上・現役500人以上）、書きかけを置かない書き方で名簿.csv を置き換えます。前の名簿は 名簿_前回.csv に残します。どこで失敗しても名簿.csv は前のまま残り、見張りは前の名簿で読み続けます。

※ SELECT：DB から行を取り出すだけの命令。書き換えはしない。
※ READ ONLY（読むだけの接続）：DB への接続を、書き込みの命令を受け付けない状態にすること。ここではつないだらまずこの状態にする。
※ TSV：タブで区切った表の文字のファイル。CSV のカンマの代わりにタブを使う。

### 開発者向け：中にある物

定数
・MIN_ALL＝1000、MIN_ACTIVE＝500：名簿の人数の下限（check が使う）
・DB_NEEDED：接続先を書いたときに要る2項目（名簿_DB名・名簿_DBの取り出し文）

| 関数 | 入力 | 出力 | 副作用 | 止まる・失敗のとき |
|--|--|--|--|--|
| conf_path(argv) | 引数 | 設定.json の場所 | なし | .json が無ければ SystemExit（使い方の文） |
| db_problem(C) | 設定.json の中身 | 問題の文か None | なし | 返すだけ |
| active(flag) | 削除フラグ | 現役なら True | なし | なし |
| from_master(rows) | DB の6列の行 | 名簿の行（辞書）の一覧 | なし | なし |
| from_db(C, log) | 設定.json の中身・表示の関数 | 名簿の行か None | DB につなぎ、READ ONLY にして SELECT を1回流し、接続を閉じる（途中で失敗しても with を出るときに閉じる）。表示1行 | つなげない・SQL の誤りは例外（main が catch で受け止めて置き場のファイルへ回す） |
| from_backup(C, out, mediation_file, log) | 設定.json の中身・名簿.csv の場所・あっせんの書き出しの場所・表示の関数 | なし | 「名簿_DBの控えのファイル」があれば backup_dump.export を呼び、2つの書き出しを置き換える（2026-10-26） | 例外（Exception の仲間）は catch で受け止めて、注意（WARNING）を道筋付きで1行。置き場のファイルのまま続ける |
| readable(path) | 名簿.csv の場所 | 読めれば True | 読めないときは注意（WARNING）を道筋付きで1行 | 例外（Exception の仲間）は catch で受け止めて False |
| from_file(C, out, log) | 設定.json の中身・名簿.csv の場所・表示の関数 | 名簿の行か None | 表示1行。読めなかった文字コードごとに、理由を道筋付きで DEBUG に1行（2026-10-19） | 文字コード・見出しがおかしければ ValueError（文字コードのときは、最後に試した形で読めなかった失敗を元の失敗としてつなぐ） |
| from_workdb(since, log) | 現役とみなす出走日・表示の関数 | 名簿の行 | 手元の控えの DB を読むだけで開く（閉じていない） | OCR_WORKDB が無ければ need が SystemExit |
| check(rows) | 名簿の行 | 使える行 | なし | 人数が下限より少なければ ValueError |
| write(rows, out, log) | 名簿の行・名簿.csv の場所・表示の関数 | なし | フォルダを作る・名簿.csv を置き換える・名簿_前回.csv を写す・表示1行 | 書いた物が読めなければ例外（置き換えない） |
| main(argv, log=logger.info) | 引数・表示の関数 | 終了コード 0・3・1 | 上の全部。台帳フォルダに詳しい記録_日付.log を足す（add_detail。2026-10-19） | Exception の仲間は catch で受け止めて、異常（ERROR）を道筋付きで出して1を返す。SystemExit は受け止めない |

失敗の受け止め方（2026-10-19 から）：try / except・try / finally を使わない。失敗しうる所は、受け止めた失敗を入れる空の一覧 caught を作り、with catch(種類, caught.append): の中で動かす。catch は common/catch.py の物で、記録の部品 loguru の受け止めの仕掛け（logger.catch）を、仕掛け自身の記録を出さない細かさ（0）にして包んだ物。決めた種類の失敗だけを受け止めて caught に入れ、ほかの種類は外へ上がる。受け止めた後に出す記録の文と終了コードは前と同じ。DB の接続は contextlib.closing で with を出るときに閉じる（前の finally と同じ）。

詳しい記録（2026-10-19 から）：main は設定.json を読んだ後に common/logsetup.py の add_detail を呼び、設定.json の「台帳フォルダ」に、見張りと同じ形の 詳しい記録_日付.log を書き足す（中身の形・残す日数は settings/logging.json の「詳しい記録」「残す日数」）。受け止めた失敗の理由と道筋は DEBUG からここに残る。from_file は、読めなかった文字コードごとに理由を DEBUG で残し、どの形でも読めなかったときの ValueError に、最後に試した形の失敗をつなぐ（raise … from）。試験 tests/test_detail_log_tools.py の test_make_roster_entry_writes_detail が、名簿を作れなかった理由が台帳フォルダの詳しい記録に書かれることを確かめている。

寿命：このプログラムは1回動いて終わる（毎日の作り直しのたびに別の処理として起動し直す）。覚えておく物は無い。

呼ばれる所：watch/base/roster_daily.py が別の処理として python -m data.make_roster 設定.json を動かす（関数ごとの説明_data.md・README による）。readable と write は名簿の読み方を data/roster.py の read とそろえている。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから12行目までがファイルの説明の文。選手名簿（名簿.csv）を作る。見張りが起動時と毎日1回、別の処理として呼ぶ。名簿更新.bat からも呼べる
"""選手名簿（名簿.csv）を作る（2026-10-03。2026-10-08 data フォルダへ移した）。見張りが起動時と毎日1回、別の処理として呼ぶ。名簿更新.bat からも呼べる。
# 使い方：python -m data.make_roster 設定.json [--workdb]（karimen の中で動かす。設定.json の場所は必ず渡す。[ ] は付けても付けなくてもよい物）
使い方: python -m data.make_roster 設定.json [--workdb]   （karimen の中で動かす。設定.json の場所は必ず渡す）
# 材料（名簿の元になるデータ）を使う順番
材料の順番
 # 1. 設定.json に「名簿_DBの接続先」が書いてあれば、DB（データベース）に読むだけでつなぎ、「名簿_DBの取り出し文」を1回流す
 1. 設定.json に「名簿_DBの接続先」が書いてあれば、DBに読むだけ（READ ONLY）でつなぎ、「名簿_DBの取り出し文」を1回流す
    # そのときは「名簿_DB名」「名簿_DBの取り出し文」も必須。無ければ理由と対処を出して失敗する
    （そのときは「名簿_DB名」「名簿_DBの取り出し文」も必須。無ければ理由と対処を出して失敗。2026-10-10 DB の名前と取り出し文をコードから設定.json へ出した）
 # 2. 1 が書いてない・失敗したときは「名簿_置き場のファイル」（DB 側の端末で 名簿書き出し_DB側.bat が書いた物）が
 2. 1 が未記入・失敗のときは「名簿_置き場のファイル」（DB側で 名簿書き出し_DB側.bat が書いたもの）が
    # 今の名簿.csv より新しければ、それを使う
    今の名簿.csv より新しければ、それを使う
    # 2026-10-26 から：設定.json に「名簿_DBの控えのファイル」があれば、その前に、毎朝の DB のバックアップが書き出しより新しいとき、
    （2026-10-26 設定.json に「名簿_DBの控えのファイル」があれば、その前に、毎朝の DB のバックアップが書き出しより新しいとき、
    # 名簿とあっせんの書き出しを DB 側の bat と同じ形で作り直す（部品は data/backup_dump.py）。バックアップが無い・読めないときは置き場のファイルのまま
    名簿とあっせんの書き出しを bat と同じ形で作り直す（data/backup_dump.py）。バックアップが無い・読めないときは置き場のファイルのまま）
 # --workdb を付けたときは検証用：手元の控え work.db の出走記録から、今までと同じ名簿を作る
 （--workdb：検証用。手元の控え work.db の出走記録から今までと同じ名簿を作る）
# 検査：選手1000人以上・現役500人以上・登録番号が数字・名前あり。外れたら名簿.csv は変えない
検査：選手1000人以上・現役500人以上・登録番号が数字・名前あり。外れたら名簿.csv は変えない
# 書き方：一時ファイルに書いてから置き換える（書きかけを読ませない）。前の名簿は 名簿_前回.csv に残す
書き方：一時ファイルに書いてから置き換える（書きかけを読ませない）。前の名簿は 名簿_前回.csv に残す
# 終了コード：0＝作り直した／3＝新しい材料が無い（前のまま）／1＝失敗（前のまま）
終了コード：0=作り直した／3=新しい材料が無い（前のまま）／1=失敗（前のまま）
# DB には書かない。パスワードは「名簿_DBのパスワードのファイル」の1行目から読む（ソースや設定.json には書かない）。「"""」で説明の文が終わる
DBには書かない。パスワードは「名簿_DBのパスワードのファイル」の1行目から読む（ソースや設定.json には書かない）"""

# loguru の logger を読み込む（表示と記録を出す部品）
from loguru import logger
# 失敗の受け止めの共通の形（common/catch.py）から catch を読み込む。catch は、記録の部品 loguru の受け止めの仕掛け（logger.catch）を、仕掛け自身の記録を出さない細かさ（0）にして包んだ物で、決めた種類の失敗だけを止めずに受け止める（2026-10-19 try/except の書き方をやめてこの形にした）
from common.catch import catch
# common/logsetup.py から、台帳フォルダに詳しい記録（詳しい記録_日付.log）を書き足す add_detail、画面の出し先を用意する setup_tool、止まる理由を出す仕掛け stop_reasons を読み込む
from common.logsetup import add_detail, setup_tool, stop_reasons
# common/config.py を config という名前で読み込む（設定.json を読む所）
from common import config  # 端末ごとに変わる場所（設定.json）
# sys を読み込む（コマンドの引数と終了コードを扱う）
import sys
# os を読み込む（ファイルの場所・有無・更新時刻を扱う）
import os
# csv を読み込む（CSV：カンマなどで区切った表の文字のファイル、を読み書きする部品）
import csv
# shutil を読み込む（ファイルを写す部品）
import shutil
# datetime を読み込む（今日の日付を取る。バックアップから書き出すときの、あっせんの境の日に使う。2026-10-26）
import datetime
# contextlib を読み込む（with で使う決まった仕掛けの部品。ここでは「with を出るときに必ず閉じる」closing を使う）
import contextlib
# TYPE_CHECKING を読み込む（型の検査のときだけ真になる値）
from typing import TYPE_CHECKING

# 型の検査のときだけ、この下の読み込みをする
if TYPE_CHECKING:
    # Callable（呼べる物＝関数）と Iterable（順に取り出せる物）を読み込む（型の注釈だけで使う）
    from collections.abc import Callable, Iterable
    # Any を読み込む（型の注釈だけで使う）
    from typing import Any

# data/roster.py から、名簿.csv の列の並び COLS を読み込む（読む側と書く側で同じ列を使うため）
from data.roster import COLS
# data/backup_dump.py を読み込む（毎朝の DB のバックアップから、名簿とあっせんの書き出しを作る部品。2026-10-26）
from data import backup_dump
# common/fileio.py から、一時ファイルに書いてから置き替える仕掛けを読み込む
from common.fileio import write_then_replace

# 名簿の人数の下限を2つ同時に決める。選手全体は1000人、現役は500人（これより少なければ名簿がおかしいとみなす）
MIN_ALL, MIN_ACTIVE = 1000, 500
# 「名簿_DBの接続先」を書いたときに要る項目の名前の組
DB_NEEDED = ('名簿_DB名', '名簿_DBの取り出し文')
```

【関数 conf_path】

```python
# conf_path という関数を作る。コマンドの引数の一覧を受け取り、設定.json の場所を返す
def conf_path(argv: 'list[str]') -> str:
    # 関数の説明の文。.json で終わる物を返す。無ければ使い方を出して止める
    """引数の中から設定.json の場所（.json で終わる物）を返す。無ければ使い方を出して止める（SystemExit）"""
    # 引数を1つずつ見る
    for a in argv:
        # .json で終わっていれば
        if a.endswith('.json'):
            # それを設定.json の場所として返す
            return a
    # 見つからなければ、使い方の文を付けて止める（SystemExit）
    raise SystemExit('設定.json の場所が渡されていない。使い方: python -m data.make_roster 設定.json [--workdb]（名簿更新.bat・見張りは場所を渡す）')
```

【関数 db_problem】

```python
# db_problem という関数を作る。設定.json の中身 C を受け取り、問題の文か None を返す
def db_problem(C: 'dict[str, Any]') -> str | None:
    # 関数の説明の文。接続先があるのに DB名・取り出し文が無いときは理由と対処を返す。問題が無ければ None
    """「名簿_DBの接続先」が書いてあるのに、DB名・取り出し文が無いときは、その理由と対処を返す。問題が無ければ None（接続先が空なら DB を使わないので None）"""
    # 接続先が書いてないか空白だけなら（strip：前後の空白を取る）
    if not (C.get('名簿_DBの接続先') or '').strip():
        # DB を使わないので問題なし（None）
        return None
    # DB名・取り出し文のうち、無いか空白だけの物を並べる
    miss = [k for k in DB_NEEDED if not (C.get(k) or '').strip()]
    # 足りない物が無ければ
    if not miss:
        # 問題なし（None）
        return None
    # 足りない物を書いた文を返す（ここから53行目のかっこの終わりまでが1つの文）
    return (
        # 接続先があるのに何が無いか、と対処（名簿書き出し_DB側.bat と同じ SELECT を書く）の文
        f'設定.json に「名簿_DBの接続先」があるのに、{"・".join(miss)} が無い。対処: 設定.json に足す（取り出し文は 名簿書き出し_DB側.bat と同じ SELECT。項目の説明は README の「設定.json の全項目」）'
    # 返す文のかっこの終わり
    )
```

【関数 active】

```python
# active という関数を作る。削除フラグ flag を受け取り、現役なら True を返す
def active(flag: object) -> bool:
    # 関数の説明の文。削除フラグが空・0 なら現役
    """削除フラグが空・0 なら現役"""
    # フラグを文字にし（None なら空の文字）、前後の空白を取って、空か「0」なら True
    return (str(flag) if flag is not None else '').strip() in ('', '0')
```

【関数 from_master】

```python
# from_master という関数を作る。選手基本情報の行の並びを受け取り、名簿の行（辞書）の一覧を返す
def from_master(rows: 'Iterable[tuple[Any, ...]]') -> 'list[dict[str, str]]':
    # 関数の説明の文。行は (登録番号, 選手名, 生年月日, 期, 級班, 削除フラグ) の6つ組
    """選手基本情報の行（scode, sname, bdate, gki, class1, delete_flg）→ 名簿の行"""
    # 返す一覧を空で用意する
    out = []
    # 1行ずつ、6つの値を名前を付けて取り出す（sc＝登録番号、nm＝名前、bd＝生年月日、ki＝期、cl＝級班、df＝削除フラグ）
    for sc, nm, bd, ki, cl, df in rows:
        # 名簿の1行を一覧に足す（ここから75行目までが1行分）
        out.append(
            # 1行分の辞書の始まり
            {
                # 登録番号：文字にして前後の空白を取る（None なら空）
                '登録番号': str(sc or '').strip(),
                # 選手名：前後の空白を取る
                '選手名': (nm or '').strip(),
                # 生年月日：前後の空白を取る
                '生年月日': (bd or '').strip(),
                # 年齢：空にしておく（読む側が生年月日から数える）
                '年齢': '',
                # 期：文字にして前後の空白を取る
                '期': str(ki or '').strip(),
                # 級班：前後の空白を取る
                '級班': (cl or '').strip(),
                # 現役：削除フラグから現役なら '1'、そうでなければ '0'
                '現役': '1' if active(df) else '0',
            # 1行分の辞書の終わり
            }
        # append のかっこの終わり
        )
    # 名簿の行の一覧を返す
    return out
```

【関数 from_db】

```python
# from_db という関数を作る。設定.json の中身 C と、表示に使う関数 log を受け取り、名簿の行の一覧か None を返す
def from_db(C: 'dict[str, Any]', log: 'Callable[[str], None]') -> 'list[dict[str, str]] | None':
    # 関数の説明の文。接続先があれば、読むだけでつないで取り出し文を1回流し、名簿の行にして返す
    """設定.json に「名簿_DBの接続先」があれば、DBに読むだけでつないで「名簿_DBの取り出し文」を1回流し、名簿の行にして返す。"""
    # 接続先を取る（無ければ空、前後の空白を取る）
    host = (C.get('名簿_DBの接続先') or '').strip()
    # 接続先が空なら
    if not host:
        # DB を使わないので None を返す
        return None
    # pymysql（MariaDB・MySQL につなぐ部品）をここで読み込む（DB を使うときだけ読み込む）
    import pymysql

    # パスワードのファイルの場所を取る（無ければ空）
    pf = C.get('名簿_DBのパスワードのファイル') or ''
    # 場所があり、ファイルもあれば、その1行目を読んで前後の空白を取る。無ければ空のパスワード（開いたファイルを閉じるのは Python の後片付け任せ）
    pw = open(pf, encoding='utf-8-sig').readline().strip() if pf and os.path.exists(pf) else ''
    # DB につなぐ。ここから98行目までがつなぎ方の指定
    con = pymysql.connect(
        # 接続先
        host=host,
        # ポートの番号（DB の受け口の番号）。書いてなければ 3306
        port=int(C.get('名簿_DBのポート') or 3306),
        # ユーザー（無ければ空）
        user=C.get('名簿_DBのユーザー') or '',
        # 上で読んだパスワード
        password=pw,
        # データベースの名前（main が db_problem で、あることを先に確かめている）
        database=C['名簿_DB名'],
        # 文字の形は utf8mb4（日本語と絵文字まで扱える形）
        charset='utf8mb4',
        # つなぐのを待つのは10秒まで
        connect_timeout=10,
        # 答えを待つのは120秒まで
        read_timeout=120,
        # 送るのを待つのは10秒まで
        write_timeout=10,
    # connect のかっこの終わり
    )
    # 2026-10-19 try/finally をなくす（精髄 04 I15）。読み終えたら（途中で失敗しても）with を出るときに接続を閉じる（前の finally と同じ）
    # with の中の処理が終わったら、うまくいっても失敗しても、出るときに決まった片付けをする。ここでは2つを1行で用意する。contextlib.closing(con) は「出るときに DB との接続を閉じる」、con.cursor() は DB に命令を送る口（cursor）を開き、出るときに口を閉じる（片付けは後に用意した口が先）。前の try … finally と同じ動き
    with contextlib.closing(con), con.cursor() as cur:
        # つないだら、まず読むだけの接続にする（2026-10-10。前は SELECT しか送らない約束だけで、書けてしまう接続だった。
        # この後に書く文を送っても DB が断る）
        # この接続を「読むだけ」にする（この後に書き換えの命令を送っても DB が断る）
        cur.execute('SET SESSION TRANSACTION READ ONLY')
        # 設定.json の取り出し文（SELECT）を1回流す
        cur.execute(C['名簿_DBの取り出し文'])
        # 答えの行を全部受け取る
        rows = cur.fetchall()
    # 何行読んだかと接続先を、log の関数で出す
    log(f'DBから読んだ: {len(rows)}行（{host}）')
    # 読んだ行を名簿の行の形にして返す
    return from_master(rows)
```

【関数 readable】

```python
# readable という関数を作る。名簿.csv の場所を受け取り、読めるなら True を返す
def readable(path: str) -> bool:
    # ここから112行目までが関数の説明の文。今の名簿.csv が読み取り側で読めるか（壊れた名簿は無いものとして扱う）。ファイルはあるのに読めないときは、理由と道筋を「注意」で出す
    """今の名簿.csv が読み取り側で読めるか（壊れた名簿は無いものとして扱う）。ファイルはあるのに読めないときは、理由と道筋を「注意」で出す
    # 前は理由を捨てていて、名簿が作り直され続ける訳が記録から分からなかった（2026-10-10 に直した）。「"""」で説明の文が終わる
    （2026-10-10。前は理由を捨てていて、名簿が作り直され続ける訳が記録から分からなかった）"""
    # ファイルが無ければ
    if not os.path.exists(path):
        # False を返す
        return False
    # 読む側と同じ名簿の部品（data/roster.py）をここで読み込む
    from data import roster  # 読み取り側と同じ名簿の部品（2026-10-08 data フォルダへ移した）

    # 2026-10-19 try/except をなくす（精髄 04 I15）。読めない名簿は catch（logger.catch）で受け、前と同じ「注意」と道筋を出す
    # 受け止めた失敗を入れる空の一覧 caught を作る（list[BaseException]：例外を並べる一覧、という型の注釈）
    caught: list[BaseException] = []
    # ここから字下げの中で、どんな種類の失敗（Exception：ほとんどの例外の大もとの種類）が起きても、止めずに受け止めて caught に足し（caught.append は一覧に1つ足す関数）、with の外の次の行へ進む（with は、中の処理の前後に決まった動きを付ける書き方）
    with catch(Exception, caught.append):
        # 読む側と同じ読み方で読んでみる（読めなければ例外になる）
        roster.read(path)
        # 読めたので True を返す（ここで関数が終わり、下へは進まない）
        return True
    # ここに来るのは読めなかったときだけ。受け止めた失敗を e に入れる
    e = caught[0]
    # 例外の道筋（どこで起きたか）を付けて（logger.opt(exception=e)：記録に例外の道筋を付ける書き方）、注意（WARNING）で「今の名簿が読めないので、無いものとして扱う」と理由を出す
    logger.opt(exception=e).warning(f'今の名簿が読めないので、無いものとして扱う: {path}。理由: {type(e).__name__}: {e}')
    # False を返す
    return False
```

【関数 from_backup（2026-10-26）】

```python
# 関数 from_backup の始まり。C（設定.json の中身）・out（名簿.csv の場所）・mediation_file（あっせんの書き出しの置き場）・log・schedule_file（予定表の書き出しの置き場。2026-10-26 足した）を受け取り、何も返さない
def from_backup(C: 'dict[str, Any]', out: str, mediation_file: str, log: 'Callable[[str], None]', schedule_file: str = '') -> None:
    # 関数の説明の文（3行）。設定.json に「名簿_DBの控えのファイル」があれば、毎朝の DB のバックアップから名簿とあっせんの書き出しを作り直す
    """設定.json に「名簿_DBの控えのファイル」があれば、毎朝の DB のバックアップから名簿とあっせんの書き出しを作り直す（2026-10-26。
    # 前は DB 側の端末で bat を手で動かすしかなく、名簿は 10/3 のまま、あっせんの表は一度も作られず、整理番号の照合が黙って飛んでいた
    前は DB 側の端末で bat を手で動かすしかなく、名簿は 10/3、あっせんの表は一度も作られず、整理番号の照合が黙って飛んでいた）。
    # 作れなかったときは、理由と道筋を注意で出して、置き場のファイルのまま続ける（DB から読めなかったときと同じ扱い）
    作れなかったときは理由と道筋を「注意」で出し、置き場のファイルのまま続ける（DB から読めなかったときと同じ）"""
    # 設定.json の「名簿_DBの控えのファイル」を取り、前後の空白を外す（無ければ空の文字）
    pat = (C.get('名簿_DBの控えのファイル') or '').strip()
    # 書いてなければ
    if not pat:
        # 何もせずに戻る（今までと同じ動き）
        return
    # 名簿の書き出しの場所：設定.json の「名簿_置き場のファイル」、無ければ名簿.csv と同じフォルダの 名簿_DB書き出し.tsv（from_file と同じ決め方）
    roster_tsv = C.get('名簿_置き場のファイル') or os.path.join(os.path.dirname(out), '名簿_DB書き出し.tsv')
    # 受け止めた失敗を入れる空の一覧を作る
    caught: list[BaseException] = []
    # この下で起きた失敗（Exception の仲間）を受け止めて caught に入れる
    with catch(Exception, caught.append):
        # バックアップから書き出しを作る（export）。予定表の置き場も渡し、同じ1回の読みで予定表も作る（行末のとおり 2026-10-26）
        backup_dump.export(pat, roster_tsv, mediation_file, log, logger.warning, datetime.date.today(), schedule_file)  # 2026-10-26 予定表も同じ1回の読みで
    # 失敗を受け止めていたら
    if caught:
        # 受け止めた失敗を e に入れる
        e = caught[0]
        # 例外の道筋を付けて、注意（WARNING）で「DB のバックアップから書き出しを作れなかった（置き場のファイルのまま）」と出す。理由の文は200字まで
        logger.opt(exception=e).warning(f'DB のバックアップから書き出しを作れなかった（置き場のファイルのまま）: {type(e).__name__}: {str(e)[:200]}')
```

【関数 from_file】

```python
# from_file という関数を作る。設定.json の中身 C・名簿.csv の場所 out・表示の関数 log を受け取り、名簿の行の一覧か None を返す
def from_file(C: 'dict[str, Any]', out: str, log: 'Callable[[str], None]') -> 'list[dict[str, str]] | None':
    # 関数の説明の文。置き場のファイル（書いてなければ名簿.csv と同じフォルダの 名簿_DB書き出し.tsv）が今の名簿.csv より新しければ読み、名簿の行にして返す
    """置き場のファイル（「名簿_置き場のファイル」。未記入なら名簿.csv と同じフォルダの 名簿_DB書き出し.tsv）が、今の名簿.csv より新しければ読み、名簿の行にして返す。"""
    # 置き場のファイルの場所を決める。書いてなければ、名簿.csv と同じフォルダの 名簿_DB書き出し.tsv
    src = C.get('名簿_置き場のファイル') or os.path.join(os.path.dirname(out), '名簿_DB書き出し.tsv')
    # 置き場のファイルが無ければ
    if not os.path.exists(src):
        # None を返す（材料なし）
        return None
    # 今の名簿が読めて、置き場のファイルの更新時刻が名簿.csv の更新時刻と同じか古ければ
    if readable(out) and os.path.getmtime(src) <= os.path.getmtime(out):
        # 「新しくない（前のまま）」と出す
        log(f'置き場のファイルは名簿より新しくない（前のまま）: {src}')
        # None を返す（材料なし）
        return None
    # 置き場のファイルを、文字に直す前のバイトのまま全部読む（開いたファイルを閉じるのは Python の後片付け任せ）
    raw = open(src, 'rb').read()
    # 文字に直した中身を入れる所を、まず空の文字で用意する
    txt = ''
    # 文字の形を2通り試す。utf-8-sig（BOM 付きでもよい UTF-8）と cp932（Windows の日本語の形）
    for enc in ('utf-8-sig', 'cp932'):
        # 2026-10-19 try/except をなくす（精髄 04 I15）。その文字コードで読めない（UnicodeDecodeError）ときは catch（logger.catch）で受け、前と同じく次の文字コードを試す
        # 受け止めた失敗を入れる空の一覧 caught を、形ごとに作り直す
        caught: list[BaseException] = []
        # 字下げの中で、その形で直せない失敗（UnicodeDecodeError）だけを止めずに受け止めて caught に足す（ほかの種類は外へ上がる）
        with catch(UnicodeDecodeError, caught.append):
            # その形で文字に直してみる
            txt = raw.decode(enc)
        # 失敗が無ければ（直せたら）
        if not caught:
            # 繰り返しを抜ける（break）
            break
        # 直せなかったときは、その形では読めなかったことと理由（何バイト目の何という字か）を、画面には出ない細かさ（DEBUG）で詳しい記録に残し、次の形を試す。logger.opt(exception=…) は、受け止めた失敗の道筋（どこで起きたか）を記録に付ける書き方
        logger.opt(exception=caught[0]).debug(f'置き場のファイルを {enc} では読めない（次の文字コードを試す）: {src}。理由: {caught[0]}')
    # for … else の else：break せずに最後まで回った（どの形でも直せなかった）ときだけ、ここが動く
    else:
        # 「文字コードが読めない」で例外（ValueError）を投げる（main が受け止めて失敗にする）。raise … from caught[0] は、新しい失敗に「元の失敗」として最後に試した形（cp932）で読めなかった失敗をつなぐ書き方で、記録の道筋に何バイト目で読めなかったかも出る
        raise ValueError('置き場のファイルの文字コードが読めない') from caught[0]  # 最後に試した文字コードの何バイト目で読めなかったかをつなぐ
    # 文字を行ごとに分ける
    lines = txt.splitlines()
    # 1行目（見出しの行）を取る。行が無ければ空
    head = lines[0] if lines else ''
    # 見出しの行にタブがあればタブ区切り、無ければカンマ区切りとみなす
    sep = '\t' if '\t' in head else ','
    # 区切りに従って、全部の行を項目ごとに分けた一覧にする
    r = list(csv.reader(lines, delimiter=sep))
    # 見出しの各項目の前後の空白を取り、小文字にそろえる（行が1つも無いと r[0] が無く、ここで IndexError になる）
    h = [c.strip().lower() for c in r[0]]
    # 要る見出しの名前：登録番号・名前・生年月日・期・級班・削除フラグ（DB の列の名前のまま）
    need = ['scode', 'sname', 'bdate', 'gki', 'class1', 'delete_flg']
    # 要る見出しが1つでも無ければ（all：全部が真なら真）
    if not all(c in h for c in need):
        # 見出しの行を付けて例外（ValueError）を投げる
        raise ValueError('置き場のファイルの見出しが違う: ' + ','.join(r[0]))
    # 要る見出しが、見出しの行の何番目にあるかを並べる
    ix = [h.index(c) for c in need]
    # 2行目からの各行（空の行は飛ばす）について、要る6項目をその順で取り出して組にする。項目が足りない行は空で埋める
    rows = [tuple((x[i] if i < len(x) else '') for i in ix) for x in r[1:] if x]
    # DB の書き出しで「NULL」と書かれた値（何も無い印）を空の文字に直す
    rows = [tuple('' if v == 'NULL' else v for v in t) for t in rows]  # mariadb --batch は NULL を文字で書く
    # 何行読んだかと置き場のファイルの場所を出す
    log(f'置き場のファイルから読んだ: {len(rows)}行（{src}）')
    # 名簿の行の形にして返す
    return from_master(rows)
```

【関数 from_workdb】

```python
# from_workdb という関数を作る。現役とみなす出走日 since と表示の関数 log を受け取り、名簿の行の一覧を返す
def from_workdb(since: str, log: 'Callable[[str], None]') -> 'list[dict[str, str]]':
    # ここから164行目までが関数の説明の文。検証用（--workdb）：手元の控え work.db の出走記録から名簿の行を作る。since（YYYY/MM/DD）以降に出走した選手を現役にする
    """検証用（--workdb）：手元の控え work.db の出走記録から名簿の行を作って返す。since（YYYY/MM/DD）以降に出走した選手を現役にする
    # since は設定.json の「名簿_現役とみなす出走日」。既定は common/config.py の ACTIVE_SINCE。「"""」で説明の文が終わる
    （since は設定.json の「名簿_現役とみなす出走日」。既定は common/config.py の ACTIVE_SINCE。2026-10-10 コードの直書きから出した）"""
    # sqlite3（1つのファイルで動く小さなデータベース SQLite を扱う部品）をここで読み込む
    import sqlite3

    # 手元の控えの DB を読むだけで開く（mode=ro）。場所は環境変数 OCR_WORKDB（設定.json の「名簿_手元のDB」。無ければ need が止める）
    db = sqlite3.connect(f"file:{config.need('OCR_WORKDB')}?mode=ro", uri=True)  # 設定.json の「名簿_手元のDB」
    # since 以降に出走した選手ごとに、登録番号 → (名前, 年齢, 級班) の辞書を作る（? の所に since が入る）。group by で選手ごとに1行にまとめ、SQLite の決まりで、名前・年齢・級班は max(rdate)＝最後に出走した日の行の値になる。dt（最後の出走日）は使わない
    act = {int(sc): (nm, age, cls) for sc, nm, age, cls, dt in db.execute('select scode,sname,sage,sclass,max(rdate) from nvis_race_entry_players where rdate>=? group by scode', (since,))}
    # 出走記録にいる登録番号を、重なり無しで全部取り出して集合にする
    allsc = {int(r[0]) for r in db.execute('select distinct scode from nvis_race_entry_players')}
    # 返す一覧を空で用意する
    out = []
    # 登録番号を小さい順に1つずつ見る
    for sc in sorted(allsc):
        # その選手が現役の辞書にいれば名前・年齢・級班を取る。いなければ全部空
        nm, age, cls = act.get(sc, ('', '', ''))
        # 名簿の1行を足す。生年月日と期は空、現役は辞書にいれば '1'、いなければ '0'
        out.append({'登録番号': str(sc), '選手名': nm or '', '生年月日': '', '年齢': str(age or ''), '期': '', '級班': cls or '', '現役': '1' if sc in act else '0'})
    # 何人分作ったかを出す
    log(f'控え(work.db)から作った: {len(out)}人')
    # 名簿の行の一覧を返す
    return out
```

【関数 check】

```python
# check という関数を作る。名簿の行の一覧を受け取り、使える行だけを返す
def check(rows: 'list[dict[str, str]]') -> 'list[dict[str, str]]':
    # 関数の説明の文。登録番号が数字で、現役なら名前がある行だけを残す。人数が下限より少なければ ValueError
    """名簿の行を確かめ、使える行（登録番号が数字で、現役なら名前がある）だけを返す。選手・現役の人数が下限より少なければ ValueError"""
    # 登録番号が数字の行だけを残す
    ok = [r for r in rows if r['登録番号'].isdigit()]  # 引退した選手は名前が無くても残す（向きの判定に使う）
    # その中で、現役で名前のある行を数える用に集める
    act = [r for r in ok if r['現役'] == '1' and r['選手名']]
    # 現役なのに名前が無い行を外す（現役でない行は名前が無くても残す）
    ok = [r for r in ok if r['現役'] != '1' or r['選手名']]  # 名前の無い現役は照合に使えないので外す
    # 全体が1000人より少ないか、現役が500人より少なければ
    if len(ok) < MIN_ALL or len(act) < MIN_ACTIVE:
        # 人数と下限を書いて例外（ValueError）を投げる（名簿.csv は書き換えない）
        raise ValueError(f'名簿が少なすぎる（選手{len(ok)}人・現役{len(act)}人。下限{MIN_ALL}人・{MIN_ACTIVE}人）')
    # 使える行を返す
    return ok
```

【関数 write】

```python
# write という関数を作る。名簿の行の一覧・名簿.csv の場所 out・表示の関数 log を受け取る。何も返さない
def write(rows: 'list[dict[str, str]]', out: str, log: 'Callable[[str], None]') -> None:
    # 関数の説明の文。一時ファイルに書いて読めることを確かめてから置き換え、前の名簿が読めれば 名簿_前回.csv に残す
    """名簿の行を名簿.csv に書く。一時ファイルに書いて読めることを確かめてから置き換え、前の名簿が読めれば 名簿_前回.csv に残す"""
    # 名簿.csv を置くフォルダが無ければ作る（exist_ok=True：もうあっても誤りにしない）
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # 読む側と同じ名簿の部品をここで読み込む
    from data import roster  # 読み取り側と同じ名簿の部品（2026-10-08 data フォルダへ移した）

    # 一時ファイル（名簿.csv.tmp）に書く。with を無事に抜けたら名簿.csv に置き替わる
    with write_then_replace(out) as tmp:
        # 一時ファイルを書く形（'w'）で開く。BOM 付き UTF-8（Excel で開いても化けない）、改行は csv の部品に任せる（newline=''）
        with open(tmp, 'w', encoding='utf-8-sig', newline='') as f:
            # 辞書の行を CSV に書く道具を作る。列の並びは COLS
            w = csv.DictWriter(f, fieldnames=COLS)
            # 見出しの行を書く
            w.writeheader()
            # 全部の行を書く
            w.writerows(rows)
        # 書いた一時ファイルを、読む側と同じ読み方で読んでみる（読めなければ例外で、置き替えない）
        roster.read(tmp)  # 読み取り側と同じ読み方で読めることを確かめてから置き換える（読めなければ例外で、置き替えない）
        # 今の名簿.csv が読めるなら
        if readable(out):
            # それを 名簿_前回.csv に写す（copy2：更新時刻も一緒に写す）。壊れた名簿で良い控えを上書きしないため、読めるときだけ
            shutil.copy2(out, os.path.join(os.path.dirname(out), '名簿_前回.csv'))  # 壊れた名簿で良い控えを上書きしない
    # 作り直したことと、選手の数・現役の数を出す（sum の中は「現役が '1' なら 1 として数える」）
    log(f'名簿を作り直した: {out}（選手{len(rows)}人・現役{sum(r["現役"] == "1" for r in rows)}人）')
```

【関数 main】

```python
# main という関数を作る。引数の一覧 argv と表示の関数 log（既定は logger.info）を受け取り、終了コードを返す
def main(argv: 'list[str]', log: 'Callable[[str], None]' = logger.info) -> int:
    # 関数の説明の文。材料は DB → 置き場のファイルの順（--workdb なら控えの work.db）。0＝作り直した／3＝新しい材料が無い／1＝失敗
    """名簿を作り直す入口。材料は DB → 置き場のファイルの順（--workdb なら控えの work.db）。終了コード（0=作り直した／3=新しい材料が無い／1=失敗）を返す"""
    # 引数から設定.json の場所を取る（無ければ止まる）
    cf = conf_path(argv)
    # 設定.json を読んで確かめ、場所の項目を環境変数にも入れる
    s = config.Settings.load(cf)  # 場所の項目を確かめ、環境変数にも入れる（2026-10-09）
    # 設定.json の「台帳フォルダ」に、見張りと同じ形の詳しい記録（詳しい記録_日付.log）を書き足す。受け止めた失敗の理由と道筋も DEBUG から残る。台帳フォルダが書いてなければ何もしない。足せないときは理由を注意で出して続ける（名簿づくりは止めない）。見張りは名簿づくりを別の処理で動かすので、見張りの記録とは出し先が重ならない（2026-10-19）
    add_detail(s.book_dir)  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く（見張りは名簿づくりを別の処理で動かすので、出し先は重ならない）
    # 設定.json の中身そのものを C に、名簿.csv の場所を out に入れる
    C, out = s.raw, s.roster_file
    # 名簿の行はまだ無い（None）
    rows = None
    # 失敗は「注意」「異常」の細かさで、道筋を付けて出す（2026-10-10。前はふつうの表示と同じ INFO で、道筋が無かった）
    # 2026-10-19 try/except をなくす（精髄 04 I15）。DBの失敗（置き場のファイルへ続ける）と、それ以外の失敗（終了コード1）を catch（logger.catch）で受け、記録の文と終了コードは前と同じ
    # 受け止めた失敗を入れる空の一覧 caught を作る
    caught: list[BaseException] = []
    # ここから字下げの中で、どんな種類の失敗（Exception の仲間）が起きても、止めずに受け止めて caught に足し、with の外の次の行へ進む。SystemExit（止まる理由の文で止める知らせ）は Exception の仲間ではないので、ここでは受け止めない
    with catch(Exception, caught.append):
        # 引数に --workdb があれば
        if '--workdb' in argv:
            # 手元の控えから名簿の行を作る
            rows = from_workdb(s.active_since, log)
        # そうでなければ（ふだんの道）
        else:
            # DB の項目の書き忘れを確かめる
            why = db_problem(C)
            # 問題があれば
            if why:
                # 「名簿を作れなかった（前のまま）」と理由を、異常（ERROR）で出す
                logger.error(f'名簿を作れなかった（前のまま）: {why}')
                # 終了コード1（失敗）を返す
                return 1
            # DB の失敗を入れる空の一覧 db_caught を作る（外側の caught とは別にする。DB の失敗は終わりにせず、置き場のファイルへ続けるため）
            db_caught: list[BaseException] = []
            # 字下げの中で、どんな種類の失敗（Exception の仲間）が起きても、止めずに受け止めて db_caught に足す
            with catch(Exception, db_caught.append):
                # DB から名簿の行を読む（接続先が無ければ None）
                rows = from_db(C, log)
            # DB で失敗したかの印。db_caught に何か入っていれば真（bool：真か偽に直す）
            dberr = bool(db_caught)
            # DB で失敗していたら
            if db_caught:
                # 受け止めた失敗を e に入れる
                e = db_caught[0]
                # 例外の道筋を付けて、注意（WARNING）で「DBから読めなかった（置き場のファイルを見る）」と出す。理由の文は200字まで
                logger.opt(exception=e).warning(f'DBから読めなかった（置き場のファイルを見る）: {type(e).__name__}: {str(e)[:200]}')
            # DB から行が来なかったら（接続先が無い、または失敗）
            if rows is None:
                # バックアップが書き出しより新しければ、名簿・あっせん・予定表の置き場のファイルを先に作り直す（行末のとおり。予定表は 2026-10-26 から）
                from_backup(C, out, s.mediation_file, log, s.schedule_file)  # 2026-10-26 バックアップが新しければ、置き場のファイルを先に作り直す
                # 置き場のファイルから読む（新しくなければ None）
                rows = from_file(C, out, log)
            # 行が無く、DB で失敗していたら
            if rows is None and dberr:
                # DB からも置き場のファイルからも作れなかったと、異常で出す
                logger.error('名簿を作れなかった（前のまま）。DBから読めず、置き場のファイルも新しくない')
                # 終了コード1（失敗）を返す
                return 1
        # どの道でも行が無ければ
        if rows is None:
            # 「新しい材料が無い。名簿は前のまま」と出す
            log('新しい材料が無い。名簿は前のまま')
            # 終了コード3を返す
            return 3
        # 行を確かめ（check）、名簿.csv に書く（write）
        write(check(rows), out, log)
        # 終了コード0（作り直した）を返す
        return 0
    # ここに来るのは、上の字下げの中で失敗が起きて受け止めたときだけ（うまくいけば上の return で終わっている）。受け止めた失敗を e に入れる
    e = caught[0]
    # 例外の道筋を付けて、異常（ERROR）で「名簿を作れなかった（前のまま）」と理由を出す。理由の文は300字まで
    logger.opt(exception=e).error(f'名簿を作れなかった（前のまま）: {type(e).__name__}: {str(e)[:300]}')
    # 終了コード1（失敗）を返す
    return 1
```

【直接動かしたときだけ動く所】

```python
# このファイルを直接動かしたときだけ、この下が動く（ほかのファイルから読み込まれたときは動かない）
if __name__ == '__main__':
    # 画面の出し先を用意する（settings/logging.json の「道具の画面」のとおり）
    setup_tool()

    # この中で止まる理由の文が出たら、loguru で出して終了コード1で止める
    with stop_reasons():
        # main を動かし、返った終了コードでプログラムを終える（sys.argv[1:]：コマンドの引数のうち、ファイル名の後ろ全部）
        sys.exit(main(sys.argv[1:]))
```


### このファイルのくせ・直すべき点

くせ
・表示の関数 log を引数で受け取る（既定は logger.info）。ふつうの表示は log、失敗は logger.warning・logger.error と、細かさで使い分けている（2026-10-10 から。前は失敗も INFO だった）。
・名簿の読み方は「書いた物を、読む側（data/roster.py の read）と同じ読み方で読めるか」で確かめる。書く側と読む側の食い違いを、置き換える前に見つける作り。
・main の中の catch(Exception, …) は SystemExit を受け止めない（SystemExit は Exception の仲間ではないため）。設定.json の誤りや OCR_WORKDB が無いときは、下の with stop_reasons(): まで出て、理由の文が CRITICAL で出る（終了コード1）。
・main の受け止めは2重になっている。内側（db_caught）は DB の失敗だけを受け止め、注意を出して置き場のファイルへ続ける。外側（caught）はそれ以外の失敗を受け止め、異常を出して終了コード1にする（2026-10-19 に try / except から書き換えた。記録の文と終了コードは前と同じ）。
・readable・main は、with catch(…) の中で return して関数を終える。with の下の行まで進むのは失敗を受け止めたときだけなので、そこでは caught[0] をそのまま使う。

［コード・試験・記録で確かめた］
・場所：main の db_problem（218〜221行目）。
・今こう：「名簿_DBの接続先」が書いてあるのに DB名・取り出し文が無いと、置き場のファイル（名簿_DB書き出し.tsv）を見ずに終了コード1で終わる。
・何が困るか：設定.json の書きかけ（接続先だけ書いた）で、置き場のファイルが新しくても名簿が作り直されない。理由の文は出るので、気づくことはできる。
・こう直すとよい：わざと（書き間違いに気づかせるため）かどうかを確かめる。相談したい点。

・場所：from_db のパスワードの読み（87行目）、from_file の open(src, 'rb').read()（135行目）、from_workdb の sqlite3.connect（167行目）。
・今こう：ファイルや DB を開いて、with や close で閉じていない（閉じるのは Python の後片付け任せ）。from_db の DB の接続は with（contextlib.closing）で閉じている。
・何が困るか：名簿づくりは1回動いて終わる処理なので、実害は小さい。
・こう直すとよい：with にそろえる。

・場所：from_file の見出しの読み（151行目）。
・今こう：置き場のファイルが空（0行）だと r[0] が無く IndexError になる。main の catch(Exception, …) が受け止めて「名簿を作れなかった（前のまま）」で終了コード1。
・何が困るか：理由が「IndexError」としか出ず、「ファイルが空」と分かりにくい。名簿は前のままなので、読み取りは止まらない。

====

## (3) karimen/data/names.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
紙から読んだ帯の文字と、名簿の1人を照らし合わせる道具です。照合の3段目（match/page_rows.py）と判定（judge/verdict.py）が使います。
・名前：名簿の名前の字が、読んだ文字の中にどれだけあるか（一致率）を数える。6割以上なら「名前が合った」
・級班：読んだ文字から級班（SS・S1 など）を拾い、名簿と同じなら「級班が合った」
・年齢：読んだ文字から「数字2つ＋才・歳」を拾い、名簿の年齢との差が1以内なら「年齢が合った」
・期：名前の字が崩れて6割に届かなくても、3割以上合い、期・級班・年齢が全部合えば「名前が合った」の代わりにする
・登録番号の補正：読んだ番号が名簿と合わないとき、1字だけ違う番号で、期・名前・（級班か年齢）が合う選手がちょうど1人なら、その番号に直す

### 開発者向け：中にある物
関数はどれも副作用なし（入力を見て値を返すだけ）。

| 関数 | 入力 | 出力 | 使う所（grep で確かめた） |
|--|--|--|--|
| check_name(texts, m_) | 帯の文字の一覧・名簿の1人（name・age・cls・ki の辞書） | (合った項目の一覧, 名前の一致率 0〜1) | check_name_ki・fix_reg・judge/verdict.py |
| check_name_ki(texts, m_, ki) | 上と、読んだ期 | 上と同じ形（期で補った物は頭に「名前」、終わりに「期」） | match/page_rows.py |
| fix_reg(active, reg, ki, texts) | 名簿の現役・読んだ登録番号・読んだ期・帯の文字 | 直した番号か空の文字 | match/page_rows.py |
| name_reasons(ok, hit) | 合った項目・一致率 | 要確認の理由の一覧（無ければ空） | match/page_rows.py・judge/verdict.py |

数の決まり：名前の一致率の合格 0.6、期で補うときの下限 0.3、年齢の差 1 以内、登録番号は数字5つ。どれもコードの中に直接書いてある（名前の付いた定数ではない）。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ファイルの説明の文。名簿との照らし合わせ（名前・級班・年齢・期）と、登録番号の1字の補正（2026-10-08 に照合から分けて data に置いた。中身は1文字も変えていない）
"""名簿との照らし合わせ（名前・級班・年齢・期）と、登録番号の1字の補正（2026-10-08 構成の作り直しで照合から分け、名簿の側として data に置いた。中身は1文字も変えていない）"""

# re（正規表現の部品）を読み込む
import re
# common/text.py から、文字の形をそろえる normalize_text と、名前を比べやすくする normalize_name を読み込む
from common.text import normalize_text, normalize_name
# TYPE_CHECKING を読み込む（型の検査のときだけ真になる値）
from typing import TYPE_CHECKING

# 型の検査のときだけ、この下の読み込みをする
if TYPE_CHECKING:
    # Any を読み込む（型の注釈だけで使う）
    from typing import Any

# common/text.py から、級班の形 CLS を読み込む
from common.text import CLS  # 級班の書き方（照合の前半と1か所で決める。2026-10-10）

# 年齢の「才」の字（2026-10-24 読み違いの字と分けた。この3字は前と同じく、どの照らしにも使う）
# 年齢の数字の後ろに来てよい字（どの照らしにも使う）
AGE_MARKS = '才歳オ'
# FAXで「才」を読み違えた字（2026-10-24 過去の紙の約120本で、年齢の数字の後ろが 寸47・年19・中14・字11・子8・手5 回。
# 奈良 10/23 21:11 11R 3番車は「40手」で年齢が照らせず、期の読み違いを名簿の期で救えずに人へ回った）。
# 中・子・年などは名前の頭の字にもなり、登録番号の下2桁の後ろに名前が続くと年齢でない数を拾う。前に数字が続く2桁は拾わず、合っても AGE_MISREAD_PROOF の印にして、
# 名前・級班まで合った行の期を名簿の期で救う所（judge/verdict.py の _ki_from_roster）にだけ使う。級班・年齢の照らし・名前の代わりの照らし（check_name_ki）には使わない
# 2026-11-06 「X」「+」を足した（小倉 11/05 23:32 1R：年齢の箱が「37X」「26+」で、期の読み違い（111→11）と、その巻き添えで期の照らしに止まった2人が、
# 名前・級班まで名簿と合うのに期を名簿の期で救えず人へ回った）。使い道は上と同じく期を名簿の期で救う所だけ
# 読み違いの字の一覧（2026-11-06 に X・+ を足した）
AGE_MISREAD = '寸年中字子手X+'
# 読み違いの字で年齢が合ったときに、合った項目の一覧へ入れる印
AGE_MISREAD_PROOF = '年齢(才の読み違い)'
```

【関数 without_proof】

```python
# without_proof という関数を作る。合った項目の一覧 ok を受け取り、才の読み違いの印を除いた一覧を返す
def without_proof(ok: 'list[str]') -> 'list[str]':
    # 関数の説明の文。合った項目の数で決める所（fix_reg・rival_reasons・name_reasons・読み直しの線）はこれで数え、印の無かった #82 の前と同じにする。前は印を2つ目と数え、名前と「40手」だけで登録番号を1字違いの別の選手に直す道があった
    """合った項目から AGE_MISREAD_PROOF の印を除く。数で決める所はこれで数え、#82 の前と同じにする（2026-10-24 印を2つ目と数え、fix_reg が名前と「40手」だけで1字違いの別の選手に直す道があった）"""
    # 印でない項目だけを残した一覧を返す
    return [x for x in ok if x != AGE_MISREAD_PROOF]
```

【関数 check_name】

```python
# 2026-10-10：名簿の名前が空なら一致率0（合わない扱い）にした（前は0で割って ZeroDivisionError で止まった）
# check_name という関数を作る。帯（紙の1人分の横長の部分）から読んだ文字の一覧 texts と、名簿の1人 m_（name・age・cls・ki の辞書）を受け取り、(合った項目の一覧, 名前の一致率) を返す
def check_name(texts: 'list[str]', m_: 'dict[str, Any]') -> 'tuple[list[str], float]':
    # 関数の説明の文。合った項目（名前・級班・年齢）と名前の一致率を返す。名簿の名前が空なら一致率は0
    """帯の文字と名簿の1人を照らす。合った項目（名前・級班・年齢）と名前の一致率を返す。名簿の名前が空なら一致率0"""
    # 読んだ文字を全部つなげて、名前を比べる形にする（空白を消し、古い字を今の字に）
    t_ = normalize_name(''.join(texts))
    # 合った項目を入れる一覧を空で用意する
    ok_ = []
    # 読んだ文字を空白でつなぎ、形をそろえ、大文字にして空白を消してから、級班の形（CLS）に当たる物を全部拾い（findall）、それぞれの中の空白も消す
    cl_ = [c.replace(' ', '') for c in CLS.findall(normalize_text(' '.join(texts)).upper().replace(' ', ''))]
    # 読んだ文字の1つ1つから「数字2つ＋空白0個以上＋才・歳・オのどれか」の形を全部探し（finditer）、数字の所を整数にして年齢の候補の一覧にする
    ag_ = [int(m.group(1)) for x in texts for m in re.finditer(rf'(\d{{2}})\s*[{AGE_MARKS}]', x)]
    # 才の読み違いの字（寸・年・中・字・子・手）の前の2桁も年齢の候補にする。ただし前に数字が続く2桁（登録番号の下2桁など）は拾わない（(?<!\d) は「直前が数字でない」。2026-10-24）
    # 読み違いの字は帯の字をつないでから探す（箱が数字の途中で割れた「145」「37中村」でも、登録番号の下2桁を年齢と拾わない。2026-10-24）
    # 帯の字を全部つないだ1つの文字で探す（''.join）
    ag2_ = [int(m.group(1)) for m in re.finditer(rf'(?<!\d)(\d{{2}})\s*[{AGE_MISREAD}]', ''.join(texts))]
    # 名簿の名前を、比べる形（空白を消し、古い字を今の字に）にして nm_ に取る
    nm_ = normalize_name(m_['name'])
    # 名簿の名前の1字ずつについて、読んだ文字の中にあるかを数え、名前の字の数で割る（名前の一致率。字の順番は見ない）。名簿の名前が空なら割らずに0（合わない扱い）
    hit_ = sum(ch in t_ for ch in nm_) / len(nm_) if nm_ else 0.0
    # 一致率が 0.6（6割）以上なら
    if hit_ >= 0.6:
        # 「名前」が合ったことにする
        ok_.append('名前')
    # 名簿の級班が、読んだ級班の候補の中にあれば
    if m_['cls'] in cl_:
        # 「級班」が合ったことにする
        ok_.append('級班')
    # 読んだ年齢の候補のどれかが、名簿の年齢との差1以内なら（any：1つでも真なら真。abs：差の大きさ）
    if any(abs(x - m_['age']) <= 1 for x in ag_):
        # 「年齢」が合ったことにする
        ok_.append('年齢')
    # 才・歳・オで合わず、才の読み違いの字の候補のどれかが名簿の年齢との差1以内なら（2026-10-24）
    elif any(abs(x - m_['age']) <= 1 for x in ag2_):
        # 読み違いの字で合った印を入れる（期を名簿の期で救う所だけが数える）
        ok_.append(AGE_MISREAD_PROOF)
    # 合った項目の一覧と一致率を返す
    return ok_, hit_
```

【関数 check_name_ki】

```python
# check_name_ki という関数を作る。check_name の材料に、読んだ期 ki を足して受け取る
def check_name_ki(texts: 'list[str]', m_: 'dict[str, Any]', ki: str) -> 'tuple[list[str], float]':
    # ここから31行目までが関数の説明の文。check_name に期の一致を足す（2026-10-04）。名前の字が崩れて一部しか合わない（防府7R5番 辰己 →「宸岂」）ときでも、
    """check_name に、期の一致を足す（2026-10-04）。名前の字が崩れて一部しか合わない（防府7R5番 辰己→「宸岂」）ときでも、
    # 読んだ期が名簿の期と同じで、級班・年齢も合い、名前の字が1つ以上合えば、名前の確認の代わりにする。「"""」で説明の文が終わる
    読んだ期が名簿の期と同じで、級班・年齢も合い、名前の字が1つ以上合えば、名前の確認の代わりにする"""
    # まず check_name で照らす
    ok, hit = check_name(texts, m_)
    # 名前は合わなかったが、一致率が 0.3 以上で、読んだ期が数字で名簿の期と同じで、級班と年齢が両方合ったなら
    if '名前' not in ok and hit >= 0.3 and str(ki).isdigit() and m_.get('ki') == int(ki) and '級班' in ok and '年齢' in ok:
        # 頭に「名前」を、終わりに「期」を足す（名前の確認の代わりにした印）
        ok = ['名前'] + ok + ['期']
    # 合った項目の一覧と一致率を返す
    return ok, hit
```

【関数 twin】

```python
# twin という関数を作る。帯の字 texts・照らした名簿の1人 m_・名簿の現役 active・読んだ番号 reg・補正の前の番号 reg0（どちらも使わない）を受け取り、ほかに合う選手の登録番号か None を返す
def twin(texts: 'list[str]', m_: 'dict[str, Any]', active: 'dict[int, dict[str, Any]]', reg: str, reg0: str = '') -> int | None:
    # 関数の説明：名簿の現役の、m_ のほかの選手で、同じ帯の字で名前・級班と年齢（印も）が合い、名前の一致率も同じか高い選手がいれば、その登録番号を返す
    """名簿の現役の、m_ のほかの選手で、同じ帯の字 texts で名前（6割以上）・級班と年齢（±1。才の読み違いの字の印も）が合い、
    # 説明の続き
    名前の一致率も m_ と同じか高い選手がいれば、その登録番号を返す。いなければ None。reg・reg0 は使わない（呼ぶ側の形をそろえるため残す）
    # 説明の続き
    （2026-10-24 登録番号を2字読み違えると、名前の6割・級班・年齢±1が合う別の選手になる。名簿の現役で62組。坂本周輝 14792 と坂本周作 14982）。
    # 説明の続き
    2026-10-24 初めは一致率を比べず、紙どおりの 鈴木 幸紀 13197（一致率1）を、鈴木 誠 13608（一致率0.67）で止めた（四日市 10/21 21:21 4R 5番車）。
    # 説明の続き
    相手を2字違いまでに絞ったこともあるが、3字以上の読み違いで別の選手のまま確定する形が名簿の総当たりで595件残ったので、名簿の現役の全員を相手にする"""
    # 照らした選手の名前の一致率を取る（[1] は返る2つ組の2つ目）
    hit = check_name(texts, m_)[1]
    # 帯の字を全部つないで、名前を比べる形にする
    t_ = normalize_name(''.join(texts))
    # 名簿の現役の番号を、小さい順に1つずつ見る
    for s in sorted(active):
        # その番号の選手
        p = active[s]
        # その選手の名前を比べる形にする（作った物は控えて使い回す）
        nm = _norm_name(p.get('name'))
        # 照らした選手そのものか、名前が空か、名前の一致率が NAME_KI_MIN より低ければ（名前が合うことがない）
        if p is m_ or not nm or sum(ch in t_ for ch in nm) / len(nm) < NAME_KI_MIN:  # 名前の一致率は check_name と同じ数え方（速さのため先にふるう）
            # 次の選手へ
            continue
        # 同じ帯の字で照らし、合った項目と名前の一致率を取る
        o, h = check_name(texts, p)
        # 名前・級班と、年齢か印が合い、名前の一致率も照らした選手と同じか高ければ
        if '名前' in o and '級班' in o and ('年齢' in o or AGE_MISREAD_PROOF in o) and h >= hit:
            # その選手の登録番号を返す
            return s
    # ほかに合う選手がいなければ None を返す
    return None
```

【関数 fix_reg】

```python
# fix_reg という関数を作る。名簿の現役 active（登録番号 → 選手の辞書）・読んだ登録番号 reg・読んだ期 ki・帯の文字 texts を受け取り、直した登録番号か空の文字を返す
def fix_reg(active: 'dict[int, dict[str, Any]]', reg: str, ki: str, texts: 'list[str]') -> str:
    # ここから40行目までが関数の説明の文。読んだ番号が名簿に無い・名前と合わないとき、1字だけ違う番号で、名簿の期が読んだ期と同じで、名前と（級班か年齢）が合う選手が
    """active：名簿の現役（Roster.active）。読んだ登録番号が名簿に無い・名前と合わないとき、1字だけ違う番号で、名簿の期が読んだ期と同じで、名前と（級班か年齢）が合う選手が
    # ちょうど1人なら、その番号を返す（2026-10-04 大宮：15918 を 16918、15693 を 15093 と読み、きれいな紙の2人が人に回った）。「"""」で説明の文が終わる
    ちょうど1人なら、その番号を返す（2026-10-04 大宮：15918を16918、15693を15093と読み、きれいな紙の2人が人に回った）"""
    # 期が数字でないか、番号がちょうど数字5つでなければ（re.fullmatch：文字全体がその形に合うか）
    if not str(ki).isdigit() or not re.fullmatch(r'\d{5}', reg or ''):
        # 直さずに空の文字を返す
        return ''
    # 候補の番号を入れる一覧を空で用意する
    got = []
    # 番号の1字目から5字目まで、どの位置を直すかを順に試す（range(5)＝0〜4）
    for p_ in range(5):
        # その位置に入れる数字を 0〜9 まで順に試す
        for d_ in '0123456789':
            # 元の数字と同じなら
            if d_ == reg[p_]:
                # 試さずに次へ
                continue
            # その位置だけを差し替えた番号を作る（reg[:p_] は前の部分、reg[p_ + 1 :] は後ろの部分）
            c_ = reg[:p_] + d_ + reg[p_ + 1 :]
            # その番号の選手を名簿の現役から探す（いなければ None）
            m2 = active.get(int(c_))
            # いないか、名簿の期が読んだ期と違えば
            if not m2 or m2.get('ki') != int(ki):
                # 次の候補へ
                continue
            # その選手と帯の文字を照らす（一致率は使わないので _ で受け捨てる）
            ok2, _ = check_name(texts, m2)
            # 名前が合い、合った項目が2つ以上（名前と、級班か年齢）なら
            if '名前' in ok2 and len(without_proof(ok2)) >= 2:
                # 候補に足す
                got.append(c_)
    # 候補がちょうど1つならその番号を、0個か2個以上なら空の文字を返す（決められないときは直さない）
    return got[0] if len(got) == 1 else ''
```

【定数 RIVAL・NAME_KI_MIN・NAME_FULL と関数 rival_reasons（別の選手のまま確定する道を塞ぐ。2026-10-20 足した。2026-10-24 名簿の現役の全員を見る）】

```python
# 別の選手で確定になる穴を塞いだときの要確認の理由の頭に名前を付ける（行末のとおり 2026-10-20。2026-10-24 から名簿の現役の全員を見る）
RIVAL = '別の選手も名簿と合う'  # 別の選手で確定になる穴を塞いだときの要確認の理由の頭（2026-10-20。2026-10-24 名簿の現役の全員を見るので「1字違いの」を外した）
# 名前の代わりを認める名前の一致率の下限（0.3）に名前を付ける。これより低い選手は名前が合うことがないので、照らす前にふるい落とす
NAME_KI_MIN = 0.3  # check_name_ki が名前の代わりを認める名前の一致率の下限。これより低い選手は名前が合うことがないので照らさない
# 名前の字が全部合ったときの一致率（1.0）に名前を付ける（2026-10-24 から rival_reasons では使わず、試験で使う）
NAME_FULL = 1.0  # 名前の字が全部合ったときの一致率（2026-10-24 から rival_reasons は一致率1の行も確かめる。試験で使う）


# rival_reasons という関数を作る。名簿の現役 active・読んだ登録番号 reg・帯の文字 texts・読んだ期 ki・合った項目 ok・名前の一致率 hit・補正の前の番号 reg0（使わない）を受け取り、要確認の理由の一覧（0か1つ）を返す
def rival_reasons(active: 'dict[int, dict[str, Any]]', reg: str, texts: 'list[str]', ki: str, ok: 'list[str]', hit: float, reg0: str = '') -> 'list[str]':
    # 説明の1行目。名前で通った行で、名簿の現役のほかの選手も同じ帯の字で通るか、を見る
    """名前で通った行で、名簿の現役のほかの選手も（reg0 は使わない。呼ぶ側の形をそろえるため残す）、
    # 説明の続き
    同じ帯の字（texts）で同じように通り（check_name_ki で名前と、ほかに1つ以上）、名前の一致率も同じか高いなら、どちらの選手か決められないので要確認の理由を1つ返す。
    # 説明の続き
    一致率を比べるのは、読んだ選手の名前の字の方がよく合う行（紙どおりに読めた行）を止めないため（過去の紙で、松阪 10/01 16:47 の3R 4番車 古川 尚耶（一致率0.75）が、
    # 説明の続き
    名前の代わりに期で通る 14222（一致率0.5）で止まった）。
    # 説明の続き
    いなければ空（今までどおり）。名前で通っていない行も空。
    # 説明の続き
    2026-10-20 登録番号の1字の読み違いが別の選手の番号になると、その選手のまま確定した（名簿で起きうる形は、1字違いで名簿にいる組 50,342通りのうち65通り：
    # 説明の続き
    期で名前の代わり52・名前の一致率0.6以上13）。1字違いの候補は、形の似た数字に限らず全部の数字で見る。
    # 説明の続き
    2026-10-24 名簿の総当たりで、登録番号を2字読み違えて別の選手（期も同じ）になり、名前と級班で確定する形が #82 の前から1,353件（465組）残っていた
    # 説明の続き
    （坂本周輝 14792 を 14982 坂本周作と読む形など）。1字違いの番号だけでは2字離れた紙の選手を見つけられないので、2字違いまで見る。
    # 説明の続き
    2026-10-24 番号の近さで相手を切る（2字違いまで）と、3字以上の読み違いで別の選手のまま確定する形が、名簿の総当たりで595件（141組）残った
    # 説明の続き
    （野崎 修一 11346 を 11451 重 一徳と読む形など）。番号の近さでは切らず、名簿の現役の全員を相手にする。
    # 説明の続き
    その代わり、正しく確定していた行も帯の字のごみで別の選手と合って止まる（過去の出力の確定3,501行で67行。AI に回り、名前と番号が読めれば確定に戻る）。
    # 説明の続き
    2026-10-24 前は名前の一致率が1で期を名前の代わりに使っていない行を確かめなかったが、2字違いの別の選手の名前の字が帯の字（名前とごみ）に全部そろうと、
    # 説明の続き
    その選手のまま確定する道があったので、名前で通った行は全部確かめる（相手も一致率が同じか高いことが要るので、紙どおりの行は近い番号に名前の字が全部そろう選手がいるときだけ止まる）"""
    # 名前で通っていない・合った項目が2つ未満・登録番号が数字でない、のどれかなら
    if '名前' not in ok or len(without_proof(ok)) < 2 or not str(reg or '').isdigit():
        # 確かめずに空を返す（今までどおり）
        return []
    # 帯の字を全部つないで、名前を比べる形にする
    t_ = normalize_name(''.join(texts))
    # 名簿の現役の番号を、小さい順に1つずつ見る
    for c in sorted(active):
        # その番号の選手
        m2 = active[c]
        # その選手の名前を比べる形にする（作った物は控えて使い回す）
        nm = _norm_name(m2.get('name'))
        # 読んだ番号の選手そのものか、名前が空か、名前の一致率が NAME_KI_MIN より低ければ（名前が合うことがない）
        if c == int(reg) or not nm or sum(ch in t_ for ch in nm) / len(nm) < NAME_KI_MIN:  # 名前の一致率は check_name と同じ数え方（速さのため先にふるう）
            # 次の選手へ
            continue
        # その選手を、同じ帯の字と読んだ期で照らす（名前の代わりに期を使う道も同じ）。合った項目と名前の一致率を受け取る
        ok2, hit2 = check_name_ki(texts, m2, ki)
        # 名前と、ほかに1つ以上が合い、名前の一致率も読んだ選手と同じか高ければ（この選手でも同じように、同じ確かさ以上で通る）
        if '名前' in ok2 and len(without_proof(ok2)) >= 2 and hit2 >= hit:
            # どちらの選手か決められないので、理由「別の選手も名簿と合う(番号)」を返す（番号は5桁）
            return [f'{RIVAL}({c:05d})']
    # 通る別の選手がいなければ空を返す（今までどおり）
    return []


# 名簿の名前を比べる形にした物の控え（名簿の名前 → 比べる形）。名簿の全員を行ごとに照らすので、1回だけ作って使い回す
_NORM: 'dict[str, str]' = {}  # 名簿の名前 → 比べる形（名簿の全員を行ごとに照らすので、1回だけ作って使い回す）


# _norm_name という関数を作る。名簿の名前を受け取り、比べる形を返す
def _norm_name(name: str | None) -> str:
    # 関数の説明：名簿の名前を比べる形（normalize_name）にして返す。作った物は控えて使い回す
    """名簿の名前を比べる形（normalize_name）にして返す。作った物は控えて使い回す"""
    # 名前が None なら空文字を鍵にする
    k = name or ''
    # まだ控えに無ければ
    if k not in _NORM:
        # 比べる形を作って控える
        _NORM[k] = normalize_name(k)
    # 控えの比べる形を返す
    return _NORM[k]
```

【関数 name_reasons】

```python
# name_reasons という関数を作る。合った項目の一覧 ok と一致率 hit を受け取り、要確認（人が確かめる扱い）の理由の一覧を返す
def name_reasons(ok: 'list[str]', hit: float) -> 'list[str]':
    # 関数の説明の文。名前が合わない／級班・年齢とも合わない、の理由を返す。どちらでもなければ空
    """照らし合わせの結果（合った項目・名前の一致率）から、要確認の理由を返す（名前が合わない／級班・年齢とも合わない。どちらでもなければ空）"""
    # 名前が合っていなければ
    if '名前' not in ok:
        # 一致率を百分率の整数にして、「名前が名簿と合わない(○%)」を返す
        return [f'名前が名簿と合わない({int(hit * 100)}%)']
    # 「読み直し」の印と、才の読み違いの字で合った年齢の印を除いて数えた合った項目が2つより少なければ（名前だけで、級班も年齢も合わない）
    if len([x for x in without_proof(ok) if x != '読み直し']) < 2:  # 才の読み違いの字で合った年齢は数えない（2026-10-24）
        # 「級班・年齢とも合わない」を返す
        return ['級班・年齢とも合わない']
    # 理由は無いので空の一覧を返す
    return []
```


### このファイルのくせ・直すべき点

くせ
・変数の名前の後ろに「_」を付けた物が多い（t_・ok_・cl_・ag_・hit_・m_・p_・d_・c_）。照合から分けてきたときの書き方のまま（説明の文に「中身は1文字も変えていない」とある）。意味は付いていない。
・名前の一致率は、字の順番を見ない（名簿の名前の字が、読んだ文字のどこかにあれば1つと数える）。崩れた読み（説明の文の例：辰己 →「宸岂」）にも強いが、別の人の名前の字が混ざっても数えてしまう。そのため級班・年齢との2つ以上の一致を合わせて見る作り。
・name_reasons の「読み直し」は、合った項目の一覧に入ることがある印で、数えるときに外している。足すのはこのファイルではなく judge/verdict.py（帯を読み直して合ったとき）。

［コード・試験・記録で確かめた］
・場所：check_name の一致率（21行目）。
・直した（2026-10-10）：前は名簿の名前が空だと、0 で割ることになり ZeroDivisionError で止まった（名簿づくりの make_roster.py の check は名前の無い現役を外すので、ふつうは起きない。名簿.csv を手で直して現役の名前を消したときだけ起きた。data/roster.py の read は名前が空でも現役に入れる）。
  今は名前が空なら一致率0（名前は合わない扱い）にして、止まらずに続ける。級班・年齢は前のとおり見る。名前のある選手の結果は前と同じ（試験 tests/test_roster_venue_fixes.py の test_check_name_empty_roster_name・test_check_name_with_name_unchanged）。

====

## (4) karimen/data/roster.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
名簿.csv を読み、照合で使う形にして持つ部品です。見張りは起動のときに1回作り、終わるまで同じ1つを使います。名簿づくりが名簿.csv を置き換えたら、PDF と PDF の間で読み直します。

持つ物
・active（現役の選手）：登録番号 → 名前・年齢・級班・期。照合と確定に使う
・everyone（全員の登録番号）：引退した選手も含む。紙の向き（上下さかさまか）の判定に使う
・names（現役の名前）：登録番号 → 空白を除いた名前。AI の読みの確認に使う

年齢は、名簿の「年齢」の列ではなく、生年月日からその日の満年齢を数えます（生年月日が読めないときだけ「年齢」の列を使う）。試験では、環境変数 KARIMEN_TODAY で「その日」を決めて、見本と比べられるようにしています。生年月日が書いてあるのに日付として読めない現役の選手がいたときは、読むたびに、その人数と登録番号の例（5人まで）を1行にまとめて「注意」で記録に出します（2026-10-19 から。前は黙って「年齢」の列に回していた）。

名簿が読めないとき・名簿.csv の更新時刻が取れないときも、見張りは止まらず前の名簿で読み続けます。2026-10-19 からは、その理由を記録に残します（読めない理由の道筋は詳しい記録に。更新時刻が取れない理由は、理由が変わったときだけ「注意」で1回）。

### 開発者向け：中にある物

| 名前 | 種類 | 中身・寿命・副作用 | 使う所（grep で確かめた） |
|--|--|--|--|
| COLS | 定数 | 名簿.csv の列の並び（7列） | read・make_roster.py |
| age_on(bdate, day) | 関数 | 満年齢か None。数字は半角の 0〜9 だけを拾う（2026-10-19。前の isdigit は ፩ のような int() で直せない字も拾った）。日付としてありえない数字（年0・月が1〜12の外・その月に無い日）は、日付を作る前に条件で見分けて None（2026-10-19。前は datetime.date の ValueError を受け止めていた。答えは前と同じ）。副作用なし | read |
| _today() | 関数 | KARIMEN_TODAY があればその日、無ければ今日。副作用なし | read |
| read(path, day=None) | 関数 | (active, everyone, names) の3つ組。列が足りない・選手0人なら ValueError。副作用：ファイルを読む。生年月日が書いてあるのに読めない現役の選手がいれば、人数と登録番号の例を1行の注意（WARNING）で出す。古い字の表でそろえると別の名前の現役が同じ名前になる組があれば、組の数と例を1行の注意で出す（2026-10-28） | Roster.reload・make_roster.py |
| merged_names(nm) | 関数 | 現役の名前（登録番号 → 名前）を古い字の表でそろえたとき、元の名前は違うのに同じ名前になる組の文の一覧（同姓同名は入れない）。副作用なし（2026-10-28） | read・試験 |
| Roster(path) | クラス | 寿命：作ってから終わりまで。作るとすぐ1回読む（読めなくても止まらず、理由を error に入れる） | watch/startup.py・ocr/pages.py・judge/result.py・試験の道具 |
| Roster.reload(path=None) | 関数 | 読めたら True。副作用：入れ物の中身を入れ替え、場所・更新時刻・人数を覚える。読めなければ（OSError・ValueError・csv.Error を catch で受け止める）中身は前のまま、error に理由を入れ、道筋を DEBUG で出す（2026-10-19） | Roster の作るとき・watch/startup.py・watch/base/roster_daily.py |
| Roster.changed(path=None) | 関数 | 更新時刻が覚えた物と違えば True。更新時刻が取れなければ（ファイルが無い等。OSError を catch で受け止める）False。副作用：取れない理由が前に出した理由と違うときだけ注意（WARNING）を1回出し、その理由を mtime_error に覚える。取れたら mtime_error を空にする（2026-10-19） | watch/base/roster_daily.py |
| Roster.ok() | 関数 | 現役が1人以上なら True。副作用なし | watch/startup.py |

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから5行目までがファイルの説明の文。選手名簿（名簿.csv）を読み、照合で使う形にして持つ部品（2026-10-03。2026-10-10 Roster にまとめた）
"""選手名簿（名簿.csv）を読み、照合で使う形にして持つ部品（2026-10-03。2026-10-08 data フォルダへ移した。2026-10-10 Roster にまとめた）。
# 名簿.csv は data/make_roster.py が作る。列は 登録番号,選手名,生年月日,年齢,期,級班,現役
・名簿.csv は data/make_roster.py が作る。列：登録番号,選手名,生年月日,年齢,期,級班,現役
# 場所は設定.json の「名簿ファイル」。入口が Roster(場所) で1回だけ作り、使う部品（向きの判定・照合・判定・AIの確かめ）へ渡す
・場所は設定.json の「名簿ファイル」。入口が Roster(場所) で1回だけ作り、使う部品（読み取りの向きの判定・照合・判定・AIの確かめ）へ渡す
# このファイルを読み込んだだけでは名簿を読まない（Roster を作ったときに読む）
・読み込んだだけでは名簿を読まない（作ったときに読む）
# 名簿が無い・壊れているときは、入れ物を空にせず前の中身のまま（ok() が False なら見張りは読み取りを始めない）
・名簿が無い・壊れているときは、入れ物を空にせず前の中身のまま（ok() が False なら見張りは読み取りを始めない）
# 2026-10-28 読むたびに、古い字の表（settings/old_kanji.json）でそろえると別の名前の現役どうしが同じ名前になる組がないかを見て、あれば注意を出す。「"""」で説明の文が終わる
・読むたびに、古い字の表（settings/old_kanji.json）でそろえると別の名前の現役どうしが同じ名前になる組がないかを見て、あれば注意を出す（2026-10-28）"""

# csv（CSV を読む部品）を読み込む
import csv
# os（ファイルの更新時刻・環境変数を扱う部品）を読み込む
import os
# calendar（暦を扱う部品）を読み込む（その月が何日まであるかを調べるのに使う）
import calendar
# datetime（日付を扱う部品）を読み込む
import datetime
# unicodedata（文字の形をそろえる部品）を読み込む
import unicodedata
# loguru の logger を読み込む（表示と記録を出す部品）
from loguru import logger
# 失敗の受け止めの共通の形（common/catch.py）から catch を読み込む。catch は、記録の部品 loguru の受け止めの仕掛け（logger.catch）を、仕掛け自身の記録を出さない細かさ（0）にして包んだ物で、決めた種類の失敗だけを止めずに受け止める（2026-10-19 try/except の書き方をやめてこの形にした）
from common.catch import catch
# 名前をそろえる関数 normalize_name（common/text.py。古い字の表で今の字にする）を読み込む。merged_names が使う（2026-10-28）
from common.text import normalize_name
# TYPE_CHECKING を読み込む（型の検査のときだけ真になる値）
from typing import TYPE_CHECKING

# 型の検査のときだけ、この下の読み込みをする
if TYPE_CHECKING:
    # Any を読み込む（型の注釈だけで使う）
    from typing import Any

# COLS：名簿.csv の列の並び。書く側（make_roster.py）もこれを使う
COLS = ['登録番号', '選手名', '生年月日', '年齢', '期', '級班', '現役']
```

【関数 age_on】

```python
# age_on という関数を作る。生年月日の文字と、年齢を数える日 day を受け取り、満年齢か None を返す
def age_on(bdate: str | None, day: datetime.date) -> int | None:
    # 関数の説明の文。生年月日は YYYYMMDD・YYYY/MM/DD・YYYY-MM-DD のどれでもよい。読めなければ None
    """生年月日（YYYYMMDD・YYYY/MM/DD・YYYY-MM-DD）から、その日の満年齢。読めなければ None"""
    # 2026-10-19 数字は 0〜9 だけを拾う（isdigit は「፩」(U+1369) なども真で、int() が ValueError になり名簿の読み込みが止まるため。前は try で None にしていた）
    # 生年月日の形をそろえ（NFKC：全角の数字も半角に）、半角の 0〜9 の字だけを順につなぐ（区切りの / や - は落ちる）。前の書き方 isdigit（数字なら真）は、エチオピアの数字「፩」のように int()（文字を数に直す）で直せない字も数字とみなすので、try をなくした形のままだと下の int() の失敗（ValueError）で名簿の読み込みが止まる。それで 0〜9 の10字だけに絞った
    d = ''.join(ch for ch in unicodedata.normalize('NFKC', bdate or '') if ch in '0123456789')
    # 数字がちょうど8つでなければ
    if len(d) != 8:
        # None を返す
        return None
    # 2026-10-19 try/except をなくす（精髄 04 I15）。datetime.date が ValueError にする日付（年0・月が1〜12の外・その月に無い日）を先に条件で分ける
    # 頭の4字を年 y、次の2字を月 mo、残りを日 dd として数に直す（[:4] は頭から4字、[4:6] は5〜6字目、[6:] は7字目から。3つを1行で同時に入れる書き方）
    y, mo, dd = int(d[:4]), int(d[4:6]), int(d[6:])
    # 年が1以上（datetime.MINYEAR：日付で使える一番小さい年＝1）、月が1〜12、日が1〜その月の最後の日（calendar.monthrange(年, 月)[1]：その月の日数。うるう年の2月は29）、のどれかを満たさなければ（13月・2月30日など、ありえない日付なら）
    if not (y >= datetime.MINYEAR and 1 <= mo <= 12 and 1 <= dd <= calendar.monthrange(y, mo)[1]):
        # None を返す
        return None
    # 確かめた年・月・日で日付を作る
    b = datetime.date(y, mo, dd)
    # 年の差から、その年の誕生日がまだ来ていなければ1を引いて返す（(月, 日) の組の比べは、月を先に、同じなら日を比べる。真は1、偽は0として引き算される）
    return day.year - b.year - ((day.month, day.day) < (b.month, b.day))
```

【関数 _today】

```python
# _today という関数を作る。年齢を数える日を返す
def _today() -> datetime.date:
    # ここから38行目までが関数の説明の文。ふつうは今日。試験では環境変数 KARIMEN_TODAY（YYYY-MM-DD）で固定する
    """年齢を数える日（ふつうは今日）。試験では環境変数 KARIMEN_TODAY（YYYY-MM-DD）で固定する（2026-10-09。
    # 年齢は生年月日から数えるので、別の日に流すと誕生日を迎えた選手の年齢だけ変わり、見本と比べられなくなるため。本番では使わない。「"""」で説明の文が終わる
    年齢は名簿の生年月日から数えるので、別の日に流すと誕生日を迎えた選手の年齢の列だけ変わり、見本と比べられなくなる）。本番では使わない"""
    # 環境変数 KARIMEN_TODAY を取る（無ければ None）
    t = os.environ.get('KARIMEN_TODAY')
    # あればその日付（YYYY-MM-DD の形を日付に直す）、無ければ今日を返す
    return datetime.date.fromisoformat(t) if t else datetime.date.today()
```

【関数 read】

```python
# read という関数を作る。名簿.csv の場所と、年齢を数える日（省けば _today()）を受け取り、3つの入れ物の組を返す
def read(path: str, day: datetime.date | None = None) -> 'tuple[dict[int, dict[str, Any]], set[int], dict[int, str]]':
    # 関数の説明の文。(現役の選手の辞書, 全員の登録番号の集合, 名前の辞書) を返す（Roster の active・everyone・names になる）。おかしければ ValueError
    """名簿.csv を読んで (現役の選手の辞書, 全員の登録番号の集合, 名前の辞書) を返す（Roster の active・everyone・names になる）。おかしければ ValueError"""
    # 日が渡されなければ _today() の日を使う
    day = day or _today()
    # 現役の辞書 m、全員の集合 ro、名前の辞書 nm を空で用意する（3つを1行で同時に作る書き方）
    m, ro, nm = {}, set(), {}
    # 生年月日が書いてあるのに日付として読めない現役の選手の登録番号を集める一覧を、空で用意する（list[int]：整数を並べる一覧、という型の注釈）
    bad_bdate: list[int] = []  # 生年月日が書いてあるのに日付として読めない現役の選手（2026-10-19 前は黙って年齢の列に回していた）
    # 名簿.csv を開く。BOM 付きでも読める UTF-8、改行は csv の部品に任せる。with を抜けると閉じる
    with open(path, encoding='utf-8-sig', newline='') as f:
        # 1行目を見出しとして、各行を「見出し → 値」の辞書で読む道具を作る
        r = csv.DictReader(f)
        # COLS の列のうち、見出しに無い物を並べる（見出しが無ければ空の一覧として扱う）
        miss = [c for c in COLS if c not in (r.fieldnames or [])]
        # 足りない列があれば
        if miss:
            # 足りない列を書いて例外（ValueError）を投げる
            raise ValueError('名簿の列が足りない: ' + ','.join(miss))
        # 1行ずつ見る
        for x in r:
            # 登録番号の前後の空白を取る（空なら空の文字）
            s = (x['登録番号'] or '').strip()
            # 数字でなければ
            if not s.isdigit():
                # その行は飛ばす
                continue
            # 整数に直す
            sc = int(s)
            # 全員の集合に入れる（引退した選手も入る）
            ro.add(sc)
            # 現役の列が '1' でなければ
            if (x['現役'] or '').strip() != '1':
                # ここから下は飛ばして次の行へ（現役でない選手は、全員の集合にだけ入る）
                continue
            # 生年月日から、その日の満年齢を数える
            a = age_on(x['生年月日'], day)
            # 生年月日から数えられなければ
            if a is None:
                # 生年月日の列に何か書いてあれば（空白だけの物は除く）、日付として読めなかったということなので
                if (x['生年月日'] or '').strip():
                    # その選手の登録番号を、読めなかった選手の一覧に足す（空の生年月日は足さない）
                    bad_bdate.append(sc)
                # 年齢の列が数字ならそれを、そうでなければ 0 を使う
                a = int(x['年齢']) if (x['年齢'] or '').strip().isdigit() else 0
            # 選手名の前後の空白を取る
            name = (x['選手名'] or '').strip()
            # 期の前後の空白を取る
            ki_ = (x['期'] or '').strip()
            # 現役の辞書に入れる。名前は全角の空白を半角の空白に直し、年齢・級班・期（数字なら整数、そうでなければ None）を持たせる
            m[sc] = dict(name=name.replace('　', ' '), age=a, cls=(x['級班'] or '').strip(), ki=int(ki_) if ki_.isdigit() else None)
            # 名前の辞書には、全角と半角の空白を両方消した名前を入れる
            nm[sc] = name.replace('　', '').replace(' ', '')
    # 全員が0人か、現役が0人なら
    if not ro or not m:
        # 「名簿に選手がいない」で例外を投げる
        raise ValueError('名簿に選手がいない')
    # 生年月日が読めなかった現役の選手が1人でもいれば
    if bad_bdate:  # 1人ずつではなく、読むたびに1行にまとめて出す（2026-10-19 握りつぶしをなくす）
        # 注意（WARNING）で1行を出す。ここから76行目のかっこの終わりまでが1つの文（f'…' の文を2つ並べると、つながって1つの文になる）
        logger.warning(
            # 人数と、年齢は名簿の「年齢」の列を使ったこと（照合は続ける）
            f'名簿の生年月日が日付として読めない現役の選手が{len(bad_bdate)}人いた。年齢は名簿の「年齢」の列を使った（照合は続ける）。'
            # 登録番号の例（頭から5人まで「・」でつなぐ。map(str, …) は数を1つずつ文字に直す）と、名簿の場所と、対処（名簿の元の DB の選手の表の生年月日の書き方を見る）
            f'登録番号の例: {"・".join(map(str, bad_bdate[:5]))}。場所: {path}。対処: 名簿の元（DBの選手の表）の生年月日の書き方を見る'
        # warning のかっこの終わり
        )
    # 古い字の表でそろえると、元の名前は違うのに同じ名前になる現役の組を集める（下の merged_names）
    same = merged_names(nm)
    # 1組でもあれば
    if same:  # 2026-10-28 古い字の表に字を足して、別の選手を名前で見分けられなくなったとき（照合の別の選手の確かめで、どちらの行も人に回る）
        # 注意（WARNING）で1行を出す。かっこの終わりまでが1つの文
        logger.warning(
            # 組の数と、照合は続けること、例（頭から3組まで「／」でつなぐ）と、対処（表のファイルから、その字の組を外す）
            f'古い字の表でそろえると、名簿の別の名前の現役が同じ名前になる組が{len(same)}組あった（照合は続ける）。例: {"／".join(same[:3])}。対処: settings/old_kanji.json から、その字の組を外す'
        # warning のかっこの終わり
        )
    # 3つの入れ物を返す
    return m, ro, nm
```

【関数 merged_names（2026-10-28 足した）】

```python
# merged_names という関数を作る。現役の名前の辞書（登録番号 → 名前）を受け取り、同じ名前になる組の文の一覧を返す
def merged_names(nm: 'dict[int, str]') -> 'list[str]':
    # 関数の説明の文。組の文は「佐藤慎太郎 13162・佐藤愼太郎 13533」の形。無ければ空
    """現役の名前（登録番号 → 名前）を古い字の表でそろえたとき、元の名前は違うのに同じ名前になる組の文（「佐藤慎太郎 13162・佐藤愼太郎 13533」の形）。無ければ空（2026-10-28）"""
    # そろえた名前 → その名前になる（元の名前, 登録番号）の一覧、の入れ物を作る
    g: dict[str, list[tuple[str, int]]] = {}
    # 登録番号の小さい順に1人ずつ
    for sc, name in sorted(nm.items()):
        # そろえた名前の一覧に（元の名前, 登録番号）を足す（無ければ空の一覧を作ってから足す）
        g.setdefault(normalize_name(name), []).append((name, sc))
    # 元の名前が2種類以上ある組だけ（同姓同名は元の名前が同じなので外す）、「名前 番号」を「・」でつないだ文にして返す
    return ['・'.join(f'{n} {s}' for n, s in v) for v in g.values() if len({n for n, _ in v}) > 1]
```

【クラス Roster（頭の説明と持ち物）】

```python
# Roster というクラスを作る。選手名簿の入れ物
class Roster:
    # ここから86行目までがクラスの説明の文。寿命は作ってから終わりまで（見張りは起動から終わりまで1つを使い、名簿.csv が置き換わったら reload で中身だけ入れ替える）
    """選手名簿。寿命：作ってから終わりまで（見張りは起動から終わりまで1つを使い、名簿.csv が置き換わったら reload で中身だけ入れ替える）
    # active：登録番号 → dict(name, age, cls, ki)。現役だけ（照合・確定に使う）
    ・active：登録番号 → dict(name, age, cls, ki)。現役だけ（照合・確定に使う）
    # everyone：名簿にある登録番号すべて（引退を含む）。向きの判定に使う
    ・everyone：名簿にある登録番号すべて（引退を含む）。向きの判定に使う
    # names：登録番号 → 空白を除いた名前。現役だけ（AIの読みの確認に使う）
    ・names：登録番号 → 空白を除いた名前。現役だけ（AIの読みの確認に使う）
    # loaded_path・mtime・rows・n_active：最後に読めた名簿の場所・更新時刻・選手の数・現役の数。error：最後に読めなかった理由
    ・loaded_path・mtime・rows・n_active：最後に読めた名簿の場所・更新時刻・選手の数・現役の数。error：最後に読めなかった理由
    # 読み直しでは、入れ物（active・everyone・names）はそのままで中身だけ入れ替える（渡した先の部品が同じ入れ物を見続けるため）。「"""」で説明の文が終わる
    読み直しでは、入れ物（active・everyone・names）はそのままで中身だけ入れ替える（渡した先の部品が同じ入れ物を見続けるため）"""
```

【関数 Roster.__init__】

```python
    # __init__ という関数を作る（Roster を作るときに動く）。名簿.csv の場所 path を受け取る
    def __init__(self, path: str) -> None:
        # 関数の説明の文。場所を覚え、空の入れ物を作ってから1回読む（読めなくても止まらない。理由は error）
        """名簿.csv の場所を覚え、空の入れ物を作ってから1回読む（読めなくても止まらない。理由は error）"""
        # 名簿.csv の場所を覚える
        self.path = path  # 既定で読む名簿.csv の場所（設定.json の「名簿ファイル」）
        # 現役の辞書を空で作る
        self.active: dict[int, dict[str, Any]] = {}
        # 全員の集合を空で作る
        self.everyone: set[int] = set()
        # 名前の辞書を空で作る
        self.names: dict[int, str] = {}
        # 最後に読めた場所は、まだ空
        self.loaded_path = ''
        # 最後に読めた名簿の更新時刻は、まだ 0
        self.mtime = 0.0
        # 選手の数は、まだ 0
        self.rows = 0
        # 現役の数は、まだ 0
        self.n_active = 0
        # 読めなかった理由は、まだ空
        self.error = ''
        # 最後に出した「更新時刻が取れない」理由は、まだ空（changed が、同じ理由の注意をくり返し出さないために覚える）
        self.mtime_error = ''  # 最後に出した「更新時刻が取れない」理由（同じ理由をくり返し出さない。2026-10-19）
        # 名簿を1回読む（下の reload）
        self.reload()
```

【関数 Roster.reload】

```python
    # reload という関数を作る。名簿.csv を読み直す。場所を渡さなければ覚えた場所を使う。読めたら True
    def reload(self, path: str | None = None) -> bool:
        # 関数の説明の文。読めなければ前の中身のまま False（理由は error）
        """名簿.csv を読み直す。読めたら True。読めなければ前の中身のまま False（理由は error）"""
        # 場所が渡されなければ、覚えた場所を使う
        path = path or self.path
        # 2026-10-19 try/except をなくす（精髄 04 I15）。無い・読めない・形が違う名簿（OSError・ValueError・csv.Error）は catch（logger.catch）で受け、理由は前と同じく error に残す
        # 受け止めた失敗を入れる空の一覧 caught を作る
        caught: list[BaseException] = []
        # 字下げの中で、ファイルが無い・読めない（OSError）、中身がおかしい（ValueError）、CSV の形が壊れている（csv.Error）のどれかが起きたら、止めずに受け止めて caught に足し、with の外の次の行へ進む（ほかの種類は外へ上がる）
        with catch((OSError, ValueError, csv.Error), caught.append):
            # ファイルの更新時刻を取る（ファイルが無ければ OSError）
            mt = os.path.getmtime(path)
            # 名簿を読む（おかしければ ValueError）
            m, ro, nm = read(path)
        # 失敗を受け止めていたら
        if caught:  # 呼び元（起動・名簿の入れ替え）が error を「注意」で出す。ここでは道筋を詳しい記録（DEBUG）に残す（2026-10-19）
            # 理由（例外の種類と中身）を error に入れる
            self.error = f'{type(caught[0]).__name__}: {caught[0]}'
            # 例外の道筋を付けて、細かさ DEBUG（障害を切り分けるための細かい記録。見張りでは 詳しい記録_日付.log に入る）で「名簿.csv が読めないので、前の名簿のまま使う」と場所と理由を出す
            logger.opt(exception=caught[0]).debug(f'名簿.csv が読めないので、前の名簿のまま使う: {path}。理由: {self.error}')
            # 前の中身のまま False を返す
            return False
        # 現役の辞書の中身を消す（clear。入れ物そのものは同じ物のまま）
        self.active.clear()
        # 読んだ中身を入れる（update）
        self.active.update(m)
        # 全員の集合の中身を消す
        self.everyone.clear()
        # 読んだ中身を入れる
        self.everyone.update(ro)
        # 名前の辞書の中身を消す
        self.names.clear()
        # 読んだ中身を入れる
        self.names.update(nm)
        # 読めた場所・更新時刻・選手の数・現役の数を覚え、理由を空にする（左右の組を1行で同時に入れる書き方）
        self.loaded_path, self.mtime, self.rows, self.n_active, self.error = path, mt, len(ro), len(m), ''
        # True を返す
        return True
```

【関数 Roster.changed】

```python
    # changed という関数を作る。名簿.csv が前に読んだ後で置き換わったかを返す
    def changed(self, path: str | None = None) -> bool:
        # 関数の説明の文。名簿.csv が前に読んだ後で置き換わったか
        """名簿.csv が前に読んだ後で置き換わったか"""
        # 2026-10-19 try/except をなくす（精髄 04 I15）。更新時刻が取れない（OSError）ときは catch（logger.catch）で受け、前と同じく「置き換わっていない」。
        # 前は理由を黙って捨てていたので、理由が変わったときだけ「注意」を1回出す（数秒ごとに呼ばれるので、同じ理由はくり返さない）
        # 場所が渡されなければ、覚えた場所を使う
        p = path or self.path
        # 受け止めた失敗を入れる空の一覧 caught を作る
        caught: list[BaseException] = []
        # 更新時刻を入れる所を、まず 0 で用意する
        mt = 0.0
        # 字下げの中で、ファイルが無い・見られないなど（OSError）が起きたら、止めずに受け止めて caught に足す（ほかの種類は外へ上がる）
        with catch(OSError, caught.append):
            # 今のファイルの更新時刻を取る
            mt = os.path.getmtime(p)
        # 失敗が無ければ（更新時刻が取れたら）
        if not caught:
            # 覚えていた「取れない」理由を空に戻す（次にまた取れなくなったら、もう1回注意を出すため）
            self.mtime_error = ''
            # 今の更新時刻が、覚えた更新時刻と違えば True
            return mt != self.mtime
        # 取れなかった理由（例外の種類と中身）の文を作る
        why = f'{type(caught[0]).__name__}: {caught[0]}'
        # その理由が、前に出した理由と違えば（同じ理由なら何も出さない）
        if why != self.mtime_error:
            # 今の理由を覚える
            self.mtime_error = why
            # 注意（WARNING）で、場所・理由・対処（名簿のフォルダの共有と権限を見る）を出す
            logger.warning(f'名簿.csv の更新時刻が取れないので、置き換わっていない扱いで前の名簿のまま使う（同じ理由は1回だけ）: {p}。理由: {why}。対処: 名簿のフォルダの共有と権限を見る')
        # 「置き換わっていない」として False を返す
        return False
```

【関数 Roster.ok】

```python
    # ok という関数を作る。照合に使える名簿を持っているかを返す
    def ok(self) -> bool:
        # 関数の説明の文。現役が1人以上いれば使える
        """照合に使える名簿を持っているか（現役が1人以上）"""
        # 現役の辞書が空でなければ True（bool：真か偽に直す）
        return bool(self.active)
```


### このファイルのくせ・直すべき点

くせ
・読み直しのとき、入れ物（辞書・集合）を新しく作らず、clear と update で中身だけ入れ替える。名簿を渡した先の部品（読み取り・照合・AI）は同じ入れ物を持ち続けるので、渡し直さなくても新しい名簿が見える。新しい入れ物を作る形に書き換えると、渡した先が古い名簿を見続けるので注意。
・ファイルが無いとき、changed は False（置き換わっていない）、reload は False（読めない）を返す。名簿が消えても、前に読んだ名簿で読み続ける。changed は、更新時刻が取れない理由が前と違うときだけ注意を1回出す（同じ理由が続く間は出さない。一度取れたら覚えた理由を消すので、また取れなくなればもう1回出す）。試験 karimen/tests/test_quiet_failures_logged.py の test_changed_logs_reason_once で確かめている。
・reload は読めない理由を error に入れるだけで、注意は出さない。注意は呼び元（watch/startup.py・watch/base/roster_daily.py）が error を使って出す。reload が自分で出すのは、道筋付きの DEBUG の1行だけ（2026-10-19）。
・read の生年月日の注意は、名簿を読むたびに出る。見張りの読み直しのほか、名簿づくり（make_roster.py）が書いた名簿と今の名簿を確かめるときにも read を使うので、そこでも出る。空の生年月日は数えない（試験 test_bad_birthdate_is_logged_once_per_read・test_good_birthdates_log_nothing）。reload の DEBUG の1行は test_reload_keeps_trace_in_debug で確かめている。
・失敗の受け止めは try / except ではなく common/catch.py の catch（2026-10-19）。age_on だけは受け止めをやめて、ありえない日付を先に条件で見分ける形にした。前の版と同じ答えを返すことを、試験 test_age_on_same_as_before が年・月・日の組み合わせで確かめている。数字は半角の 0〜9 だけを拾う（2026-10-19）ので、0〜9 でないのに数字とみなされる字（エチオピアの数字 ፩）が混ざっても止まらず None になることも、同じ試験で確かめている。

［コード・試験・記録で確かめた］
・場所：read の現役の行（59〜69行目）。
・今こう：現役の行は、名前が空でも active に入る。
・何が困るか：前は data/names.py の check_name が 0 で割って止まる元になった（上の (3)）。名簿づくりが作った名簿.csv では起きない。
・直した所（2026-10-10）：check_name の側で、名前が空なら一致率0（合わない扱い）にした。read は前のまま（名前の無い現役も active に入る）。

====

## (5) karimen/data/venues.py
［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
開催場マスタ.csv を読み、2つの表を作って持つ部品です。
・書き方 → 正式名：紙に正式名や別の書き方（マスタの「別の書き方」の列に書いた物）で場名が出たとき、正式名に直す（1文字の書き方は使わない。「平」は「平塚」にも出るため）
・FAX の番号 → 正式名：FAX の送り元の番号から、どの場の紙かを引く

マスタが無い・列が足りない・場が1つも無いときは、理由と直し方を付けて止めます（前は黙って内蔵の一覧に切り替わっていた）。

※ FAX の送り元の番号：FAX の紙の上の端に印字される、送った側の電話番号。

### 開発者向け：中にある物

| 名前 | 種類 | 中身・寿命・副作用 | 使う所（grep で確かめた） |
|--|--|--|--|
| COL_NAME・COL_ALIAS・COL_FAX | 定数 | 開催場マスタ.csv の3つの列の名前 | __init__ |
| NEEDED_COLS | 定数 | 無ければ止める列の組 | __init__ |
| VenueMasterError | クラス（例外） | ValueError の仲間。文に理由と対処が入る | watch/startup.py が OSError と一緒に受け止める |
| VenueMaster(path) | クラス | 寿命：作ってから終わりまで（見張りは起動のときに1回作る）。持ち物：path・alias・faxmap・codes（正式名 → 場コード。2026-10-22 あっせんの表で整理番号を照らすため）・dups・n_places。作るときにファイルを読むだけ | watch/startup.py・judge/result.py・試験の道具 |
| VenueMaster._note_dup(kind, val, name, row, seen) | 関数 | 前の別の行にも同じ値があれば dups に足す。副作用：dups と seen を書き足す（2026-10-10） | __init__ |
| VenueMaster.find_places(txt) | 関数 | 文字の中に出てくる場の正式名の集合。副作用なし | match/page_race.py |

開催場マスタ.csv の列は、場コード・正式名・別の書き方（;で区切る）・FAXの送り元の番号（;で区切る）・メールで届く・メモ（docs/開発の決まりと手順.md の「開催場を足す」）。このファイルが読むのは 正式名・別の書き方・FAXの送り元の番号 の3つだけ。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから5行目までがファイルの説明の文。開催場マスタの部品（2026-10-08 に照合から分けた。2026-10-10 VenueMaster にまとめた）
"""開催場マスタ（2026-10-08 構成の作り直しで照合（extract.py）から分けた。2026-10-10 VenueMaster にまとめた）。
# 開催場マスタ.csv（人が直せる表）は、正式名・別の書き方・FAXの送り元の番号を持つ。場所は設定.json の「開催場マスタ」
・開催場マスタ.csv（人が直せる表）：正式名・別の書き方・FAXの送り元の番号。場所は設定.json の「開催場マスタ」
# マスタが無い・列が足りない・場が0件のときは、理由と対処を付けた VenueMasterError で止める（2026-10-10。前はマスタが無いと
・マスタが無い・列が足りない・場が0件のときは、理由と対処を付けた VenueMasterError で止める（2026-10-10。前はマスタが無いと
  # 黙って内蔵の場名の一覧に切り替わり、FAXの番号の表が空のまま動いていた。内蔵の一覧は消した）
  黙って内蔵の場名の一覧に切り替わり、FAXの番号の表が空のまま動いていた。内蔵の一覧は消した）
# 入口が VenueMaster(場所) で1回だけ作り、照合へ渡す（読み込んだだけではマスタを読まない）。「"""」で説明の文が終わる
・入口が VenueMaster(場所) で1回だけ作り、照合へ渡す（読み込んだだけではマスタを読まない）"""

# csv（CSV を読む部品）を読み込む
import csv
# os（ファイルの有無を見る部品）を読み込む
import os
# re（正規表現の部品）を読み込む
import re

# 開催場マスタ.csv の「正式名」の列の名前
COL_NAME = '正式名'
# 「別の書き方（;で区切る）」の列の名前
COL_ALIAS = '別の書き方（;で区切る）'
# 「FAXの送り元の番号（;で区切る）」の列の名前
COL_FAX = 'FAXの送り元の番号（;で区切る）'
# 「場コード」の列の名前（2026-10-22 あっせんの表で整理番号を照らすため。基幹DBの競輪場コード2桁で、あっせんの表を場で引くのに使う。この列が無い表でも動く）
COL_CODE = '場コード'  # 基幹DBの競輪場コード（2桁）。あっせんの表（data/mediation.py）を場で引くときに使う。無い表でも動く（2026-10-22）
# 無ければ止める列の組（上の3つ）
NEEDED_COLS = (COL_NAME, COL_ALIAS, COL_FAX)
```

【クラス VenueMasterError（頭の説明と持ち物）】

```python
# VenueMasterError というクラスを作る。ValueError を受け継いだ、開催場マスタが使えないときの例外の種類
class VenueMasterError(ValueError):
    # クラスの説明の文。開催場マスタが使えない（無い・列が足りない・場が0件）。文に理由と対処が入る（中身は説明の文だけで、処理は無い）
    """開催場マスタが使えない（無い・列が足りない・場が0件）。文に理由と対処が入る"""
```

【クラス VenueMaster（頭の説明と持ち物）】

```python
# VenueMaster というクラスを作る。開催場マスタの入れ物
class VenueMaster:
    # ここから25行目までがクラスの説明の文。寿命は作ってから終わりまで（見張りは起動から終わりまで1つを使う）
    """開催場マスタ。寿命：作ってから終わりまで（見張りは起動から終わりまで1つを使う）
    # alias：書き方 → 正式名（1文字の別名は持たない）
    ・alias：書き方 → 正式名（1文字の別名は持たない）
    # faxmap：FAXの送り元の番号（数字だけ）→ 正式名
    ・faxmap：FAXの送り元の番号（数字だけ） → 正式名
    # codes：正式名 → 場コード（2桁）。「場コード」の列が空か無い場は入れない（2026-10-22 あっせんの表で整理番号を照らすため）
    ・codes：正式名 → 場コード（2桁。「場コード」の列が空・無い場は入れない。2026-10-22）
    # dups：別の行に同じ書き方・同じFAXの番号があった所の一覧（種類・値・前の行の正式名・後の行の正式名）。表は後の行が勝つ。「"""」で説明の文が終わる
    ・dups：別の行に同じ書き方・同じFAXの番号があった所 (種類「書き方」か「FAXの番号」, 値, 前の行の正式名, 後の行の正式名)。後の行が勝つ（2026-10-10）"""
```

【関数 VenueMaster.__init__】

```python
    # __init__ という関数を作る（VenueMaster を作るときに動く）。開催場マスタ.csv の場所 path を受け取る
    def __init__(self, path: str) -> None:
        # 関数の説明の文。CSV を読んで、書き方 → 正式名・FAXの番号 → 正式名の表を作る。無い・列が足りない・場が0件なら VenueMasterError
        """開催場マスタ（CSV）を読んで、書き方 → 正式名・FAXの番号 → 正式名の表を作る。無い・列が足りない・場が0件なら VenueMasterError"""
        # 開催場マスタ（人が直せるCSV）：正式名・別の書き方・FAXの送り元の番号（2026-10-03）
        # 場所を覚える
        self.path = path
        # 書き方 → 正式名 の辞書を空で作る
        self.alias: dict[str, str] = {}
        # FAXの番号 → 正式名 の辞書を空で作る
        self.faxmap: dict[str, str] = {}
        # 正式名 → 場コード の辞書を空で作る（2026-10-22 あっせんの表で整理番号を照らすため）
        self.codes: dict[str, str] = {}
        # 別の行との重なりの一覧を空で作る（1つは（種類, 値, 前の行の正式名, 後の行の正式名）の4つ組）
        self.dups: list[tuple[str, str, str, str]] = []
        # 2026-10-10：同じ書き方・同じFAXの番号が別の行にあるのを覚える（前は黙って後の行で上書きした。上書きの動きは前のまま）
        # （種類, 値）→（最後に入れた行の番号, その行の正式名）の辞書を空で作る（行末のとおり。重なりを見つけるためだけに使う）
        seen: dict[tuple[str, str], tuple[int, str]] = {}  # (種類, 値) → (最後に入れた行の番号, その行の正式名)
        # 止まるときに付ける対処の文を、先に作っておく
        fix = '対処: 設定.json の「開催場マスタ」の場所と、開催場マスタ.csv の中身を確かめる（README の「開催場を足す」）'
        # そこにファイルが無ければ
        if not os.path.isfile(path):
            # 「開催場マスタが無い」と対処を付けて、例外を投げて止める
            raise VenueMasterError(f'開催場マスタが無い: {path}。{fix}')
        # 開催場マスタ.csv を開く（BOM 付きでも読める UTF-8）。with を抜けると閉じる
        with open(path, encoding='utf-8-sig', newline='') as f:
            # 1行目を見出しとして、各行を辞書で読む道具を作る
            rd = csv.DictReader(f)
            # 要る3つの列のうち、見出しに無い物を並べる
            miss = [c for c in NEEDED_COLS if c not in (rd.fieldnames or [])]
            # 足りない列があれば
            if miss:
                # 足りない列と対処を付けて、例外を投げて止める
                raise VenueMasterError(f'開催場マスタに列が無い: {"・".join(miss)}（{path}）。{fix}')
            # 正式名を集める集合を空で作る（場の数を数えるため）
            names = set()
            # 1行ずつ見る（n_ は 0 から数えた行の番号。同じ行の中の重なりと、別の行との重なりを見分けるのに使う）
            for n_, r_ in enumerate(rd):
                # 正式名を取り、前後の空白を取る
                nm_ = (r_.get(COL_NAME) or '').strip()
                # 正式名が空なら
                if not nm_:
                    # その行は飛ばす
                    continue
                # 正式名を集合に入れる
                names.add(nm_)
                # 「場コード」の列の値を取り、前後の空白を取る。列が無いか空なら空の文字（2026-10-22 あっせんの表で整理番号を照らすため）
                code_ = (r_.get(COL_CODE) or '').strip()
                # 数字だけでできているときだけ使う（空・文字の混ざった値は入れない）
                if code_.isdigit():
                    # 頭を0で埋めて2桁にし（例 7 → 07）、正式名 → 場コード の辞書に入れる
                    self.codes[nm_] = code_.zfill(2)
                # 正式名そのものと、「;」で区切った別の書き方を1つずつ見る（それぞれ前後の空白を取る）
                for a_ in [nm_] + [x.strip() for x in (r_.get(COL_ALIAS) or '').split(';')]:
                    # 2文字以上の書き方だけを使う
                    if len(a_) >= 2:
                        # 同じ書き方が前の別の行にあれば、下の _note_dup が重なりの一覧に足す
                        self._note_dup('書き方', a_, nm_, n_, seen)
                        # 書き方 → 正式名 を辞書に入れる（同じ書き方が2つの行にあれば、前と同じく後の行で上書きされる）
                        self.alias[a_] = nm_  # 1文字の別名は使わない（「平」は「平塚」にも出る）
                # FAXの送り元の番号を「;」で区切って1つずつ見る
                for f_ in (r_.get(COL_FAX) or '').split(';'):
                    # 数字でない字（\D）を全部消して、数字だけにする（re.sub：形に合う所を置き換える）
                    f_ = re.sub(r'\D', '', f_)
                    # 数字が残っていれば
                    if f_:
                        # 同じ FAX の番号が前の別の行にあれば、下の _note_dup が重なりの一覧に足す
                        self._note_dup('FAXの番号', f_, nm_, n_, seen)
                        # FAXの番号 → 正式名 を辞書に入れる（重なっていれば、前と同じく後の行で上書きされる）
                        self.faxmap[f_] = nm_
        # 正式名が1つも無ければ
        if not names:
            # 「場が1つも無い（0件）」と対処を付けて、例外を投げて止める
            raise VenueMasterError(f'開催場マスタに場が1つも無い（0件）: {path}。{fix}')
        # 場の数（正式名の数）を覚える（起動の記録に出す）
        self.n_places = len(names)
```

【関数 VenueMaster._note_dup】

```python
    # _note_dup という関数を作る。種類 kind（書き方か FAXの番号）・値 val・今の行の正式名 name・今の行の番号 row・これまでに見た物の辞書 seen を受け取る
    def _note_dup(self, kind: str, val: str, name: str, row: int, seen: 'dict[tuple[str, str], tuple[int, str]]') -> None:
        # 関数の説明の文。前の別の行にも同じ値があれば dups に足す（同じ行の中の重なりは数えない）
        """種類 kind の値 val が前の別の行にもあれば、(種類, 値, 前の行の正式名, 今の行の正式名 name) を dups に足す（同じ行の中の重なりは数えない）"""
        # これまでにこの種類・この値を入れた行（行の番号と正式名）を取る。初めてなら None
        prev = seen.get((kind, val))
        # 前にあって、それが今と別の行なら（正式名を別の書き方の列にも書いたような、同じ行の中の重なりは数えない）
        if prev is not None and prev[0] != row:
            # 重なりの一覧に（種類, 値, 前の行の正式名, 今の行の正式名）を足す
            self.dups.append((kind, val, prev[1], name))
        # この種類・この値を最後に入れた行として、今の行の番号と正式名を覚える
        seen[(kind, val)] = (row, name)
```

【関数 VenueMaster.find_places】

```python
    # find_places という関数を作る。文字 txt を受け取り、その中に出てくる開催場の正式名の集合を返す
    def find_places(self, txt: str) -> set[str]:
        # 関数の説明の文。他の名前の一部になっている名前は除く
        """文字列の中の開催場（正式名）の集まり。他の名前の一部になっている名前は除く"""
        # 書き方の表のうち、文字の中に出てくる物を全部拾う
        hit = [a for a in self.alias if a in txt]
        # 拾った中で、ほかの拾った書き方の一部になっている物を外す（例：書き方 A と、A を含むもっと長い書き方 B の両方を拾ったら、A を外して B だけ残す）
        hit = [a for a in hit if not any(a != b and a in b for b in hit)]
        # 残った書き方を正式名に直して、集合で返す（集合なので同じ場は1つになる）
        return {self.alias[a] for a in hit}
```


### このファイルのくせ・直すべき点

［コード・試験・記録で確かめた］
・場所：__init__ の alias・faxmap への入れ方（53行目・58行目）と _note_dup（63行目）。
・直した（2026-10-10）：前は同じ書き方や同じ FAX の番号が2つの行にあると、黙って後の行の正式名で上書きした（マスタに打ち間違いで同じ書き方を2つの場に書くと、片方の場が見つからなくなり、気づく手がかりが無かった）。
  今は別の行との重なりを dups に覚え、見張りの起動の確かめ（watch/startup.py の check_venues）が起動の記録に「注意」（ev は venue_dup。場・書き方・番号と直し方）を出す。止めない。表は前と同じく後の行が勝つので、重なりがあっても読み取りの動きは今と同じ。
  同じ行の中の重なり（正式名を別の書き方の列にも書いた）は数えない。試験の開催場マスタ（試験のデータの置き場の 開催場マスタ.csv）には重なりが無いので、試験の見本の記録は変わらない。
・試験：tests/test_roster_venue_fixes.py の test_venue_master_notes_duplicates・test_check_venues_logs_duplicates。


====

## (6) karimen/data/mediation.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
あっせんの表（基幹DBの nvis_mediation_players を、DB 側の端末で書き出したファイル「あっせん_DB書き出し.tsv」）を読み、「どの開催で、どの登録番号の選手に、どの整理番号が付いているか」を引けるようにする部品です（2026-10-22 から。あっせんの表で整理番号を照らすため）。

・ファイルは、名簿書き出し_DB側.bat が名簿と同じ1回の実行で書きます（タブ区切り・1行目は列名。DB は読むだけ）
・置き場は設定.json の「あっせん_置き場のファイル」。書かなければ、名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv です
・照らすのは正あっせん（区分 100）と正追加（区分 110）で、整理番号が空でも 999 でもない選手だけです。予備を正に変更の選手は、紙の番号が予備のときの番号のままのことがあるので照らしません。補充などは表の整理番号が空、配分欠場は同じ開催で同じ番号（999）が何人にも付くので照らしません
・開催は（場コード, 開催の初日）で見分けます。紙の日付か、その翌日を含む開催を引きます（前の日に届く紙があるため）。2つ以上に当たれば決めません
・ファイルが無い・読めないときは、空の表のまま（照らさない＝今と同じ）です
・ファイルが空（0バイト。DB の書き出しが0行のときは列名の行も書かれない）のときは、列が足りないとは言わず、照らす選手0人の表として読みます（照らさない＝今と同じ。起動の記録には「照らす選手が0人」と注意で出ます）

※ あっせん：競輪で、どの選手をどの開催に出すかを決めること。
※ TSV：タブで区切った文字のファイル。Excel でも開ける。

### 開発者向け：中にある物

定数（どれもファイルを読み込んだときに1回だけ作り、その後は変えない）

| 名前 | 中身 | 使う所 |
|--|--|--|
| COLS | 無いと読めない6つの列（kplacecd・ksdate・kedate・sserino・scode・akcode） | read |
| COL_KIND | 'akname'（区分の名前の列。無い書き出しでも読める） | read |
| CHECK_KINDS | ('100', '110')（照らす区分＝正あっせん・正追加） | read |
| NO_SEIRI | '999'（配分欠場などに付く、整理番号でない番号） | read |
| NEXT_DAYS | 1（紙の日付の何日後までを含む開催を引くか） | Mediation.kaisai |
| DATE | 開催の日付の形（YYYY/MM/DD）の正規表現 | day_of |

関数

| 名前 | 中身 | 副作用 | 使う所 |
|--|--|--|--|
| day_of(text) | YYYY/MM/DD の文を日付にする。形が違う・無い日なら None | なし | read・md_text |
| md_text(ymd) | YYYY/MM/DD を記録用の M/D にする | なし | Mediation.note・judge/mediation_check.py |
| read(path) | ファイルを読み、照らす表・開催の期間・照らさない区分・数を返す。列が足りなければ ValueError。0バイトの空のファイルは、照らす選手0人の表として返す（2026-10-22） | ファイルを読む | Mediation.reload |

クラス Mediation（あっせんの表）
・寿命：作ってから終わりまで。見張りは起動から終わりまで1つを使い、ファイルが置き換わったら reload で中身だけ入れ替える
・欄：path・table（(場コード, 初日) → {登録番号: 整理番号}）・spans（場コード → [(初日, 最終日, 開催)]）・others（開催 → {登録番号: 照らさない区分}）・loaded_path・mtime・tried・counts・first・last・error
・関数：reload（読み直す。読めなければ前の中身のまま False）・changed（置き換わったか）・ok（照らせる表を持っているか）・kaisai（紙の日付の開催を引く）・made（作られた日）・note（記録に出す要約）
・使う所：judge/result.py（Judge が持つ）・judge/mediation_check.py（照らす）・watch/startup.py（起動で作る）・watch/mediation_log.py（記録）・watch/base/roster_daily.py（読み直し）

### コードの全部の行と解説

【ファイルの説明・読み込み・定数（1〜24行目）】

```python
# ファイルの説明の1行目。あっせんの書き出したファイルを読み、(開催, 登録番号) → その選手の整理番号を引く部品（2026-10-22 あっせんの表で整理番号を照らすため）
"""あっせん（基幹DBの nvis_mediation_players を DB 側で書き出したファイル）を読み、(開催, 登録番号) → その選手の整理番号 を引く部品（2026-10-22）。
# 2行目。ファイルは 名簿書き出し_DB側.bat が名簿と同じ1回の実行で書く。DB は読むだけ
・ファイルは 名簿書き出し_DB側.bat が名簿と同じ1回の実行で書く「あっせん_DB書き出し.tsv」（タブ区切り・1行目は列名。DB には読むだけ）
# 3行目。場所は設定.json の「あっせん_置き場のファイル」。書かなければ名簿ファイルと同じフォルダ
・場所は設定.json の「あっせん_置き場のファイル」。書かなければ名簿ファイルと同じフォルダの あっせん_DB書き出し.tsv（common/config.py の MEDIATION_FILE_NAME・mediation_path）
# 4行目。照らすのは正あっせんと正追加で、整理番号が空でも999でもない選手だけ。正追加は 2026-11-02 に足した（食い違いは手入力の全359,147行で1行）
・照らすのは正あっせん（akcode 100）と正追加（110）で、整理番号が空でも 999 でもない選手だけ（110 は 2026-11-02 に足した。手入力の全359,147行で食い違いは1行で、
# 5行目。正追加を照らさないと、2回とも同じ読み違いの行がそのまま確定する。予備を正に変更は紙の番号が予備のときの番号のままのことがある（12行が表と食い違った）
  照らさないと2回とも同じ読み違いの行がそのまま確定する）。予備を正に変更（130）は、仮メンの紙の番号が予備のときの番号のままのことがある（同じ照らしで12行が
# 6行目。予備を正に変更は照らさない。補充・予備繰上・流用は表の整理番号が空。配分欠場は同じ開催で同じ番号（999）が何人にも付く
  表と食い違った）ので照らさない。補充・予備繰上・流用は表の整理番号が空、配分欠場（500）は同じ開催で同じ整理番号（999）が何人にも付く
# 7行目。開催は（場コード, 開催の初日）。紙の日付か翌日を含む開催を引く（前の日に届く紙があるため）。手入力の4,896の（場・開催・日）で
・開催は (場コード, 開催の初日)。紙の日付か、その翌日を含む開催を引く（前の日に届く紙があるため。手元の写しの手入力の4,896の（場・開催・日）で、
# 8行目。全部1つに決まり全部正しかった。2つ以上に当たれば決めない
  全部1つに決まり、全部正しかった）。2つ以上に当たれば決まらない
# 9行目。ファイルが無い・読めないときは空の入れ物のまま（照らさない＝今と同じ）。読み込んだだけではファイルを読まない
・ファイルが無い・読めないときは空の入れ物のまま（照らさない＝今と同じ）。読み込んだだけではファイルを読まない（作ったときに読む）"""

# 暦（月の日数）を扱う部品
import calendar
# CSV（区切った文字のファイル）を読む部品
import csv
# 日付を扱う部品
import datetime
# ファイルの有る無し・更新時刻を見る部品
import os
# 正規表現（文字の形を探す書き方）の部品
import re
# 記録を書く部品 loguru の logger を読み込む
from loguru import logger
# 思いがけない失敗を受け止める catch（try/except の代わりの決まりの部品）を読み込む
from common.catch import catch

# 書き出したファイルに無いと読めない6つの列の名前（bat の SELECT と同じ並び）
COLS = ('kplacecd', 'ksdate', 'kedate', 'sserino', 'scode', 'akcode')  # 書き出したファイルに無いと読めない列（名簿書き出し_DB側.bat の SELECT と同じ並び）
# あっせんの区分の名前の列。無い書き出しでも読める（記録の文で「表に無い」と「区分が違う」を分けるため）
COL_KIND = 'akname'  # あっせんの区分の名前（補充(2日目から) など）。無い書き出しでも読める（2026-10-22 記録の文で「表に無い」と「区分が違う」を分けるため）
# 照らす区分（正あっせん＝100、正追加＝110）
CHECK_KINDS = ('100', '110')  # 照らすあっせんの区分（正あっせん・正追加）
# 配分欠場などに付く、整理番号でない番号
NO_SEIRI = '999'  # 配分欠場などに付く、整理番号でない番号
# 紙の日付の何日後までを含む開催を引くか（1日。前の日に届く紙のため）
NEXT_DAYS = 1  # 紙の日付の何日後までを含む開催を引くか（前の日に届く紙のため）
# 開催の日付の形（YYYY/MM/DD）の正規表現。崩れた日付（「204/10/10」など）の行は読まない
DATE = re.compile(r'(\d{4})/(\d{2})/(\d{2})')  # 開催の日付の形（YYYY/MM/DD。崩れた日付の行は読まない：手元の写しに kedate が「204/10/10」の行が36行あった）
```

【関数 day_of・real_day・md_text（27〜47行目）】

```python
# day_of という関数を作る。日付の文を受け取り、日付か None を返す
def day_of(text: str) -> datetime.date | None:
    # 関数の説明の文
    """YYYY/MM/DD の日付を日にする。形が違う・その月に無い日なら None"""
    # 前後の空白を取った文が、全体で YYYY/MM/DD の形かを見る
    m = DATE.fullmatch((text or '').strip())
    # 形が違えば
    if not m:
        # None を返す
        return None
    # 年・月・日を数にする
    y, mo, d = (int(x) for x in m.groups())
    # 暦にある日なら日付、無い日なら None を返す（real_day に任せる）
    return real_day(y, mo, d)


# real_day という関数を作る。年・月・日の数を受け取り、日付か None を返す
def real_day(y: int, mo: int, d: int) -> datetime.date | None:
    # 関数の説明の文
    """年・月・日が暦にある日なら日にする。年が0・月が1〜12でない・その月に無い日なら None（2026-10-24 day_of と照らしの paper_day の月の日数の表を1つにした。
    # 説明の続き：年が0000の行は datetime.date が止まり、表全体が読めない扱いになったので、年0も崩れた日付と同じく None にした
    同じ日に、年が0000の行で datetime.date が ValueError を出し、表全体が読めない扱いになっていたので、年0もほかの崩れた日付と同じく None にした）"""
    # 年が0か、月が1〜12でないか、日がその年のその月の日数（calendar.monthrange の2つ目。2月はうるう年なら29）を超えれば
    if not (1 <= y and 1 <= mo <= 12 and 1 <= d <= calendar.monthrange(y, mo)[1]):
        # 無い日なので None を返す
        return None
    # 日付を作って返す
    return datetime.date(y, mo, d)


# md_text という関数を作る。YYYY/MM/DD の文を受け取り、記録に出す M/D の文を返す
def md_text(ymd: str) -> str:
    # 関数の説明の文
    """YYYY/MM/DD を記録に出す M/D にする（読めなければそのまま）"""
    # 日付にする
    d = day_of(ymd)
    # 日付にできれば「月/日」、できなければ受け取った文のまま返す
    return f'{d.month}/{d.day}' if d else ymd
```

【関数 read（50〜95行目）】

```python
# read という関数を作る。ファイルの場所を受け取り、4つ組（照らす表・開催の期間・照らさない区分・数）を返す
def read(path: str) -> 'tuple[dict[tuple[str, str], dict[int, str]], dict[str, list[tuple[datetime.date, datetime.date, tuple[str, str]]]], dict[tuple[str, str], dict[int, str]], dict[str, int]]':
    # 関数の説明の1行目。返す4つの中身と、列が足りなければ ValueError（値の誤り）で止めること
    """書き出したファイルを読み、(開催 → {登録番号: 整理番号}, 場コード → [(初日, 最終日, 開催)], 開催 → {登録番号: 照らさない区分}, 数) を返す。列が足りなければ ValueError。
    # 2行目。照らさない区分と数の中身
    照らさない区分：表に居るが照らす選手でない人の区分の名前（無い書き出しは「区分{akcode}」）。数：行・照らす行・開催・日付の崩れた行・同じ開催で同じ選手に整理番号が2つ以上ある組（その選手は照らさない）"""
    # 開催 → {登録番号: 整理番号} の入れ物を空で作る
    table: dict[tuple[str, str], dict[int, str]] = {}
    # 場コード → [(初日, 最終日, 開催)] の入れ物を空で作る
    spans: dict[str, list[tuple[datetime.date, datetime.date, tuple[str, str]]]] = {}
    # 開催 → {登録番号: 照らさない区分} の入れ物を空で作る
    others: dict[tuple[str, str], dict[int, str]] = {}
    # もう見た開催の集まりを空で作る
    seen: set[tuple[str, str]] = set()
    # 数の入れ物を0で作る
    n = dict(行=0, 照らす行=0, 開催=0, 日付の崩れ=0, 整理番号が2つ=0)
    # 同じ開催で同じ選手に違う整理番号があった組の集まりを空で作る
    twice: set[tuple[tuple[str, str], int]] = set()
    # ファイルを UTF-8（頭の印 BOM があれば外す）で開く
    with open(path, encoding='utf-8-sig', newline='') as f:
        # タブ区切りで、1行目を列名として読む
        rd = csv.DictReader(f, delimiter='\t')
        # 列名の行も無い（0バイトの空のファイル）なら（2026-10-22：DB の書き出しの部品 mariadb の --batch は、0行のとき列名の行も書かないため）
        if rd.fieldnames is None:  # 2026-10-22 空のファイル：mariadb --batch は0行のとき見出しも書かない。列が足りないのではなく、照らす選手が0人の表として読む
            # 列が足りないとは言わず、空の表と0の数のまま返す（照らす選手0人の表。起動の記録は「照らす選手が0人」と注意で出す）
            return table, spans, others, n
        # 無いと読めない列のうち、ファイルに無い列を集める
        miss = [c for c in COLS if c not in (rd.fieldnames or [])]
        # 足りない列があれば
        if miss:
            # 「列が足りない」と足りない列の名前で止める（呼び元の reload が受け止めて、前の中身のまま使う）
            raise ValueError('あっせんのファイルの列が足りない: ' + ','.join(miss))
        # 行を1つずつ見る
        for x in rd:
            # 行を数える
            n['行'] += 1
            # 場コードと開催の初日の文を、前後の空白を取って取る
            code, ks = (x['kplacecd'] or '').strip(), (x['ksdate'] or '').strip()
            # 初日と最終日を日付にする
            d0, d1 = day_of(ks), day_of(x['kedate'])
            # 場コードが無いか、日付が読めないか、最終日が初日より前なら
            if not code or d0 is None or d1 is None or d1 < d0:
                # 日付の崩れた行として数える
                n['日付の崩れ'] += 1
                # 読まずに次の行へ
                continue
            # 開催の見分けの鍵（場コード, 初日）
            key = (code, ks)
            # その開催をまだ見ていなければ
            if key not in seen:
                # 見た開催に足す
                seen.add(key)
                # 場コードごとの開催の期間の一覧に（初日, 最終日, 開催）を足す
                spans.setdefault(code, []).append((d0, d1, key))
            # 整理番号（頭の0を外す）・登録番号・区分を、前後の空白を取って取る
            se, reg, ak = (x['sserino'] or '').strip().lstrip('0'), (x['scode'] or '').strip(), (x['akcode'] or '').strip()
            # 登録番号が数字でなければ
            if not reg.isdigit():
                # 次の行へ
                continue
            # 照らす区分でないか、整理番号が数字でないか、999 なら
            if ak not in CHECK_KINDS or not se.isdigit() or se == NO_SEIRI:
                # 2026-10-22 の説明：表に居るが照らさない選手の区分を覚える（記録で「表に無い」と分け、紙の言葉でうそにしないため）
                # 2026-10-22 表に居るが照らさない選手の区分を覚える（記録で「表に無い」と分けて、紙の言葉でうそにしない）
                # 区分の名前（無い書き出しなら「区分〇」）
                kind = (x.get(COL_KIND) or '').strip() or f'区分{ak}'
                # 照らさない区分として覚える。正あっせんなのに整理番号が無いときは「（整理番号が空）」を付ける
                others.setdefault(key, {})[int(reg)] = kind + ('（整理番号が空）' if ak in CHECK_KINDS else '')
                # 次の行へ
                continue
            # その開催の {登録番号: 整理番号} を取る（無ければ作る）
            m = table.setdefault(key, {})
            # 登録番号を数にする
            r = int(reg)
            # 同じ選手にもう別の整理番号が入っていれば
            if r in m and m[r] != se:
                # 2つ以上ある組として覚える
                twice.add((key, r))
            # 整理番号を入れる
            m[r] = se
            # 照らす行として数える
            n['照らす行'] += 1
    # 同じ開催で同じ選手に整理番号が2つ以上ある組を1つずつ見る（表で決まらないので、その選手は照らさない）
    for key, r in twice:  # 同じ開催で同じ選手に違う整理番号が2つ以上：表で決まらないので、その選手は照らさない（今と同じ）
        # 照らす表から外す
        table[key].pop(r, None)
        # 照らさない区分「整理番号が2つ」として覚える
        others.setdefault(key, {})[r] = '整理番号が2つ'
    # 開催の数と、2つある組の数を入れる
    n['開催'], n['整理番号が2つ'] = len(seen), len(twice)
    # 4つを返す
    return table, spans, others, n
```

【クラス Mediation（98〜177行目）】

```python
# Mediation というクラス（入れ物と、その入れ物を扱う関数のまとまり）を作る
class Mediation:
    # クラスの説明の1行目。寿命：作ってから終わりまで。見張りはファイルが置き換わったら reload で中身だけ入れ替える
    """あっせんの表。寿命：作ってから終わりまで（見張りは起動から終わりまで1つを使い、ファイルが置き換わったら reload で中身だけ入れ替える）
    # 2行目。table の中身
    ・table：(場コード, 開催の初日) → {登録番号: 整理番号（頭の0なし）}。照らす選手だけ
    # 3行目。spans と others の中身
    ・spans：場コード → [(開催の初日, 最終日, 開催)]。others：開催 → {登録番号: 照らさない区分}
    # 4行目。最後に読めたファイルの場所・更新時刻・数、開催の初日のいちばん前と後、最後に読めなかった理由
    ・loaded_path・mtime・counts：最後に読めたファイルの場所・更新時刻・数（read の数）。first・last：開催の初日のいちばん前と後。error：最後に読めなかった理由
    # 5行目。tried：最後に読もうとしたファイルの更新時刻（同じ壊れたファイルを見張りの回ごとに読み直さないため）
    ・tried：最後に読もうとしたファイルの更新時刻（読めなくても覚える。同じ壊れたファイルを見張りの回ごとに読み直さないため）"""

    # 作るときに呼ばれる関数。ファイルの場所を受け取る
    def __init__(self, path: str) -> None:
        # 関数の説明の文。空の入れ物を作ってから、ファイルがあれば1回読む（無い・読めなくても止まらない）
        """ファイルの場所を覚え、空の入れ物を作ってから、ファイルがあれば1回読む（無い・読めなくても止まらない。理由は error）"""
        # ファイルの場所を覚える
        self.path = path
        # 照らす表を空で作る
        self.table: dict[tuple[str, str], dict[int, str]] = {}
        # 開催の期間の表を空で作る
        self.spans: dict[str, list[tuple[datetime.date, datetime.date, tuple[str, str]]]] = {}
        # 照らさない区分の表を空で作る
        self.others: dict[tuple[str, str], dict[int, str]] = {}
        # 最後に読めたファイルの場所を空にする
        self.loaded_path = ''
        # 最後に読めた更新時刻と、最後に読もうとした更新時刻を0にする
        self.mtime = self.tried = 0.0
        # 数の入れ物を空で作る
        self.counts: dict[str, int] = {}
        # 開催の初日のいちばん前と後を空にする
        self.first = self.last = ''
        # 読めなかった理由を空にする
        self.error = ''
        # ファイルがあれば
        if os.path.exists(path):
            # 1回読む
            self.reload()
        # 無ければ
        else:
            # 理由を「ファイルが無い」にする（照らさない＝今と同じ）
            self.error = 'ファイルが無い'

    # reload という関数を作る。読み直すファイルの場所（省けば覚えた場所）を受け取り、読めたかを返す
    def reload(self, path: str | None = None) -> bool:
        # 関数の説明の文
        """ファイルを読み直す。読めたら True。読めなければ前の中身のまま False（理由は error。読もうとした更新時刻は tried）"""
        # 場所が渡されなければ、覚えた場所を使う
        path = path or self.path
        # 受け止めた失敗を入れる入れ物を空で作る
        caught: list[BaseException] = []
        # 更新時刻を0にしておく
        mt = 0.0
        # ファイルの失敗・値の誤り・CSV の誤り・文字の読み違いを受け止める
        with catch((OSError, ValueError, csv.Error, UnicodeDecodeError), caught.append):
            # ファイルの更新時刻を取る
            mt = os.path.getmtime(path)
            # ファイルを読む
            table, spans, others, n = read(path)
        # 読もうとした更新時刻を覚える（読めなくても）
        self.tried = mt
        # 失敗を受け止めていれば（理由は呼び元の mediation_log.py が「注意」で出す。ここでは道筋を詳しい記録に残す）
        if caught:  # 呼び元（起動・入れ替え。watch/mediation_log.py）が error を「注意」で出す。ここでは道筋を詳しい記録（DEBUG）に残す
            # 理由を「失敗の種類: 中身」の文にして覚える
            self.error = f'{type(caught[0]).__name__}: {caught[0]}'
            # 失敗の道筋つきで、詳しい記録（DEBUG）に1行残す
            logger.opt(exception=caught[0]).debug(f'あっせんのファイルが読めないので、前の中身のまま使う: {path}。理由: {self.error}')
            # 読めなかったので False を返す（前の中身はそのまま）
            return False
        # 照らす表を空にして
        self.table.clear()
        # 読んだ中身を入れる
        self.table.update(table)
        # 開催の期間の表を空にして
        self.spans.clear()
        # 読んだ中身を入れる
        self.spans.update(spans)
        # 照らさない区分の表を空にして
        self.others.clear()
        # 読んだ中身を入れる
        self.others.update(others)
        # 開催の初日を全部集めて並べる
        starts = sorted(k for v in self.spans.values() for _, _, (_, k) in v)
        # 読めたファイルの場所・更新時刻・数を覚え、理由を空にする
        self.loaded_path, self.mtime, self.counts, self.error = path, mt, n, ''
        # 開催の初日のいちばん前と後を覚える（開催が無ければ空）
        self.first, self.last = (starts[0], starts[-1]) if starts else ('', '')
        # 読めたので True を返す
        return True

    # changed という関数を作る。ファイルが前に読もうとした後で置き換わったかを返す
    def changed(self, path: str | None = None) -> bool:
        # 関数の説明の文。無い・更新時刻が取れないときは、置き換わっていない扱い
        """ファイルが前に読もうとした後で置き換わったか（無い・更新時刻が取れないときは、置き換わっていない扱い。無いのは取り込みを始める前の今と同じ形）"""
        # 場所が渡されなければ、覚えた場所を使う
        p = path or self.path
        # 受け止めた失敗を入れる入れ物を空で作る
        caught: list[BaseException] = []
        # 更新時刻を0にしておく
        mt = 0.0
        # ファイルの失敗を受け止める
        with catch(OSError, caught.append):
            # 更新時刻を取る
            mt = os.path.getmtime(p)
        # 失敗が無く、更新時刻が前に読もうとしたときと違えば True
        return not caught and mt != self.tried

    # ok という関数を作る。照らせる表を持っているかを返す
    def ok(self) -> bool:
        # 関数の説明の文
        """照らせる表を持っているか（照らす選手が1人以上）"""
        # 照らす表が空でなければ True
        return bool(self.table)

    # kaisai という関数を作る。場コードと紙の日付を受け取り、開催の鍵か None を返す
    def kaisai(self, code: str, day: datetime.date) -> 'tuple[str, str] | None':
        # 関数の説明の文。紙の日付か、その NEXT_DAYS 日後までを含む開催。ちょうど1つに当たらなければ None
        """場コード code で、紙の日付 day か、その NEXT_DAYS 日後までを含む開催。ちょうど1つに当たらなければ None"""
        # その場の開催のうち、紙の日付〜NEXT_DAYS 日後のどれかが初日〜最終日に入る開催を集める
        hit = {k for d0, d1, k in self.spans.get(code, []) if any(d0 <= day + datetime.timedelta(days=i) <= d1 for i in range(NEXT_DAYS + 1))}
        # ちょうど1つならその開催、そうでなければ None を返す
        return hit.pop() if len(hit) == 1 else None

    # made という関数を作る。読めたファイルの作られた日を返す
    def made(self) -> str:
        # 関数の説明の文
        """読めたファイルの作られた日（M/D。読めていなければ「不明」）"""
        # 更新時刻があれば日時にする（無ければ None）
        d = datetime.datetime.fromtimestamp(self.mtime) if self.mtime else None
        # 「月/日」か「不明」を返す
        return f'{d.month}/{d.day}' if d else '不明'

    # note という関数を作る。記録に出す要約の文を返す
    def note(self) -> str:
        # 関数の説明の文
        """記録に出す要約（行数・照らす選手・開催の数・いちばん新しい開催の初日・作られた時刻）"""
        # 数の入れ物を短い名前で持つ
        c = self.counts
        # 作られた日時の文（無ければ「不明」）
        made = datetime.datetime.fromtimestamp(self.mtime).strftime('%Y-%m-%d %H:%M') if self.mtime else '不明'
        # 要約の文をつないで返す（かっこの中の文はつながって1つになる）
        return (
            # 行数・照らす選手・開催の数・いちばん新しい開催の初日
            f'{c.get("行", 0)}行・照らす選手{c.get("照らす行", 0)}人・開催{c.get("開催", 0)}・いちばん新しい開催は {md_text(self.last)} 初日'
            # いちばん古い開催の初日と、作られた日時
            f'（いちばん古い開催は {md_text(self.first)} 初日）・{made}に作成'
            # 日付の崩れた行があれば、その数
            + (f'・日付の崩れた行{c["日付の崩れ"]}（読まない）' if c.get('日付の崩れ') else '')
            # 同じ選手に整理番号が2つある組があれば、その数
            + (f'・同じ選手に整理番号が2つある組{c["整理番号が2つ"]}（その選手は照らさない）' if c.get('整理番号が2つ') else '')
        # 要約の文のかっこの終わり
        )
```

## (7) karimen/data/backup_dump.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）
毎朝 05:02 に会社の DB のバックアップ（O:\mariadb\DBBackup\nextvis の backup_nextvis_日.sql。約7.5GB）が書かれます。このファイルから、選手基本情報とあっせんの表だけを1回の読みで抜き出し、DB 側の端末の bat（名簿書き出し_DB側.bat）が書くのと同じ形の2つのファイル（名簿_DB書き出し.tsv・あっせん_DB書き出し.tsv）に書きます（2026-10-26 から）。名簿づくり（data/make_roster.py）が、設定.json に「名簿_DBの控えのファイル」があるときに呼びます。DB にはつながず、バックアップは読むだけです。

・使わないバックアップ：書き終わっていない物（最後に「-- Dump completed」の行が無い）。いちばん新しい1本が書きかけなら、古い1本にも戻りません
・書かない中身：選手が1000行より少ない、または残したあっせんが0行のとき（良い書き出しを壊れた中身や空の表で上書きしないため）
・あっせんは、bat と同じく終わりの日が今日の7日前の日以後の開催だけ残します
・2026-10-26 から、予定表（nvis_mediation_races）も同じ1回の読みで抜き出し、bat と同じ形の 予定表_DB書き出し.csv に書きます（初日が今日の7日前の日以後の開催の分）。バックアップに予定表が無い・0行のときは、予定表だけ前のまま（名簿・あっせんは書く）で、注意を1行出します
・読みながら要る列と残す行だけを持つので、使うメモリは本物のバックアップで最大 約34MB でした（約500秒）

※ 正規表現：文字の並びの形を決まった書き方で表したもの。
※ mariadb --batch：MariaDB の取り出しの道具の、タブ区切りで出す書き方。NULL（値が無い）は NULL の字で、タブ・改行・\ は \t・\n・\\ と書く。

### 開発者向け：中にある物

| 名前 | 入力 | 出力 | 副作用 | 止まる・失敗のとき |
|--|--|--|--|--|
| newest(pattern) | {DD} を含む場所 | いちばん新しい1本か None | なし | なし |
| finished(path) | バックアップの場所 | 書き終わっていれば True | 最後の4KBを読む | 読めなければ OSError |
| values(line) | INSERT の1行 | 行ごとの値の並び（順に） | なし | 形が崩れていれば IndexError |
| read(path, specs) | 場所・表ごとの（要る列, 残す確かめ） | 表ごとの（表の列, 残した行, 読んだ数） | バックアップを1回読む | 要る列が無い・値の数が違えば ValueError。読めなければ OSError |
| strdate(text) | 文字 | 日か None | なし | なし |
| batch_text(v) | 値 | --batch の書き方の文字 | なし | なし |
| recent(today) | 今日 | あっせんの行を残すかの確かめ | なし | なし |
| recent_start(today) | 今日 | 予定表の行（初日が7日前の日以後）を残すかの確かめ（2026-10-26） | なし | なし |
| schedule_line(r) | 予定表の1行の値 | bat の CONCAT_WS と同じ文字（初日の「/」・発走時刻の「:」を外す。NULL は飛ばす。2026-10-26） | なし | なし |
| write_schedule(path, rows) | 場所・予定表の行 | なし | 見出し yotei・カンマ区切りで、一時ファイルに書いてから置き換える（2026-10-26） | 書けなければ OSError（置き換えない） |
| write(path, want, rows) | 場所・列・行 | なし | 一時ファイルに書いてから置き換える | 書けなければ OSError（置き換えない） |
| export(pattern, roster_tsv, mediation_tsv, log, warn, today, schedule_csv) | 上の全部（schedule_csv は予定表の置き場。空なら予定表は作らない。2026-10-26） | 作り直したら True | 名簿・あっせん（と予定表）の書き出しを置き換える・記録に1行。予定表が無い・0行なら予定表だけ前のままで注意を1行 | 表が無い・少なすぎる・読めないときは例外（名簿づくりの from_backup が受け止めて注意を出す） |

寿命：状態を持たない（呼ばれている間だけ）。呼ばれる所：data/make_roster.py の from_backup。試験：tests/test_backup_dump.py・tests/test_backup_dump_oni.py。

### コードの全部の行と解説

【ファイルの頭：説明の文・読み込み・定数】

```python
# ここから7行目までがファイルの説明の文。毎朝の DB のバックアップから、選手基本情報とあっせんの表を1回の読みで抜き出す
"""毎朝の DB のバックアップ（mariadb-dump の .sql）から、選手基本情報とあっせんの表を1回の読みで抜き出し、
# DB 側の bat と同じ形の2つのタブ区切りのファイルに書く（2026-10-26）
名簿書き出し_DB側.bat と同じ形のタブ区切り（名簿_DB書き出し.tsv・あっせん_DB書き出し.tsv）に書く（2026-10-26）。
# 名簿づくりが、DB へ直接つながないときの材料として呼ぶ。DB にはつながず、バックアップは読むだけ
・名簿づくり（data/make_roster.py）が、DB へ直接つながないときの材料として呼ぶ。DB にはつながない。バックアップは読むだけ
# バックアップの場所は設定.json の「名簿_DBの控えのファイル」。{DD} は日の2桁で、どの日の分も見ていちばん新しい1本を使う
・バックアップは設定.json の「名簿_DBの控えのファイル」（{DD} は日の2桁。どの日の分も見て、いちばん新しい1本を使う）
# 書き終わっていないバックアップは使わない（05:02 から数分かけて書かれるため）
・書き終わっていないバックアップ（最後の行に Dump completed が無い）は使わない。05:02 から数分かけて書かれるため
# 書き方は mariadb --batch と同じ。一時ファイルに書いてから置き換える
・書き方は mariadb --batch と同じ（見出し1行・タブ区切り・NULL は NULL・タブ/改行/\\ は逃がす）。一時ファイルに書いてから置き換える
# 説明の続き：あっせんは bat と同じく、終わりの日が今日の7日前の日以後の開催の分だけであること
・あっせんは bat と同じく、終わりの日が今日の7日前の日以後の開催の分だけ（WHERE STR_TO_DATE(kedate, '%Y/%m/%d') >= CURDATE() - INTERVAL 7 DAY）
# 説明の続き：2026-10-26 から予定表（nvis_mediation_races）も同じ1回の読みで抜き出し、bat と同じ形（見出し yotei・1行に 場コード,初日YYYYMMDD,何日目,R,発走時刻hhmm,車立て の
・2026-10-26 予定表（nvis_mediation_races）も同じ1回の読みで抜き出し、bat と同じ形（見出し yotei・1行に 場コード,初日YYYYMMDD,何日目,R,発走時刻hhmm,車立て の
  # 説明の続き：カンマ区切り）の 予定表_DB書き出し.csv に書くこと（初日が今日の7日前の日以後の開催の分。data/schedule.py が読む）
  カンマ区切り）の 予定表_DB書き出し.csv に書く（初日が今日の7日前の日以後の開催の分。R番号を紙の発走時刻で確かめる data/schedule.py が読む）。
  # 説明の続き：バックアップに予定表が無い・0行のときは、予定表だけ前のまま（名簿・あっせんは書く）であること。行の終わりの """ で説明の文が閉じる
  バックアップに予定表が無い・0行のときは、予定表だけ前のまま（名簿・あっせんは書く）"""

# calendar を読み込む（その月に何日あるかを数える）
import calendar
# datetime を読み込む（日付と時刻を扱う）
import datetime
# glob を読み込む（* などの印でファイルを探す）
import glob
# os を読み込む（ファイルの大きさ・更新時刻・有無を扱う）
import os
# re を読み込む（正規表現※で文字の形を調べる）
import re
# Callable（呼べる物＝関数）と Iterator（順に取り出せる物）を読み込む（型の注釈と、残す確かめの型に使う）
from collections.abc import Callable, Iterator
# common/fileio.py から、一時ファイルに書いてから置き換える仕掛けを読み込む
from common.fileio import write_then_replace

# 選手基本情報の表の名前
ROSTER_TABLE = 'nvis_player_basic_information'
# 名簿で取り出す列（bat の名簿の SELECT と同じ並び）
ROSTER_COLS = ('scode', 'sname', 'bdate', 'gki', 'class1', 'delete_flg')  # 名簿書き出し_DB側.bat の名簿の SELECT と同じ並び
# あっせんの表の名前
MEDIATION_TABLE = 'nvis_mediation_players'
# あっせんで取り出す列（bat のあっせんの SELECT と同じ並び）
MEDIATION_COLS = ('kplacecd', 'ksdate', 'kedate', 'sserino', 'scode', 'akcode', 'akname')  # bat のあっせんの SELECT と同じ並び
# あっせんは終わりの日がこの日数前の日以後の開催だけ残す（bat の CURDATE() - INTERVAL 7 DAY）
DAYS_BACK = 7  # あっせんは終わりの日がこの日数前の日以後の開催（bat の CURDATE() - INTERVAL 7 DAY）
# 選手がこれより少なければ書き出さない（名簿づくりの下限と同じ。良い書き出しを壊れた中身で上書きしない）
MIN_PLAYERS = 1000  # 選手がこれより少なければ書き出さない（名簿づくりの下限 data/make_roster.py の MIN_ALL と同じ。良い書き出しを壊れた中身で上書きしない）
# 予定表の表の名前（nvis_mediation_races）に名前を付ける（2026-10-26）
SCHEDULE_TABLE = 'nvis_mediation_races'
# 予定表から抜き出す列の並び（場コード・初日・何日目・R・発走時刻・車立て）に名前を付ける（行末のとおり、DB 側の bat の SELECT と同じ並び）
SCHEDULE_COLS = ('kplacecd', 'ksdate', 'rdayno', 'rraceno', 'rhtime', 'rsno')  # 名簿書き出し_DB側.bat の予定表の SELECT と同じ並び（karimen-ocr-desktop。2026-10-26）
# 残したあっせんの行がこれより少なければ書き出さない（良い表を空の表で置き換えない）
MIN_MEDIATION = 1  # 残したあっせんの行がこれより少なければ書き出さない（良い表を空の表で置き換えて、照合を全部飛ばさない）
# 書き終わったバックアップの最後に書かれる行の頭
DONE_MARK = b'-- Dump completed'  # 書き終わったバックアップの最後の行
# 書き終わりの印を探す、ファイルの最後の大きさ（4KB）
TAIL_BYTES = 4096  # 書き終わりの印を探す最後の大きさ
# SQL の文字の逃がし（\ の次の字 → 元の字）の表
ESC = {'0': '\0', "'": "'", '"': '"', 'b': '\b', 'n': '\n', 'r': '\r', 't': '\t', 'Z': '\x1a', '\\': '\\'}  # SQL の文字の逃がし
```

【関数 newest】

```python
# newest という関数を作る。バックアップの場所の形を受け取り、いちばん新しい1本の場所か None を返す
def newest(pattern: str) -> str | None:
    # 関数の説明の文
    """「名簿_DBの控えのファイル」の {DD} をどの日にも当てて、更新時刻のいちばん新しい1本を返す。1本も無ければ None"""
    # {DD} を「0〜3 の数字と数字」に替えて、当てはまるファイルを全部探す
    files = glob.glob(pattern.replace('{DD}', '[0-3][0-9]'))
    # 1本でもあれば更新時刻のいちばん新しい1本を、無ければ None を返す
    return max(files, key=os.path.getmtime) if files else None
```

【関数 finished】

```python
# finished という関数を作る。バックアップの場所を受け取り、書き終わっていれば True を返す
def finished(path: str) -> bool:
    # 関数の説明の文
    """バックアップが書き終わっているか（最後の4KBに Dump completed の行があるか）"""
    # バックアップをバイトのまま読むために開く（with を出るときに閉じる）
    with open(path, 'rb') as f:
        # 最後の4KBの所まで飛ぶ（ファイルが4KBより小さければ頭から）
        f.seek(max(0, os.path.getsize(path) - TAIL_BYTES))
        # そこから最後までの中に書き終わりの印があるかを返す
        return DONE_MARK in f.read()
```

【関数 values】

```python
# values という関数を作る。INSERT の1行を受け取り、行ごとの値の並びを順に返す
def values(line: str) -> Iterator[list[str | None]]:
    # 関数の説明の文
    """INSERT INTO `表` VALUES (...),(...); の1行から、行ごとの値の並びを順に返す。NULL は None"""
    # 「 VALUES 」の後ろから読む（その前は表の名前など）
    s = line[line.index(' VALUES ') + 8 :]
    # i は今読んでいる字の場所、n は全部の字の数
    i, n = 0, len(s)
    # 最後の字まで繰り返す
    while i < n:
        # 今の字が行の始まりのかっこでなければ
        if s[i] != '(':
            # 次の字へ進む
            i += 1
            # 繰り返しの頭へ戻る
            continue
        # かっこの次の字へ進む
        i += 1
        # この行の値を入れる空の一覧を作る
        row: list[str | None] = []
        # 行の終わりのかっこまで、値を1つずつ読む
        while True:
            # 値が引用符で始まれば（文字の値）
            if s[i] == "'":
                # 引用符の次の字へ進む
                i += 1
                # 値の字を入れる空の一覧を作る
                buf = []
                # 閉じの引用符まで繰り返す
                while s[i] != "'":
                    # 今の字が逃がしの印（\）なら
                    if s[i] == '\\':
                        # 次の字を元の字に戻して入れる（表に無い字はそのまま）
                        buf.append(ESC.get(s[i + 1], s[i + 1]))
                        # 2字進む
                        i += 2
                    # 逃がしの印でなければ
                    else:
                        # その字をそのまま入れる
                        buf.append(s[i])
                        # 1字進む
                        i += 1
                # 閉じの引用符の次へ進む
                i += 1
                # 集めた字をつないで、この行の値に足す
                row.append(''.join(buf))
            # 引用符で始まらなければ（数か NULL）
            else:
                # 値の終わりを探し始める場所を、今の場所にする
                j = i
                # コンマか閉じのかっこまで繰り返す
                while s[j] not in ',)':
                    # 1字進む
                    j += 1
                # 値の文字を取り出す
                v = s[i:j]
                # NULL なら None、それ以外は文字のまま、この行の値に足す
                row.append(None if v == 'NULL' else v)
                # 今の場所を値の終わりにする
                i = j
            # 区切り（コンマか閉じのかっこ）の次へ進む
            i += 1
            # 今の区切りが閉じのかっこなら
            if s[i - 1] == ')':
                # この行の読みを終える
                break
        # 読んだ行の値の並びを返す（呼び元が受け取ったら、続きを読む）
        yield row
```

【型 Keep】

```python
# 残す確かめの型：要る列だけの並びを受け取って True なら残す。None なら全部残す
Keep = Callable[[list[str | None]], bool] | None  # 残す行か（要る列だけの並びで呼ぶ）。None なら全部残す
```

【関数 read】

```python
# read という関数を作る。バックアップの場所と、表ごとの（要る列, 残す確かめ）を受け取り、表ごとの（表の列, 残した行, 読んだ行の数）を返す
def read(path: str, specs: dict[str, tuple[tuple[str, ...], Keep]]) -> dict[str, tuple[list[str], list[list[str | None]], int]]:
    # 関数の説明の文（4行）。頭から1回読み、表ごとに要る列だけの行のうち残す行を集める
    """バックアップを頭から1回読み、specs の表ごとに、要る列（specs の並び）だけの行のうち keep で残した物を集める。
    # 返す物と、バックアップに無い表は返さないこと
    表ごとに (表の列の名前の並び, 残した行, 読んだ行の数) を返す。バックアップに無い表は返さない。
    # 読みながら列と行を絞る訳（全部を持つと、本物のバックアップで Cannot allocate memory になった）
    読みながら列と行を絞る（2026-10-26。あっせんの表の約71万行を全部抱えてから絞る作りでは、本物のバックアップで
    # 要る列が無い・値の数が違う行があれば ValueError
    Cannot allocate memory になった）。要る列が無い・値の数が列の数と違う行があれば ValueError"""
    # 返す物を入れる空の辞書を作る
    out: dict[str, tuple[list[str], list[list[str | None]], int]] = {}
    # 表ごとの、要る列の場所の一覧を入れる空の辞書を作る（表の作りを読み終えてから入る）
    ix: dict[str, list[int]] = {}
    # 表ごとの、表の作りの行の頭（バイト）
    heads = {t: f'CREATE TABLE `{t}` ('.encode() for t in specs}
    # 表ごとの、INSERT の行の頭（バイト）
    inserts = {t: f'INSERT INTO `{t}` VALUES '.encode() for t in specs}
    # 今読んでいる表の作りの表の名前（読んでいなければ空）
    in_create = ''
    # バックアップをバイトのまま読むために開く（with を出るときに閉じる）
    with open(path, 'rb') as f:
        # 1行ずつ読む
        for b in f:
            # 表の作りの中なら
            if in_create:
                # その行が列の行（空白・`列の名前`・空白）か調べる
                m = re.match(rb'\s+`([^`]+)`\s', b)
                # 列の行なら
                if m:
                    # 列の名前を、その表の列の一覧に足す
                    out[in_create][0].append(m.group(1).decode())
                # 表の作りの終わりの行（閉じのかっこで始まる）なら
                elif b.startswith(b')'):
                    # 表の列の一覧と、要る列を取り出す
                    cols, want = out[in_create][0], specs[in_create][0]
                    # 要る列のうち、表に無い列を集める
                    miss = [c for c in want if c not in cols]
                    # 無い列があれば
                    if miss:
                        # 表の名前と無い列を書いた ValueError で止める
                        raise ValueError(f'バックアップの表 {in_create} に要る列が無い: {",".join(miss)}')
                    # 要る列それぞれが、表の列の何番目かを覚える
                    ix[in_create] = [cols.index(c) for c in want]
                    # 表の作りの外へ出る
                    in_create = ''
                # 次の行へ
                continue
            # 表の作りでも INSERT でもない行なら
            if not b.startswith((b'CREATE TABLE `', b'INSERT INTO `')):
                # 読まずに次の行へ（ほとんどの行はここで飛ばす）
                continue
            # 要る表ごとに
            for t in specs:
                # その表の作りの頭なら
                if b.startswith(heads[t]):
                    # 表の作りの中へ入る
                    in_create = t
                    # その表の（列, 残した行, 読んだ数）を空で始める
                    out[t] = ([], [], 0)
                # その表の INSERT の行で、表の作りを読み終えていれば
                elif b.startswith(inserts[t]) and t in ix:
                    # 今までの（列, 残した行, 読んだ数）を取り出す
                    cols, kept, n = out[t]
                    # その表の残す確かめを取り出す
                    keep = specs[t][1]
                    # 行を文字にし、行の終わりの改行（CRLF も）を外して、値の並びを1行ずつ受け取る
                    for r in values(b.decode('utf-8').rstrip('\r\n')):
                        # 読んだ行の数を1つ足す
                        n += 1
                        # 値の数が列の数と違えば
                        if len(r) != len(cols):
                            # 表の名前・何行目・数を書いた ValueError で止める
                            raise ValueError(f'バックアップの表 {t} の {n} 行目の値の数 {len(r)} が列の数 {len(cols)} と違う')
                        # 要る列だけを、要る列の並びで取り出す
                        p = [r[i] for i in ix[t]]
                        # 残す確かめが無いか、確かめに合えば
                        if keep is None or keep(p):
                            # 残す行に足す
                            kept.append(p)
                    # 読んだ数を書き戻す
                    out[t] = (cols, kept, n)
    # 表ごとの結果を返す
    return out
```

【関数 strdate】

```python
# strdate という関数を作る。文字を受け取り、暦にある日なら日、ほかは None を返す
def strdate(text: str | None) -> datetime.date | None:
    # 関数の説明の文
    """MariaDB の STR_TO_DATE(x, '%Y/%m/%d') と同じく、YYYY/MM/DD で暦にある日だけ日にする（ほかは None）"""
    # 前後の空白を外し、「数字1〜4字/数字1〜2字/数字1〜2字」の形か調べる
    m = re.fullmatch(r'(\d{1,4})/(\d{1,2})/(\d{1,2})', (text or '').strip())
    # 形が違えば
    if not m:
        # None を返す
        return None
    # 年・月・日を数にする
    y, mo, d = (int(x) for x in m.groups())
    # 年が1以上・月が1〜12・日がその月の日数の中でなければ（2月30日や年0は日にしない）
    if not (1 <= y and 1 <= mo <= 12 and 1 <= d <= calendar.monthrange(y, mo)[1]):
        # None を返す
        return None
    # 日にして返す
    return datetime.date(y, mo, d)
```

【関数 batch_text】

```python
# batch_text という関数を作る。値（None もある）を受け取り、mariadb --batch と同じ書き方の文字を返す
def batch_text(v: str | None) -> str:
    # 関数の説明の文
    """mariadb --batch の書き方：NULL は NULL、\\・タブ・改行・NUL は逃がす"""
    # 値が None なら
    if v is None:
        # NULL の字を返す
        return 'NULL'
    # \・タブ・改行・NUL を逃がした文字を返す（\ を最初に逃がす）
    return v.replace('\\', '\\\\').replace('\t', '\\t').replace('\n', '\\n').replace('\0', '\\0')
```

【関数 recent】

```python
# recent という関数を作る。今日を受け取り、あっせんの行を残すかの確かめを返す
def recent(today: datetime.date) -> Callable[[list[str | None]], bool]:
    # 関数の説明の文
    """あっせんの行（MEDIATION_COLS の並び）を、終わりの日が today の DAYS_BACK 日前の日以後なら残す、という確かめを返す"""
    # 境の日（今日の7日前の日）
    edge = today - datetime.timedelta(days=DAYS_BACK)
    # 終わりの日の列が、要る列の何番目か
    k = MEDIATION_COLS.index('kedate')
    # 終わりの日が暦にある日で、境の日以後なら True を返す確かめを返す
    return lambda r: (d := strdate(r[k])) is not None and d >= edge
```

【関数 write】

```python
# 関数 recent_start の始まり。today（今日）を受け取り、予定表の行を残すかを決める関数を返す（2026-10-26 足した）
def recent_start(today: datetime.date) -> Callable[[list[str | None]], bool]:
    # 関数の説明の文：予定表の行を、初日が today の DAYS_BACK（7）日前の日以後なら残す、という確かめを返すこと（bat の WHERE と同じ）
    """予定表の行（SCHEDULE_COLS の並び）を、初日が today の DAYS_BACK 日前の日以後なら残す、という確かめを返す（bat の STR_TO_DATE(ksdate, ...) >= CURDATE() - INTERVAL 7 DAY）"""
    # 境の日（今日の7日前の日）を求める
    edge = today - datetime.timedelta(days=DAYS_BACK)
    # 列の並びの中の初日（ksdate）の位置を求める
    k = SCHEDULE_COLS.index('ksdate')
    # 行の初日を日付にし（暦に無い・形の違う日付は None）、境の日以後なら真を返す関数を返す
    return lambda r: (d := strdate(r[k])) is not None and d >= edge


# 関数 schedule_line の始まり。予定表の1行（値の並び）を受け取り、書き出しの1行の文字を返す（2026-10-26 足した）
def schedule_line(r: list[str | None]) -> str:
    # 関数の説明の文：bat の CONCAT_WS と同じ文字にすること（初日の「/」と発走時刻の「:」を外し、カンマでつなぐ。NULL は飛ばす）
    """予定表の1行を bat の CONCAT_WS(',', kplacecd, REPLACE(ksdate,'/',''), rdayno, rraceno, REPLACE(rhtime,':',''), rsno) と同じ文字にする（NULL は CONCAT_WS と同じく飛ばす）"""
    # 列の並びの中の初日と発走時刻の位置を求める
    k, t = SCHEDULE_COLS.index('ksdate'), SCHEDULE_COLS.index('rhtime')
    # 値を1つずつ見て、初日なら「/」を、発走時刻なら「:」を外し、NULL（None）でない物をカンマでつないで返す
    return ','.join(x.replace('/', '') if i == k else x.replace(':', '') if i == t else x for i, x in enumerate(r) if x is not None)


# 関数 write_schedule の始まり。path（書く場所）と rows（予定表の行の一覧）を受け取り、何も返さない（2026-10-26 足した）
def write_schedule(path: str, rows: list[list[str | None]]) -> None:
    # 関数の説明の文：予定表を bat と同じ形（見出し yotei・カンマ区切り）で書き、一時ファイルに書いてから置き換えること
    """予定表を bat と同じ形（見出し yotei・カンマ区切り）で書く。一時ファイルに書いてから置き換える"""
    # 一時ファイルに書いてから置き換える仕組みの中で（途中で落ちても前のファイルが残る）
    with write_then_replace(path) as tmp:
        # 一時ファイルを、文字の形 utf-8・改行は LF で開く
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            # 見出しの行 yotei を書く（bat の書き出しと同じ）
            f.write('yotei\n')
            # 予定表の行を1行ずつ、bat と同じ形の文字にして書く
            f.writelines(schedule_line(r) + '\n' for r in rows)


# write という関数を作る。書き出しの場所・列・行を受け取り、何も返さない
def write(path: str, want: tuple[str, ...], rows: list[list[str | None]]) -> None:
    # 関数の説明の文
    """mariadb --batch と同じ形で書く。一時ファイルに書いてから置き換える（書きかけを読ませない）。0行なら bat と同じく空のファイル"""
    # 一時ファイルの場所を受け取り、with を抜けたら書き出しの場所に置き換える（途中で失敗したら置き換えない）
    with write_then_replace(path) as tmp:
        # 一時ファイルを文字（UTF-8・改行は LF）で書くために開く
        with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
            # 行が1行でもあれば（0行なら bat と同じく空のファイル）
            if rows:
                # 見出しの1行（列の名前のタブ区切り）を書く
                f.write('\t'.join(want) + '\n')
                # 行ごとに、値を逃がしてタブでつなぎ、改行を付けて書く
                f.writelines('\t'.join(batch_text(v) for v in r) + '\n' for r in rows)
```

【関数 export】

```python
# 関数 export の始まり。pattern（バックアップの場所の形）・roster_tsv・mediation_tsv（書き出しの置き場）・log・warn（記録の1行を出す関数）・today・schedule_csv（予定表の書き出しの置き場。空なら予定表は作らない。2026-10-26 足した）を受け取り、作り直したかを返す
def export(pattern: str, roster_tsv: str, mediation_tsv: str, log: 'Callable[[str], None]', warn: 'Callable[[str], None]', today: datetime.date, schedule_csv: str = '') -> bool:
    # 関数の説明の文の1行目：いちばん新しいバックアップが書き出しより新しければ、表を抜き出して書き出しを作り直すこと。schedule_csv があれば予定表も作ること
    """いちばん新しいバックアップが書き出しより新しければ、表を抜き出して書き出しを作り直す。作り直したら True。schedule_csv があれば予定表も（2026-10-26）。
    # 作らないときは理由を1行出して False、読めない・形が違うときは例外
    バックアップが無い・書き終わっていない・書き出しより新しくないときは何もせず False（理由は log か warn に1行）。読めない・形が違うときは例外"""
    # いちばん新しいバックアップを探す
    src = newest(pattern)
    # 1本も無ければ
    if src is None:
        # 注意で「見つからないので書き出しは前のまま（O:\ がつながっていない恐れ）」と出す
        warn(f'DB のバックアップが見つからないので、書き出しは前のまま（O:\\ が WSL につながっていない恐れ）: {pattern}')
        # 作らずに False を返す
        return False
    # バックアップの更新時刻
    mt = os.path.getmtime(src)
    # 更新時刻を人が読める形（年-月-日 時:分）にする
    made = f'{datetime.datetime.fromtimestamp(mt):%Y-%m-%d %H:%M}'
    # 名簿・あっせん・予定表（置き場があるときだけ）の書き出しが、どれもあり、バックアップより新しければ
    if all(os.path.exists(p) and os.path.getmtime(p) >= mt for p in (roster_tsv, mediation_tsv, schedule_csv) if p):
        # 「新しくない（前のまま）」と出す
        log(f'DB のバックアップ（{made}）は書き出しより新しくない（前のまま）: {src}')
        # 作らずに False を返す
        return False
    # バックアップが書き終わっていなければ
    if not finished(src):
        # 注意で「まだ書き終わっていないので前のまま。次の名簿づくりで読む」と出す
        warn(f'DB のバックアップ（{made}）はまだ書き終わっていないので、書き出しは前のまま。次の名簿づくりで読む: {src}')
        # 作らずに False を返す
        return False
    # かかった秒を数えるために、始めた時刻を覚える
    t0 = datetime.datetime.now()
    # 抜き出す表と列と残す確かめの表を作る：名簿（全部）と、あっせん（終わりの日が7日前以後）
    specs = {ROSTER_TABLE: (ROSTER_COLS, None), MEDIATION_TABLE: (MEDIATION_COLS, recent(today))}
    # 予定表の置き場があれば
    if schedule_csv:
        # 予定表も、初日が7日前以後の行だけ抜き出すように足す
        specs[SCHEDULE_TABLE] = (SCHEDULE_COLS, recent_start(today))
    # バックアップを頭から1回読み、表ごとに抜き出す
    got = read(src, specs)
    # バックアップに無かった表を集める
    miss = [t for t in (ROSTER_TABLE, MEDIATION_TABLE) if t not in got]
    # 無い表があれば
    if miss:
        # どの表が無いかを書いた ValueError で止める（書き出しは前のまま）
        raise ValueError(f'DB のバックアップに表が無い: {",".join(miss)}（{src}）')
    # 名簿の行・残したあっせんの行・読んだあっせんの行の数を取り出す
    players, med, med_all = got[ROSTER_TABLE][1], got[MEDIATION_TABLE][1], got[MEDIATION_TABLE][2]
    # 2026-10-26 書く前に数を確かめる。少なければどちらも書かず、前の書き出しのまま（名簿.csv だけでなく材料の良い書き出しも守る）
    # 選手が下限より少ないか、残したあっせんが下限より少なければ
    if len(players) < MIN_PLAYERS or len(med) < MIN_MEDIATION:
        # 数と下限を書いた ValueError で止める（どちらの書き出しも書かない）
        raise ValueError(f'バックアップの中身が少なすぎるので書き出さない（選手 {len(players)}行・下限 {MIN_PLAYERS}／あっせん {len(med)}行・下限 {MIN_MEDIATION}）: {src}')
    # 名簿の書き出しを書く
    write(roster_tsv, ROSTER_COLS, players)
    # あっせんの書き出しを書く
    write(mediation_tsv, MEDIATION_COLS, med)
    # 予定表の残した行を取り出す（予定表が無ければ空の一覧）
    sch = got.get(SCHEDULE_TABLE, ([], [], 0))[1]
    # 予定表の置き場があり、行があれば
    if schedule_csv and sch:
        # 予定表を bat と同じ形で書く
        write_schedule(schedule_csv, sch)
    # 予定表の置き場はあるが、行が無ければ
    elif schedule_csv:
        # 「DB のバックアップに予定表が無いか、初日が … 以後の開催が0行なので、予定表は前のまま」を注意で出す（予定表だけ前のまま。名簿・あっせんは書いた）
        warn(f'DB のバックアップに予定表（{SCHEDULE_TABLE}）が無いか、初日が {today - datetime.timedelta(days=DAYS_BACK)} 以後の開催が0行なので、予定表は前のまま: {src}')
    # かかった秒
    sec = (datetime.datetime.now() - t0).total_seconds()
    # 記録に1行出す（ここから下の4行で1つの呼び出し）
    log(
        # 文の前半：バックアップの日時・秒・選手の行数・名簿の書き出しの場所
        f'DB のバックアップ（{made}）から書き出しを作り直した（{sec:.1f}秒）: 選手 {len(players)}行 → {roster_tsv}／'
        # 文の後半：読んだあっせんの行数・境の日・残した行数・あっせんの書き出しの場所
        f'あっせん {med_all}行のうち終わりの日が {today - datetime.timedelta(days=DAYS_BACK)} 以後の {len(med)}行 → {mediation_tsv}'
        # 予定表を書いたときだけ、文に「／予定表 初日が … 以後の nレース → 置き場」を足す
        + (f'／予定表 初日が {today - datetime.timedelta(days=DAYS_BACK)} 以後の {len(sch)}レース → {schedule_csv}' if schedule_csv and sch else '')
    # 呼び出しの終わり
    )
    # 作り直したので True を返す
    return True
```

## (8) karimen/data/schedule.py

［コード・試験で確かめた］

### 何のためのファイルか（素人向け）
予定表（基幹DBの nvis_mediation_races を、DB 側の端末で書き出したファイル「予定表_DB書き出し.csv」）を読み、「どの場の・どの日の・何時何分発走のレースが何Rか・何車立てか」を引けるようにする部品です（2026-10-26）。

・照合の後半で、R番号が確かめ待ちのまま決まらなかったページを、紙に刷られた発走時刻で予定表と照らすのに使います（judge/schedule_check.py）。AI の答えが予定表と違うときに人へ回すのにも使います（judge/ai/rows.py）
・ファイルはカンマ区切りで、1行に 場コード・初日（YYYYMMDD）・何日目・R・発走時刻（hhmm）・車立て の6列です。1行目が列名でも読めます。DB は読むだけです
・置き場は設定.json の「予定表_置き場のファイル」。書かなければ、名簿ファイルと同じフォルダの 予定表_DB書き出し.csv です
・ファイルが無い・読めないときは、空の入れ物のまま（照らさない＝今と同じ）です。起動したときに、読めた・無い・読めないを記録に1行出します（watch/mediation_log.py の schedule_loaded）。読めたときは、いちばん新しいレースの日とファイルの更新日時も出し、今日のレースが入っていない（書き出しが古い）ときは注意にします

※ 車立て：そのレースに出る選手の数（7車立てなら7人）。
※ 発走時刻：レースが始まる時刻。同じ場・同じ日なら、レースごとに違う。

### 開発者向け：中にある物

| 名前 | 中身 | 使う所 |
|--|--|--|
| COLS | 1行の列の数（6） | read |
| read(path) | ファイルを読み、(場コード, レースの日) → {発走時刻（分）: [(R, 何日目, 車立て)]} の表と、数（行・使った行・読めない行）を返す。列が足りない・数字でない・日付や時刻が崩れた行は数えて飛ばす。副作用なし | Schedule |
| class Schedule | 予定表の入れ物。欄：path・table・counts・state（loaded・missing・bad・off）・why（読めなかった訳）・newest（表のいちばん新しいレースの日）・mtime（ファイルの更新日時。どちらも起動の1行で書き出しが古くないかを知らせるのに使う。2026-10-26）・tried（読もうとしたファイルの更新時刻。読めなくても覚える）。寿命：作ってから終わりまで（見張りは起動で1つ作る） | judge/result.py（Judge が持つ）・judge/schedule_check.py・watch/startup.py・watch/mediation_log.py |
| Schedule.changed() | ファイルが置き換わったか（読もうとした時と更新時刻が違う・無かったのにできた）。場所が無い・今もファイルが無いなら False。副作用なし（2026-10-26） | watch/mediation_log.py の schedule_reload_if_changed |
| Schedule.race_at(code, day, minute) | その場・その日・その発走時刻のレースを1つだけ返す。無い・2つ以上なら (None, 訳)。副作用なし | judge/schedule_check.py |

### コードの全部の行と解説

【ファイルの説明・読み込み・定数（1〜14行目）】

```python
# ファイルの説明の文の1行目：予定表（基幹DBの nvis_mediation_races を DB 側で書き出したファイル）を読み、(場コード, レースの日, 発走時刻) → R番号と車立て を引く部品であること
"""予定表（基幹DBの nvis_mediation_races を DB 側で書き出したファイル）を読み、(場コード, レースの日, 発走時刻) → その R番号と車立て を引く部品（2026-10-26）。
# 説明の2行目：照合の後半1で決まらなかった R番号の確かめ待ちのページを、紙の発走時刻で予定表と照らすのに使い、AI の答えも照らすこと
・照合の後半1（judge/file_race.py）で決まらなかった R番号の確かめ待ちのページを、紙の発走時刻で予定表と照らす（judge/schedule_check.py）。AI の答えも照らす（judge/ai/rows.py）
# 説明の3行目：ファイルの形（カンマ区切り・1行に 場コード・初日・何日目・R・発走時刻・車立て の6列。1行目が列名でも読める）と、DB は読むだけであること
・ファイルはカンマ区切りで、1行に 場コード・初日（YYYYMMDD）・何日目・R・発走時刻（hhmm）・車立て の6列（1行目が列名でも読める）。DB には読むだけ
# 説明の4行目：置き場（設定.json の「予定表_置き場のファイル」。書かなければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv）
・場所は設定.json の「予定表_置き場のファイル」。書かなければ名簿ファイルと同じフォルダの 予定表_DB書き出し.csv（common/config.py の SCHEDULE_FILE_NAME・schedule_path）
# 説明の5行目：ファイルが無い・読めないときは空の入れ物のまま（照らさない＝今と同じ）であること。行の終わりの """ で説明の文が閉じる
・ファイルが無い・読めないときは空の入れ物のまま（照らさない＝今と同じ）"""

# カンマ区切りのファイルを読む部品 csv を読み込む
import csv
# 日付を扱う部品 datetime を読み込む
import datetime
# ファイルがあるかを見る部品 os を読み込む
import os
# 記録を書く部品 loguru の logger を読み込む
from loguru import logger
# 失敗を受け止める仕組み catch を読み込む（try/except を使わない決まり。common/catch.py）
from common.catch import catch
# 年・月・日から本当にある日付を作る小道具 real_day を読み込む（あっせんの表の読み方と同じ。無い日なら None）
from data.mediation import real_day

# 1行の列の数（6）に名前を付ける（場コード・初日・何日目・R・発走時刻・車立て）
COLS = 6  # 1行の列の数（場コード・初日・何日目・R・発走時刻・車立て）
```

【関数 read（17〜39行目）】

```python
# 関数 read の始まり。path（ファイルの場所）を受け取り、(表, 数) を返す
def read(path: str) -> 'tuple[dict[tuple[str, datetime.date], dict[int, list[tuple[int, int, int]]]], dict[str, int]]':
    # 関数の説明の文の1行目：書き出したファイルを読み、((場コード, レースの日) → {発走時刻（0時からの分）: [(R, 何日目, 車立て)]}, 数) を返すこと
    """書き出したファイルを読み、((場コード, レースの日) → {発走時刻（0時からの分）: [(R, 何日目, 車立て)]}, 数) を返す。
    # 説明の2行目：数の中身（行・使った行・読めない行）と、レースの日は 初日＋(何日目−1) 日であること。行の終わりの """ で説明の文が閉じる
    数：行・使った行・読めない行（列が足りない・数字でない・日付や時刻が崩れた行）。レースの日は 初日＋(何日目−1) 日"""
    # 表を入れる空の辞書を用意する
    table: dict[tuple[str, datetime.date], dict[int, list[tuple[int, int, int]]]] = {}
    # 数を入れる辞書を用意する（行・使った行・読めない行。どれも0から）
    n = dict(行=0, 使った行=0, 読めない行=0)
    # ファイルを開く（utf-8。頭の BOM があっても外す。newline="" は csv の部品の決まり）
    with open(path, encoding='utf-8-sig', newline='') as f:
        # カンマで分けた1行ずつを見る
        for row in csv.reader(f):
            # 空の行か、1列目が数字でない行（列名の行）なら
            if not row or not row[0].strip().isdigit():
                # 数えずに次の行へ（行末のとおり、空の行・列名の行）
                continue  # 空の行・列名の行
            # 行の数を1つ足す
            n['行'] += 1
            # 頭の6列を、前後の空白を取って並べる
            v = [x.strip() for x in row[:COLS]]
            # 列が6つに足りない・数字でない列がある・初日が8桁でない なら
            if len(v) < COLS or not all(x.isdigit() for x in v) or len(v[1]) != 8:
                # 読めない行の数を1つ足す
                n['読めない行'] += 1
                # 次の行へ
                continue
            # 初日を年・月・日に分けて、本当にある日付にする（無い日なら None）
            first = real_day(int(v[1][:4]), int(v[1][4:6]), int(v[1][6:]))
            # 何日目・R・発走時刻（hhmm）・車立て を数にする
            day_no, race, hm, cars = int(v[2]), int(v[3]), int(v[4]), int(v[5])
            # 初日が無い日・何日目が1〜7の外・発走時刻の分が59より大きい・時が23より大きい なら
            if first is None or not 1 <= day_no <= 7 or hm % 100 > 59 or hm // 100 > 23:
                # 読めない行の数を1つ足す
                n['読めない行'] += 1
                # 次の行へ
                continue
            # レースの日を、初日に（何日目−1）日を足して作る
            day = first + datetime.timedelta(days=day_no - 1)
            # 表の (場コード（2桁にそろえる）, レースの日) の下の、発走時刻（0時からの分）の一覧に (R, 何日目, 車立て) を足す
            table.setdefault((v[0].zfill(2), day), {}).setdefault(hm // 100 * 60 + hm % 100, []).append((race, day_no, cars))
            # 使った行の数を1つ足す
            n['使った行'] += 1
    # 表と数を返す
    return table, n
```

【クラス Schedule と __init__（42〜74行目）】

```python
# クラス Schedule（予定表の入れ物）の始まり
class Schedule:
    # クラスの説明の文の1行目：予定表の入れ物であること。path が空・ファイルが無い・読めないときは空（照らさない）
    """予定表の入れ物。path が空・ファイルが無い・読めないときは空（照らさない）。
    # 説明の2行目：table の中身（(場コード, レースの日) → {発走時刻（分）: [(R, 何日目, 車立て)]}）
    ・table：(場コード, レースの日) → {発走時刻（分）: [(R, 何日目, 車立て)]}
    # 説明の3行目：state の中身（読めた loaded・ファイルが無い missing・読めない bad・場所が無い off。記録に出す）
    ・state：読めた（loaded）・ファイルが無い（missing）・読めない（bad）・場所が無い（off）。記録に出す
    # 説明の4行目：counts の中身（行・使った行・読めない行）。行の終わりの """ で説明の文が閉じる
    ・counts：行・使った行・読めない行"""

    # 作るときに動く関数の始まり。path（予定表のファイルの場所）を受け取る
    def __init__(self, path: str) -> None:
        # 関数の説明の文：path の予定表を読む（無ければ空のまま）
        """path の予定表を読む（無ければ空のまま）"""
        # ファイルの場所を覚える
        self.path = path
        # 表を空にしておく
        self.table: dict[tuple[str, datetime.date], dict[int, list[tuple[int, int, int]]]] = {}
        # 数を空にしておく
        self.counts: dict[str, int] = {}
        # 状態を「場所が無い」（off）にしておく
        self.state = 'off'
        # 読めなかった訳を空にしておく
        self.why = ''
        # 表のいちばん新しいレースの日を入れる欄を、無し（None）にしておく（行末のとおり、起動の1行で書き出しが古くないかを知らせるのに使う。2026-10-26）
        self.newest: datetime.date | None = None  # 表のいちばん新しいレースの日（起動の1行で、書き出しが古くないかを知らせる。2026-10-26）
        # ファイルの更新日時を入れる欄を、無し（None）にしておく
        self.mtime: datetime.datetime | None = None  # ファイルの更新日時
        # 読もうとしたファイルの更新時刻を入れる欄を0にしておく（2026-10-26。changed で置き換わりを見るのに使う）
        self.tried = 0.0
        # 場所が空なら
        if not path:
            # 空のまま戻る（照らさない）
            return
        # その場所にファイルが無ければ
        if not os.path.exists(path):
            # 状態を「ファイルが無い」（missing）にする
            self.state = 'missing'
            # 空のまま戻る
            return
        # 読もうとしたファイルの更新時刻を覚える（行末のとおり、読めなくても覚える）
        self.tried = os.path.getmtime(path)  # 読もうとしたファイルの更新時刻（読めなくても覚える。changed で置き換わりを見る。2026-10-26）
        # 受け止めた失敗を入れる空の一覧を用意する
        caught: list[BaseException] = []
        # ファイルの読み書きの失敗・値の失敗・csv の失敗・字の形の失敗を受け止めて、一覧に入れる範囲を始める（catch）
        with catch((OSError, ValueError, csv.Error, UnicodeDecodeError), caught.append):
            # ファイルを読み、表と数を受け取る
            self.table, self.counts = read(path)
        # 失敗を受け止めていれば
        if caught:
            # 表と数を空に戻す（半端に読んだ中身を使わない）
            self.table, self.counts = {}, {}
            # 状態を「読めない」（bad）にし、訳に失敗の種類と中身を入れる
            self.state, self.why = 'bad', f'{type(caught[0]).__name__}: {caught[0]}'
            # 記録に「予定表が読めないので、予定表との照らしは飛ばす」と、置き場と理由を注意で出す
            logger.warning(f'予定表が読めないので、予定表との照らしは飛ばす。置き場: {path}・理由: {self.why}')
            # 戻る
            return
        # 状態を「読めた」（loaded）にする
        self.state = 'loaded'
        # 表のキー（場コード, レースの日）のうち、いちばん新しいレースの日を入れる（表が空なら None）
        self.newest = max((d for _, d in self.table), default=None)
        # ファイルの更新日時を入れる
        self.mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path))
```

【関数 Schedule.race_at（76〜89行目）】

```python
    # 関数 changed の始まり。ファイルが置き換わったかを真か偽で返す（2026-10-26 足した）
    def changed(self) -> bool:
        # 関数の説明の文：前に読もうとした時と更新時刻が違う・無かったのにできた、なら置き換わり。場所が無い・今もファイルが無いなら偽
        """ファイルが置き換わったか（前に読もうとした時と更新時刻が違う・無かったのにできた）。場所が無い・今もファイルが無いなら False"""
        # 場所があり、ファイルがあり、その更新時刻が覚えた時刻と違えば真を返す
        return bool(self.path) and os.path.exists(self.path) and os.path.getmtime(self.path) != self.tried

    # 関数 race_at の始まり。code（場コード）・day（レースの日）・minute（発走時刻。0時からの分）を受け取り、((R, 何日目, 車立て) か None, 引けない訳) を返す
    def race_at(self, code: str, day: datetime.date, minute: int) -> 'tuple[tuple[int, int, int] | None, str]':
        # 関数の説明の文の1行目：その場・その日・その発走時刻のレースを返すこと。引けなければ (None, 訳)
        """場コード code・レースの日 day・発走時刻 minute（0時からの分）の ((R, 何日目, 車立て), '')。引けなければ (None, 訳)：
        # 説明の2行目：引けない訳の3つ（その場・その日のレースが無い／その時刻のレースが無い／その時刻のレースが2つ以上）。行の終わりの """ で説明の文が閉じる
        その場・その日のレースが予定表に無い／その時刻のレースが無い／その時刻のレースが2つ以上"""
        # 表から、その場（2桁にそろえる）・その日のレースを、発走時刻ごとに取り出す
        races = self.table.get((code.zfill(2), day))
        # 1つも無ければ
        if not races:
            # 「その場・その日のレースが予定表に無い」を返す
            return None, 'その場・その日のレースが予定表に無い'
        # その発走時刻のレースの一覧を取り出す（無ければ空の一覧）
        got = races.get(minute, [])
        # 1つも無ければ
        if not got:
            # 「その発走時刻のレースが予定表に無い」を返す
            return None, 'その発走時刻のレースが予定表に無い'
        # ちょうど1つならそのレースを、2つ以上なら「その発走時刻のレースが予定表に2つ以上ある」を返す（どれか分からないので決めない）
        return (got[0], '') if len(got) == 1 else (None, 'その発走時刻のレースが予定表に2つ以上ある')

    # 関数 minutes_of の始まり。その場・その日の R番号 race の発走時刻の一覧を返す（2026-10-31 足した）
    def minutes_of(self, code: str, day: datetime.date, race: int) -> 'list[int]':
        # 関数の説明の文
        """場コード code・レースの日 day の R番号 race の発走時刻（0時からの分）の一覧。無ければ空（2026-10-31）"""
        # その場・その日のレースを発走時刻ごとに見て、その R のある時刻を集める
        return [m for m, got in self.table.get((code.zfill(2), day), {}).items() if any(x[0] == race for x in got)]
```

