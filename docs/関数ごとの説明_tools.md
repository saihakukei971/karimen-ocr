# 関数ごとの説明：開発の道具（tools/）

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
| tools/ast_nodoc.py | 1 | 5 |
| tools/ast_notypes.py | 0 | 3 |
| tools/ast_same.py | 0 | 3 |
| tools/check_lines.py | 0 | 3 |
| 合計 | 1 | 14 |

## ［コード・試験・記録で確かめた］tools/ast_nodoc.py

### （ファイルの説明）

1行目から書いてあった、ファイルの説明文：

```text
説明（docstring）と型の注釈を足しただけで、プログラムの意味が変わっていないかを確かめる（2026-10-10）。
版A（git の版）と作業中のファイルを、docstring・型の注釈・if TYPE_CHECKING: の中身とその import を外した構文の木で比べる。
使い方: ~/ocr_test/rapid/venv/bin/python tools/ast_nodoc.py 版A [ファイル...]（リポジトリの直下で動かす。ファイルを省くと karimen の .py 全部）。同じなら終了コード0
```

### 処理の行に付けていた解説

- 10行目（ファイルの直下）`ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`
  リポジトリの直下（tools の1つ上）
- 11行目（ファイルの直下）`sys.path.insert(0, os.path.join(ROOT, 'karimen'))`
  表示の用意（karimen/common/logsetup.py）を読むため
- 12行目（ファイルの直下）`from loguru import logger`
  表示は loguru（部品の python で動かす）
- 13行目（ファイルの直下）`from common.logsetup import setup_tool`
  表示の出し先（settings/logging.json の「道具の画面」）
- 31行目（strip.T）`class T(ast.NodeTransformer):`
  値の無い型の注釈（x: int）は消し、値のある物は代入にする。TYPE_CHECKING の if は消す

## ［コード・試験・記録で確かめた］tools/ast_notypes.py

### 処理の行に付けていた解説

- 10行目（ファイルの直下）`sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'karimen'))`
  表示の用意（karimen/common/logsetup.py）を読むため
- 11行目（ファイルの直下）`from loguru import logger`
  表示は loguru で出す（print は使わない。部品の python で動かす）
- 12行目（ファイルの直下）`from common.logsetup import setup_tool`
  表示の出し先（settings/logging.json の「道具の画面」）

## ［コード・試験・記録で確かめた］tools/ast_same.py

### 処理の行に付けていた解説

- 11行目（ファイルの直下）`sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'karimen'))`
  表示の用意（karimen/common/logsetup.py）を読むため
- 12行目（ファイルの直下）`from loguru import logger`
  表示は loguru で出す（print は使わない。部品の python で動かす）
- 13行目（ファイルの直下）`from common.logsetup import setup_tool`
  表示の出し先（settings/logging.json の「道具の画面」）

## ［コード・試験・記録で確かめた］tools/check_lines.py

### 処理の行に付けていた解説

- 10行目（ファイルの直下）`sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'karimen'))`
  表示の用意（karimen/common/logsetup.py）を読むため
- 11行目（ファイルの直下）`from loguru import logger`
  表示は loguru で出す（print は使わない。部品の python で動かす）
- 12行目（ファイルの直下）`from common.logsetup import setup_tool`
  表示の出し先（settings/logging.json の「道具の画面」）
