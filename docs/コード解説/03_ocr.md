# 03 ocr（karimen/ocr/）

このフォルダは、仮メン※の FAX の PDF を「紙を読む」部品の置き場です。PDF をページの画像にし、紙の向き（逆さ・横向き）をそろえてから、写っている文字とその位置を読み取って、ページごとの JSON※ に書き残します。見出しのレース番号は読み違えやすいので、別のやり方でもう一度読み直して書き足します。照合※の工程が「ここだけもう一度読みたい」と言ったときに、欄や名前の帯を読み直す部品（reread/）もここにあります。

読み取りの本体は RapidOCR※ という部品で、場所探し※は OpenVINO※ で速く動かします。部品の立ち上げは重いので、どの部品も見張り※の起動のときに1回だけ作り、終わるまで使い回します。

※ 仮メン：レースの数日前に届く、出走予定の選手の一覧表（仮のメンバー表）。FAX で届く。
※ OCR：画像に写った文字を読み取って、文字のデータにすること（光学文字認識）。
※ JSON：{ "名前": 値 } の形で値を書く文字のファイルの形式。プログラムどうしで受け渡しやすい。
※ 照合：読み取った文字を選手名簿や前後の行と照らし合わせて、正しいかを確かめる工程（match・judge のフォルダ）。
※ RapidOCR：画像から文字の場所を探し、文字を読む部品。このプログラムの読み取りの本体。
※ 場所探し（検出）：画像の中で文字が書いてある四角い範囲（箱）を見つける処理。見つけた箱の中の字を読むのが「文字読み（認識）」。
※ OpenVINO：Intel の CPU で学習済みのモデルを速く動かす部品。このプログラムでは場所探しに使う。
※ 見張り：未分類フォルダを一定の間隔で見て、PDF が来たら読むプログラム（watcher.py）。
※ 目印：選手の行ごとに印刷されている「登録番号（5桁）＋期」の文字。読めた目印の数で、紙の向きが正しいかや、ページに選手の行があるかを決める。
※ Tesseract：RapidOCR とは別に作られた文字読みの部品。整理番号の3人目の読み手に使う。

［このフォルダのファイル］

| ファイル | 行数 | 何のためか（素人向け1行） |
|:--|--:|:--|
| __init__.py | 9 | フォルダの中のファイルの役割を書いた説明の文だけ（処理は無い） |
| engine.py | 75 | 読み取り部品の設定（スレッドの数・場所探しの大きさなど）を1か所で決めて渡す |
| page_engine.py | 41 | ページ全体を読む部品を1回だけ立ち上げて使い回す |
| pages.py | 195 | PDF をページの画像にし、向きをそろえて読み、ページの JSON と画像を置く入口。画像を取り出せない PDF は Windows の部品で描き直す |
| orient.py | 171 | 紙の向き（0度・90度・180度・270度）を、読めた目印の数で決めて読む |
| header_race.py | 338 | 見出しの大きなレース番号を、「R」の字の左を切り抜いてもう一度読み、JSON に書き足す |
| pdf/__init__.py | 1 | pdf フォルダの説明の1行だけ |
| pdf/image.py | 191 | PDF の中のスキャン画像を、描き直さずに直接取り出す |
| pdf/parse.py | 161 | PDF の中身（オブジェクト・辞書・ストリーム・ページの木）を読む小さな読み手 |
| reread/__init__.py | 1 | reread フォルダの説明の1行だけ |
| reread/rec.py | 39 | 照合の読み直しで使う文字読みの部品を作る。読みの確からしさの下限 |
| reread/cell.py | 197 | 整理番号・車番・整理番号の枠を、欄ごとに切り抜いて読み直す。車の列のマスの中の数字の場所も探す（2026-10-17） |
| reread/reader.py | 160 | 照合のときの読み直しの入口（名前の帯・ページの一部・Tesseract） |
| reread/race_box.py | 64 | 見出しの「nR」の箱を、形を確かめてから2通りに読み直す。見出しの読み直しと照合の段が使う（2026-10-17） |

14ファイル・合わせて1638行（2026-10-26 に header_race.py へ見出しの下の端を読む read_band と、その1・2 の守り（left_char・_head_one_left）を足し、その数に名前（LEFT_H・BOX_PAD）を付けた後（版 3a4930f）に数え直した。同じ日の版 a3cecdb では1608行、前は 2026-10-19 の版 de434eb で1584行、その前は 2026-10-17 の版 df3bb7f で13ファイル・1405行）。コードから外した詳しい説明の文の全文と、前にコードの行に付いていた解説は docs/関数ごとの説明_ocr.md にある。この資料は、コードを1行も変えずに全部引用し、コードの行ごとにすぐ上へ解説を1行付けたものである。

====

## ［コード・試験・記録で確かめた］このフォルダの処理の流れ

```text
【見張りの起動のとき（1回だけ）】
 watch/startup.py
   ├─ PageReader を作る（pages.py。中に PageEngine：page_engine.py）
   ├─ HeaderReader を作る（header_race.py。文字読みの部品を立ち上げる）
   ├─ Rereader を作る（reread/reader.py。欄の読み直しの部品を立ち上げる）→ Judge に渡す
   ├─ 字を書いた白い画像で、ページ全体の部品と照合の部品を1回ずつ動かす（遅い1回目を済ませる）
   └─ render.ps1 を Windows の一時フォルダに用意する（ensure_script）

【PDF1本ごと（watch/process_pdf.py）】
 PDF
  │ PageReader.load_pages
  ├─ pdf/image.py の pages（pdf/parse.py で中身を読む）で画像を直接取り出す ─ できなければ PdfErr
  │     └─ PdfErr などのとき：render（powershell.exe で render.ps1）で PNG に描き直す
  ▼
 ページのグレー画像（縦長は幅4000画素）
  │ PageReader.ocr_image（ページごと）
  ├─ orient.py の read_oriented：向きを決めて全部の箱を読む（PageEngine）
  ├─ 向きをそろえた画像を PdfJob に入れ、PNG は裏のスレッドで保存
  ▼
 p01.json …（文字・箱の位置・向き・目印の数）
  │ HeaderReader.run_dir（ページごと）
  ▼
 p01.json に race_no（見出しのレース番号の読み直し）を書き足す
  │
  ▼
 照合（match・judge）── 必要な所だけ Rereader で読み直す（reread/cell.py・reread/reader.py・Tesseract）
```

一括の入口（run.py）は、同じことを `python -m ocr.pages PDF 出力dir` と `python -m ocr.header_race 出力dir` の別の処理として順に動かす。

====

## (1) karimen/ocr/__init__.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

ocr フォルダの「中身の案内板」です。動く処理は無く、説明の文（docstring※1）だけが書いてあります。Python では、フォルダに __init__.py があると、そのフォルダを部品のまとまり（パッケージ※2）として読み込めます。

説明の文に書いてある、このフォルダの分け方

・pdf/：PDF からページの画像を取り出す（image.py）と、PDF の中身を読む（parse.py）
・pages.py：向きをそろえて、文字と位置を読む
・page_engine.py：ページ全体を読む部品（1つだけ）と設定／orient.py：向きをそろえて読む
・header_race.py：見出しのレース番号を読み直す
・engine.py：読み取り部品の設定を1か所で決める
・reread/：照合※3のときの読み直し（reader.py・rec.py・cell.py）

※1 docstring：ファイル・関数・クラスの頭に「"""」で囲んで書く説明の文字。プログラムの動きには関係しない。
※2 パッケージ：フォルダの単位でまとめた Python の部品。「from ocr import engine」のように、フォルダの名前を付けて読み込める。
※3 照合：読み取った文字を名簿と照らし合わせ、選手の行（車番・整理番号・登録番号など）を作る工程（match・judge のフォルダ）。

### 開発者向け：中にある物

・定数・クラス・関数：無し。説明の文（9行）だけ
・副作用：無し（読み込んでも何も起きない）
・説明の文の中の前の名前：pdfimg.py → pdf/image.py、ocr_pages.py → pages.py、header_pass.py → header_race.py
・2026-10-10 に「1フォルダのファイルの数」の決まりに合わせて pdf/ と reread/ を分けた（中身は変えていない）

### コードと1行ずつの解説

全部で 9 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜9行目）

```python
# 説明の文（docstring：ファイルの頭に「"""」で囲んで書く説明の文字。動く処理ではない）の1行目：このフォルダは紙を読む部品の置き場で、2026-10-08 の構成の作り直しで分けた
"""紙を読む部品（2026-10-08 構成の作り直しで分けた）。
# 説明の文の続き：pdf/ は PDF からページの画像を取り出す所（image.py。前の名前は pdfimg.py）と、PDF の中身を読む所（parse.py。image.py が使う）
・pdf/：PDFからページの画像を取り出す（image.py。前の pdfimg.py）と、PDFの中身（オブジェクト・ページの木）を読む（parse.py。image.py が使う）
# 説明の文の続き：pages.py は向きをそろえて、文字と文字の位置を読む所（前の名前は ocr_pages.py）
・pages.py：向きをそろえて、文字と位置を読む（前の ocr_pages.py）
# 説明の文の続き：page_engine.py はページ全体を読む部品（1つだけ作る）とその設定、orient.py は向きをそろえて読む所。どちらも pages.py が使う
・page_engine.py：ページ全体を読む部品（1つだけ）と設定／orient.py：向きをそろえて読む。どちらも pages.py が使う
# 説明の文の続き：header_race.py は見出しのレース番号を読み直す所（前の名前は header_pass.py）
・header_race.py：見出しのレース番号を読み直す（前の header_pass.py）
# 説明の文の続き：engine.py は読み取り部品の設定（同時に使う計算の数＝スレッド数など）を1か所で決める所
・engine.py：読み取り部品の設定（スレッド数など）を1か所で決める
# 説明の文の続き：reread/ は照合（名簿と照らし合わせる工程）のときの読み直し。reader.py が欄・名前の帯・ページの一部・Tesseract での読み直しの入口
・reread/：照合のときの読み直し（reader.py：欄・名前の帯・ページの一部・Tesseract）。
  # 説明の文の続き：rec.py は読み直しの文字読みの部品（1つだけ）と小道具、cell.py は欄ごと（整理番号・車番・整理番号の枠）の読み直し。どちらも reader.py から読める
  rec.py：読み直しの文字読みの部品（1つだけ）と小道具／cell.py：欄ごと（整理番号・車番・整理番号の枠）の読み直し。どちらも reader.py から読める
# 説明の文の終わり：2026-10-10 に「1フォルダのファイルの数」の決まりに合わせて pdf/ と reread/ をフォルダに分けた（中身は変えていない）。最後の「"""」で説明の文が閉じる
・2026-10-10 1フォルダのファイルの数の決まりで、PDF（pdf/）と読み直し（reread/）をフォルダに分けた（中身は変えていない）"""
```

====

## (2) karimen/ocr/engine.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

文字を読む部品（RapidOCR※1）に渡す「設定」を、1か所にまとめたファイルです。設定とは、画像をどのくらいの大きさにして読むか、どのくらい自信のない文字を捨てるか、同時にいくつの計算を走らせるか（スレッド数※2）といった値です。

前は4つのファイルに同じような設定が散らばっていたので、2026-10-08 にここへ集めました（値は1つも変えていません）。読む場面ごとに関数が1つずつあり、呼ぶたびに新しい設定の入れ物（辞書※3）を作って返します。ある部品が設定を書き換えても、ほかの部品に移らないようにするためです。

※1 RapidOCR：画像から文字の場所を探し（場所探し）、その文字を読む（文字読み）部品。このプログラムの読み取りの本体。
※2 スレッド数：1つの計算を、CPU の中でいくつに分けて同時に進めるかの数。このパソコンの CPU は12スレッド。
※3 辞書：「名前: 値」の組を集めた入れ物。{ } で書く。
※ OpenVINO：Intel の CPU で学習済みのモデルを速く動かす部品。文字の場所探しに使う。
※ 場所探し（Det）：画像の中で、文字が書いてある所を四角（箱）で囲んで見つける段。文字読み（Rec）は、その箱を切り抜いて文字にする段。

### 開発者向け：中にある物

定数・クラスは無し。関数が5つ。どれも入力なし（name だけ detov を受け取る）、出力は RapidOCR の params に渡す辞書、副作用なし。ただし page は呼んだときの環境変数 OCR_THREADS を読む。

【設定の値の早見表】

| 項目 | page | header | rec | name | assen |
|:--|:--|:--|:--|:--|:--|
| 使う所 | ocr/page_engine.py（P） | ocr/header_race.py | ocr/reread/rec.py の make_rec | ocr/reread/reader.py の name_engine | assen_ocr.py |
| 段 | 場所探し＋文字読み | 文字読みだけ | 文字読みだけ | 場所探し＋文字読み | 場所探し＋文字読み |
| Global.use_cls（向きを当てる機能） | False | False | False | False | False |
| Global.max_side_len（画像の長い辺の上限） | 6000 | 書かない | 書かない | 6000 | 7000 |
| Global.log_level（部品の記録） | warning | warning | warning | warning | warning |
| Global.text_score（これより低い読みは捨てる） | 0.3 | 0.0 | 0.0 | 0.3 | 0.3 |
| intra_op_num_threads（スレッド数） | OCR_THREADS（既定8） | 4 | 4 | 4 | 6 |
| inter_op_num_threads | 1 | 書かない | 書かない | 書かない | 書かない |
| Det.limit_type | max | ― | ― | max | max |
| Det.limit_side_len（場所探しの長い辺） | 2000 | ― | ― | 3000 | 4000 |
| Det.box_thresh（箱にする境目） | 0.4 | ― | ― | 0.3 | 0.4 |
| Det.unclip_ratio（箱を広げる度合い） | 1.6 | ― | ― | 1.6 | 1.6 |
| Det.max_candidates（箱の候補の上限） | 5000 | ― | ― | 5000 | 書かない（部品の既定1000） |
| そのほか | ― | ― | ― | detov（OpenVINO を使うとき Det.engine_type）を先頭に広げる | ― |

・page()：ページ全体を読む部品の設定。呼ばれる所は ocr/page_engine.py の一番外側（P = engine_cfg.page()。読み込んだときに1回）。Det.limit_side_len の2000は、page_engine.py が場所探しの前処理を差し替えるので、実際には PageEngine.det_side（OCR_DET。既定2000）が効く
・header()：見出しのレース番号の読み直し。HeaderReader の __init__ が使う
・rec()：照合での欄の読み直し。ocr/reread/rec.py の make_rec が使う（Rereader が1つ持つ）
・name(detov)：名前の帯とページの一部の読み直し（1つの部品を共用）。detov は ocr/reread/rec.py の _DETOV（OpenVINO を使えるときは {"Det.engine_type": EngineType.OPENVINO}、使えないときは空）
・assen()：あっせん表の道具のページ全体の読み取り。見張りとは別の道具で、同時には動かさない（2026-10-10 に道具の中から移した）

### くせ・気を付ける点

・Det.max_candidates の5000は、2026-10-03 松山の紙で、手書きのコメントの細かいかたまりが多く候補が1000を超え、紙の上側（FAX の送り元の行・場名・逆さの紙の選手の行）が捨てられたために上げた値（コードのコメントによる）。assen には入っていない
・4つの部品を全部足すと最大20スレッドで、CPU の12を超える。ふつう同時に動くのは1つか2つ、という前提（説明の文による）

### コードと1行ずつの解説

全部で 75 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜14行目）

```python
# 説明の文（docstring：ファイルの頭に書く説明の文字。動く処理ではない）の1行目：読み取り部品（RapidOCR）の設定をこのファイル1か所で決める。前は4つのファイルに散らばっていた設定を集めた物で、値は1つも変えていない
"""読み取り部品（RapidOCR）の設定を1か所で決める（2026-10-08 構成の作り直しで、4つのファイルに散らばっていた設定を集めた。値は1つも変えていない）。
# 説明の文の続き：部品は4つと、あっせん表の道具の1つ。どの関数も呼ぶたびに新しい設定の入れ物を返すので、ある部品が設定を書き換えても、ほかの部品には移らない
部品は4つと、あっせん表の道具の1つ。どれも呼ぶたびに新しい設定の入れ物を返す（部品が設定を書き換えても、ほかの部品に移らないように）
# 説明の文の続き：page はページ全体の「文字の場所探し」と「文字読み」の設定（使う所は ocr/pages.py）。同時に使う計算の数（スレッド数）は環境変数 OCR_THREADS で決め、無ければ8
・page：ページ全体の場所探しと文字読み（読み取り：ocr/pages.py）。スレッド数は環境変数 OCR_THREADS（既定8）
# 説明の文の続き：header は見出しのレース番号の読み直しの設定（ocr/header_race.py）。文字読みだけで、スレッド数は4
・header：見出しのレース番号の読み直し（ocr/header_race.py）。文字読みだけ、4スレッド
# 説明の文の続き：rec は照合のときの欄の読み直しの設定（ocr/reread/rec.py の make_rec。読み直しの部品 Rereader が1つ持つ）。文字読みだけで、スレッド数は4
・rec：照合での欄の読み直し（ocr/reread/rec.py の make_rec。Rereader が1つ持つ）。文字読みだけ、4スレッド
# 説明の文の続き：name は名前の帯の読み直しの設定（Rereader.name_engine。ページの一部の読み直しと同じ部品を使う）。スレッド数は4
・name：名前の帯の読み直し（Rereader.name_engine。ページの一部の読み直しと共用）。4スレッド
# 説明の文の続き：assen はあっせん表の道具（assen_ocr.py）がページ全体を読む設定。スレッド数は6。2026-10-10 に道具の中にあった設定をここへ移した（値は変えていない）
・assen：あっせん表の道具（assen_ocr.py）のページ全体の読み取り。6スレッド（2026-10-10 道具の中にあった設定をここへ移した。値は1つも変えていない）
# 説明の文の終わり：パソコンの CPU は12スレッド。4つを足すと最大20スレッドになるが、同時に動くのはふつう1つか2つ、という注意書き
CPUは12スレッド。4つを合わせると最大20スレッドになるが、同時に動くのはふつう1つか2つ"""

# os（Python に付いてくる、環境変数やファイルの場所を扱う道具）を読み込む
import os
# 型の検査の道具だけが見る印 TYPE_CHECKING を読み込む（動かすときはいつも False）
from typing import TYPE_CHECKING

# 型の検査のときだけ下の行を読む（動かすときはこの if の中は動かない）
if TYPE_CHECKING:
    # 「何の型でもよい」を表す Any を、型の検査のためだけに読み込む
    from typing import Any
```

【関数 page】（17〜33行目）

```python
# 関数 page：ページ全体を読む部品の設定を、辞書（「名前: 値」の組の入れ物）で返す
def page() -> 'dict[str, Any]':
    # 説明の文（docstring）：ページ全体を読む部品の設定
    """ページ全体を読む部品の設定"""
    # ここから下の「{ }」の中の辞書を作って返す
    return {
        # 文字の向きを当てる機能（use_cls）は使わない。向きはこのプログラムが自分でそろえる（orient.py）
        "Global.use_cls": False,
        # 部品に渡す画像の長い辺の上限を6000画素にする
        "Global.max_side_len": 6000,
        # 部品が自分で出す記録は「warning（注意）」以上だけにする
        "Global.log_level": "warning",
        # 読んだ文字の確からしさ（0〜1）がこの0.3より低い物は捨てる
        "Global.text_score": 0.3,
        # 1つの計算の中で使うスレッドの数。環境変数 OCR_THREADS の値（文字）を int で数に直す。無ければ '8'
        "EngineConfig.onnxruntime.intra_op_num_threads": int(os.environ.get('OCR_THREADS', '8')),
        # 計算どうしを並べて動かす数は1にする
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        # 場所探しに渡す画像の大きさの決め方を「長い辺を下の値に合わせる（max）」にする
        "Det.limit_type": "max",
        # 場所探しに渡す画像の長い辺を2000画素にする（実際の値は page_engine.py で上書きする）
        "Det.limit_side_len": 2000,
        # 文字のかたまりとみなす確からしさの境目を0.4にする（これより低い所は箱にしない）
        "Det.box_thresh": 0.4,
        # 見つけた文字の箱を、まわりへ少し広げる度合いを1.6にする（字の端が切れないように）
        "Det.unclip_ratio": 1.6,
        # 場所探しの候補の上限（部品の既定1000）：手書きのコメントで細かいかたまりが多い紙は1000を超え、紙の上側の候補が捨てられた
        # （2026-10-03 松山：逆さの紙で酒井・大石の行、正しい向きでも上の帯のFAXの送り元の行と場名が消えていた）
        # 場所探しで見つける箱の候補の上限を5000にする（部品の既定は1000。上のコメントのとおり、超えると紙の上側の候補が捨てられた）
        "Det.max_candidates": 5000,
    # 辞書の閉じかっこ。ここまでの設定を返す
    }
```

【関数 header】（36〜38行目）

```python
# 関数 header：見出しのレース番号を読み直す部品の設定を返す
def header() -> 'dict[str, Any]':
    # 説明の文（docstring）：見出しのレース番号を読み直す部品の設定（文字読みだけ）
    """見出しのレース番号を読み直す部品の設定（文字読みだけ）"""
    # 向きを当てない・記録は注意以上・確からしさで捨てない（0.0）・スレッド数4、の4つの設定を1行の辞書で返す
    return {"Global.use_cls": False, "Global.log_level": "warning", "Global.text_score": 0.0, "EngineConfig.onnxruntime.intra_op_num_threads": 4}
```

【関数 rec】（41〜43行目）

```python
# 関数 rec：照合で欄を読み直す部品の設定を返す
def rec() -> 'dict[str, Any]':
    # 説明の文（docstring）：照合で欄を読み直す部品の設定（文字読みだけ）
    """照合で欄を読み直す部品の設定（文字読みだけ）"""
    # header と同じ4つの設定（向きを当てない・記録は注意以上・確からしさで捨てない・スレッド数4）を返す
    return {"Global.use_cls": False, "Global.log_level": "warning", "Global.text_score": 0.0, "EngineConfig.onnxruntime.intra_op_num_threads": 4}
```

【関数 name】（46〜60行目）

```python
# 関数 name：名前の帯を読み直す部品の設定を返す。detov は場所探しを OpenVINO で行うときに足す設定
def name(detov: 'dict[str, Any]') -> 'dict[str, Any]':
    # 説明の文（docstring）：名前の帯を読み直す部品の設定。detov は OpenVINO を使うときの追加の設定（使わないときは空の辞書）
    """名前の帯を読み直す部品の設定。detov は場所探しを OpenVINO で行うときの追加の設定（使わないときは空）"""
    # ここから下の辞書を作って返す
    return {
        # detov の前に星印を2つ付けた書き方は、渡された辞書 detov の中身をそのまま、ここに広げて入れる意味
        **detov,
        # 文字の向きを当てる機能は使わない
        "Global.use_cls": False,
        # 部品が自分で出す記録は注意以上だけ
        "Global.log_level": "warning",
        # 確からしさが0.3より低い文字は捨てる
        "Global.text_score": 0.3,
        # 部品に渡す画像の長い辺の上限を6000画素にする
        "Global.max_side_len": 6000,
        # 1つの計算の中で使うスレッドの数を4にする
        "EngineConfig.onnxruntime.intra_op_num_threads": 4,
        # 場所探しの画像の大きさは「長い辺を合わせる」決め方にする
        "Det.limit_type": "max",
        # 場所探しに渡す画像の長い辺を3000画素にする（帯は細長いので、ページ全体より大きめ）
        "Det.limit_side_len": 3000,
        # 文字のかたまりとみなす境目を0.3にする（ページ全体の0.4より拾いやすい）
        "Det.box_thresh": 0.3,
        # 見つけた箱を広げる度合いを1.6にする
        "Det.unclip_ratio": 1.6,
        # 場所探しの箱の候補の上限を5000にする
        "Det.max_candidates": 5000,
    # 辞書の閉じかっこ。ここまでの設定を返す
    }
```

【関数 assen】（63〜75行目）

```python
# 関数 assen：あっせん表の道具がページ全体を読む部品の設定を返す
def assen() -> 'dict[str, Any]':
    # 説明の文（docstring）：あっせん表の道具（assen_ocr.py）がページ全体を読む部品の設定（場所探しと文字読み）。見張りとは別の道具で、同時には動かさない
    """あっせん表の道具（assen_ocr.py）がページ全体を読む部品の設定（場所探しと文字読み）。見張りとは別の道具で、同時には動かさない"""
    # ここから下の辞書を作って返す
    return {
        # 文字の向きを当てる機能は使わない
        "Global.use_cls": False,
        # 部品に渡す画像の長い辺の上限を7000画素にする
        "Global.max_side_len": 7000,
        # 部品が自分で出す記録は注意以上だけ
        "Global.log_level": "warning",
        # 確からしさが0.3より低い文字は捨てる
        "Global.text_score": 0.3,
        # 1つの計算の中で使うスレッドの数を6にする
        "EngineConfig.onnxruntime.intra_op_num_threads": 6,
        # 場所探しの画像の大きさは「長い辺を合わせる」決め方にする
        "Det.limit_type": "max",
        # 場所探しに渡す画像の長い辺を4000画素にする
        "Det.limit_side_len": 4000,
        # 文字のかたまりとみなす境目を0.4にする
        "Det.box_thresh": 0.4,
        # 見つけた箱を広げる度合いを1.6にする（候補の上限は書いていないので部品の既定のまま）
        "Det.unclip_ratio": 1.6,
    # 辞書の閉じかっこ。ここまでの設定を返す
    }
```

====

## (3) karimen/ocr/page_engine.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

ページ全体を読む部品（RapidOCR）を、1回だけ立ち上げて使い回すための入れ物です。部品の立ち上げは重いので、見張りの起動のときに1回だけ作り、あとは同じ部品で全部のページを読みます。

あわせて、部品の2つの値をこのプログラムに合うように変えています。

・場所探しに渡す画像の大きさ（det_side）：向きをそろえて読む所（orient.py）が、白い余白を除いた切り抜きを読むときに、ページ全体と同じ拡大率になるよう読むたびに小さくする
・文字読みの最低の幅（REC_MINW）：部品の既定は320で、1〜2字の小さな箱も7字分の幅に広げて読むため遅い。96にしている

※ 環境変数：プログラムを起動するときに外から渡す「名前＝値」の組。設定.json の項目を common/config.py が環境変数に入れ、ここで読む。
※ OpenVINO：Intel の CPU で学習済みのモデルを速く動かす部品。ここでは場所探しだけに使う。
※ 場所探し：画像の中で文字のある所を四角（箱）で囲んで見つける段。文字読みは、その箱を切り抜いて文字にする段。

### 開発者向け：中にある物

【定数（読み込んだときに1回だけ決まる）】

| 名前 | 中身 | 決まり方 | 使う所 |
|:--|:--|:--|:--|
| P | ページ全体を読む部品の設定の辞書 | ocr/engine.py の page() | get（写して使う）、orient.py（P["Global.text_score"] で捨てる境目） |
| DET_SIDE | 場所探しに渡す画像の長い辺 | 環境変数 OCR_DET（設定.json の「場所探しの大きさ」。既定2000） | __init__・orient.py（拡大率の計算と戻し） |
| DET_ENGINE | 場所探しの部品 | OCR_DET_ENGINE（「場所探しの部品」。既定 openvino） | get |
| REC_MINW | 文字読みの最低の幅 | OCR_RECW（「文字読みの最低幅」。既定96。正解269人で誤り0を確かめた 2026-10-02） | get |

【クラス PageEngine】寿命：起動から終わりまで。PageReader（ocr/pages.py）が1つ作って持つ

・__init__()：入力なし。_eng を None、det_side を DET_SIDE にする。部品はまだ立ち上げない
・get()：入力なし。出力は RapidOCR の部品。初めて呼ばれたときだけ立ち上げる（OpenVINO を使うなら Det.engine_type を足す、場所探しの前処理を「det_side を長い辺にする」物に差し替える、文字読みの形を [3, 48, REC_MINW] にする）。副作用：1回目だけ _eng に部品を入れる
・det_side（値）：orient.py の _try が、読むたびに切り抜きに合わせて変え、読んだ後に（失敗したときも）DET_SIDE に戻す（戻すのは contextlib.ExitStack に登録した後始末。2026-10-19 に try/finally から変えた）
・呼ばれる所：orient.py の _try（pe.get()）、watch/startup.py（起動のときに「12345」を書いた画像で1回読んで、遅い1回目を済ませる）

### くせ・気を付ける点

・場所探しの前処理の差し替え（37行目）は、部品の中の text_det.get_preprocess を書き換える形。部品の版が変わってこの名前が無くなると動かなくなる
・OpenVINO を使う場所探しは、測ると約3倍速く、結果は全741箱で同じ（コードのコメントによる）。文字読みは今の部品（onnxruntime）のほうが速いので OpenVINO にしていない

### コードと1行ずつの解説

全部で 41 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜13行目）

```python
# 説明の文（docstring：ファイルの頭に書く説明の文字。動く処理ではない）の1行目：ページ全体を読む部品（1つだけ）とその設定。2026-10-09 に pages.py から分け、2026-10-10 に PageEngine というクラスにまとめた
"""ページ全体を読む部品（1つだけ）と、その設定（2026-10-09 pages.py から分けた。2026-10-10 PageEngine にまとめた）。
# 説明の文の終わり：PageEngine.get() は部品を1回だけ立ち上げて使い回す。場所探しに渡す画像の大きさ（det_side）は、向きをそろえて読む所（orient.py）が読むたびに決める
・PageEngine.get()：部品を1回だけ立ち上げて使い回す。場所探しに渡す画像の大きさ（det_side）は、向きをそろえて読む所（orient.py）が読むたびに決める"""

# os（環境変数などを扱う、Python に付いてくる道具）を読み込む
import os
# openvino_guard を先に読み込む（読み込んだだけで、OpenVINO の利用状況の送信を止める。送信の仕組みが本体をもう1回動かしてメモリが2倍になるのを防ぐ）。noqa は「使っていない読み込み」の注意を検査の道具に出させない印
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
# 文字を読む部品 RapidOCR を読み込む
from rapidocr import RapidOCR
# 読み取り部品の設定のファイル ocr/engine.py を、engine_cfg という別の名前で読み込む（部品の名前とまぎれないように）
from ocr import engine as engine_cfg  # 読み取り部品の設定（部品の名前とまぎれないように別の名前で読む）

# ページ全体を読む部品の設定（辞書）を engine.py の page() からもらい、P という名前で持つ（ファイルを読み込んだときに1回だけ作る）
P = engine_cfg.page()  # ページ全体を読む部品の設定（スレッド数などは ocr\engine.py の1か所で決める。2026-10-08）
# 場所探しに渡す画像の長い辺（部品の既定は「max」指定だと2000に固定される。ここで直接決める）
# 場所探しに渡す画像の長い辺。環境変数 OCR_DET の値を数に直す。無ければ2000
DET_SIDE = int(os.environ.get('OCR_DET', '2000'))
# 場所探しに使う部品の種類。環境変数 OCR_DET_ENGINE の値。無ければ 'openvino'
DET_ENGINE = os.environ.get('OCR_DET_ENGINE', 'openvino')
# 文字読みに渡す画像の最低の幅（画素）。環境変数 OCR_RECW の値を数に直す。無ければ96（正解269人で誤り0を確かめた値）
REC_MINW = int(os.environ.get('OCR_RECW', '96'))  # 正解269人で誤り0を確認済み(2026-10-02)
```

【クラス PageEngine（説明文）】（16〜18行目）

```python
# クラス PageEngine（クラス：データとそれを扱う関数をひとまとめにした型）の始まり。ページ全体を読む部品を持つ
class PageEngine:
    # 説明の文（docstring）：ページ全体を読む部品。寿命は起動から終わりまで（立ち上げが重いので1回だけ）
    """ページ全体を読む部品。寿命：起動から終わりまで（立ち上げは重いので1回だけ）
    # 説明の文の続き：det_side は今の場所探しの大きさ。余白を除いた切り抜きを読むときは、ページ全体と同じ拡大率になるよう小さくする
    ・det_side：今の場所探しの大きさ（余白を除いた切り抜きでは、ページ全体と同じ拡大率になるよう小さくする）"""
```

【クラス PageEngine の関数 __init__】（20〜23行目）

```python
    # 関数 __init__：PageEngine を作るときに1回だけ動く準備の関数
    def __init__(self) -> None:
        # 説明の文（docstring）：部品はまだ立ち上げず、場所探しの大きさ det_side を既定の DET_SIDE にしておく
        """部品はまだ立ち上げず、場所探しの大きさ（det_side）を既定の DET_SIDE にしておく"""
        # 部品を入れる所を「まだ無い（None）」にしておく
        self._eng = None
        # 場所探しの大きさを既定の DET_SIDE（ふつう2000）にしておく
        self.det_side = DET_SIDE
```

【クラス PageEngine の関数 get】（25〜41行目）

```python
    # 関数 get：ページ全体を読む部品を返す。返す物の型は RapidOCR
    def get(self) -> RapidOCR:
        # 説明の文（docstring）：初めて呼ばれたときだけ部品を立ち上げる。OCR_DET_ENGINE が openvino なら場所探しは OpenVINO、場所探しの大きさは det_side、文字読みの最低幅は REC_MINW
        """ページ全体を読む部品を返す。初めて呼ばれたときだけ立ち上げる（OCR_DET_ENGINE が openvino なら場所探しは OpenVINO。場所探しの大きさは det_side、文字読みの最低幅は REC_MINW）"""
        # 部品がまだ無い（初めて呼ばれた）ときだけ、下の立ち上げをする
        if self._eng is None:
            # 設定の辞書 P を写して prm を作る（dict(P) で写すので、足しても P 自体は変わらない）
            prm = dict(P)
            # 場所探しの部品が 'openvino' と決めてあれば、下の1行を足す
            if DET_ENGINE == 'openvino':
                # 部品の種類の名前 EngineType を、ここで初めて読み込む（OpenVINO を使うときだけ要るので）
                from rapidocr import EngineType

                # 設定に「場所探しは OpenVINO で動かす」を足す（行末のコメントのとおり、測ると約3倍速く、結果は741個の箱で同じ）
                prm["Det.engine_type"] = EngineType.OPENVINO  # 場所探しだけOpenVINO（実測で約3倍速く、結果は全741箱で同じ）。文字読みは今の部品のほうが速い
            # 設定 prm を渡して読み取り部品を立ち上げる（時間がかかる重い処理）
            eng = RapidOCR(params=prm)
            # 場所探しの前に画像の大きさをそろえる部品 DetPreProcess を読み込む
            from rapidocr.ch_ppocr_det.utils import DetPreProcess

            # 部品の中の「場所探し」の係を、短い名前 d で持つ
            d = eng.text_det
            # 場所探しの係が画像の大きさをそろえる道具の作り方を差し替える。lambda（その場で作る小さな関数）で、部品が渡す大きさ max_wh を使わず、そのとき持っている self.det_side を長い辺にする道具を作る
            d.get_preprocess = lambda max_wh: DetPreProcess(self.det_side, 'max', d.mean, d.std)
            # 文字読みの最低幅：部品の既定は320（1〜2字の小さな箱も7字分の幅に広げて読むため遅い）
            # 文字読みに渡す画像の形を「3色・高さ48・最低の幅 REC_MINW」にする（上のコメントのとおり、部品の既定は幅320で遅い）
            eng.text_rec.rec_image_shape = [3, 48, REC_MINW]
            # 立ち上げた部品を覚えておく（次からはこれを返す）
            self._eng = eng
        # 覚えている部品を返す
        return self._eng
```

====

## (4) karimen/ocr/pages.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

仮メン※1の FAX の PDF を、1ページずつ画像にして、向きをそろえ、文字とその位置を読んで、ページごとのファイル（JSON※2）に保存する係です。読み取り（OCR※3）の入口にあたります。

1ページの流れ

・PDF から画像を取り出す：PDF の中のスキャン画像を直接取り出す（ocr/pdf/image.py。1ファイル0.1秒以下）。扱えない形の PDF だけ、Windows に付いている PDF の部品で描き直す（render.ps1 を PowerShell※4 で動かす）
・向きをそろえて読む：orient.py の read_oriented に任せる（逆さ・横向きの紙も直す）
・置く：ページの読みを p01.json のような名前で、向きをそろえた画像を p01_rot.png のような名前で置く

描き直しの台本（render.ps1）は Windows の一時フォルダに置いて動かします。一時フォルダの掃除で消えても困らないよう、無い・中身が違うときはプログラムの置き場の render.ps1 から写してから呼びます（2026-10-10）。

※1 仮メン：レースの数日前に届く、出走予定の選手の一覧表（仮のメンバー表）。FAX で届く。
※2 JSON：プログラムが読める形で値を書いた文字のファイル。
※3 OCR：画像に写った文字を読み取って、文字のデータにすること。
※4 PowerShell：Windows の命令の仕組み。命令を書いたファイル（.ps1）を powershell.exe で動かせる。
※ WSL：Windows の中で Linux を動かす仕組み。このプログラムはその中で動くので、Windows の部品に場所を渡すときは書き方（Linux の形 → Windows の形）を直す。
※ 目印：選手の行にある「登録番号（5桁）＋期」の文字。数が多いほど出走表のページらしい。
※ スレッド：1つのプログラムの中で、同時に動く別の仕事の流れ。ここでは画像の保存を裏で進めるのに使う。

### 開発者向け：中にある物

【定数】

・SCRIPT_NAME：'render.ps1'（Windows の一時フォルダの直下に置く台本の名前）
・SCRIPT_SRC：写す元。karimen\render.ps1（ocr の1つ上）

【関数】

・wslpath_to_win(p)：入力は WSL の場所、出力は Windows の場所（wslpath -w を呼ぶ）。副作用なし。2026-10-10 に winpath から名前を変えた（watch/base/log.py に同じ名前で中身の違う物があるため）
・ensure_script(win_tmp, src=SCRIPT_SRC)：台本を用意する。出力は、写したら写した訳の文字（「無い」「中身が違う」「読めない（失敗の種類: 中身）」のどれか）、同じ中身がもうあれば空の文字 ''（2026-10-19 に変えた。前は True・False。写した訳を起動の記録に出すため）。副作用：win_tmp が無ければ作る、写すときは一時ファイルに書いてから置き替える、写したら「注意」を記録に出す（写す先が読めなかったときは、その失敗の道筋も付ける。無かったときは失敗ではないので付けない）。例外：元が読めない・一時フォルダに書けないときは理由と対処を付けた RuntimeError（呼んだ側では、その PDF の読み取りの失敗になる）。失敗の受け止めは try/except ではなく common/catch.py の catch で行う（2026-10-19）。呼ばれる所：render、watch/startup.py（起動のときに1回。写したら写した訳を入れて起動の記録に「注意」、写せなければ「異常」）
・render(win_tmp, pdf, key, sub='pdf', width=RENDER_WIDTH)：PDF を1ページずつ PNG にして、PNG の場所の一覧（名前の順）を返す。画像は win_tmp/sub/key/p01.png… に置き、もう有れば描き直さない。sub は読み取りなら pdf、あっせん表の道具は assen。width は縦長のページの幅（横長はその1.4142倍。台本の中で計算）。例外：PowerShell の終了コードが0でない、または画像が1枚もできないときは RuntimeError（PowerShell の文を cp932 で読み、最後の500字を入れる）。呼ばれる所：PageReader.load_pages、assen_ocr.py
・_save(path, im)：向きをそろえた画像を PNG（圧縮1）で書く。一時ファイル（path＋'.tmp.png'）に書いてから置き替える。裏のスレッドで動く

【クラス PageReader】寿命：起動から終わりまで。watch/startup.py の prepare_parts が1つ作る（一括の入口 run.py は、このファイルを python -m ocr.pages で別の処理として動かす）

・持つ物：engine（PageEngine）・everyone（名簿の全選手の登録番号の集合。Roster.everyone と同じ入れ物）・win_tmp（Windows の一時フォルダ）
・load_pages(pdf, key)：出力は (ページ名とグレー画像の組の一覧, 取り出し方)。直接取り出せたら名前は p01・p02…、取り出し方は '直接'。直接取り出せなければ（どんな例外でも。common/catch.py の catch で受け止める）理由の全文と道筋を「注意」で記録に出し、render で描き直す。取り出し方は「描き直し(例外の文の頭40字)」で、台帳のメモになる。描き直しも失敗したときは、その失敗をそのまま呼んだ側へ上げ、記録の道筋には最初の失敗（直接取り出せなかった理由）もつないで残す（common/catch.py の chained。2026-10-19）。呼ばれる所：watch/process_pdf.py（key は作業フォルダの名前＋'_'＋「PDFの名前__指紋の頭8字」）
・ocr_image(job, gray, name, out, pdf)：1ページを読み、out/name.json と out/name_rot.png を置き、目印の数を返す。out/name.json がもうあれば読まずにその目印の数を返す。副作用：job.images に向きをそろえた画像を入れる・job.writers に保存のスレッドを足す（job.flush() で待つ）・毎ページ gc.collect()。呼ばれる所：watch/process_pdf.py（ページごと）、tests/oni.py

【JSON（name.json）の中身】

| キー | 中身 |
|:--|:--|
| pdf | 読んだ PDF の場所 |
| page | ページ名（p01 など） |
| img | 向きをそろえた画像の場所（name_rot.png） |
| rot | 回した角度（0・90・180・270） |
| shape | 画像の [高さ, 幅] に 3 を足した物 |
| sec | このページの読みにかかった秒 |
| anchors | 目印の数 |
| items | 読んだ文字の一覧（箱の4つの角の座標・文字・確からしさ） |

【直接動かしたとき（python -m ocr.pages PDF [出力のフォルダ]）】

出力のフォルダを省くと karimen/cache/PDFの名前。設定は入口が環境変数に入れた場所（Settings.from_env）から読み、無ければ理由を出して止まる。設定を読んだ後、見張りと同じ「詳しい記録_日付.log」を台帳フォルダ（入口が環境変数 OCR_BOOK に入れた場所）に足す（common/logsetup.py の add_detail。2026-10-19）。この記録には、画面に出ない細かい記録（DEBUG）と、受け止めた失敗の理由・どこで起きたかの道筋が残る。台帳フォルダが空なら何もせず、足せないときは理由を「注意」で出して読み取りは続ける。ページごとに「ページ名・目印の数・秒・取り出し方」を記録に出す。

### くせ・気を付ける点

・render の PowerShell の呼び出しには時間切れが無い。固まると、見張りは動いているように見えて止まる（docs/開発の決まりと手順.md の問題点の一覧にある。待つ秒の上限は未決）
・PowerShell は render.ps1 が無いときも終了コード0を返す。そのため「画像が1枚もできなければ失敗」も見る（2026-10-10 試験で見つけた。前は0ページの PDF として黙って対象外になった）
・PowerShell の文は日本語の Windows では CP932。前は UTF-8 として読もうとして UnicodeDecodeError で落ち、本当の理由が記録に出なかった（2026-10-10）
・ocr_image は、name.json がもうあると読み直さず、job.images にも画像を入れない。照合は画像をディスクから読むことになる
・shape は、画像がグレー（2次元）でも末尾に 3 を足して書く（カラーの3色の形で書き残す作り）
・gc.collect() を毎ページ呼ぶのは、Python 3.14 が大きな画像のメモリの片付けを溜め、1ページ約43MBずつ増えて WSL が落ちたため（2026-10-02 実測）

### コードと1行ずつの解説

全部で 195 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜39行目）

```python
# 説明の文（docstring：ファイルの頭に書く説明の文字。動く処理ではない）の1行目：仮メンの FAX の PDF を1ページずつ画像にし、向きをそろえ、RapidOCR で文字と位置を読み、JSON（プログラムが読める文字のファイルの形）に保存する。前の名前は ocr_pages.py
"""仮メンFAXのPDFを1ページずつ画像にし、向きをそろえて、RapidOCRで文字と位置を読み、JSONに保存する（前の ocr_pages.py。2026-10-08 ocr フォルダへ移した）。
# 説明の文の続き：使い方は「python -m ocr.pages PDF [出力のフォルダ]」で、karimen の中で動かす
使い方: python -m ocr.pages PDF [出力dir]   （karimen の中で動かす）
# 説明の文の続き：PDF を画像にするには、PDF の中のスキャン画像を直接取り出す（ocr/pdf/image.py。1ファイル0.1秒以下）。扱えない形の PDF だけ Windows に付いている PDF の部品（render.ps1）で描き直す
・PDF→画像：PDFの中のスキャン画像を直接取り出す（ocr/pdf/image.py。1ファイル0.1秒以下）。扱えない形のPDFだけ Windows 標準の PDF 部品（render.ps1）で描き直す。
  # 説明の文の続き：描き直しの台本 render.ps1 は、Windows の一時フォルダに無い・中身が違うときに、プログラムの置き場（karimen の中）の render.ps1 から写してから呼ぶ（2026-10-10）
  描き直しの台本 render.ps1 は、Windows の一時フォルダに無い・中身が違うときに、プログラムの置き場（karimen の中）の render.ps1 から写してから呼ぶ（2026-10-10）
# 説明の文の続き：向きは、文字の場所探しを1回だけして、長い箱を約24個「そのまま」と「逆さ」で読み比べて決め、その向きで全部の箱を読む
・向き：文字の場所探しは1回だけ。長い箱を約24個「そのまま」と「逆さ」で読み比べて向きを決め、その向きで全部の箱を読む
  # 説明の文の続き：逆さの紙でも読み取りは1回分の時間で済む。横長のページは先に左回りに90度回して縦長にしてから同じことをする
  （逆さの紙でも読み取りは1回分の時間で済む）。横長のページは先に左回りに90度回して縦長にしてから同じことをする。
  # 説明の文の続き：向きが決まらないときだけ、さらに90度回して1回やり直す
  決まらないときだけ、さらに90度回して1回やり直す
# 説明の文の続き：見張りの起動の準備（watch/startup.py）が PageReader を1つだけ作り、PDF ごとの処理（watch/process_pdf.py）が load_pages() と ocr_image() を呼ぶ
・見張りの起動の準備（watch/startup.py）が PageReader を1つだけ作り、PDFごとの処理（watch/process_pdf.py）が load_pages() と ocr_image() を呼ぶ。
  # 説明の文の続き：読み取り部品は1回だけ立ち上げて使い回す（2026-10-10 に「見張り（watcher.py）が作る」と書いていた誤りを直した）
  読み取り部品は1回だけ立ち上げて使い回す（2026-10-10 説明を直した。前は「見張り（watcher.py）が作る」と書いていた）
# 説明の文の終わり：PDF を描き直す PowerShell の呼び出しは render の1か所だけ（あっせん表の道具 assen_ocr.py も、置き場を変えてここを呼ぶ）
・PDF を描き直す PowerShell の呼び出しは render の1か所だけ（あっせん表の道具 assen_ocr.py も、置き場を変えてここを呼ぶ）"""

# 記録を書き出す部品 loguru の logger を読み込む（表示と記録は loguru で出し、print は使わない）
from loguru import logger
# 詳しい記録を台帳フォルダに足す add_detail（2026-10-19 足した）と、画面の出し先の用意 setup_tool と、止まる理由を loguru で出す仕掛け stop_reasons を読み込む
from common.logsetup import add_detail, setup_tool, stop_reasons
# 失敗の受け止めの共通の形（common/catch.py）から catch と chained を読み込む。catch は、記録の部品 loguru の受け止めの仕掛け（logger.catch）を、仕掛け自身の記録を出さない細かさ（0）にして包んだ物で、決めた種類の失敗だけを止めずに受け止める。chained は、受け止めたあとの処理でまた失敗したとき、最初の失敗も記録の道筋（どこで起きたか）につないで残す物（2026-10-19 try/except の書き方をやめてこの形にした）
from common.catch import catch, chained
# sys（起動したときに渡された引数などを扱う道具）を読み込む
import sys
# os（ファイルの場所やフォルダを扱う道具）を読み込む
import os
# json（JSON のファイルを読み書きする道具）を読み込む
import json
# time（時刻をはかる道具）を読み込む
import time
# glob（「p*.png」のような形に合うファイルを探す道具）を読み込む
import glob
# subprocess（別のプログラム、ここでは PowerShell や wslpath を動かす道具）を読み込む
import subprocess
# threading（裏で同時に別の仕事をさせる道具）を読み込む
import threading
# gc（使い終わったメモリを片付けさせる道具）を読み込む
import gc
# cv2（画像を扱う部品 OpenCV）を読み込む
import cv2
# PDF からページの画像を取り出すファイル ocr/pdf/image.py を、pdfimg という名前で読み込む
from ocr.pdf import image as pdfimg  # PDFからページの画像を取り出す（前の pdfimg.py。2026-10-08 ocr フォルダへ移し、2026-10-10 ocr/pdf フォルダへ移した）
# ページ全体を読む部品 PageEngine を読み込む
from ocr.page_engine import PageEngine  # ページ全体を読む部品（2026-10-09 page_engine.py へ分けた）
# 向きをそろえて読む関数 read_oriented を読み込む
from ocr.orient import read_oriented  # 向きをそろえて読む（2026-10-09 orient.py へ分けた）
# PDF1本の間だけ覚える入れ物 PdfJob を読み込む（向きをそろえた画像・裏で保存しているスレッド）
from common.job import PdfJob  # PDF1本の間だけ覚える物（向きをそろえた画像・裏で保存しているスレッド）
# 画像の読み書きの道具 image_io を読み込む（日本語を含む場所でも読み書きできる）
from common import image_io  # 画像の読み書き（日本語を含む場所でも読み書きできる形。2026-10-08）
# 一時ファイルに書いてから置き替える道具 write_then_replace を読み込む（書きかけのファイルを置かない）
from common.fileio import write_then_replace
# 縦長のページの幅（画素。4000）RENDER_WIDTH を読み込む。直接取り出した画像をそろえる幅と同じ値を1か所で決めている
from ocr.pdf.image import RENDER_WIDTH  # 縦長のページの幅（画素）。直接取り出した画像をそろえる幅と同じ値を1か所で決める（2026-10-10）
# 型の検査の道具だけが見る印 TYPE_CHECKING を読み込む（動かすときはいつも False）
from typing import TYPE_CHECKING

# 型の検査のときだけ下の2行を読む（動かすときはこの if の中は動かない）
if TYPE_CHECKING:
    # 「何の型でもよい」を表す Any を、型の検査のためだけに読み込む
    from typing import Any
    # 画像の型（numpy の配列）を書くために numpy を np という名前で、型の検査のためだけに読み込む
    import numpy as np


# 描き直しの台本のファイルの名前を 'render.ps1' と決める（Windows の一時フォルダの直下に置く）
SCRIPT_NAME = 'render.ps1'
# 写す元の台本の場所：このファイル（ocr/pages.py）の場所から2つ上のフォルダ（karimen）にある render.ps1。__file__ はこのファイルの場所
SCRIPT_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), SCRIPT_NAME)
```

【関数 wslpath_to_win】（42〜45行目）

```python
# 関数 wslpath_to_win：WSL の場所の書き方を Windows の場所の書き方に直して返す
def wslpath_to_win(p: str) -> str:
    # 説明の文（docstring）：WSL の場所を Windows の場所に直す（wslpath -w という命令を呼ぶ。PowerShell に渡すため）
    """WSL の場所を Windows の場所に直す（wslpath -w を呼ぶ。PowerShell に渡すため）。
    # 説明の文の続き：2026-10-10 に名前を winpath から変えた。見張りの記録の watch/base/log.py に同じ名前で中身の違う物（WSL から見た Windows のドライブの場所の形を、文字の置き換えで直すだけ）があり、まぎれるため
    2026-10-10 名前を winpath から変えた：見張りの記録の watch/base/log.py にも同じ名前で中身の違う物（/mnt/ の形を文字で直すだけ）があり、まぎれるため"""
    # wslpath -w に場所 p を渡して動かし、出てきた文字（Windows の場所）の前後の空白・改行を取って返す。capture_output=True は出力を受け取る、text=True は文字として受け取る、の意味
    return subprocess.run(['wslpath', '-w', p], capture_output=True, text=True).stdout.strip()
```

【関数 ensure_script】（48〜85行目）

```python
# 関数 ensure_script：描き直しの台本を Windows の一時フォルダ win_tmp に用意する。src は写す元（省くと SCRIPT_SRC）。写したら写した訳の文字を、写さなかったら空の文字を返す
def ensure_script(win_tmp: str, src: str = SCRIPT_SRC) -> str:
    # 説明の文（docstring）：台本（render.ps1）を Windows の一時フォルダ win_tmp に用意する。写したら写した訳（「無い」「中身が違う」「読めない（失敗の種類: 中身）」）を返す
    """描き直しの台本（render.ps1）を Windows の一時フォルダ win_tmp に用意する。写したら写した訳（「無い」「中身が違う」「読めない（種類: 文）」）、
    # 説明の文の続き：もう同じ中身があれば何もせず空の文字 '' を返す（2026-10-19 に変えた。前は True・False。写した訳を起動の記録に出すため）
    もう同じ中身があれば何もせず ''（2026-10-19 前は True・False。写した訳を起動の記録に出すため）。
    # 説明の文の続き：副作用（値を返す以外に外に残す変化）は、win_tmp が無ければ作ること。写すときは一時ファイルに書いてから置き替える（書きかけの台本を PowerShell に読ませない）
    副作用：win_tmp が無ければ作る。写すときは一時ファイルに書いてから置き替える（書きかけの台本を PowerShell に読ませない）
    # 説明の文の終わり：2026-10-10 に作った。前は手で置いた台本をそのまま呼んでいて、一時フォルダの掃除で消えると、画像を直接取り出せない PDF が読めなくなった
    （2026-10-10。前は手で置いた台本をそのまま呼んでいて、一時フォルダの掃除で消えると、画像を直接取り出せない PDF が読めなくなった）"""
    # 写す先の場所 dst を「win_tmp の中の render.ps1」にする
    dst = os.path.join(win_tmp, SCRIPT_NAME)
    # 受け止めた失敗を入れる一覧 caught を空で作る（BaseException は、どんな失敗の知らせも入る型）
    caught: list[BaseException] = []
    # ここから字下げの中で写す元を読む。OSError（ファイルの読み書きの失敗）が起きたら、止めずに受け止めて caught に足し（caught.append は一覧に1つ足す関数）、with の外の次の行へ進む。catch は common/catch.py の受け止めの仕掛け、with は中の処理の前後に決まった動きを付ける書き方。行末のとおり 2026-10-19 に try/except の書き方をやめてこの形にした
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 写す元の台本をバイトのまま（'rb'）開く。with は使い終わったら自動でファイルを閉じる書き方
        with open(src, 'rb') as f:
            # 写す元の中身を全部読んで want（あるべき中身）に入れる
            want = f.read()
    # 失敗を受け止めていたら（写す元が読めなかったら）
    if caught:
        # 受け止めた最初の失敗を e という名前で持つ（[0] は一覧の1つ目）
        e = caught[0]
        # 理由と対処を書いた RuntimeError（実行時の失敗の知らせ）を出して止める。f'…{src}…' は {} の中の値を文字に埋め込む書き方。from e は元の失敗を付けて残す印
        raise RuntimeError(f'描き直しの台本の元が読めないので、PDFを画像にできません: {src}（{type(e).__name__}: {e}）。対処: プログラムの置き場に karimen\\render.ps1 があるか確かめる') from e
    # 受け止めた失敗の一覧を空に作り直す（次の確かめで使う）
    caught = []
    # ここから写す先にもう台本があるかを確かめる。OSError を受け止める（ファイルが無いときの FileNotFoundError も OSError の一種なので、ここで受け止める）
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 写す先の台本をバイトのまま開く
        with open(dst, 'rb') as f:
            # 写す先の中身を全部読んで have に入れる
            have = f.read()
        # 写す先の中身が写す元とまったく同じなら
        if have == want:
            # 何もせず空の文字 ''（写していない）を返して終わる
            return ''
        # 違っていたら、写す理由を「中身が違う」にする
        why = '中身が違う'
    # 記録に道筋を付ける失敗 bad を「無し（None）」にしておく（行末のとおり、台本が無いのはふつうに起きることで失敗ではないので、そのときは入れない）
    bad = None  # 読めなかった例外（無いのは失敗ではないので入れない）
    # 失敗を受け止めていたら（写す先が無い・読めなかったら）
    if caught:
        # 受け止めた最初の失敗を e という名前で持つ
        e = caught[0]
        # 写す理由を、ファイルが無かった（FileNotFoundError）なら「無い」、ほかの理由で読めなかったなら「読めない（失敗の種類: 中身）」にする。isinstance(e, 型) は e がその型かを確かめる書き方、type(e).__name__ は失敗の種類の名前（読めない台本は写し直して直す。写せなければ下で失敗にする）
        why = '無い' if isinstance(e, FileNotFoundError) else f'読めない（{type(e).__name__}: {e}）'
        # 無かったときは bad を無しのまま、読めなかったときは bad にその失敗を入れる（下で記録に道筋を付けるため）
        bad = None if isinstance(e, FileNotFoundError) else e
    # 受け止めた失敗の一覧を空に作り直す（次の写す所で使う）
    caught = []
    # ここから台本を写す。写せない（OSError）ときは受け止めて caught に足す
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        # 一時フォルダが無ければ作る（exist_ok=True はもうあっても失敗にしない、の意味）
        os.makedirs(win_tmp, exist_ok=True)
        # 写す先に「一時ファイル」を開き、with を抜けたら本物の名前に置き替える。tmp は一時ファイルの場所、fw は書き込み用に開いたファイル（'wb' はバイトで書く）
        with write_then_replace(dst) as tmp, open(tmp, 'wb') as fw:
            # あるべき中身 want を一時ファイルに書く
            fw.write(want)
    # 失敗を受け止めていたら（写せなかったら）
    if caught:
        # 受け止めた最初の失敗を e という名前で持つ
        e = caught[0]
        # RuntimeError を出して止める。下の2行がその文
        raise RuntimeError(
            # 文の1つ目：一時フォルダに台本が無い・違う等の理由で写そうとしたが写せないので、PDF を画像にできない、写す元 → 写す先、失敗の種類と中身
            f'描き直しの台本（render.ps1）が Windows の一時フォルダに{why}ので写そうとしたが、写せないので、PDFを画像にできません: {src} → {dst}（{type(e).__name__}: {e}）。'
            # 文の2つ目：対処は、設定.json の「Windowsの一時フォルダ」の場所と、そこに書けるかを確かめる
            '対処: 設定.json の「Windowsの一時フォルダ」の場所と、そこに書けるかを確かめる'
        # RuntimeError の閉じかっこ。from e で元の失敗を付けて残す
        ) from e
    # 写したことを「注意」（warning）で記録に出す。理由・写す元・写す先を書く。logger.opt(exception=bad) は記録に失敗の道筋（どこで起きたか）を付ける書き方で、bad が無し（無い・中身が違うとき）なら道筋は付かない
    logger.opt(exception=bad).warning(f'描き直しの台本（render.ps1）が Windows の一時フォルダに{why}ので、プログラムの置き場の物を写した: {src} → {dst}')
    # 写した訳（「無い」「中身が違う」「読めない（…）」）を返す。起動の準備（watch/startup.py）は、これを起動の記録に出す
    return why
```

【関数 render】（88〜120行目）

```python
# 関数 render：PDF を1ページずつ PNG の画像にする（直接取り出せない PDF のときだけ使う）。win_tmp は一時フォルダ、pdf は PDF の場所、key は置き場の名前、sub は一時フォルダの中の置き場（既定 'pdf'）、width は縦長のページの幅（既定4000）。PNG の場所の一覧を返す
def render(win_tmp: str, pdf: str, key: str, sub: str = 'pdf', width: int = RENDER_WIDTH) -> list[str]:
    # 説明の文（docstring）：PDF を1ページずつ PNG にする（Windows の部品）。PNG の場所の一覧を返す
    """PDFを1ページずつPNGにする（Windowsの部品。直接取り出せないPDFのときだけ使う）。PNGのパス一覧を返す。
    # 説明の文の続き：PowerShell の呼び出しはここの1か所だけ（2026-10-10 にあっせん表の道具にあった写しをまとめた）。画像が1枚もできなければ RuntimeError
    PowerShell の呼び出しはここの1か所だけ（2026-10-10 あっせん表の道具にあった写しをまとめた）。画像が1枚もできなければ RuntimeError"""
    # 画像を置くフォルダ imgdir を「win_tmp/sub/key」にする
    imgdir = os.path.join(win_tmp, sub, key)
    # そのフォルダに p で始まる PNG が1枚も無いときだけ、下で描き直す（もうあれば描き直さない）
    if not glob.glob(imgdir + '/p*.png'):
        # 画像を置くフォルダを作る（もうあっても失敗にしない）
        os.makedirs(imgdir, exist_ok=True)
        # 台本が一時フォルダに無い・違うときは写しておく（写せなければここで RuntimeError になり失敗）
        ensure_script(win_tmp)
        # PowerShell を動かし、終わるまで待って、結果を r に入れる。動かす命令は下の [ ] の一覧
        r = subprocess.run(
            # 命令の一覧の始まり
            [
                # 動かすプログラム：powershell.exe（Windows の命令の仕組み）
                'powershell.exe',
                # PowerShell の利用者ごとの設定を読まない
                '-NoProfile',
                # 台本を動かしてよいかの決まり（実行ポリシー）を
                '-ExecutionPolicy',
                # この1回だけ「確かめずに通す（Bypass）」にする
                'Bypass',
                # 次に渡す台本のファイルを動かす、という指定
                '-File',
                # 台本の場所：一時フォルダの render.ps1 を Windows の場所の書き方に直した物
                wslpath_to_win(os.path.join(win_tmp, SCRIPT_NAME)),
                # 台本に渡す引数の名前 -pdf
                '-pdf',
                # PDF の場所を Windows の書き方に直した物
                wslpath_to_win(pdf),
                # 台本に渡す引数の名前 -outdir（画像を置くフォルダ）
                '-outdir',
                # 画像を置くフォルダを Windows の書き方に直した物
                wslpath_to_win(imgdir),
                # 台本に渡す引数の名前 -width（縦長のページの幅）
                '-width',
                # 幅の数を文字に直した物（横長のページは台本の中でこの1.4142倍にする）
                str(width),
            # 命令の一覧の閉じかっこ
            ],
            # PowerShell の出力を受け取る（画面に出さない）
            capture_output=True,
        # subprocess.run の閉じかっこ
        )
        # 失敗の見分け：終了コードが0でも、画像が1枚もできなければ失敗（PowerShell は render.ps1 が無いときも終了コード0を返し、
        # 前は0ページの PDF として黙って「対象外」になった。2026-10-10 試験で見つけた）
        # 終了コードが0でない（失敗）か、PNG が1枚もできていなければ、失敗として下を動かす
        if r.returncode or not glob.glob(imgdir + '/p*.png'):
            # PowerShell の出す文は Windows の文字コード（日本語の Windows では CP932）。前は UTF-8 として読もうとして UnicodeDecodeError で落ち、
            # 本当の理由が記録に出なかった（2026-10-10 試験で見つけた）。読めない字は置き換える。エラーの文（標準エラー出力）があればそれを、無ければ出力を出す
            # （出力には PowerShell のあいさつの文が入るので、混ぜると末尾がそれで埋まる）
            # PowerShell が出したエラーの文（無ければふつうの出力）の前後の空白を取り、Windows の文字コード cp932 で文字に直す。errors='replace' は読めない字を置き換えて止まらないようにする指定
            said = (r.stderr.strip() or r.stdout.strip()).decode('cp932', errors='replace')
            # RuntimeError を出して止める。終了コードと、PowerShell の文の最後の500字（[-500:] は後ろから500字を取り出す書き方）を入れる
            raise RuntimeError(f'PDFを画像にできません（PowerShell の終了コード {r.returncode}・できた画像0枚）: {said[-500:]}')
    # フォルダの中の p で始まる PNG を全部探し、名前の順に並べて返す（p01.png, p02.png…）
    return sorted(glob.glob(imgdir + '/p*.png'))
```

【クラス PageReader（説明文）】（123〜127行目）

```python
# クラス PageReader（クラス：データとそれを扱う関数をひとまとめにした型）の始まり。PDF を読んでページの読みを置く係
class PageReader:
    # 説明の文（docstring）：PDF をページの画像にし、向きをそろえて読み、ページの読み（JSON）と向きをそろえた画像を置く。寿命は起動から終わりまで
    """PDFをページの画像にし、向きをそろえて読み、ページの読み（JSON）と向きをそろえた画像を置く。寿命：起動から終わりまで
    # 説明の文の続き：engine はページ全体を読む部品（PageEngine。初めて使うときに立ち上げる）
    ・engine：ページ全体を読む部品（PageEngine。初めて使うときに立ち上げる）
    # 説明の文の続き：everyone は向きの判定に使う名簿の全選手（Roster.everyone。名簿を読み直すと中身が入れ替わる）
    ・everyone：向きの判定に使う名簿の全選手（Roster.everyone。名簿を読み直すと中身が入れ替わる）
    # 説明の文の終わり：win_tmp は Windows の一時フォルダ（描き直しの置き場。設定.json の「Windowsの一時フォルダ」）
    ・win_tmp：Windows の一時フォルダ（描き直しの置き場。設定.json の「Windowsの一時フォルダ」）"""
```

【クラス PageReader の関数 __init__】（129〜133行目）

```python
    # 関数 __init__：PageReader を作るときに1回だけ動く準備。win_tmp（一時フォルダ）と everyone（名簿の全選手の登録番号の集まり）を受け取る
    def __init__(self, win_tmp: str, everyone: set[int]) -> None:
        # 説明の文（docstring）：ページ全体を読む部品の入れ物（立ち上げは初めて読むとき）・名簿の全選手・Windows の一時フォルダを持つ
        """ページ全体を読む部品の入れ物（立ち上げは初めて読むとき）・向きの判定に使う名簿の全選手・Windows の一時フォルダを持つ"""
        # ページ全体を読む部品の入れ物を作って持つ（この時点では部品はまだ立ち上げない）
        self.engine = PageEngine()
        # 名簿の全選手の登録番号の集まりを持つ（同じ入れ物を見るので、名簿を読み直すと中身も新しくなる）
        self.everyone = everyone
        # Windows の一時フォルダの場所を持つ
        self.win_tmp = win_tmp
```

【クラス PageReader の関数 load_pages】（135〜148行目）

```python
    # 関数 load_pages：PDF の各ページの画像を取り出す。pdf は PDF の場所、key は描き直しの置き場の名前。(ページ名と画像の組の一覧, 取り出し方の文) を返す
    def load_pages(self, pdf: str, key: str) -> 'tuple[list[tuple[str, Any]], str]':
        # 説明の文（docstring）：ページ名とグレー画像（今までの描き直しと同じ大きさ）の組の一覧と、取り出し方を返す
        """ページ名とグレー画像（今までの描き直しと同じ大きさ）の組の一覧。(一覧, 取り出し方) を返す"""
        # 受け止めた失敗を入れる一覧 caught を空で作る（BaseException は、どんな失敗の知らせも入る型）
        caught: list[BaseException] = []
        # まず PDF から画像を直接取り出してみる。字下げの中でどんな種類の失敗（Exception）が起きても、止めずに受け止めて caught に足し、with の外の次の行へ進む（catch は common/catch.py の受け止めの仕掛け。2026-10-19 に try/except の書き方をやめてこの形にした）
        with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            # PDF の中のスキャン画像を直接取り出す（扱えない形なら PdfErr という失敗の知らせが出る）
            ims = pdfimg.pages(pdf)
            # ページ名を p01・p02…（{k:02d} は2桁にそろえる書き方）にし、画像を描き直しと同じ大きさにそろえて組にした一覧と、取り出し方 '直接' を返す。[… for … in …] は一覧を1行で作る書き方（内包表記）、enumerate(ims, 1) は1から番号を振る書き方
            return [(f'p{k:02d}', pdfimg.scaled(im)) for k, im in enumerate(ims, 1)], '直接'
        # 失敗を受け止めていたら（行末のとおり、直接取り出せたときは上の return で終わっているので、ここに来るのは失敗を受け止めたときだけ）
        if caught:  # 直接取り出せたときは上で返すので、ここに来るのは受け止めたときだけ
            # 受け止めた最初の失敗を e という名前で持つ（[0] は一覧の1つ目）
            e = caught[0]
            # 直接取り出せなかった理由の全文と道筋（どこで起きたか）を「注意」で出す（2026-10-10。前は台帳のメモに頭の40字だけで、道筋は残らなかった）。
            # 台帳のメモ（返す取り出し方の文）は前のまま
            # 取り出せなかった理由の全文と、どこで起きたかの道筋（opt(exception=e)）を「注意」で記録に出す
            logger.opt(exception=e).warning(f'PDFの画像を直接取り出せないので、Windows の部品で描き直す: {pdf}（{type(e).__name__}: {e}）')
            # 下の描き直しで失敗したら、その失敗はそのまま呼んだ側へ上がる。chained（common/catch.py）は、そのとき記録の道筋に最初の失敗（直接取り出せなかった理由）もつないで残す書き方（2026-10-19。try/except の中で失敗したときと同じ形の道筋にするため）
            with chained(e):  # 描き直しの失敗はそのまま上へ。記録の道筋に最初の失敗（直接取り出せなかった理由）も付ける（2026-10-19）
                # Windows の部品で PDF を PNG に描き直し、その場所の一覧をもらう
                pngs = render(self.win_tmp, pdf, key)
            # PNG ごとに、ファイル名から拡張子を取った名前（p01 など）と、グレーで読んだ画像を組にした一覧と、取り出し方「描き直し(失敗の文の頭40字)」を返す。この取り出し方の文は台帳のメモになる
            return [(os.path.splitext(os.path.basename(f))[0], image_io.imread(f, cv2.IMREAD_GRAYSCALE)) for f in pngs], f'描き直し({str(e)[:40]})'
```

【クラス PageReader の関数 ocr_image】（150〜166行目）

```python
    # 関数 ocr_image：1ページのグレー画像を読み、結果を out のフォルダに置く。job は PDF1本の入れ物、gray は画像、name はページ名、out は置き場、pdf は PDF の場所。目印（登録番号＋期）の数を返す
    def ocr_image(self, job: PdfJob, gray: 'np.ndarray', name: str, out: str, pdf: str) -> int:
        # 説明の文（docstring）：1ページ分のグレー画像を読み、out に name.json と向きをそろえた画像を置く。目印の数を返す
        """1ページ分のグレー画像を読み、out に name.json と向きをそろえた画像を置く。目印の数を返す。
        # 説明の文の続き：向きをそろえた画像は job に入れ、照合がディスクから読み直さずに使う（保存は裏で行い、job.flush() で書き終わりを待つ）
        向きをそろえた画像は job に入れ、照合がディスクから読み直さずに使う（保存は裏で行い、job.flush() で書き終わりを待つ）"""
        # このページの読みを置くファイルの場所を「out/ページ名.json」にする
        jf = f'{out}/{name}.json'
        # そのファイルがもうあれば（前に読んだページなら）
        if os.path.exists(jf):
            # そのファイルを開いて JSON を読み、中の目印の数 'anchors' を返す（読み直さない）
            return json.load(open(jf))['anchors']
        # 今の時刻を t に覚える（このページにかかった秒をはかるため）
        t = time.time()
        # 向きをそろえて読む。返ってくる4つ（向きの角度・向きをそろえた画像・読んだ文字の一覧・目印の数）を deg・im・its・n に分けて入れる
        deg, im, its, n = read_oriented(self.engine, gray, self.everyone)
        # 向きをそろえた画像を置く場所を「out/ページ名_rot.png」にする
        rimg = f'{out}/{name}_rot.png'
        # 向きをそろえた画像を、その場所を名前にして job に入れる（この PDF の間だけ持つ）
        job.images[rimg] = im  # このPDFの間だけ持つ
        # 画像を保存する仕事 _save を、裏で動くスレッド（同時に動く別の流れ）として用意する
        th = threading.Thread(target=_save, args=(rimg, im))
        # そのスレッドを動かし始める（書き終わりは待たない）
        th.start()
        # そのスレッドを job の一覧に足す（あとで job.flush() が書き終わりを待つ）
        job.writers.append(th)  # 画像の保存は裏で行う（待たない）
        # JSON を一時ファイルに書き、with を抜けたら本物の名前に置き替える。tmp は一時ファイルの場所、fw は書き込み用に開いたファイル
        with write_then_replace(jf) as tmp, open(tmp, 'w') as fw:
            # 読みの結果を JSON で書く。中身は PDF の場所・ページ名・画像の場所・向きの角度・画像の大きさ（[高さ, 幅] に 3 を足した物）・かかった秒・目印の数・読んだ文字の一覧。ensure_ascii=False は日本語をそのまま書く指定
            json.dump(dict(pdf=pdf, page=name, img=rimg, rot=deg, shape=list(im.shape) + [3], sec=time.time() - t, anchors=n, items=its), fw, ensure_ascii=False)
        # 使い終わったメモリを今すぐ片付けさせる（行末のコメントのとおり、しないと1ページ約43MBずつ増えて WSL が落ちた）
        gc.collect()  # Python 3.14は大きな画像のゴミの片付けを溜める。毎ページ片付けないとメモリが1ページ約43MBずつ増えてWSLが落ちる（2026-10-02実測）
        # 目印の数を返す
        return n
```

【関数 _save】（169〜172行目）

```python
# 関数 _save：画像 im を場所 path に PNG で書く（裏のスレッドで動く）
def _save(path: str, im: 'np.ndarray') -> None:
    # 説明の文（docstring）：向きをそろえた画像を PNG（圧縮の強さ1）で path に書く。一時ファイルに書いてから置き替える
    """向きをそろえた画像を PNG（圧縮1）で path に書く。一時ファイルに書いてから置き替える（裏のスレッドで動く）"""
    # 一時ファイル（path に '.tmp.png' を付けた名前）の場所 tmp をもらい、with を抜けたら本物の名前に置き替える
    with write_then_replace(path, '.tmp.png') as tmp:
        # 画像を一時ファイルに PNG で書く。圧縮の強さ1（弱い圧縮で速く書く）
        image_io.imwrite(tmp, im, [cv2.IMWRITE_PNG_COMPRESSION, 1])
```

【直接動かしたときだけ動く所（if __name__ == '__main__':）】（175〜195行目）

```python
# このファイルを直接動かしたとき（python -m ocr.pages …）だけ、下を動かす。ほかのファイルから読み込まれたときは動かない
if __name__ == '__main__':
    # 画面の出し先を用意する（settings/logging.json の「道具の画面」のとおり）
    setup_tool()
    # 1つ目の引数（PDF の場所）を、どこから動かしても同じ所を指す「絶対の場所」に直して PDF に入れる
    PDF = os.path.abspath(sys.argv[1])
    # 結果を置くフォルダ OUT を決める。下の2行がその中身
    OUT = (
        # 2つ目の引数があればそれ、無ければ karimen/cache/PDFの名前（拡張子なし）。A if 条件 else B は「条件が合えば A、違えば B」の書き方
        sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cache', os.path.splitext(os.path.basename(PDF))[0])
    # かっこの閉じ。行末のコメントのとおり、作業フォルダは前と同じ karimen\cache
    )  # 作業フォルダは前と同じ karimen\cache（2026-10-08 ocr フォルダへ移したので1つ上）
    # 結果を置くフォルダを作る（もうあっても失敗にしない）
    os.makedirs(OUT, exist_ok=True)
    # 設定の入れ物 Settings を、ここで初めて読み込む
    from common.config import Settings
    # 名簿の入れ物 Roster を、ここで初めて読み込む
    from data.roster import Roster

    # 場所の設定が無いときは、理由を loguru で出して止める仕掛けの中で、下の1行を動かす
    with stop_reasons():
        # 入口が環境変数に入れた場所から設定を作る（OCR_WINTMP・OCR_ROSTER などが無ければ止まる）
        _s = Settings.from_env()  # 入口が環境変数に入れた場所
    # 見張りと同じ「詳しい記録_日付.log」を台帳フォルダ（_s.book_dir。入口が環境変数 OCR_BOOK に入れた場所）に足す（common/logsetup.py の add_detail。2026-10-19）。画面の出方は変えない。台帳フォルダが空なら何もしない。足せないときは理由を「注意」で出して続ける
    add_detail(_s.book_dir)  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く
    # PageReader を作る。Windows の一時フォルダと、名簿.csv を読んだ全選手の登録番号を渡す
    reader = PageReader(_s.win_tmp, Roster(_s.roster_file).everyone)  # 向きの判定に使う名簿
    # この PDF の間だけ覚える入れ物を作る
    job = PdfJob()
    # PDF のページの画像を取り出す。置き場の名前は PDF の名前（拡張子なし）。返ってくる一覧を pages、取り出し方を how に入れる
    pages, how = reader.load_pages(PDF, os.path.splitext(os.path.basename(PDF))[0])
    # ページごとに、ページ名を name、画像を g にして下を繰り返す
    for name, g in pages:
        # 今の時刻を覚える
        t = time.time()
        # そのページを読み、結果を OUT に置き、目印の数を n にもらう
        n = reader.ocr_image(job, g, name, OUT, PDF)
        # ページ名・目印の数・かかった秒（:.1f は小数1桁で出す書き方）・取り出し方を記録に出す
        logger.info(f'{name} 目印{n} {time.time() - t:.1f}秒 {how}')
    # 裏で保存している画像を全部書き終えるまで待ってから終わる
    job.flush()
```

====

## (5) karimen/ocr/orient.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

FAXやスキャナーで届いた紙は、逆さまや横向きで画像になっていることがあります。このファイルは、ページの画像の向きを自動で正しくそろえてから、文字と位置を読む係です。

やり方は「人が紙を回して、名前の欄が読めたら正しい向き」と同じ考えです。
・まず文字のある場所（箱）を1回だけ探す
・横に長い箱を24個選び、「そのまま」と「逆さ」で読み比べる
・選手の目印（登録番号の5桁＋期、例「12345 98期」）が多く読めたほうを正しい向きとする
・横長のページは、先に左回りに90度回して縦長にしてから同じことをする。それでも決まらないときだけ、さらに90度回して1回やり直す

逆さの紙でも、場所探しは1回で済むので、読み取りの時間はほぼ1回分です。

※ 登録番号：選手ごとに決まった5桁の番号。選手が変わらない限り変わらない。
※ 期：選手が養成所を出た回。仮メンには「登録番号＋期」が並んで印刷されている。
※ 目印：このプログラムでは、選手の行にある「登録番号＋期」の文字のこと。これが読めれば、その行は選手の行だと分かる。
※ 箱：読み取り部品（RapidOCR）が見つけた「文字が書いてある所」を囲む四角。4つの角の座標で表す。
※ グレー画像：色を持たず、明るさ（0＝黒〜255＝白）だけで表した画像。
※ OpenCV（cv2）：画像を回す・縮める・切り抜くなどをする部品。
※ NFKC：全角の「１２３」を半角の「123」にするなど、見た目が同じ文字を1つの形にそろえる決まり。

### 開発者向け：中にある物

【定数】
・SAMPLE_BOXES＝24：向きを決める見本にする横長の箱の数（長い順）
・MIN_ANCHORS＝2：目印がこれ未満なら、その向きでは決められない（全部の箱を読んで決め直す・目印なしとする）
・SURE_ANCHORS＝3：目印がこれ以上読めたら向きは決まり、90度回した物は試さない
・WIDE_RATIO＝1.5：幅が高さのこの倍より大きい箱を横長とみなす
・WIDE_SHARE＝0.7：横長の箱がこの割合以上なら、横書きの向きは合っている（90度は試さない）
・ROT：向き（0・90・180・270度）→ OpenCV の回し方の対応表。0度は回さない（None）
・5つの数は 2026-10-10 に名前を付けた（値は前のまま）

【関数】
・_roster_hit(t, everyone)：文字の中の、前後に数字が続かない5桁の数字が、名簿の全選手（引退を含む）の登録番号にあるか。逆さの紙の数字を別の5桁と読み違えて「向きは正しい」としないための確かめ。副作用なし
・_is_anchor(t, everyone)：文字が「登録番号＋期」（common/text.py の ANCH）に合うか、または文字全体が5桁の数字だけで名簿にあるか。副作用なし
・_score(txts, everyone)：読んだ文字の一覧のうち、目印の数（向きの点数）。None は空の文字として数える。副作用なし
・_wide(box)：箱が横長か。副作用なし
・_flip(c)：画像を180度回して返す。副作用なし
・_content_box(im)：上下左右の白い余白を除いた、字のある範囲（上・下・左・右）。8分の1に縮めて、黒っぽい点が2つ以上ある行・列を探し、まわりに約100画素の余白を付ける。字が無い・範囲がページの9割を超えるときはページ全体。副作用なし
・_try(pe, im, everyone)：1つの向き（0度か180度か）を決めて読む。返り値は（逆さか, 文字の一覧, 目印の数, 見本の点数）、箱が無ければ None。目印が見本で2つ未満なら、全部の箱をそのままで読み、それでも2つ未満なら逆さで全部読む。それでも2つ未満なら（False, None, 0, 点数）を返す。副作用：場所探しの間だけ pe.det_side（場所探しに渡す画像の大きさ）を切り抜きに合わせて小さくし、終わったら（場所探しで失敗したときも）必ず DET_SIDE に戻す（戻すのは contextlib.ExitStack に登録した後始末。2026-10-19 に try/finally から変えた）
・_try の中の rec_idx(ix)：ix の番号の箱をまとめて読み、_try の中の一覧 txt・scr に入れる
・read_oriented(pe, gray, everyone)：向きをそろえて読む入口。返り値は（向き(度), 向きをそろえた画像, 文字の一覧, 目印の数）。どの向きでも箱が無ければ（0, 元の画像, [], 0）。返す文字の一覧の座標は、向きをそろえた画像の座標。文字の一覧に入るのは、確からしさが設定の下限（ocr/engine.py の page の Global.text_score＝0.3）以上の箱だけ。目印の数は、横長の箱の目印だけを数える

【寿命・呼ばれる所】
・このファイルは状態を持たない（モジュールの変数は定数だけ）。読む部品 PageEngine と名簿の全選手 everyone は呼ぶ側から受け取る
・read_oriented を呼ぶのは ocr/pages.py の PageReader.ocr_image だけ。ほかの関数はこのファイルの中だけで使う

### くせ・気を付ける点

・逆さも必ず読んで比べる。切り貼りの紙は1枚の中に向きの違う部分が混ざり、そのままで目印が3つ読めても逆さのほうが多いことがある（コードのコメントでは、「3つ読めたら逆さは読まない」にしたら武雄の2ページで向きを取り違えた。2026-10-02 実測）
・見本の24箱で目印が2つ未満でも、すぐに「文字のないページ」としない。手書きのコメントや成績の欄が横長の箱を占めると目印の箱が見本に入らないため（コードのコメントでは 2026-10-03 松山12R・松戸p01）
・逆さの紙は、切り出した後に回すのではなく、画像ごと180度回して箱の座標も移してから切り出す。切り出した後に回すと、背の高い箱（見出しの大きな字）を部品が90度回す向きが逆になり、文字化けした（コードのコメントによる）
・点数が同じときは「そのまま」の向きになる（sf > sa のときだけ逆さ）
・2026-10-10 に、環境変数 OCR_SELECT=1 のときだけ動いた「2段で読む」道を消した。既定の動き（全部読む）は前と同じ

### コードと1行ずつの解説

全部で 171 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜24行目）

```python
# 説明の文（docstring：ファイルの頭に書く説明の文字。動く処理ではない）の1行目：このファイルは、紙の向きをそろえてページを読む所。2026-10-09 に pages.py から中身を変えずに分けた
"""向きをそろえてページを読む（2026-10-09 pages.py から分けた。中身は元のまま）。
# 説明の文の続き：文字の場所探しは1ページに1回だけ。横に長い箱を約24個選び、「そのまま」と「逆さ（180度回した物）」で読み比べて向きを決め、決まった向きで全部の箱を読む
・文字の場所探しは1回だけ。長い箱を約24個「そのまま」と「逆さ」で読み比べて向きを決め、その向きで全部の箱を読む。
  # 説明の文の続き：横長のページは、先に左回りに90度回して縦長にしてから同じことをする。それでも決まらないときだけ、さらに90度回して1回やり直す
  横長のページは先に左回りに90度回して縦長にしてから同じことをする。決まらないときだけ、さらに90度回して1回やり直す
# 説明の文の続き（ここで説明の文が終わる）：向きを決めるのに名簿の全選手の登録番号（Roster.everyone）を使う。読む部品（PageEngine）と一緒に、呼ぶ側の pages.py から受け取る
・向きの判定に、名簿の全選手の登録番号（Roster.everyone）を使う。読む部品（PageEngine）と一緒に、呼ぶ側（pages.py）から受け取る"""

# re（正規表現：文字の並びの型を書いて、合う所を探す道具）を読み込む
import re
# unicodedata（全角・半角などの文字の形をそろえる道具）を読み込む
import unicodedata
# contextlib（with の書き方で使う小道具の集まり。ここでは、抜けるときに必ず動かす後始末を登録できる ExitStack を使う）を読み込む
import contextlib
# cv2（OpenCV：画像を回す・縮める・色を変えるなどの画像処理の部品）を読み込む
import cv2
# numpy（数の表をまとめて計算する部品。画像も数の表として扱う）を np という短い名前で読み込む
import numpy as np
# ページ全体を読む部品（PageEngine）と、その設定（P）と、場所探しに渡す画像の大きさの既定（DET_SIDE）を page_engine.py から読み込む
from ocr.page_engine import PageEngine, P, DET_SIDE
# 選手の目印「登録番号（5桁）＋期」を見つける正規表現 ANCH を、共通の置き場（common/text.py）から読み込む
from common.text import ANCH  # 選手の目印「登録番号＋期」（2026-10-10 見出しの読み直しと同じ中身の写しを1か所にまとめた）
# TYPE_CHECKING（型を調べる道具で調べるときだけ True になり、動かすときは False になる印）を読み込む
from typing import TYPE_CHECKING

# 型を調べるときだけ、下の2行の読み込みをする（動かすときは読まないので、余計な読み込みの時間がかからない）
if TYPE_CHECKING:
    # 「何の型でもよい」を表す Any を読み込む（型の書き込み用）
    from typing import Any
    # 「順に1つずつ取り出せる物」を表す Iterable を読み込む（型の書き込み用）
    from collections.abc import Iterable

# 向きの判定の数（2026-10-10 名前を付けた。値は前のまま）
# 向きを決める見本にする横長の箱の数。長い順に24個
SAMPLE_BOXES = 24
# 目印がこの数（2個）より少なければ、その向きでは決められない（全部の箱を読んで決め直す・目印なしとする）
MIN_ANCHORS = 2
# 目印がこの数（3個）以上読めたら向きは決まり、もう1方向（90度回した物）は試さない
SURE_ANCHORS = 3
# 横長の箱とみなす境目：幅が高さの1.5倍より大きい
WIDE_RATIO = 1.5
# 横長の箱がこの割合（7割）以上なら、横書きの向きは合っている（90度回すのは試さない）
WIDE_SHARE = 0.7
```

【関数 _roster_hit】（27〜31行目）

```python
# 関数 _roster_hit の始まり。文字 t と、名簿の全選手の登録番号の集まり everyone を受け取り、真か偽（bool）を返す
def _roster_hit(t: str, everyone: set[int]) -> bool:
    # 説明の文（docstring）：文字の中の5桁の数字が、名簿にある登録番号かを答える
    """文字の中の5桁の数字が、名簿にある登録番号か"""
    # 向きの判定には、名簿にある登録番号だけを数える（逆さの紙の数字を別の5桁と読み違えて「向きは正しい」としないため）。everyone：名簿の全選手（引退を含む）
    # 正規表現で、前後に数字が続かない「ちょうど5桁の数字」を t の中から探す（(?<!\d) は「前が数字でない」、(?!\d) は「後ろが数字でない」の意味）
    m = re.search(r'(?<!\d)(\d{5})(?!\d)', t)
    # 見つかって、しかもその5桁を数にした物が名簿の集まりに入っていれば True を返す
    return bool(m) and int(m.group(1)) in everyone
```

【定数 ROT】（34〜34行目）

```python
# 向き（度）→ OpenCV の回し方の対応表（辞書）。0度は回さない（None）、180度は逆さ、90度は右回り、270度は左回りに90度
ROT = {0: None, 180: cv2.ROTATE_180, 90: cv2.ROTATE_90_CLOCKWISE, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
```

【関数 _is_anchor】（37〜39行目）

```python
# 関数 _is_anchor の始まり。文字 t が選手の目印かを、真か偽で返す
def _is_anchor(t: str, everyone: set[int]) -> bool:
    # 説明の文（docstring）：選手の目印（「登録番号＋期」、または名簿にある登録番号だけ）の文字かを答える
    """選手の目印（登録番号＋期、または名簿にある登録番号だけ）の文字か"""
    # 「登録番号＋期」の型に合う所があるか、または文字全体が前後の空白を除いて5桁の数字だけ（re.fullmatch は文字全体が型に合うかを見る）で、しかも名簿にある登録番号なら True を返す
    return bool(ANCH.search(t) or (re.fullmatch(r'\s*\d{5}\s*', t) and _roster_hit(t, everyone)))
```

【関数 _score】（42〜44行目）

```python
# 関数 _score の始まり。読んだ文字の一覧 txts と名簿の登録番号を受け取り、整数（点数）を返す
def _score(txts: 'Iterable[str | None]', everyone: set[int]) -> int:
    # 説明の文（docstring）：読んだ文字の一覧のうち、選手の目印の数を数える。これが向きを決める点数になる
    """読んだ文字の一覧のうち、選手の目印の数（向きの判定の点数）"""
    # 一覧の文字を1つずつ取り出し（読めなかった None は空の文字にする）、全角・半角をそろえて（NFKC）目印なら1を足していき、その合計を返す（sum(1 for … if …) は「条件に合う物の数を数える」書き方）
    return sum(1 for t0 in txts if _is_anchor(unicodedata.normalize('NFKC', t0 or ''), everyone))
```

【関数 _wide】（47〜51行目）

```python
# 関数 _wide の始まり。箱（4つの角の座標の一覧）を受け取り、横長かを真か偽で返す
def _wide(box: 'list[list[float]]') -> bool:
    # 説明の文（docstring）：箱が横長（幅が高さの WIDE_RATIO＝1.5倍より大きい）かを答える
    """箱（4つの角の座標）が横長（幅が高さの WIDE_RATIO＝1.5倍より大きい）か"""
    # 4つの角の横の位置（x）だけを並べた一覧を作る（[… for p in box] は「box の中の物を1つずつ取り出して一覧を作る」書き方。内包表記という）
    xs = [p[0] for p in box]
    # 4つの角の縦の位置（y）だけを並べた一覧を作る
    ys = [p[1] for p in box]
    # 横の幅（いちばん右−いちばん左）が、縦の高さ（いちばん下−いちばん上）の1.5倍より大きければ True を返す
    return (max(xs) - min(xs)) > WIDE_RATIO * (max(ys) - min(ys))
```

【関数 _flip】（54〜56行目）

```python
# 関数 _flip の始まり。画像 c（numpy の数の表）を受け取り、画像を返す
def _flip(c: np.ndarray) -> np.ndarray:
    # 説明の文（docstring）：画像を180度回して返す
    """画像を180度回して返す"""
    # OpenCV で画像を180度回した物を返す
    return cv2.rotate(c, cv2.ROTATE_180)
```

【関数 _content_box】（59〜75行目）

```python
# 関数 _content_box の始まり。画像を受け取り、字のある範囲（上・下・左・右の4つの整数）を返す
def _content_box(im: np.ndarray) -> tuple[int, int, int, int]:
    # 説明の文（docstring）：字のある範囲（上下左右の白い余白を除いた所）を返す。画像を8分の1に縮めて黒い点のある行・列を探し、まわりに少し余白を付ける
    """字のある範囲（上下左右の白い余白を除く）。8分の1に縮めて黒い点のある行・列を探し、まわりに少し余白を付ける。
    # 説明の文の続き：FAXの小さな汚れは縮めると薄まって消えるので、汚れで範囲が広がらない
    FAXの小さな汚れは縮めると消えるので範囲を広げない"""
    # 画像の高さ H と幅 W を取り出す（shape は画像の大きさの組。[:2] は前の2つだけを取り出す書き方）
    H, W = im.shape[:2]
    # 画像が白黒（2次元）ならそのまま、カラーなら最初の色の面だけを使う（[:, :, 0] は「全部の行・全部の列の、0番目の色」の意味）
    g = im if im.ndim == 2 else im[:, :, 0]
    # 画像を縦横8分の1に縮める（小さくなりすぎて0にならないよう最低1画素。INTER_AREA は縮めるのに向いた平均のとり方）
    sm = cv2.resize(g, (max(1, W // 8), max(1, H // 8)), interpolation=cv2.INTER_AREA)
    # 縮めた画像で、明るさが128より小さい（黒っぽい）点を True にした表を作る
    dark = sm < 128
    # 黒っぽい点が2つ以上ある行の番号を全部取り出す（sum(1) は行ごとの合計、np.where は条件に合う場所の番号を返す）
    rows = np.where(dark.sum(1) >= 2)[0]
    # 黒っぽい点が2つ以上ある列の番号を全部取り出す（sum(0) は列ごとの合計）
    cols = np.where(dark.sum(0) >= 2)[0]
    # 黒い点のある行か列が1つも無い（ほぼ白紙）なら
    if len(rows) == 0 or len(cols) == 0:
        # ページ全体（上0・下H・左0・右W）を返す
        return 0, H, 0, W
    # まわりに付ける余白の大きさ。縮めた画像で12画素（元の画像で約100画素）
    m = 12  # 縮めた画像で12画素＝元の約100画素の余白
    # 字のある最初の行と最後の行に余白を付けて、元の大きさ（8倍）に戻し、画像の外にはみ出さないように上下の範囲を決める
    y0, y1 = max(0, (rows[0] - m) * 8), min(H, (rows[-1] + 1 + m) * 8)
    # 同じやり方で、左右の範囲を決める
    x0, x1 = max(0, (cols[0] - m) * 8), min(W, (cols[-1] + 1 + m) * 8)
    # 決めた範囲の面積が、ページ全体の9割より大きいなら（切り抜いても速くならないので）
    if (y1 - y0) * (x1 - x0) > 0.9 * H * W:
        # ページ全体を返す
        return 0, H, 0, W
    # 字のある範囲（上・下・左・右）を返す
    return y0, y1, x0, x1
```

【関数 _try】（78〜148行目）

```python
# 関数 _try の始まり。読む部品 pe・画像 im・名簿の登録番号を受け取り、（逆さか, 文字の一覧, 目印の数, 見本の点数）の組か、箱が無ければ None を返す
def _try(pe: PageEngine, im: np.ndarray, everyone: set[int]) -> 'tuple[bool, list[dict[str, Any]] | None, int, int] | None':
    # 説明の文（docstring）：1つの向き（0度か180度か）を決めて読む。返す物は（逆さか, 文字の一覧, 目印の数, 見本の点数）で、箱が無ければ None
    """1つの向き（0度か180度か）を決めて読む。返り値：(逆さか, 文字の一覧, 目印の数, 見本の点数) / 箱が無ければ None"""
    # ページ全体を読む部品を受け取る（初めてならここで立ち上がる）
    e = pe.get()
    # 画像の高さ H と幅 W を取り出す
    H, W = im.shape[:2]
    # 場所探しは、白い余白を除いた部分だけで行う（拡大率はページ全体のときと同じにそろえる＝見つかる箱は同じ。速さのため）
    # 白い余白を除いた、字のある範囲を求める
    y0, y1, x0, x1 = _content_box(im)
    # 画像からその範囲だけを切り抜く（im[上:下, 左:右] は、その範囲の部分を取り出す書き方。スライスという）
    sub = im[y0:y1, x0:x1]
    # 場所探しに渡す画像の大きさを、ページ全体のときと同じ拡大率になるよう、切り抜いた分だけ小さくする（最低32画素）
    pe.det_side = max(32, int(round(DET_SIDE * max(sub.shape[:2]) / max(H, W))))
    # ここから、失敗しても必ず後始末をする形で動かす。contextlib.ExitStack は、登録しておいた後始末を with を抜けるときに必ず動かす入れ物で、undo という名前で持つ（途中で失敗の知らせ（例外）が起きても後始末は動き、失敗はそのまま呼んだ側へ上がる）。行末のとおり 2026-10-19 に try/finally の書き方をやめてこの形にした
    with contextlib.ExitStack() as undo:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。抜けるとき（例外でも）場所探しの幅を元に戻す
        # 後始末として「pe の det_side を既定の DET_SIDE に戻す」を登録する（setattr(物, 名前, 値) は、物の名前の値を書き換える関数。ほかの読みに影響させないため）
        undo.callback(setattr, pe, 'det_side', DET_SIDE)
        # 切り抜いた画像で、文字のある場所（箱）を探す
        det = e.text_det(sub)
    # 箱が1つも見つからなければ
    if det.boxes is None or len(det.boxes) == 0:
        # None を返す（このページは、この向きでは読めない）
        return None
    # 切り抜いた画像の中の座標に、切り抜いた左上の位置を足して、ページ全体の座標に直す（numpy は表の全部の数にまとめて足せる）
    boxes = det.boxes + np.array([x0, y0], dtype=det.boxes.dtype)
    # ページ全体の画像から、箱ごとに文字の部分を切り出す
    crops = e.crop_text_regions(im, boxes)
    # 箱ごとの幅（右端−左端）の一覧を作る
    ws = [max(p[0] for p in b) - min(p[0] for p in b) for b in boxes]
    # 箱ごとの高さ（下端−上端）の一覧を作る
    hs = [max(p[1] for p in b) - min(p[1] for p in b) for b in boxes]
    # 箱の番号を「幅÷高さ」の大きい順（横に長い順）に並べ、先頭の24個を見本にする（lambda は名前の無い小さな関数。ここでは並べる基準を渡している。高さが0でも割れるよう最低1にする）
    idx = sorted(range(len(boxes)), key=lambda i: -ws[i] / max(1, hs[i]))[:SAMPLE_BOXES]  # 見本：横長の箱を長い順に24個
    # 見本の24個の切り出しを、そのままの向きでまとめて読む
    ra = e.recognize_txt([crops[i] for i in idx])
    # 読んだ文字の中の目印の数を、そのままの向きの点数 sa にする（読めた文字が無ければ空の一覧で数える）
    sa = _score(ra.txts or [], everyone)
    # 逆さも必ず読んで比べる（切り貼りの紙は1枚の中に向きの違う部分が混ざり、そのままで目印が3つ読めても逆さのほうが多いことがある。
    # 「3つ読めたら逆さは読まない」にしたら武雄の2ページで向きを取り違えた：2026-10-02実測）
    # 見本の切り出しを1つずつ180度回して読み、目印の数を逆さの点数 sf にする
    sf = _score(e.recognize_txt([_flip(crops[i]) for i in idx]).txts or [], everyone)
    # 先に全部の箱を読んだときの結果を入れておく入れ物（辞書）。はじめは空
    pre = {}  # 先に読んだ箱の結果（向き決めのために全部読んだときは、本読みで読み直さない）
    # そのままと逆さのどちらの点数も2つ未満なら（見本だけでは向きを決められない）
    if max(sa, sf) < MIN_ANCHORS:
        # 見本の24箱に目印が2つ未満でも、すぐに「文字のないページ」とはしない：手書きのコメントや成績の欄が横長の箱を占めると、
        # 目印の箱が見本に入らない（2026-10-03 松山12R・きれいな紙を対象外にした。松戸p01も同じ）。全部の箱をそのまま読んで決め直し、
        # それでも2つ未満なら逆さで全部読む。それでも2つ未満なら、これまでどおり目印なしとする
        # 全部の箱をそのままの向きで読む
        rall = e.recognize_txt(crops)
        # その中の目印の数を数える
        n_up = _score(rall.txts or [], everyone)
        # そのままの向きで目印が2つ以上あれば
        if n_up >= MIN_ANCHORS:
            # そのままの向きの勝ちにする（逆さの点数は0にする）
            sa, sf = n_up, 0
            # 読んだ全部の箱の結果を「箱の番号 → (文字, 確からしさ)」の辞書にして取っておく（enumerate は番号を付けながら取り出す、zip は2つの一覧を組にして取り出す書き方）
            pre = {i: (t, float(s)) for i, (t, s) in enumerate(zip(rall.txts or [], rall.scores or []))}
        # そのままの向きでも2つ未満なら
        else:
            # 全部の箱を180度回して読み、目印の数を数える
            n_dn = _score(e.recognize_txt([_flip(c) for c in crops]).txts or [], everyone)
            # 逆さでも2つ未満なら
            if n_dn < MIN_ANCHORS:
                # 目印なしとして（逆さでない, 文字の一覧なし, 目印0, 点数の大きいほう）を返す
                return (False, None, 0, max(n_up, n_dn))
            # 全部の箱で数え直した点数を、そのままと逆さの点数にする
            sa, sf = n_up, n_dn
    # 逆さの点数のほうが大きければ「逆さ」と決める（同じならそのまま）
    flipped = sf > sa
    # 逆さと決めたなら
    if flipped:
        # 逆さの紙：画像ごと180度回し、箱も回した画像の座標に移してから切り出す（正しい向きの紙とまったく同じ読み方になる。
        # 切り出した後に回すと、背の高い箱（見出しの大きな字）を部品が90度回す向きが逆になり、文字化けした）
        # 画像ごと180度回す
        im = cv2.rotate(im, cv2.ROTATE_180)
        # 箱の座標も回した画像の座標に移す（「幅−1・高さ−1」から引くと180度回した位置になる。角の並びも [2,3,0,1] に入れ替えて左上から始まる順にそろえ、ascontiguousarray でメモリの並びを整える）
        boxes = np.ascontiguousarray((np.array([W - 1, H - 1], dtype=boxes.dtype) - boxes)[:, [2, 3, 0, 1], :])
        # 回した画像から、箱ごとに文字の部分を切り出し直す
        crops = e.crop_text_regions(im, boxes)
    # 箱の座標を、ふつうの小数の一覧（[[x, y], …] の形）に直す（JSON に書けるようにするため）
    PB = [[[float(x), float(y)] for x, y in b] for b in boxes]
    # 箱ごとの読んだ文字を入れる一覧を、箱の数だけ「まだ読んでいない（None）」で作る
    txt: list[str | None] = [None] * len(boxes)
    # 箱ごとの確からしさを入れる一覧を、箱の数だけ0.0で作る
    scr = [0.0] * len(boxes)
    # そのままの向きと決めたなら（見本の結果をそのまま使えるので）
    if not flipped:  # 見本の24箱は読んだ結果をそのまま使う（同じ切り抜きを同じ部品で読むので結果は同じ）
        # 見本の箱の番号・読んだ文字・確からしさを組にして1つずつ取り出す
        for i, t, s in zip(idx, ra.txts or [], ra.scores or []):
            # その箱の文字を入れる
            txt[i] = t
            # その箱の確からしさを小数にして入れる
            scr[i] = float(s)
        # 先に全部読んでいたときの結果を1つずつ取り出す（items は辞書の「鍵と値」の組を取り出す）
        for i, (t, s) in pre.items():
            # その箱の文字を入れる
            txt[i] = t
            # その箱の確からしさを入れる
            scr[i] = s

    # _try の中だけで使う小さな関数 rec_idx の始まり。読む箱の番号の一覧 ix を受け取り、何も返さない
    def rec_idx(ix: list[int]) -> None:
        # 説明の文（docstring）：ix の番号の箱をまとめて読み、txt・scr に読んだ文字と確からしさを入れる
        """ix の番号の箱をまとめて読み、txt・scr に読んだ文字と確からしさを入れる"""
        # 読む箱が1つも無ければ
        if not ix:
            # 何もせずに終わる
            return
        # ix の番号の箱の切り出しをまとめて読む
        r = e.recognize_txt([crops[i] for i in ix])
        # 箱の番号・読んだ文字・確からしさを組にして1つずつ取り出す
        for i, t, s in zip(ix, r.txts or [], r.scores or []):
            # その箱の文字を入れる
            txt[i] = t
            # その箱の確からしさを小数にして入れる
            scr[i] = float(s)

    # まだ読んでいない箱を全部読む（2026-10-10 環境変数 OCR_SELECT=1 のときだけ動いた「2段で読む」道を消した。使っていない道で、
    # 既定の動き（全部読む）はこの1行で前と同じ）
    # まだ読んでいない（None の）箱の番号を全部集めて、まとめて読む
    rec_idx([i for i in range(len(boxes)) if txt[i] is None])
    # 読めた箱のうち、確からしさが設定の下限（0.3）以上の物だけを「箱・文字・確からしさ」の辞書にして一覧にする
    its: list[dict[str, Any]] = [dict(box=PB[i], txt=txt[i], score=scr[i]) for i in range(len(boxes)) if txt[i] is not None and scr[i] >= P["Global.text_score"]]
    # その中で、横長の箱で、しかも全角・半角をそろえた文字が選手の目印である物の数を数える
    n = sum(1 for i in its if _wide(i['box']) and _is_anchor(unicodedata.normalize('NFKC', i['txt']), everyone))
    # （逆さか, 文字の一覧, 目印の数, 見本の点数の大きいほう）を返す
    return (flipped, its, n, max(sa, sf))
```

【関数 read_oriented】（151〜171行目）

```python
# 関数 read_oriented の始まり。読む部品 pe・グレー画像 gray・名簿の登録番号を受け取り、（向き（度）, 向きをそろえた画像, 文字の一覧, 目印の数）を返す
def read_oriented(pe: PageEngine, gray: np.ndarray, everyone: set[int]) -> 'tuple[int, np.ndarray, list[dict[str, Any]], int]':
    # 説明の文（docstring）：グレー画像を受け取り、向きをそろえて読む。返す物は（向き(度), 向きをそろえた画像, 文字の一覧, 目印の数）
    """グレー画像を受け取り、向きをそろえて読む。返り値：(向き(度), 向きをそろえた画像, 文字の一覧, 目印の数)"""
    # 元の画像の高さ H0 と幅 W0 を取り出す
    H0, W0 = gray.shape[:2]
    # 横長の紙なら最初は270度（左回りに90度回して縦長にする）、縦長なら0度（回さない）から試す
    first = 270 if W0 > H0 else 0  # 横長の紙は、まず左回りに90度回して縦長にする
    # いちばん良かった結果を入れておく所。はじめは無し（None）
    best = None
    # 最初の向きと、そこからさらに90度回した向きの2つを、順に試す（% 360 は360で割った余りで、360度を0度に戻す）
    for base in (first, (first + 90) % 360):
        # 0度ならそのまま、それ以外は対応表のとおりに画像を回す（A if 条件 else B は「条件が合えば A、違えば B」の書き方）
        im = gray if ROT[base] is None else cv2.rotate(gray, ROT[base])
        # 回した画像をカラーの形に直して、0度か180度かを決めて読む
        r = _try(pe, cv2.cvtColor(im, cv2.COLOR_GRAY2BGR), everyone)
        # 箱が1つも無かったら
        if r is None:
            # この向きは飛ばして次の向きを試す
            continue
        # 結果の組を、逆さか・文字の一覧・目印の数・見本の点数に分けて受け取る
        flipped, its, n, s = r
        # 逆さなら180度を足した向き、そうでなければ試した向きを、このページの向きにする
        deg = (base + 180) % 360 if flipped else base
        # まだ結果が無いか、今の目印の数が前の結果より多ければ
        if best is None or n > best[3]:
            # （向き, 向きをそろえた画像, 文字の一覧, 目印の数）を一番良い結果として取っておく。逆さなら画像も180度回して直す（文字の座標は直した画像の座標）。文字の一覧が None なら空の一覧にする
            best = (deg, cv2.rotate(im, cv2.ROTATE_180) if flipped else im, its or [], n)  # 逆さなら画像も直す（座標は直した画像の座標）
        # 目印が3つ以上あれば
        if n >= SURE_ANCHORS:
            # 向きは決まったので、もう1つの向きは試さずに繰り返しを抜ける
            break  # 決まった：もう1方向は試さない
        # 文字の一覧があって、そのうち横長の箱が7割以上なら
        if its and sum(1 for i in its if _wide(i['box'])) >= WIDE_SHARE * len(its):
            # 横書きの向きは合っているので、90度回すのは試さずに繰り返しを抜ける
            break  # 横長の箱が7割以上＝横書きの向きは合っている。90度は試さない
    # どちらの向きでも箱が見つからなかったら
    if best is None:
        # 向き0度・元の画像・文字なし・目印0 を返す
        return 0, gray, [], 0
    # 一番良かった結果を返す
    return best
```

====

## (6) karimen/ocr/header_race.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

仮メンの出走表の上には、大きな数字と小さな「R」で「12R」のようにレース番号が書いてあります。ページ全体の読み取りでは、この大きな数字を読み落としたり読み違えたりすることがあるので、このファイルが見出しのレース番号だけをもう一度、別のやり方で読み直します。

やり方
・読み取りの結果から、見出しの「R」の字の箱を探す
・「R」の左側を切り抜き、白黒にして、背の高い字のかたまり（大きな数字）だけを残す
・場所探しをせずに文字読みだけで読む。さらに縮めた画像でもう1回読み、2回とも同じ数字かを記録する
・それで読めなかったときだけ、「R」の字の位置を取り直す、または大きな数字の右下から小さな「R」を画像の中で探して、同じやり方で読む
・大きな数字も字として拾えていないときは、画像の字のかたまりから大きな数字を取り、右下の小さな字が「R」と読めるものだけ同じやり方で読む（2026-10-17）
・何も読めなかったページだけ、見出しの「nR」（R が数字と同じ大きさの書式）の語を、灰色のままと白黒の2通りに読み直し、どちらも同じ番号ならその番号を控える（2026-10-17）

読めた結果は、読み取りの結果のJSONに race_no という項目で、「nR」の2通りの読み直しの番号は race_nr という項目で書き足します。決めるのは後の照合（match・judge）で、ここは手がかりを足すだけです。

※ R番号（レース番号）：その日の何番目のレースか（1R〜12R）。
※ 見出し：出走表のページの上の、レース番号や開催の名前が書いてある所。
※ 白黒にする（2値化）：画像の点を、明るさの境目で白か黒のどちらかにすること。境目は大津の方法（画像から自動で境目を決めるやり方）で決める。
※ 字のかたまり：白黒にした画像で、黒い点がつながっている1つのまとまり。数字1字はふつう1つのかたまりになる。
※ 文字読みだけ：場所探しをせず、渡した画像全体を1行の文字として読むこと。
※ JSON：{ "名前": 値 } の形で値を書く文字のファイルの形式。
※ 確からしさ：読み取り部品が付ける「この読みにどれだけ自信があるか」の数（0〜1）。

### 開発者向け：中にある物

【定数】
・SECOND_H＝64：2回目の読みで、字のかたまりを縮める高さ（画素。2026-10-10 名前を付けた。値は前のまま）。2026-10-17 から ocr/reread/race_box.py に置き、ここは読み込む（照合の段と共有するため）
・RMIN＝0.7（ocr/reread/rec.py から読み込む）：読みの確からしさの下限。confirm_nr が使う
・BIG_H＝2.2：見出しの大きな数字とみなす高さ（選手の行の字の高さの何倍より高いか。2026-10-17 名前を付けた。値は前のまま）
・NR_H＝1.25：見出しの「nR」の語とみなす高さ（選手の行の字の高さの何倍以上か。2026-10-17）
・LEFT_GAP＝1.0：字のかたまりから読んだ 1・2 の左に、この幅（数字の高さの何倍）以内に同じくらいの高さの字があれば使わない（2026-10-17）

【関数（ファイルの直下）】
・_ytop(i)・_ybot(i)：箱の上の端・下の端（4つの角の縦の位置のいちばん小さい値・大きい値）。副作用なし（2026-10-17）
・big_blob(g, minh, info=None)：グレーの切り抜きを白黒にし、高さ minh 以上で幅が高さの3倍未満のかたまりだけを残して切り出し、上下左右20画素の白い余白を付けたカラー（BGR）の画像を返す。かたまりが無ければ None。副作用：info を渡すと、かたまりの外枠（x0・y0・x1・y1。切り抜きの中の座標）・いちばん細い幅（minw）・数（n）を書き込む（形の確認用）
・shape_ok(f, h, xa, xb, rbot)：「Rの左」のかたまりが数字の形かの6つの条件（上端が切り抜きの上端に接していない・下端がRの下端とそろう・高さがRの2〜4.4倍・右端がRのすぐ左・どのかたまりも幅がRの0.35倍以上・かたまりは1〜2個）。副作用なし
・r_glyph(g, i, ah)：読み取りの箱の中で、いちばん右にある字のかたまり（＝「R」）の外枠をページの座標で返す。かたまりの高さの下限は選手の行の字の高さ ah の半分（箱の高さを基準にすると、箱が縦に大きいとき小さな「R」が落ちるため）。副作用なし
・r_right_of(g, d, ah)：大きな数字の箱 d のすぐ右下にある小さな「R」を、画像のかたまりから探して外枠を返す。候補は、切り抜きの上端に接していない・高さが数字の0.15〜0.6倍で選手の字の半分以上・下端が数字の下端とそろう物で、いちばん左の物を選ぶ。副作用なし
・left_char(comps, x, h)：字のかたまりの一覧 comps に、x の左（h の LEFT_GAP 倍以内）に高さが h の0.6〜1.4倍の字があるか。10〜12R の頭の「1」が離れて読み落ちた形を止める守りで、read_blobs と read_band が使う。副作用なし（2026-10-26 read_blobs の式を外へ出した）
・_head_one_left(comps, bx)：読んだ数字の外枠 bx の中のいちばん右の数字の高さのかたまりを読んだ数字の字とし、その左に同じくらいの高さの字があるかを left_char で見る。外枠に離れた「1」が入っていても見分けられる。副作用なし（2026-10-26）

【クラス HeaderReader】
・寿命：起動から終わりまで（文字読みの部品の立ち上げは重いので1回だけ）。入口（見張りの起動の準備 watch/startup.py・一括の入口の見出しの段・試験の道具）が1つだけ作る
・持つ物：eng（文字読みだけの部品。設定は ocr/engine.py の header）
・__init__()：部品を立ち上げる
・rec(img)：画像を文字読みだけで読み、（NFKC でそろえた文字, 確からしさ）を返す。読めなければ ('', 0.0)。副作用なし
・read_left(g, h, xr, ycr)：「R」の左の大きな数字を切り抜いて2通り（そのまま・高さ64に縮めて）で読む。返り値は辞書 {no（番号の文字）・score（1回目の確からしさ）・how（読み方）・shape（形が数字らしいか）・agree（2回の読みがそろったか）・score2（2回目の確からしさ）} か None。辞書には、数字のかたまりの外枠（ページの座標の4つの角）の box も入る（照合の段が、この読みだけが手がかりのページを確かめ待ちにする箱に使う。2026-10-26）。番号が1〜12（RACE_MAX）でなければ None。副作用なし
・is_r(g, b)：ページの (左, 上, 右, 下) の字を切り抜いて読み、「R」と読めたか。副作用なし（2026-10-17）
・read_blobs(g, top, ah)：見出しの範囲の字のかたまりから大きな数字を取り、右下の小さな字が「R」と読めるものだけ read_left で読む。形と2通りの読みがそろった物だけ、車番の列の数字と、左に同じくらいの字がある 1・2 は使わない。番号が1つに決まらなければ空の一覧。副作用なし（2026-10-17）
・read_band(g, its, ah, top, sel)：見出しの下の端（top 以上・sel 未満）の「R」「nR」・大きな数字を、run_dir のその1〜その3と同じ順と読み方で読む（その3の大きな数字は、その1・その2で読めなければ「R」の箱があっても読む。run_dir のその3は「R」の箱も「数字＋R」の箱も無いときだけ）。形と2通りの読みがそろった物だけ、how は BAND_HOW（「Rの左(見出しの下の端で拾った)」）。1・2 は、読んだ数字の字の左に同じくらいの高さの字があれば使わない（_head_one_left）。数字のかたまりの外枠を box に入れる（照合の段が確かめ待ちの箱に使う）。前の段で読めたら次の段は読まない。副作用なし（2026-10-26）
・confirm_nr(g, its, ah, y0)：見出しの「nR」の語（「数字」「R」が別々の語の組も）を、_nr_reads で2通りに読み直し、同じ番号のものを返す。番号が1つに決まらなければ空。副作用なし（2026-10-17）
・_nr_reads(g, w)：見出しの語 w=(番号, 左, 上, 右, 下) を、ocr/reread/race_box.py の nr_two_reads で確かめる。副作用なし（2026-10-17）
・run_dir(job, d, only=None, quiet=False)：フォルダ d の p*.json を名前の順に読み、見出しのR番号の読み直しの結果を race_no に、「nR」の2通りの読み直しの番号を race_nr に入れて書き戻す。副作用：JSON のファイルを書き替える（一時ファイルに書いてから置き替える）。quiet でなければ画面に1行出す。向きをそろえた画像は job.images（メモリ）から取り、無ければディスクから読む。ディスクにも無ければそのページは飛ばす（race_no を書かない）

【run_dir の読み方の順】
・その1：見出しの範囲（いちばん上の目印から字の高さの3.6倍より上）の「R」の箱ごとに、その左を読む。番号が1〜12なら、形や2回の読みがそろわなくても結果に入れる（how は「Rの左」）
・その2：その1で1つも読めなかったときだけ、「R」の箱と「数字＋R」がひとかたまりの箱から、r_glyph で「R」の位置を取り直して読む。形が数字らしく、2回の読みがそろったときだけ入れる
・その3：それでも読めず、「R」の箱も「数字＋R」の箱も無いときだけ、高さが字の高さの2.2倍（BIG_H）より大きい1〜12の数字の箱から、r_right_of で「R」を画像の中で探して読む。条件はその2と同じ
・その4：それでも読めず、大きな数字の箱も無いときだけ、read_blobs で画像の字のかたまりから読む（2026-10-17）
・その5：ここまでの道で何も読めなかったときだけ、見出しの下の端（top から、1人目の目印の真ん中より目印の高さ2つ分上まで）の字を read_band で読む（2026-10-26）。和歌山 10/26 11:00 着の2ページ目（7R）は、見出しと表の間が狭く目印の箱が大きい紙で、見出しの「R」が top の外に落ち、R が空のまま人に回った
・最後に、何も読めなかったページだけ confirm_nr を動かして race_nr に入れる。読めたページは race_nr を空にする（照合の段が使うのはほかの手がかりが無いページだけで、汚い紙で遅くなったため。2026-10-17）

【呼ばれる所】
・watch/startup.py が HeaderReader を作り、watch/process_pdf.py が1ページ読むごとに run_dir(job, フォルダ, only=ページ名, quiet=True) を呼ぶ
・run.py（一括の入口）は「python -m ocr.header_race 作業フォルダ」として別の処理で動かす。直接動かしたときは、一括の入口が環境変数（OCR_BOOK）に入れた台帳フォルダに、見張りと同じ「詳しい記録_日付.log」を足してから読む（common/logsetup.py の add_detail。2026-10-19）。環境変数が無ければ足さない
・試験の道具（tests/oni.py など）も run_dir を呼ぶ

### くせ・気を付ける点

・取り直しの読み（その2・その3）は、数字の形を確かめられて2通りの読みが同じときだけ使う。コードのコメントでは、形を確かめられない読みは過去の紙で12Rを「1」「4」、8Rを「11」と読んだ。2026-10-06 に過去の紙の全ページで確かめ、形と2通りがそろった読みは19ページとも正解と一致した
・その2・その3は「それまでで読めなかったときだけ」動くので、前から読めていたページの結果は変わらない
・その5（read_band）も、その1〜その4のどれでも読めなかったページだけで動くので、前から読めていたページの race_no は変わらない。見出しの下の端の字は、形と2通りの読みがそろったときだけ使い、1・2 は離れた頭の「1」の守り（_head_one_left）も通す（2026-10-26。1人目の行の中の「6R-6」「R」の欄は、この下の端より下にある）。照合の段では、この読みは「Rの左(下の端)」という別の種類の手がかりになり、これだけが手がかりのページは確かめ待ち（1か2・手がかり1つ）になって、並び・発走時刻で決まらなければ AI に回る（match/race_cands.py）
・向きをそろえた画像が無いページは、確かめ読みをせずに飛ばす（2026-10-09。前は PDF 1本ごと「読み取りに失敗」になった）。R番号は見出しの読みと前後のページで決め、決まらなければ人に回る
・shape_ok の引数 ya・yb（切り抜きの上下）は中で使っていなかったので、2026-10-10 に外した（呼ぶ側の read_left も）。結果は変わらない（試験 tests/test_ocr_shared_fixes.py の test_shape_ok_without_unused_args が、外す前の式と同じ答えになることを確かめている）
・run_dir は json.load(open(jf)) の形で読んでいて、ファイルを閉じるのは Python の片付けに任せている
・読めた物が無くても race_no に空の一覧を書く
・big_blob の説明文の続き（かたまりが無ければ None・info に書き込む）は、docs/関数ごとの説明_ocr.md に移してある

### コードと1行ずつの解説

全部で 338 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜36行目）

```python
# 説明の文（docstring：ファイルの頭に書く説明の文字。動く処理ではない）の1行目：見出しのレース番号（大きな数字＋小さなR）を読み直し、読み取りの結果のJSONに 'race_no' の項目を書き足す。前の名前は header_pass.py
"""見出しのレース番号（大きな数字＋小さなR）を読み直す。読み取り（ocr/pages.py）のJSONに 'race_no' を書き足す（前の header_pass.py。2026-10-08 ocr フォルダへ移した）。
# 説明の文の続き：使い方。karimen のフォルダの中で「python -m ocr.header_race 読み取りの結果のフォルダ」と打つ（フォルダはいくつ並べてもよい）
使い方: python -m ocr.header_race JSONdir [...]   （karimen の中で動かす）
# 説明の文の続き：手順は、見出しの「R」の左側を切り抜く → 白黒にして一番背の高い字のかたまりだけを残す → 場所探しをせずに文字読みだけで読む
手順: 見出しの「R」の左側を切り抜き → 白黒にして一番背の高い字のかたまりだけを残す → 文字認識（検出なし）
# 説明の文の続き（ここで説明の文が終わる）：入口（見張りの起動の準備・一括の入口の見出しの段・試験の道具）が HeaderReader を1つだけ作って使う
入口（見張りの起動の準備・一括の入口の見出しの段・試験の道具）が HeaderReader を1つだけ作って使う"""

# 表示と記録を出す loguru の logger を読み込む（print は使わない）
from loguru import logger
# 画面の出し先の用意をする setup_tool を読み込む（settings/logging.json の「道具の画面」のとおりに出す）
from common.logsetup import setup_tool
# sys（起動したときに渡された引数などを扱う道具）を読み込む
import sys
# json（JSON：{ "名前": 値 } の形の文字のファイルを読み書きする道具）を読み込む
import json
# glob（「p*.json」のような型でファイルを探す道具）を読み込む
import glob
# re（正規表現：文字の並びの型を書いて、合う所を探す道具）を読み込む
import re
# os（ファイルの名前や場所を扱う道具）を読み込む
import os
# cv2（OpenCV：画像の白黒化・切り抜き・大きさ変えなどの画像処理の部品）を読み込む
import cv2
# numpy（数の表をまとめて計算する部品。画像も数の表として扱う）を np という短い名前で読み込む
import numpy as np
# OpenVINO の利用状況の送信を止める仕掛けを、読み取り部品より先に読み込む（送信の仕組みが本体をもう1回動かしてメモリが2倍になるのを防ぐ。noqa は「使っていない読み込み」と検査の道具に言われないための印）
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
# 読み取り部品 RapidOCR（画像から文字の場所を探し、文字を読む部品）を読み込む
from rapidocr import RapidOCR
# PDF1本の間だけ覚える物の入れ物 PdfJob を読み込む（向きをそろえた画像は読み取りと共通で使う）
from common.job import PdfJob  # PDF1本の間だけ覚える物（向きをそろえた画像は読み取りと共通）
# 文字の形をそろえる normalize_text と、箱の位置を出す小道具（縦の真ん中・左端・右端・高さ）を共通の置き場から読み込む
from common.text import normalize_text, box_center_y, box_left, box_right, box_height  # 文字と箱の位置の小道具（照合と共通。2026-10-08）
# 選手の目印「登録番号＋期」の正規表現 ANCH と、レース番号の上限 RACE_MAX（12）を共通の置き場から読み込む
from common.text import ANCH, RACE_MAX  # 選手の目印「登録番号＋期」とレース番号の上限（2026-10-10 向きの判定・照合と同じ中身の写しを1か所にまとめた）
# 画像の読み書きの小道具（日本語を含む場所でも読み書きできる形）を読み込む
from common import image_io  # 画像の読み書き（日本語を含む場所でも読み書きできる形。2026-10-08）
# 一時ファイルに書いてから置き替える小道具 write_then_replace を読み込む（書きかけのファイルを置かない）
from common.fileio import write_then_replace
# 読み取り部品の設定を1か所で決めている ocr/engine.py を読み込む
from ocr import engine
# 読みの確からしさの下限 RMIN（0.7）を読み込む（2026-10-17 見出しの nR の確かめで使う。照合と同じ値）
from ocr.reread.rec import RMIN  # 読みの確からしさの下限（照合と同じ値。2026-10-17 見出しの nR の確かめで使う）
# 2回目の読みで字のかたまりを縮める高さ SECOND_H（64画素）と、見出しの「nR」の語を2通りに読み直す関数 nr_two_reads を、ocr/reread/race_box.py から読み込む（2026-10-17 照合の段と共有するため移した。値と読み方は前のまま）
from ocr.reread.race_box import SECOND_H, nr_two_reads  # 2回目の読みの高さと、nR の箱の2通りの読み直し（2026-10-17 照合の段と共有するため race_box.py へ移した。値と読み方は前のまま）
# TYPE_CHECKING（型を調べる道具で調べるときだけ True になり、動かすときは False になる印）を読み込む
from typing import TYPE_CHECKING

# 型を調べるときだけ、下の読み込みをする
if TYPE_CHECKING:
    # 「何の型でもよい」を表す Any を読み込む（型の書き込み用）
    from typing import Any

# 見出しの大きな数字とみなす高さの物差し 2.2（選手の行の字の高さの2.2倍より高い字）に名前を付ける（2026-10-17。値は前のまま）
BIG_H = 2.2  # 見出しの大きな数字とみなす高さ（選手の行の字の高さの何倍より高いか。2026-10-17 名前を付けた。値は前のまま）
# 見出しの「nR」の語とみなす高さの物差し 1.25（選手の行の字の高さの1.25倍以上）に名前を付ける（行末のとおり、前走欄・手書きの nR は0.5〜1.16倍、見出しは1.32倍以上だった）
NR_H = 1.25  # 見出しの「nR」の語とみなす高さ（選手の行の字の高さの何倍以上か。前走欄・手書きの nR は0.5〜1.16倍、見出しは1.32倍以上だった。2026-10-17）
# 字のかたまりから読んだ 1・2 の左を見る幅の物差し 1.0（数字の高さの1倍以内）に名前を付ける
LEFT_GAP = 1.0  # 字のかたまりから読んだ 1・2 の左に、この幅（数字の高さの何倍）以内に同じくらいの高さの字があれば使わない（2026-10-17）
# 「同じくらいの高さ」の幅：数字の高さの0.6倍から1.4倍まで（2026-10-17 から read_blobs で使っていた値に、2026-10-26 名前を付けた。left_char と _head_one_left が使う）
LEFT_H = (0.6, 1.4)  # 上の「同じくらいの高さ」：数字の高さの何倍から何倍まで（2026-10-17 から read_blobs で使っていた値。2026-10-26 名前を付け、read_band と共有）
# 読んだ数字の外枠の中の字のかたまりを探すときの、外枠の左右のゆとり（1点。外枠とかたまりの端が同じ点のときも中に数える。2026-10-26）
BOX_PAD = 1  # 読んだ数字の外枠の中の字のかたまりを探すときの、外枠の左右のゆとり（点の数。外枠とかたまりの端が同じ点のときも中に数える。2026-10-26）
# 見出しの下の端の帯の下の端を、1人目の目印の真ん中から目印の高さの何倍上にするか（2.0 倍。2026-10-26）
BAND_AH = 2.0  # 見出しの下の端の帯：見出しの範囲の下の端から、1人目の目印の中心より目印の高さのこの倍だけ上まで（1人目の行の中の「6R-6」「R」の欄は、これより下にある。2026-10-26）
# read_band で読んだ物に付ける読み方の名前に名前を付ける（照合の段の race_cands.py が、ほかの読みと分けるのに使う。2026-10-26）
BAND_HOW = 'Rの左(見出しの下の端で拾った)'  # read_band が付ける読み方の名前（match/race_cands.py が手がかりの種類を分けるのに使う。2026-10-26）

```

【関数 left_char】（39〜42行目）

```python
# 字のかたまりの一覧 comps の中に、x の左（字の高さ h の LEFT_GAP 倍以内）に同じくらいの高さの字があるかを返す関数（2026-10-26 read_blobs の式を外へ出した）
def left_char(comps: 'list[tuple[int, ...]]', x: float, h: float) -> bool:
    # 関数の説明の文の1行目：何を見るか（x の左・高さ h の LEFT_H の倍の字）
    """字のかたまり comps（(左, 上, 幅, 高さ) の並び）に、x の左 LEFT_GAP×h 以内で、高さが h の LEFT_H（0.6〜1.4倍）の字があるか。
    # 説明の2行目：なぜ見るか（10〜12R の頭の「1」が離れて読み落ちた形を止める）と、どこが使うか。行の終わりの """ で説明の文が閉じる
    10〜12R の頭の「1」が離れて読み落ちた形（2026-10-03 松阪12Rを2Rで確定した誤り）を止めるため、1・2 の読みに使う（read_blobs と read_band で共有。2026-10-26）"""
    # どれか1つでも、x の左に間があき過ぎず（0〜LEFT_GAP×h）、高さが h の LEFT_H（0.6〜1.4倍）のかたまりがあれば真を返す
    return any(0 <= x - (cx + cw) <= LEFT_GAP * h and LEFT_H[0] * h <= ch <= LEFT_H[1] * h for cx, cy, cw, ch in comps)

```

【関数 _ytop】（45〜47行目）

```python
# 箱の上の端（4つの角の縦の位置のいちばん小さい値）を返す関数。i＝読み取りの箱
def _ytop(i: 'dict[str, Any]') -> float:
    # 関数の説明の文
    """箱の上の端"""
    # 4つの角の縦の位置のいちばん小さい値を返す
    return min(p[1] for p in i['box'])

```

【関数 _ybot】（50〜52行目）

```python
# 箱の下の端（4つの角の縦の位置のいちばん大きい値）を返す関数
def _ybot(i: 'dict[str, Any]') -> float:
    # 関数の説明の文
    """箱の下の端"""
    # 4つの角の縦の位置のいちばん大きい値を返す
    return max(p[1] for p in i['box'])

```

【関数 big_blob】（55〜72行目）

```python
# 関数 big_blob の始まり。グレーの切り抜き g・残す字の高さの下限 minh・形を書き込む辞書 info（無くてもよい）を受け取り、カラー画像か None を返す
def big_blob(g: np.ndarray, minh: float, info: 'dict[str, Any] | None' = None) -> np.ndarray | None:
    # 説明の文（docstring）：グレーの切り抜きを白黒にし、高さ minh 以上で横長すぎない字のかたまりだけを残して切り出し、白い余白を付けたカラー（BGR：青・緑・赤の順の色の形）の画像を返す
    """グレーの切り抜きを白黒にし、高さ minh 以上で横長すぎない字のかたまりだけを残して切り出し、白い余白を付けたカラー（BGR）の画像を返す。"""
    # 切り抜きを白黒にする。明るさの境目は大津の方法（THRESH_OTSU：画像から自動で境目を決める）で決め、字を白・地を黒に反転する（[1] は返ってきた組の2つ目＝白黒の画像）
    bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # 白い点がつながったかたまりごとに番号を付け、かたまりの数 n・番号の画像 lab・かたまりごとの位置と大きさ st を受け取る（st の列は 0＝左・1＝上・2＝幅・3＝高さ。_ は使わない値）
    n, lab, st, _ = cv2.connectedComponentsWithStats(bw)
    # かたまりのうち（0番は地なので1番から）、高さが minh 以上で、幅が高さの3倍未満（横長すぎない）物の番号だけを集める
    keep = [k for k in range(1, n) if st[k, 3] >= minh and st[k, 2] < 3 * st[k, 3]]
    # 残すかたまりが1つも無ければ
    if not keep:
        # None を返す（読める数字が無い）
        return None
    # 残したかたまりの左端の一覧を作る
    xs = [st[k, 0] for k in keep]
    # 残したかたまりの上端の一覧を作る
    ys = [st[k, 1] for k in keep]
    # 残したかたまりの右端（左端＋幅）の一覧を作る
    xe = [st[k, 0] + st[k, 2] for k in keep]
    # 残したかたまりの下端（上端＋高さ）の一覧を作る
    ye = [st[k, 1] + st[k, 3] for k in keep]
    # info が渡されたときだけ（形の確かめ用）
    if info is not None:  # 形の確認用：かたまりの外枠（切り抜きの中の座標）と、いちばん細いかたまりの幅、かたまりの数
        # info に、かたまり全体の外枠（左・上・右・下。切り抜きの中の座標）と、いちばん細いかたまりの幅と、かたまりの数を書き込む
        info.update(x0=min(xs), y0=min(ys), x1=max(xe), y1=max(ye), minw=min(st[k, 2] for k in keep), n=len(keep))
    # 白黒の画像と同じ大きさの、全部0（黒）の画像を作る
    m = np.zeros_like(bw)
    # 残したかたまりの点だけを255（白）にする（一覧を作る書き方を、点を書き換えるためだけに使っている。lab == k は「番号が k の点」の印）
    [m.__setitem__(lab == k, 255) for k in keep]
    # かたまり全体の外枠の範囲を切り出し、255から引いて白黒を戻す（字が黒・地が白になる）
    c = 255 - m[min(ys) : max(ye), min(xs) : max(xe)]
    # 切り出した画像のまわりに、上下左右20画素ずつ白い余白を付ける
    c = cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    # 白黒の画像をカラー（BGR）の形に直して返す（読み取り部品はカラーの画像を受け取るため）
    return cv2.cvtColor(c, cv2.COLOR_GRAY2BGR)

```

【関数 shape_ok】（75〜81行目）

```python
# 2026-10-10：使っていない引数 ya・yb（切り抜きの上下）を外した（結果は変わらない）
# 関数 shape_ok の始まり。かたまりの形 f・Rの字の高さ h・切り抜きの左右（xa・xb）・切り抜きの中でのRの下端 rbot を受け取り、真か偽を返す
def shape_ok(f: 'dict[str, Any]', h: float, xa: int, xb: int, rbot: float) -> bool:
    # 説明の文（docstring）：「Rの左」のかたまりが、レース番号の数字の形か（表の縦線などではないか）を答える。h はRの字の高さ
    """「Rの左」のかたまりが、レース番号の数字の形か（表の縦線などではないか）。h はRの字の高さ。
    # 説明の文の続き：条件の1つ目は、上端が切り抜きの上端に接していないこと（縦線は切り抜きの外まで続くので接する）。2つ目は、下端がRの下端とそろうこと
    (1) 上端が切り抜きの上端に接していない（縦線は切り抜きの外まで続くので接する）(2) 下端がRの下端とそろう
    # 説明の文の続き（ここで説明の文が終わる）：3つ目は高さがRの2〜4.4倍、4つ目は右端がRのすぐ左、5つ目はどのかたまりも幅がRの0.35倍以上（細い線ではない）、6つ目はかたまりが1〜2個
    (3) 高さがRの2〜4.4倍 (4) 右端がRのすぐ左 (5) どのかたまりも幅がRの0.35倍以上（細い線ではない）(6) かたまりは1〜2個"""
    # かたまり全体の高さ（下端−上端）を求める
    H = f['y1'] - f['y0']
    # 上の6つの条件が全部そろったときだけ True を返す（上端が2画素より下・下端とRの下端の差がRの0.45倍以内・高さがRの2〜4.4倍・切り抜きの右端からの距離がRの1.8倍以内・いちばん細い幅がRの0.35倍以上・かたまりが1〜2個）
    return f['y0'] > 2 and abs(f['y1'] - rbot) <= 0.45 * h and 2.0 * h <= H <= 4.4 * h and (xb - xa) - f['x1'] <= 1.8 * h and f['minw'] >= 0.35 * h and 1 <= f['n'] <= 2

```

【関数 r_glyph】（84〜100行目）

```python
# 関数 r_glyph の始まり。グレーのページ画像 g・読み取りの箱 i・選手の行の字の高さ ah を受け取り、Rの字の外枠（左・上・右・下）か None を返す
def r_glyph(g: np.ndarray, i: 'dict[str, Any]', ah: float) -> tuple[int, int, int, int] | None:
    # 説明の文（docstring）：読み取りの箱の中で、いちばん右にある字のかたまり（＝見出しの「R」の字）の外枠を、ページの座標の（左, 上, 右, 下）で返す。見つからなければ None
    """OCRの箱の中で、いちばん右にある字のかたまり（＝見出しの「R」の字）の外枠を返す。(左, 上, 右, 下) ページの座標。見つからなければ None
    # 説明の文の続き：2026-10-06 松山6Rでは、「R」の箱が左の大きな「6」の右端まで広がって高さが172（ふつうは107〜111）になり、Rの左を切り抜いても「6」が入らず読めなかった
    （2026-10-06 松山6R：「R」の箱が左の大きな「6」の右端まで広がり高さ172（ふつうは107〜111）になり、Rの左を切り抜いても「6」が入らず読めなかった。
      # 説明の文の続き（ここで説明の文が終わる）：松山5Rでは「5R」がひとかたまりの字として読まれ、「R」だけの箱が無かった。どちらも箱の中の字の形から「R」の字そのものの位置を取り直す
      松山5R：「5R」がひとかたまりの字として読まれ、「R」だけの箱が無かった。どちらも箱の中の字の形から「R」の字そのものの位置を取り直す）"""
    # 箱の左端（画像の外に出ないよう0以上）と右端を整数にして求める
    X0, X1 = int(max(0, box_left(i))), int(box_right(i))
    # 箱の上端（4つの角のうち一番上。0以上）を整数にして求める
    Y0 = int(max(0, min(p[1] for p in i['box'])))
    # 箱の下端（4つの角のうち一番下）を整数にして求める
    Y1 = int(max(p[1] for p in i['box']))
    # 箱の幅か高さが4画素未満なら
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        # None を返す（小さすぎて調べられない）
        return None
    # 箱の範囲を切り抜いて白黒にする（大津の方法で境目を自動で決め、字を白に反転する）
    bw = cv2.threshold(g[Y0:Y1, X0:X1], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # 白い点のかたまりごとに番号を付け、かたまりの数 n と位置・大きさ st を受け取る（使わない値は _ で受ける）
    n, _, st, _ = cv2.connectedComponentsWithStats(bw)
    # 字のかたまりの高さの下限は、選手の行の字の高さ（ah）の半分。箱の高さを基準にすると、箱が縦に大きいとき（「5R」は400）小さな「R」が落ちる
    # かたまりのうち、高さが選手の行の字の半分以上で、幅が3画素以上の物の番号を集める
    ks = [k for k in range(1, n) if st[k, 3] >= 0.5 * ah and st[k, 2] >= 3]
    # 1つも無ければ
    if not ks:
        # None を返す
        return None
    # 右端（左端＋幅）がいちばん右にあるかたまりを選ぶ（max の key に lambda：名前の無い小さな関数で「何で比べるか」を渡す）
    k = max(ks, key=lambda k: st[k, 0] + st[k, 2])
    # 選んだかたまりの外枠を、箱の左上の位置を足してページの座標に直して（左, 上, 右, 下）で返す
    return X0 + st[k, 0], Y0 + st[k, 1], X0 + st[k, 0] + st[k, 2], Y0 + st[k, 1] + st[k, 3]

```

【関数 r_right_of】（103〜121行目）

```python
# 関数 r_right_of の始まり。グレーのページ画像 g・大きな数字の箱 d・選手の行の字の高さ ah を受け取り、Rの字の外枠（左・上・右・下）か None を返す
def r_right_of(g: np.ndarray, d: 'dict[str, Any]', ah: float) -> tuple[int, int, int, int] | None:
    # 説明の文（docstring）：見出しの大きな数字（読み取りの箱 d）のすぐ右下にある小さな「R」の字を、画像の字のかたまりから探す。返すのは（左, 上, 右, 下）か None
    """見出しの大きな数字（OCRの箱 d）のすぐ右下にある小さな「R」の字を、画像の字のかたまりから探す。(左, 上, 右, 下) か None
    # 説明の文の続き（ここで説明の文が終わる）：2026-10-06 大宮3Rで、見出しの「R」が字として1つも拾われず、「R」を手がかりにする確かめ読みが動けなかったために足した
    （2026-10-06 大宮3R：見出しの「R」が字として1つも拾われず、「R」を手がかりにする確かめ読みが動けなかった）"""
    # 大きな数字の箱の高さを求める
    hd = box_height(d)
    # 大きな数字の箱の左端と右端を求める
    X0, X1 = box_left(d), box_right(d)
    # 大きな数字の箱の下端（4つの角のうち一番下）を求める
    yb_d = max(p[1] for p in d['box'])
    # 探す範囲の左右を決める：左は数字の箱の左から4割の所、右は数字の右端から数字の高さの0.9倍先まで（画像の外に出ないようにする）
    xa, xb = int(max(0, X0 + 0.4 * (X1 - X0))), int(min(g.shape[1], X1 + 0.9 * hd))
    # 探す範囲の上下を決める：上は数字の下端から数字の高さの0.7倍上、下は数字の下端から0.15倍下まで（画像の外に出ないようにする）
    ya, yb = int(max(0, yb_d - 0.7 * hd)), int(min(g.shape[0], yb_d + 0.15 * hd))
    # 探す範囲の幅か高さが4画素未満なら
    if xb - xa < 4 or yb - ya < 4:
        # None を返す
        return None
    # 探す範囲を切り抜いて白黒にする（大津の方法で境目を自動で決め、字を白に反転する）
    bw = cv2.threshold(g[ya:yb, xa:xb], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # 白い点のかたまりごとに番号を付け、かたまりの数 n と位置・大きさ st を受け取る
    n, _, st, _ = cv2.connectedComponentsWithStats(bw)
    # 「R」の候補：切り抜きの上端に接していない（接しているのは大きな数字の下半分）・高さが数字の0.15〜0.6倍で選手の字の半分以上・
    # 下端が数字の下端とそろう
    # 「R」の候補だけを集める：切り抜きの上端に接していない・高さが「選手の字の半分と数字の0.15倍の大きいほう」以上で数字の0.6倍以下・幅3画素以上・下端が数字の下端と数字の高さの0.15倍以内でそろう
    ks = [k for k in range(1, n) if st[k, 1] > 0 and max(0.5 * ah, 0.15 * hd) <= st[k, 3] <= 0.6 * hd and st[k, 2] >= 3 and abs(ya + st[k, 1] + st[k, 3] - yb_d) <= 0.15 * hd]
    # 候補が1つも無ければ
    if not ks:
        # None を返す
        return None
    # 候補のうち、いちばん左にあるかたまりを選ぶ（数字のすぐ右にある字）
    k = min(ks, key=lambda k: st[k, 0])
    # 選んだかたまりの外枠を、探した範囲の左上の位置を足してページの座標に直して（左, 上, 右, 下）で返す
    return xa + st[k, 0], ya + st[k, 1], xa + st[k, 0] + st[k, 2], ya + st[k, 1] + st[k, 3]

```

【関数 _head_one_left】（124〜132行目）

```python
# 読んだ数字の外枠 bx の中の、読んだ数字の字の左に、同じくらいの高さの字（離れた頭の「1」）があるかを返す関数（2026-10-26）
def _head_one_left(comps: 'list[tuple[int, ...]]', bx: 'list[list[int]]') -> bool:
    # 関数の説明の文の1行目：外枠の中のいちばん右の数字の高さのかたまりを読んだ数字の字とし、その左を left_char で見る
    """読んだ数字の外枠 bx（4つの角）の中で、いちばん右の数字の高さの字のかたまりを読んだ数字の字とし、その左に同じくらいの高さの字があるか（left_char）。
    # 説明の2行目：外枠が切り抜きのかたまり全部を囲むので、外枠に入った離れた「1」も見分けられる。行の終わりの """ で説明の文が閉じる
    外枠は「Rの左」の切り抜きのかたまり全部を囲むので、離れた頭の「1」が外枠に入っていても見分けられる（2026-10-26）"""
    # 外枠の4つの角から、左・上・右・下の座標を取り出す
    x0, y0, x1, y1 = bx[0][0], bx[0][1], bx[2][0], bx[2][1]
    # 外枠の中に収まり（左右は BOX_PAD 点のはみ出しまで許す）、高さが外枠の高さの LEFT_H（0.6〜1.4倍）のかたまりを、読んだ数字の字の候補として集める
    own = [c for c in comps if x0 - BOX_PAD <= c[0] and c[0] + c[2] <= x1 + BOX_PAD and LEFT_H[0] * (y1 - y0) <= c[3] <= LEFT_H[1] * (y1 - y0)]
    # 候補が1つも無ければ
    if not own:
        # 左の字は無い扱いで偽を返す
        return False
    # 候補のうち、右の端がいちばん右の物を読んだ数字の字とし、その左の端と高さを取り出す
    cx, _, _, ch = max(own, key=lambda c: c[0] + c[2])
    # その字の左に同じくらいの高さの字があるかを left_char で見て返す
    return left_char(comps, cx, ch)

```

【クラス HeaderReader（説明文）】（135〜137行目）

```python
# クラス HeaderReader の始まり（クラス：値と、その値を使う関数をひとまとめにした型）
class HeaderReader:
    # 説明の文（docstring）：見出しのR番号を読み直す部品。寿命は起動から終わりまで（文字読みの部品の立ち上げは重いので1回だけ）
    """見出しのR番号を読み直す部品。寿命：起動から終わりまで（文字読みの部品の立ち上げは重いので1回だけ）
    # 説明の文の続き（ここで説明の文が終わる）：eng は文字読みだけの部品。設定は ocr/engine.py の1か所で決める（2026-10-08）
    ・eng：文字読みだけの部品（設定は ocr/engine.py の1か所で決める。2026-10-08）"""

```

【クラス HeaderReader の関数 __init__】（139〜141行目）

```python
    # 作るときに1回だけ動く関数 __init__ の始まり
    def __init__(self) -> None:
        # 説明の文（docstring）：文字読みだけの部品を立ち上げる（設定は ocr/engine.py の header）
        """文字読みだけの部品を立ち上げる（設定は ocr/engine.py の header）"""
        # ocr/engine.py の header の設定で読み取り部品を立ち上げ、self.eng に持っておく（self はこの部品自身を指す）
        self.eng = RapidOCR(params=engine.header())

```

【クラス HeaderReader の関数 rec】（143〜146行目）

```python
    # 関数 rec の始まり。画像 img を受け取り、（読んだ文字, 確からしさ）の組を返す
    def rec(self, img: np.ndarray) -> tuple[str, float]:
        # 説明の文（docstring）：画像を文字読みだけで読み、（読んだ文字（NFKC でそろえた形）, 確からしさ）を返す。読めなければ ('', 0.0)
        """画像を文字読みだけで読み、(読んだ文字（NFKC でそろえた形）, 確からしさ) を返す。読めなければ ('', 0.0)"""
        # 場所探し（use_det）と向きの判定（use_cls）をせず、文字読み（use_rec）だけで画像を読む
        r = self.eng(img, use_det=False, use_cls=False, use_rec=True)
        # 読めた文字があれば1つ目を形をそろえて、無ければ空の文字に。確からしさも1つ目を小数にして、無ければ0.0にして返す（行末の pyright: ignore は型の検査の道具に「ここは調べなくてよい」と伝える印）
        return (normalize_text(r.txts[0]) if r.txts else ''), (float(r.scores[0]) if r.scores else 0.0)  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない

```

【クラス HeaderReader の関数 read_left】（148〜172行目）

```python
    # 「R」の左の大きな数字を切り抜き、2通り（そのまま・縮めて）で読む関数。読めれば番号・数字のかたまりの外枠（box）などの辞書、読めなければ None（外枠は 2026-10-26 に足し、その日のうちにどの道の読みにも付けるようにした）
    def read_left(self, g: np.ndarray, h: float, xr: float, ycr: float) -> 'dict[str, Any] | None':
        # 関数の説明の文の1行目：何を読み、何を返すか
        """「R」の字（高さ h・左端 xr・上下の真ん中 ycr）の左にある大きな数字を切り抜いて2通りに読む。読めた番号の dict か None。
        # 説明の2行目：数字のかたまりの外枠（ページの座標の4つの角）を box に入れることと、照合の段がこの箱を、この読みだけが手がかりのページを確かめ待ちにするのに使うこと
        数字のかたまりの外枠（ページの座標の4つの角）を box に入れる。照合の段が、この読みだけが手がかりのページを確かめ待ちにする箱に使う
        # 説明の3行目：2026-10-26 に見出しの下の端の読み（read_band）だけで入れ、その日のうちに全部の道に広げたこと（番号などの中身は前のまま）。行の終わりの """ で説明の文が閉じる
        （2026-10-26 下の端の読みだけで入れ、その日のうちに全部の道に広げた。番号・確からしさ・読み方・形・2通りの一致の中身は前のまま）"""
        # 切り抜く範囲の上下を決める：上はRの真ん中からRの高さの4.5倍上（0より上には出さない）、下はRの真ん中から0.8倍下
        ya, yb = int(max(0, ycr - 4.5 * h)), int(ycr + 0.8 * h)
        # 切り抜く範囲の左右を決める：左はRの左端からRの高さの5倍左（0より左には出さない）、右はRの左端から0.2倍右
        xa, xb = int(max(0, xr - 5 * h)), int(xr + 0.2 * h)
        # かたまりの形を書き込んでもらう空の辞書を用意する
        f = {}
        # 切り抜いた範囲から、高さがRの1.8倍以上の字のかたまりだけを残した画像を作る（形は f に書き込まれる）
        c = big_blob(g[ya:yb, xa:xb], 1.8 * h, f)
        # 残せるかたまりが無ければ
        if c is None:
            # None を返す
            return None
        # 作った画像を文字読みだけで読み、文字 t と確からしさ s を受け取る
        t, s = self.rec(c)
        # 読んだ文字が「数字でない字が0個以上＋1〜2桁の数字＋数字でない字が0個以上」の形かを正規表現で調べる（\D は数字でない字、\d は数字。( ) で囲んだ所が取り出せる）
        m = re.fullmatch(r'\D*(\d{1,2})\D*', t)
        # かたまりの形がレース番号の数字の形かを調べる（切り抜きの左右を渡す。最後の引数は、切り抜きの中でのRの下端の位置）
        ok = shape_ok(f, h, xa, xb, (ycr + h / 2) - ya)
        # もう1回：かたまりを小さく（高さ64）してから読む。2回とも同じ数字かを記録する（1回の読みだけに頼らない）
        # もう1回読むために、画像を高さ64画素に縮める（縦横とも同じ倍率。INTER_AREA は縮めるのに向いた平均のとり方）
        c2 = cv2.resize(c, None, fx=SECOND_H / c.shape[0], fy=SECOND_H / c.shape[0], interpolation=cv2.INTER_AREA)
        # 縮めた画像のまわりに、上下左右8画素ずつ白い余白を付ける
        c2 = cv2.copyMakeBorder(c2, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        # 縮めた画像を文字読みだけで読み、文字 t2 と確からしさ s2 を受け取る
        t2, s2 = self.rec(c2)
        # 2回目に読んだ文字も、1〜2桁の数字の形かを正規表現で調べる
        m2 = re.fullmatch(r'\D*(\d{1,2})\D*', t2)
        # 2回とも数字が読めて、しかも同じ数字なら True（2通りの読みがそろった）
        agree = bool(m and m2 and m.group(1) == m2.group(1))
        # 1回目に数字が読めて、それが1以上12（RACE_MAX）以下なら
        if m and 1 <= int(m.group(1)) <= RACE_MAX:
            # 番号・1回目の確からしさ（小数2桁）・読み方の名前「Rの左」・数字の形の確かめの結果・2回の読みが同じか・2回目の確からしさを、辞書にまとめる
            x = dict(no=m.group(1), score=round(s, 2), how='Rの左', shape=bool(ok), agree=agree, score2=round(s2, 2))
            # 数字のかたまりの外枠（切り抜きの中の位置）に切り抜きの左上の位置を足し、ページの座標の左・上・右・下にする（JSON に書くので Python の整数にする）
            x0, y0, x1, y1 = (int(v) for v in (xa + f['x0'], ya + f['y0'], xa + f['x1'], ya + f['y1']))  # ページの JSON に書くので Python の整数にする
            # 外枠を4つの角（左上・右上・右下・左下）の並びにして box に入れる
            x['box'] = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
            # まとめた辞書を返す
            return x
        # それ以外は None を返す
        return None

```

【クラス HeaderReader の関数 is_r】（174〜181行目）

```python
    # ページの中の (左, 上, 右, 下) の字を切り抜いて読み、「R」と読めたかを返す関数（2026-10-17）
    def is_r(self, g: np.ndarray, b: tuple[int, int, int, int]) -> bool:
        # 関数の説明の文：「A級」の「級」を R とみなして「A」を数字と読む穴を止めるため、R の字そのものを読んで確かめる
        """ページの (左, 上, 右, 下) の字だけを切り抜いて読み、「R」と読めたか（2026-10-17。「A級」の「級」を R とみなして「A」を数字と読む穴を止める）"""
        # 字の高さ（下の端−上の端）
        h = b[3] - b[1]
        # 字の上下左右に、高さの4分の1ずつ広げて切り抜く（ページの外にははみ出さない）
        c = g[max(0, b[1] - h // 4) : b[3] + h // 4, max(0, b[0] - h // 4) : b[2] + h // 4]
        # 切り抜きが空なら
        if c.size == 0:
            # R ではないとする
            return False
        # 切り抜きの上下左右に20画素の白い余白を付ける（字が端に触れていると読み落とすため）
        c = cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        # カラーに直して文字読みだけで読み、空白を除いて大文字にした文字が「R」なら True
        return self.rec(cv2.cvtColor(c, cv2.COLOR_GRAY2BGR))[0].strip().upper() == 'R'

```

【クラス HeaderReader の関数 read_blobs】（183〜205行目）

```python
    # 見出しの範囲の字のかたまりから大きな数字を取り、右下の小さな字が「R」と読めるものだけ「Rの左」で読む関数（2026-10-17）。返すのは読みの辞書の一覧
    def read_blobs(self, g: np.ndarray, top: float, ah: float) -> 'list[dict[str, Any]]':
        # 関数の説明の文の1行目：字のかたまりから大きな数字を取り、右下が「R」と読めるものだけ読む
        """見出しの範囲の字のかたまりから大きな数字を取り、右下の小さな字が「R」と読めるものだけ「Rの左」で読む（2026-10-17）。
        # 説明の2行目：形の確認と2通りの読みの一致がそろった物だけ。車番の列の数字は使わない。番号が1つに決まらなければ使わない
        形の確認と2通りの読みの一致がそろった物だけ。車番の列（同じ大きさの数字が縦に3つ以上）の数字は使わない。番号が1つに決まらなければ使わない"""
        # 見出しの範囲（ページの上から top まで）を、大津の方法で白黒にして、字を白・地を黒に反転する
        bw = cv2.threshold(g[0 : int(top), :], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        # 白黒の画像の、つながった白い点のかたまりを全部数え、かたまりごとの外枠（左・上・幅・高さ・点の数）を受け取る
        _, _, st, _ = cv2.connectedComponentsWithStats(bw)
        # いちばん目（地全体）を除いたかたまりの外枠を、(左, 上, 幅, 高さ) の整数の組の一覧にする
        comps = [tuple(int(v) for v in s[:4]) for s in st[1:]]
        # 読めた結果と外枠の組をためる一覧を空で作る
        got = []
        # かたまりを1つずつ見る
        for x, y, w, h in comps:
            # 高さが字の高さの2.2倍以下、横幅が高さ以上（横長）、上の端が画像の上の端に触れている、のどれかなら
            if h <= BIG_H * ah or w >= h or y <= 2:  # 大きな数字の形だけ（横長の字・帯の上の端に触れる字は使わない）
                # 飛ばす
                continue
            # そのかたまりを数字の箱の形にして、すぐ右下にある小さな「R」の外枠を画像の中で探す
            b = r_right_of(g, dict(box=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]]), ah)
            # 「R」が見つからないか、切り抜いて読むと「R」でなければ
            if b is None or not self.is_r(g, b):
                # 飛ばす
                continue
            # 「R」の左の大きな数字を、2通りで読む（read_left）
            r = self.read_left(g, b[3] - b[1], b[0], (b[1] + b[3]) / 2)
            # 1・2 は、左に同じくらいの高さの字があれば使わない（10〜12R の頭の「1」が離れて読み落ちた形。2026-10-03 松阪12Rを2Rで確定した誤りと同じ道を開けない）
            # 読めた番号が1か2で、そのすぐ左に同じくらいの高さのかたまりがあれば（left_char。10〜12R の頭の「1」が離れて読み落ちた形）
            if r and r['no'] in ('1', '2') and left_char(comps, x, h):
                # 使わずに次へ
                continue
            # 読めて、数字の形を確かめられて、2通りの読みが同じなら
            if r and r['shape'] and r['agree']:
                # 読み方の名前を「Rの左(字のかたまりから)」にする（照合の段がこの名前で見分ける）
                r['how'] = 'Rの左(字のかたまりから)'
                # 読みと外枠の組を一覧に足す
                got.append((r, (x, y, w, h)))
        # 読めた物の外枠だけを並べる
        boxes = [c for _, c in got]
        # 横の真ん中が近く、高さが同じくらいの外枠がほかに2つ以上ある物（車番の列のように縦に並んだ数字）を除く
        got = [(r, c) for r, c in got if sum(1 for o in boxes if o is not c and abs(o[0] + o[2] / 2 - (c[0] + c[2] / 2)) < max(c[2], 0.6 * c[3]) and 0.7 < o[3] / c[3] < 1.4) < 2]
        # 残った物の番号が1種類だけなら、その読みの一覧を返す。0か2種類以上なら空の一覧を返す
        return [r for r, _ in got] if len({r['no'] for r, _ in got}) == 1 else []

```

【クラス HeaderReader の関数 read_band】（207〜227行目）

```python
    # 見出しの下の端（top 以上・sel 未満）の「R」「nR」・大きな数字を、run_dir の道と同じ読み方で読む関数（2026-10-26）。返すのは読みの辞書の一覧
    def read_band(self, g: np.ndarray, its: 'list[dict[str, Any]]', ah: float, top: float, sel: float) -> 'list[dict[str, Any]]':
        # 関数の説明の文の1行目：見出しの下の端の字を、run_dir の道と同じ読み方で読む
        """見出しの下の端（top 以上・sel 未満）の「R」「nR」・大きな数字を、run_dir の道と同じ読み方で読む（2026-10-26）。
        # 説明の2行目：形の確認と2通りの読みの一致がそろった物だけ使い、読む順も run_dir と同じで、前の段で読めたら次の段は読まない
        数字の形の確認と2通りの読みの一致がそろった物だけ。読む順も run_dir と同じ（Rの左 → Rの箱を取り直し・数字とRがひとかたまり → Rを画像から探した）で、前の段で読めたら次の段は読まない。
        # 説明の3行目：1・2 は left_char の守りで、左に同じくらいの字があれば使わない。数字のかたまりの外枠を box に入れる（照合の段が確かめ待ちの箱に使う）。行の終わりの """ で説明の文が閉じる
        1・2 は、左に同じくらいの高さの字があれば使わない（read_blobs と同じ守り left_char）。数字のかたまりの外枠を box に入れる（照合の段が確かめ待ちの箱に使う）"""
        # 真ん中の高さが top 以上・sel 未満で、高さが目印の字の0.6倍以上の箱だけを集める（見出しの下の端の字）
        band = [i for i in its if top <= box_center_y(i) < sel and box_height(i) >= 0.6 * ah]
        # その中で、字が「R」だけの箱を集める
        rs = [i for i in band if normalize_text(i['txt']).strip().upper() == 'R']
        # 「数字＋R」がひとかたまり（例「7R」「7 R」）の箱を集める
        nr = [i for i in band if re.fullmatch(r'\d{1,2}\s?R', normalize_text(i['txt']).strip().upper())]
        # 1〜12の数字だけで、高さが目印の字の2.2倍（BIG_H）より大きい箱を集める
        bigd = [i for i in band if re.fullmatch(r'\d{1,2}', normalize_text(i['txt']).strip()) and 1 <= int(normalize_text(i['txt']).strip()) <= RACE_MAX and box_height(i) > BIG_H * ah]
        # 1段目：「R」の箱ごとに、その高さ・左の端・真ん中の高さを並べる（run_dir のその1と同じ「Rの左」の読み）
        steps = [[(box_height(r_), box_left(r_), box_center_y(r_)) for r_ in rs]]
        # 2段目：「R」の箱と「数字＋R」の箱から r_glyph で「R」の位置を取り直し、取れて高さが目印の字の0.4倍以上の物だけ並べる（run_dir のその2と同じ）
        steps.append([(b[3] - b[1], b[0], (b[1] + b[3]) / 2) for b in (r_glyph(g, r_, ah) for r_ in rs + nr) if b is not None and b[3] - b[1] >= 0.4 * ah])
        # 3段目：大きな数字の箱の右下の「R」を r_right_of で画像の中で探し、見つかった物を並べる（run_dir のその3と同じ）
        steps.append([(b[3] - b[1], b[0], (b[1] + b[3]) / 2) for b in (r_right_of(g, d_, ah) for d_ in bigd) if b is not None])
        # 見出しから1人目の目印の真ん中まで（sel＋目印の高さ×BAND_AH）を大津の方法で白黒にして、字を白・地を黒に反転する（頭の「1」の守りに使う）
        bw = cv2.threshold(g[0 : int(sel + BAND_AH * ah), :], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]  # 見出しから1人目の目印の中心まで
        # 白黒の画像のつながった白い点のかたまりを全部数え、地全体を除いたかたまりの外枠を (左, 上, 幅, 高さ) の整数の組の一覧にする
        comps = [tuple(int(v) for v in s_[:4]) for s_ in cv2.connectedComponentsWithStats(bw)[2][1:]]
        # 段を上から1つずつ見る
        for step in steps:
            # その段の位置ごとに「R」の左を2通りに読み（read_left。数字のかたまりの外枠 box も付く）、数字の形を確かめられて2通りの読みが同じ物だけ残す
            got = [x for x in (self.read_left(g, h, xr, ycr) for h, xr, ycr in step) if x and x['shape'] and x['agree']]
            # 読めた番号が1か2で、読んだ数字の字の左に同じくらいの高さの字があるもの（_head_one_left。離れた頭の「1」）は外す
            got = [x for x in got if not (x['no'] in ('1', '2') and _head_one_left(comps, x['box']))]
            # 残った読みを1つずつ見る
            for x in got:
                # 読み方の名前を BAND_HOW（「Rの左(見出しの下の端で拾った)」）にする（照合の段がこの名前で、ほかの読みと分ける）
                x['how'] = BAND_HOW
            # この段で1つでも読めたら
            if got:
                # その読みの一覧を返す（次の段は読まない）
                return got
        # どの段でも読めなければ空の一覧を返す
        return []

```

【クラス HeaderReader の関数 confirm_nr】（229〜249行目）

```python
    # 見出しの「nR」（R が数字と同じ大きさの書式）を、語の箱の切り抜きで2通りに読み直し、同じ番号のものを返す関数（2026-10-17）。its＝ページの読み、ah＝選手の行の字の高さ、y0＝最初の目印の上下の真ん中
    def confirm_nr(self, g: np.ndarray, its: 'list[dict[str, Any]]', ah: float, y0: float) -> list[str]:
        # 関数の説明の文の1行目
        """見出しの「nR」（R が数字と同じ大きさの書式）を、語の箱の切り抜きで2通りに読み直し、同じ番号のものを返す（2026-10-17）。
        # 説明の2行目：見出しの語とみなす条件（高さ・位置）
        見出しの語＝高さが選手の字の NR_H 倍以上・下端が最初の目印より選手の字1つ分以上上。前走欄・手書きの nR（選手の字の0.5〜1.16倍）は入らない。
        # 説明の3行目：使わないとき（罫線・枠がはみ出す、左に字がある）と、番号が1つに決まらなければ空
        罫線・枠が上下にはみ出す、語の左に字がある（頭の1の読み落としの恐れ）ときは使わない。番号が1つに決まらなければ空"""
        # 高さが字の高さの1.25倍以上で、下の端が最初の目印より字1つ分以上上にあり、確からしさが下限以上の箱を集める
        big = [i for i in its if box_height(i) >= NR_H * ah and _ybot(i) <= y0 - ah and i.get('score', 0) >= RMIN]
        # 見出しの「nR」の語の候補（番号, 左, 上, 右, 下）をためる一覧を空で作る
        words = []
        # 集めた箱を1つずつ見る
        for i in big:
            # 文字をそろえ、空白を消して大文字にした頭が「1〜2桁の数字＋R」で、R の後ろが「-」でも数字でもないか見る
            m = re.match(r'(\d{1,2})R(?![-\d])', normalize_text(i['txt']).replace(' ', '').upper())
            # 形が合い、番号が1〜12なら
            if m and 1 <= int(m.group(1)) <= RACE_MAX:
                # 頭の0を除いた番号と、箱の左・上・右・下を候補に足す
                words.append((m.group(1).lstrip('0'), box_left(i), _ytop(i), box_right(i), _ybot(i)))
        # 「数字」と「R」が別々の語に分かれた組も探す。数字の箱を1つずつ見る
        for d_ in big:  # 「数字」と「R」が別々の語に分かれた組
            # 箱の文字をそろえて前後の空白を除く
            t = normalize_text(d_['txt']).strip()
            # 文字が1〜2桁の数字で、1〜12でなければ
            if not (re.fullmatch(r'\d{1,2}', t) and 1 <= int(t) <= RACE_MAX):
                # 飛ばす
                continue
            # 数字の箱の高さ
            hd = box_height(d_)
            # 集めた箱から「R」を探す
            for r_ in big:
                # 下の端がそろい（数字の高さの0.25倍以内）、R の左の端が数字の右の端のすぐ右（−0.3〜1.0倍）にあるか
                near = abs(_ybot(r_) - _ybot(d_)) <= 0.25 * hd and -0.3 * hd <= box_left(r_) - box_right(d_) <= 1.0 * hd  # 下の端がそろい、R が数字のすぐ右
                # 文字が「R」で、高さが数字の0.7〜1.4倍で、すぐ右にあれば
                if normalize_text(r_['txt']).strip().upper() == 'R' and 0.7 <= box_height(r_) / hd <= 1.4 and near:
                    # 数字と R を合わせた範囲（左は数字、右は R、上と下は2つの外側）を候補に足す
                    words.append((t.lstrip('0'), box_left(d_), min(_ytop(d_), _ytop(r_)), box_right(r_), max(_ybot(d_), _ybot(r_))))
        # 候補ごとに2通りに読み直し（_nr_reads）、どちらも同じ番号だった物の番号を集める
        got = {w[0] for w in words if self._nr_reads(g, w)}
        # 番号が1種類だけなら、その番号の一覧を返す。0か2種類以上なら空の一覧を返す
        return list(got) if len(got) == 1 else []

```

【クラス HeaderReader の関数 _nr_reads】（251〜254行目）

```python
    # 見出しの語 w の形を確かめ、灰色のままと白黒の2通りで読み直して、どちらも同じ番号の「nR」と読めたかを返す関数
    def _nr_reads(self, g: np.ndarray, w: tuple[str, float, float, float, float]) -> bool:
        # 関数の説明の文の1行目
        """見出しの語 w=(番号, 左, 上, 右, 下) の形を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の「nR」と読めたか。
        # 説明の2行目：中身は ocr/reread/race_box.py の nr_two_reads（照合の段と共有するため移した）
        中身は ocr/reread/race_box.py の nr_two_reads（左の字は全部止める。2026-10-17 照合の段と共有するため移した）"""
        # 文字読みだけで読む関数（読んだ文字だけを返す形）を渡して、nr_two_reads で確かめる
        return nr_two_reads(lambda c_: self.rec(c_)[0], g, w)

```

【クラス HeaderReader の関数 run_dir】（256〜327行目）

```python
    # 関数 run_dir の始まり。PDF1本の入れ物 job・読み取りの結果のフォルダ d・そのページだけにする名前 only（無くてもよい）・画面に出さない印 quiet を受け取り、何も返さない
    def run_dir(self, job: PdfJob, d: str, only: str | None = None, quiet: bool = False) -> None:
        # 説明の文（docstring）：1つのPDFの読み取りの結果のフォルダに、見出しのR番号の読み直しの結果（race_no）を書き足す。only を付けるとそのページだけ
        """1つのPDFのJSONdirに、見出しのR番号の読み直し結果（race_no）を書き足す。only を付けるとそのページだけ。
        # 説明の文の続き（ここで説明の文が終わる）：quiet=True のときは見張りの画面に何も出さない（見張りは自分で分かる言葉の記録を出す）
        quiet=True のときは見張りの画面に何も出さない（見張りは自分で分かる言葉の記録を出す）"""
        # フォルダの中の「p で始まる .json」のファイルを名前の順に1つずつ取り出す
        for jf in sorted(glob.glob(d + '/p*.json')):
            # only が渡されていて、ファイル名（拡張子を除いた物）がそれと違えば
            if only and os.path.splitext(os.path.basename(jf))[0] != only:
                # このファイルは飛ばして次へ進む
                continue
            # JSON のファイルを開いて中身を読み込む
            J = json.load(open(jf))
            # 読んだ文字の一覧（items）を取り出す
            its = J['items']
            # 文字の形をそろえたうえで選手の目印（登録番号＋期）がある箱だけを集め、縦の真ん中の位置の順（上から順）に並べる
            A = sorted([i for i in its if ANCH.search(normalize_text(i['txt']))], key=box_center_y)
            # 目印が1つも無ければ（選手の行が無いページ）
            if not A:
                # このページは飛ばして次へ進む
                continue
            # 目印の箱の高さを小さい順に並べ、真ん中の値（中央値）を選手の行の字の高さ ah にする
            ah = sorted(box_height(a) for a in A)[len(A) // 2]
            # いちばん上の目印の真ん中から、字の高さの3.6倍（1.2×3）上までを「見出しの範囲の下の境目」top にする
            top = box_center_y(A[0]) - 1.2 * ah * 3
            # 向きをそろえた画像を、PDF1本の入れ物（メモリ）から取り出す
            g = job.images.get(J['img'])
            # メモリに無ければ
            if g is None:
                # ディスクから画像を読む（無い・読めないときは None）
                im_ = image_io.imread(J['img'])
                # もし（ここから3行で1つの条件の文。かっこで行を分けている）
                if (
                    # ディスクにも画像が無ければ
                    im_ is None
                # 条件の文の終わり。行末のコメントのとおり、このページの確かめ読みはしない
                ):  # 向きをそろえた画像が無い：このページの確かめ読みはしない（R番号は見出しの読みと前後のページで決め、決まらなければ人へ。2026-10-09。前は PDF 1本ごと「読み取りに失敗」になった）
                    # このページは飛ばして次へ進む
                    continue
                # ディスクから読んだカラーの画像をグレーに直す
                g = cv2.cvtColor(im_, cv2.COLOR_BGR2GRAY)
            # 読めた結果を入れる一覧を空で用意する
            res = []
            # 見出しの範囲（top より上）で、文字を形をそろえて空白を除き大文字にした物がちょうど「R」で、高さが字の高さの0.6倍以上の箱を集める
            rs = [i for i in its if box_center_y(i) < top and normalize_text(i['txt']).strip().upper() == 'R' and box_height(i) >= 0.6 * ah]
            # 見つけた「R」の箱を1つずつ取り出す
            for r_ in rs:
                # その「R」の左にある大きな数字を、箱の高さ・左端・縦の真ん中を手がかりに読む
                x = self.read_left(g, box_height(r_), box_left(r_), box_center_y(r_))
                # 読めたら
                if x:
                    # 結果の一覧に足す
                    res.append(x)
            # 上のやり方で1つも読めなかったときだけ：「R」の字そのものの位置を取り直して、もう一度読む（今まで読めていたページの結果は変えない）
            # 見出しの範囲で、「1〜2桁の数字＋（空白0か1個）＋R」がひとかたまりで読まれた箱（例「5R」）も集めておく（re.fullmatch は文字全体が型に合うかを見る。\s? は空白が0か1個）
            nr = [i for i in its if box_center_y(i) < top and re.fullmatch(r'\d{1,2}\s?R', normalize_text(i['txt']).strip().upper()) and box_height(i) >= 0.6 * ah]
            # 上のやり方で1つも読めなかったときだけ
            if not res:
                # 「R」の箱には「Rの箱を取り直し」、数字とRがひとかたまりの箱には「数字とRがひとかたまり」の名前を付けて、1つずつ取り出す
                for r_, kind in [(i, 'Rの箱を取り直し') for i in rs] + [(i, '数字とRがひとかたまり') for i in nr]:
                    # 箱の中の字の形から、「R」の字そのものの外枠を取り直す
                    b = r_glyph(g, r_, ah)
                    # 取り直せないか、取り直したRの高さが字の高さの0.4倍未満なら
                    if b is None or b[3] - b[1] < 0.4 * ah:
                        # この箱は飛ばして次へ進む
                        continue
                    # 取り直したRの高さ・左端・縦の真ん中を手がかりに、その左の大きな数字を読む
                    x = self.read_left(g, b[3] - b[1], b[0], (b[1] + b[3]) / 2)
                    # 取り直しの読みは、数字の形を確かめられて、2通りの読みが同じときだけ使う（過去の紙で、形を確かめられない読みは
                    # 12Rを「1」「4」、8Rを「11」と読んだ。2026-10-06 過去の紙の全ページで確かめ：形と2通りがそろった読みは19ページとも正解と一致）
                    # 読めて、数字の形が確かめられ、2通りの読みがそろったときだけ
                    if x and x['shape'] and x['agree']:
                        # 読み方の名前を「Rの左(取り直しの種類)」に書き換える
                        x['how'] = 'Rの左(' + kind + ')'
                        # 結果の一覧に足す
                        res.append(x)
            # それでも読めず、見出しの「R」が字として拾われていないとき：大きな数字（1〜12）の右下の小さな「R」を画像から探し、同じやり方で読む
            # 見出しの範囲にある、1〜12の数字で、高さが字の高さの2.2倍より大きい箱を集める
            bigd = [
                # （集める物は箱そのもの）
                i
                # ページの読みの箱を1つずつ見る
                for i in its
                # 見出しの範囲にあり、文字が1〜12の数字で、高さが BIG_H 倍より大きい物だけ
                if box_center_y(i) < top and re.fullmatch(r'\d{1,2}', normalize_text(i['txt']).strip()) and 1 <= int(normalize_text(i['txt']).strip()) <= RACE_MAX and box_height(i) > BIG_H * ah
            # 集めた一覧の終わり
            ]
            # それでも読めず、しかも「R」の箱も「数字とR」の箱も1つも無いときだけ
            if not res and not rs and not nr:
                # 集めた大きな数字の箱を1つずつ見る
                for d_ in bigd:
                    # 大きな数字の右下にある小さな「R」の字を、画像から探す
                    b = r_right_of(g, d_, ah)
                    # 見つからなければ
                    if b is None:
                        # この箱は飛ばして次へ進む
                        continue
                    # 見つけたRの高さ・左端・縦の真ん中を手がかりに、その左の大きな数字を読む
                    x = self.read_left(g, b[3] - b[1], b[0], (b[1] + b[3]) / 2)
                    # 読めて、数字の形が確かめられ、2通りの読みがそろったときだけ
                    if x and x['shape'] and x['agree']:
                        # 読み方の名前を「Rの左(Rを画像から探した)」に書き換える
                        x['how'] = 'Rの左(Rを画像から探した)'
                        # 結果の一覧に足す
                        res.append(x)
            # 大きな数字も字として拾われていないとき：大きな数字を画像の字のかたまりから取り、同じやり方で読む（2026-10-17 大垣9R・武雄4R・別府5R/6R/12R が R番号の読めないまま人に回った）
            # ここまでで読めず、「R」の箱・「数字＋R」の箱・大きな数字の箱のどれも無ければ
            if not res and not rs and not nr and not bigd:
                # 画像の字のかたまりから大きな数字を取って読む（read_blobs）
                res = self.read_blobs(g, top, ah)
            # 上の道が全部読めなかったときだけ：見出しの下の端（top から、1人目の目印の中心の目印の高さ2つ分上まで）の「R」「nR」・大きな数字を読む（2026-10-26）。
            # 和歌山 10/26 11:00 着の2ページ目（7R）：見出しと表の間が狭く、目印の箱の高さが大きい（118）紙で、見出しの「R」（中心 1004）が top（986）の外に落ち、
            # 紙に「7R」がはっきり刷られているのに R が空のまま7人が人に回った。1人目の行の中の「6R-6」「R」の欄は、この下の端より下にある。
            # 上の道で読めたページは通らないので、前に読めていたページの race_no は変わらない。形の確認と2通りの読みの一致がそろった物だけ使う（取り直しの道と同じ守り）
            # ここまでの道で何も読めなかったときだけ
            if not res:
                # 見出しの下の端（top から、1人目の目印の真ん中より目印の高さ×BAND_AH 上まで）の字を read_band で読む
                res = self.read_band(g, its, ah, top, box_center_y(A[0]) - BAND_AH * ah)
            # 読めた結果の一覧を、JSON の中身の race_no の項目に入れる（1つも読めなければ空の一覧）
            J['race_no'] = res
            # 見出しの「nR」を2通りに読み直して同じ番号のもの。照合の段が別の種類の手がかりとして足す（2026-10-17 松阪・静岡・いわき平・武雄の R が数字と同じ大きさの見出しが「手がかり1つ」で止まった）
            # 照合の段が使うのはほかの手がかりが無いページだけなので、見出しの読み直しで何か読めたページでは動かさない（2026-10-17 汚い紙で遅くなった）
            # 見出しの読み直しで何も読めなかったページだけ、見出しの「nR」を2通りに読み直して同じだった番号を race_nr に入れる。読めたページは空の一覧
            J['race_nr'] = self.confirm_nr(g, its, ah, box_center_y(A[0])) if not res else []
            # 一時ファイルを開いて書き、書き終わったら元の名前に置き替える（with：抜けるときに後始末を自動でする書き方。ここではファイルを閉じて置き替える）
            with write_then_replace(jf) as tmp, open(tmp, 'w') as fw:
                # JSON の中身を一時ファイルに書く（ensure_ascii=False は日本語をそのままの字で書く指定）
                json.dump(J, fw, ensure_ascii=False)
            # quiet でなければ
            if not quiet:
                # フォルダ名・ページ名・読めた結果を、画面に「情報」として出す（f"…{ }…" は { } の中の値を文字に埋め込む書き方）
                logger.info(f"{os.path.basename(d)} {J['page']} {res}")

```

【直接動かしたときだけ動く所（if __name__ == '__main__':）】（330〜338行目）

```python
# このファイルを直接動かしたときだけ、下の行を動かす（ほかのファイルから読み込まれたときは動かない）
if __name__ == '__main__':
    # 画面の出し先を用意する（settings/logging.json の「道具の画面」のとおり）
    setup_tool()
    # 入口が環境変数（OCR_BOOK）に入れた台帳フォルダの場所を返す関数 book_dir_from_env を、ここで初めて読み込む（2026-10-19 足した）
    from common.config import book_dir_from_env
    # 見張りと同じ「詳しい記録_日付.log」を台帳フォルダに足す関数 add_detail を、ここで初めて読み込む（2026-10-19 足した）
    from common.logsetup import add_detail

    # 台帳フォルダに詳しい記録を足す。画面に出ない細かい記録（DEBUG）と、受け止めた失敗の理由・道筋が残る。この段は設定.json を読まないので、一括の入口（run.py）が環境変数に入れた台帳フォルダを使う。環境変数が無ければ何もしない。足せないときは理由を「注意」で出して続ける
    add_detail(book_dir_from_env())  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く（この段は設定.json を読まないので、入口が環境変数に入れた台帳フォルダを使う）
    # 見出しの読み直しの部品を1つ作る（ここで文字読みの部品が立ち上がる）
    _hr = HeaderReader()
    # 起動したときに渡されたフォルダを1つずつ取り出す（sys.argv[1:] は「1つ目（ファイル名）を除いた引数の全部」）
    for d in sys.argv[1:]:
        # フォルダごとに新しい PDF1本の入れ物を作り、見出しのR番号の読み直しをする
        _hr.run_dir(PdfJob(), d)

```

## (7) karimen/ocr/pdf/__init__.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

ocr/pdf/ のフォルダの「名札」です。中身は説明の文（docstring※）の1行だけで、動く処理はありません。Python では、フォルダに __init__.py があると、そのフォルダを部品のまとまり（パッケージ）として読み込めます（例：from ocr.pdf import image）。

このフォルダの2本の役割

・image.py：PDFから各ページのスキャン画像を直接取り出す（扱えない形は PdfErr を出し、ocr/pages.py が Windows の部品で描き直す）
・parse.py：PDFの中身（オブジェクト・辞書・ストリーム・ページの木）を読む（image.py が使う）

※ docstring：ファイル・関数・クラスの頭に書く、そのものの説明の文字。動く処理ではない。前はここにも上の2本の役割を書いていたが、2026-10-10 にコードから docs/関数ごとの説明_ocr.md へ移した（1行目だけ残した）。

### 開発者向け：中にある物

・定数・関数・クラス：無し
・読み込んだときに起きること（副作用）：無し

### コードと1行ずつの解説

全部で 1 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜1行目）

```python
# 説明の文（docstring：ファイルの頭に書く、そのファイルの説明の文字。動く処理ではない）：このフォルダは「PDFからスキャン画像を取り出す部品」の置き場で、2026-10-10 に ocr フォルダから役割ごとに分け、中身は変えていない、と書いてある
"""PDFからスキャン画像を取り出す部品（2026-10-10 ocr フォルダから役割ごとに分けた。中身は変えていない）。"""
```

====

## (8) karimen/ocr/pdf/image.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

仮メン※の FAX をスキャンした PDF から、ページごとの画像を「そのまま抜き出す」ファイルです。スキャナー・複合機が作る PDF は、たいてい「1ページ＝スキャンした画像1枚を、ページいっぱいに貼っただけ」の作りです。それなら、PDF の中に入っている画像のデータを取り出して解く（圧縮を元に戻す）だけで、ページの画像が手に入ります。Windows の部品で PDF を絵として描き直す（render.ps1）より速く、1ファイル0.1秒以下で済みます（ocr/pages.py の説明の文による）。

取り出せるのは、次の条件が全部そろった PDF だけです。1つでも外れたら PdfErr という知らせを出し、呼んだ側（ocr/pages.py）が Windows の部品での描き直しに切り替えます。

・1ページに描く画像がちょうど1枚
・文字を書く命令が無い（文字で作った PDF ではない）
・画像がまっすぐ（傾き・裏返しなし）、ページ全体に置かれている（ずれは3%まで）
・画像の圧縮の形が CCITT G3/G4※・JPEG※・Flate※・圧縮なしのどれか
・ページの回転の指定が 0・90・180・270 度のどれか

最後に scaled で、今までの描き直しと同じ大きさ（縦長は幅4000画素、横長は幅5657画素）にそろえます。同じ大きさにそろえるので、後の読み取りは、どちらの道で画像にしても同じ条件で動きます。

【用語】

※ 仮メン：レースの数日前に届く、出走予定の選手の一覧表（仮のメンバー表）。FAX で届く。
※ CCITT G3/G4：FAX で使う白黒の画像の圧縮の形。G4 のほうが縮む。PDF では CCITTFaxDecode と書く。
※ JPEG：写真などに使う圧縮の形。PDF では DCTDecode と書く。
※ Flate：zip と同じ方式の圧縮。PDF では FlateDecode と書く。
※ TIFF：画像ファイルの形の1つ。頭に「幅・高さ・圧縮の形・データの位置」などの欄（タグ）を並べ、その後ろにデータを置く。CCITT の圧縮データは、TIFF の頭を付けると画像の部品（PIL）が解ける。
※ グレー画像：1画素を 0（黒）〜255（白）の1つの数で表した画像。numpy の uint8（0〜255 の整数）の表で持つ。
※ /Rotate・/MediaBox・/DecodeParms・/Decode・BlackIs1：PDF の辞書に書く値の名前。順に、ページの回転・ページの大きさ・圧縮の解き方の設定・色の読み替え・「黒を1で書いた」の印。
※ cm：PDF の描き方の命令の1つで、次に描く物の置き方（倍率・傾き・位置）を6つの数で決める。
※ PDF の中身の作り（オブジェクト・辞書・ストリーム・参照）：隣の parse.py の節を見る。

### 開発者向け：中にある物

【定数】（どれも読み込んだときに1回決まり、変わらない。2026-10-10 に名前を付けた。値は前のまま。試験 tests/test_ocr_shared_fixes.py が値を確かめている）

・RENDER_WIDTH = 4000：縦長のページの幅（画素）。ocr/pages.py の render（Windows での描き直し）の既定の幅と、ここの scaled の両方が使う
・LANDSCAPE_RATIO = 1.4142：横長のページは幅を RENDER_WIDTH のこの倍にする（A判の長い辺と短い辺の比。render.ps1 の中の値と同じ）
・CCITT_COLUMNS = 1728：CCITT の解読設定に幅（/Columns）が無いときの既定の幅（PDF の決まりの既定値）

【関数 _ccitt(raw, w, h, parms, p)】

・入力：CCITT の圧縮データ・幅・高さ・解読設定（/DecodeParms。無ければ None）・Pdf の読み手
・出力：グレー画像
・中身：解読設定から K（負なら G4、0以上なら G3）・Columns・Rows・BlackIs1 を読み、TIFF の頭（欄10個）をバイト列で組み立てて圧縮データの前に付け、PIL で開いて解く。BlackIs1 なら白黒を反転する
・例外：Columns と幅 w が違えば PdfErr（幅が合わない）。PIL が解けなければ PIL の例外
・副作用：無し

【関数 _image(p, n)】

・入力：Pdf の読み手と、画像のオブジェクトの番号
・出力：グレー画像（uint8・メモリの上で切れ目なく並んだ形）
・扱う形：CCITT（_ccitt で解く）・JPEG（OpenCV で解く）・Flate または圧縮なし（1色8ビットのグレーか RGB、または1ビットの白黒）。/Decode が [1 0] なら白黒を反転する
・例外（どれも PdfErr）：画像ではない・複数の解読設定・JPEGを解読できない・予測付きのFlateは扱わない・色の形が扱えない・色の深さが扱えない・圧縮の形が扱えない・大きさが合わない
・副作用：無し

【関数 _content(p, d)】

・入力：Pdf の読み手・ページの辞書の文字（前は親から受け継いだ値 inh も受け取っていたが、中で使っていなかったので 2026-10-10 に外した）
・出力：ページの描き方の命令（/Contents のストリーム）を解いて、改行でつないだバイト列
・XObject・Subtype の印がある物（画像などの部品）は飛ばす。Flate 以外の圧縮なら PdfErr（中身の圧縮が扱えない）
・副作用：無し

【関数 pages(path)】

・入力：PDF の場所
・出力：ページごとのグレー画像の一覧（回転の指定は反映済み）
・確かめる順：MediaBox が4つの数か → 描く画像が1枚で部品の一覧にあるか → 文字の命令が無いか → cm を全部掛け合わせた置き方がまっすぐでページ全体か → 画像を解く → 回転
・例外：MediaBoxが読めない・1ページに画像が1枚ではない・文字を含むページ・画像がまっすぐ置かれていない・画像がページ全体に置かれていない・回転の値が扱えない・ページが無い（どれも PdfErr）。ほかに Pdf・_image・_content からの PdfErr や、壊れたデータでの別の例外
・副作用：PDF ファイルを読むだけ
・呼ばれる所：ocr/pages.py の PageReader.load_pages（直接取り出しの道。失敗したら描き直しの道へ）

【関数 scaled(im, width=RENDER_WIDTH)】

・入力：グレー画像・縦長のときの幅
・出力：縦長なら幅4000、横長（幅＞高さ）なら幅 round(4000×1.4142)＝5657 にした画像。縦横の比は保つ。もう同じ幅なら同じ画像をそのまま返す
・広げるときは LINEAR、縮めるときは AREA で大きさを変える
・副作用：無し
・呼ばれる所：ocr/pages.py の PageReader.load_pages（直接取り出した各ページ）。試験 tests/test_ocr_shared_fixes.py が、300×200 → 6000×4000、200×300 → 高さ×5657 になることを確かめている

【直接動かしたとき（python -m ocr.pdf.image PDF …）】

・調べ物の道具。渡した PDF ごとに、ページの数・各ページの大きさ・かかった秒を「情報」で、取り出せなければ「扱えない」と理由に、どこで失敗したかの道筋も付けて「注意」で記録に出す（道筋は 2026-10-19 に足した。失敗の受け止めは common/catch.py の catch）。見張りの本番の流れでは使わない
・読む前に、環境変数（OCR_BOOK）に台帳フォルダが入っていれば、見張りと同じ「詳しい記録_日付.log」をそこに足す（common/logsetup.py の add_detail。2026-10-19）。この道具は設定.json を読まないので、環境変数で場所を受け取る。環境変数が無ければ足さない。試験 tests/test_detail_log_tools.py が、扱えない PDF の理由と道筋がこの記録に入ることを確かめている

### くせ・気を付ける点

・pages は PDF を open(path, 'rb').read() で読み、ファイルを閉じる書き方（with）を使っていない。閉じるのは Python の後片付けに任せている
・_image の1色8ビットの道で、データが幅×高さ×色の数より短いと、並べ直し（reshape）で PdfErr ではない例外になる。呼んだ側はどんな例外でも描き直しに切り替えるので、結果は同じ
・_content の引数 inh は中で使っていなかったので、2026-10-10 に外した（呼ぶ側の pages も）。結果は変わらない（試験 tests/test_ocr_shared_fixes.py の test_content_without_unused_arg が、つなぎ方・画像を指す物を飛ばす・扱えない圧縮で PdfErr を確かめている）

### ［有力だが確認が必要］コードの作りから考えた動き

理由：コードを読んで考えた動きで、その形の実物の PDF を流して確かめていないため。どの場合も、呼んだ側（ocr/pages.py）はどんな例外でも Windows の部品での描き直しに切り替えるので、読み取りは止まらない作り。

・置き方（cm）は、命令の中の cm を全部掛け合わせる。描き方を一時的に保存・戻す命令（q・Q）の入れ子は見ていない。PDF の作りによっては置き方を取り違えて PdfErr になることがある（その場合は描き直しに回るだけ）

### コードと1行ずつの解説

全部で 191 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜23行目）

```python
# 説明の文（docstring：ファイルの頭の説明の文字。動く処理ではない）の1行目：PDFから各ページのスキャン画像を、Windows で描き直さずに直接取り出すファイルで、前の名前は pdfimg.py。描き直すより速く、追加で入れる部品も要らない
"""PDFから各ページのスキャン画像を直接取り出す（前の pdfimg.py。2026-10-08 ocr フォルダへ移した。Windowsで画像に描き直すより速い。追加の導入なし）。
# 説明の文の続き：対象はスキャナー・複合機が作る「1ページ＝画像1枚」のPDFで、画像の圧縮の形は CCITT G3/G4（FAXの白黒の圧縮）・JPEG・Flate（zip と同じ圧縮）の3つ
対象：スキャナー・複合機が作る「1ページ＝画像1枚」のPDF（CCITT G3/G4・JPEG・Flate）。
# 説明の文の続き：それ以外の形（文字で書いたPDF、1ページに画像が何枚もある、画像が斜めに置かれている等）は PdfErr という知らせを出し、呼んだ側（ocr/pages.py）は Windows の部品での描き直しに切り替える
それ以外の形（文字のPDF、1ページに画像が複数、画像が斜めに置かれている等）は PdfErr を出す → 呼び出し側（ocr/pages.py）は Windows の部品での描き直しを使う
# 説明の文の続き：2026-10-10 に説明を直した記録。前は「None を返す」と書いていたが、前から PdfErr を出す作りだった
（2026-10-10 説明を直した。前は「None を返す」と書いていたが、前から PdfErr を出す作り）。
# 説明の文の終わり：ページの回転の指定（/Rotate）は回した後の向きで返す。返す物は、ページごとの白黒（グレー）の画像（numpy の uint8＝0〜255 の数の表）の一覧
ページの回転（/Rotate）は反映済みの向きで返す。返り値：ページごとの白黒（グレー）画像 numpy uint8 の一覧"""

# 記録（ログ）を書き出す部品 loguru から、書き出し係の logger を読み込む（print は使わない決まり）
from loguru import logger
# 道具として直接動かしたときの画面の出し先を用意する関数 setup_tool を、共通の部品から読み込む
from common.logsetup import setup_tool
# 失敗の受け止めの共通の形（common/catch.py）から catch を読み込む。catch は、記録の部品 loguru の受け止めの仕掛け（logger.catch）を、仕掛け自身の記録を出さない細かさ（0）にして包んだ物で、決めた種類の失敗だけを止めずに受け止める（2026-10-19 try/except の書き方をやめてこの形にした）
from common.catch import catch
# 正規表現（文字やバイトの並びの「型」で探す仕組み）の部品 re を読み込む
import re
# バイト列をファイルのように扱う部品 io を読み込む（作ったTIFFを PIL に渡すのに使う）
import io
# Flate（zip と同じ方式）の圧縮を解く部品 zlib を読み込む
import zlib
# 数をバイト列に詰める部品 struct を読み込む（TIFF の頭を組み立てるのに使う）
import struct
# 数の表（画像）を扱う部品 numpy を、短い名前 np で読み込む
import numpy as np
# 画像の処理の部品 OpenCV（名前は cv2）を読み込む
import cv2
# 画像を開く部品 PIL（Pillow）から Image を読み込む（CCITT の圧縮を解くのに使う）
from PIL import Image

# PDFの中身を読む部分（parse.py）から、知らせ PdfErr・読み手 Pdf・圧縮の形の一覧を出す _filters を読み込む（行末のコメントは分けた日付）
from ocr.pdf.parse import PdfErr, Pdf, _filters  # PDFの中身を読む部分（2026-10-09 parse.py へ分けた）

# 画像の大きさの決まり（2026-10-10 名前を付けた。値は前のまま。描き直し（ocr/pages.py の render）と、ここの scaled の両方がこれを使う）
# 縦長のページをそろえる幅を4000画素と決める（Windows の描き直しの幅と、直接取り出した画像をそろえる幅に同じ値を使う）
RENDER_WIDTH = 4000
# 横長のページは幅を4000のこの倍（1.4142＝A判の長い辺と短い辺の比）にする、と決める
LANDSCAPE_RATIO = 1.4142
# CCITT の解読設定に幅（/Columns）が書かれていないときに使う既定の幅1728（PDFの決まりの既定値）
CCITT_COLUMNS = 1728
```

【関数 _ccitt】（26〜52行目）

```python
# 関数 _ccitt の始まり。CCITT の圧縮データ raw・幅 w・高さ h・解読設定 parms（無ければ None）・PDFの読み手 p を受け取り、画像（数の表）を返す
def _ccitt(raw: bytes, w: int, h: int, parms: bytes | None, p: Pdf) -> np.ndarray:
    # 説明の文（docstring）：CCITT G3/G4 の圧縮データに TIFF（画像ファイルの形の1つ）の頭を付けて PIL で解き、グレーの画像にして返す。parms は解読設定（/DecodeParms）
    """CCITT G3/G4 の圧縮データに TIFF の頭を付けて PIL で解き、グレー画像にして返す。parms：解読設定（/DecodeParms）。"""
    # 解読設定の K（G3 か G4 かの印。負なら G4）を数で取る。設定が無ければ 0（「A if 条件 else B」は条件が合えば A、違えば B という書き方）
    K = int(p.num(parms, b'K', 0)) if parms else 0
    # 解読設定の Columns（1行の画素の数＝幅）を取る。書いていなければ既定の1728
    cols = int(p.num(parms, b'Columns', CCITT_COLUMNS)) if parms else CCITT_COLUMNS
    # 解読設定の Rows（行の数）を取る。書いていない・0 なら 0（「or 0」は空なら0にする書き方）
    rows = int(p.num(parms, b'Rows', 0) or 0) if parms else 0
    # 解読設定の BlackIs1 が true なら True（黒が1で書かれている＝あとで白黒を反対にする印）
    black1 = bool(parms and (p.val(parms, b'BlackIs1') or b'') == b'true')
    # 解読設定の幅と、画像の辞書に書かれた幅 w が違えば
    if cols != w:
        # 「幅が合わない」として PdfErr を出す（raise：知らせを出して処理を止め、呼んだ側に渡す）
        raise PdfErr('幅が合わない')
    # 画像の高さは、解読設定に行の数があればそれ、無ければ画像の辞書の高さ h を使う
    H = rows or h
    # K が負なら G4（TIFF の圧縮の番号4・設定の欄293・値0）、そうでなければ G3（番号3・欄292・K が正なら2次元の印1、0なら0）の組を決める
    comp, opt_tag, opt = (4, 293, 0) if K < 0 else (3, 292, (1 if K > 0 else 0))
    # TIFF の頭に書く欄（タグ）の一覧を作る。1つは (欄の番号, 型 3＝短い数・4＝長い数, 個数, 値)。幅・高さ・1画素1ビット・圧縮の形・白が0・データの位置（後で入れる）・1画素1色・帯の行数・データの長さ・G3/G4 の設定
    tags = [(256, 4, 1, w), (257, 4, 1, H), (258, 3, 1, 1), (259, 3, 1, comp), (262, 3, 1, 0), (273, 4, 1, 0), (277, 3, 1, 1), (278, 4, 1, H), (279, 4, 1, len(raw)), (opt_tag, 4, 1, opt)]
    # 欄を番号の小さい順に並べる（TIFF の決まり）
    tags.sort()
    # 欄の一覧を置く位置を、ファイルの頭から8バイト目と決める
    ifd_off = 8
    # 欄の数を数える
    n = len(tags)
    # 圧縮データを置く位置を計算する：8バイト＋欄の数を書く2バイト＋欄1つ12バイト×欄の数＋「次は無い」の4バイト
    data_off = ifd_off + 2 + n * 12 + 4
    # TIFF の頭を作り始める：「II*」と0（小さい桁が先の TIFF という印）、欄の一覧の位置、欄の数を、struct.pack（数を決まった形のバイト列に詰める。'<I' は4バイト、'<H' は2バイト、< は小さい桁が先）で並べる
    b = bytearray(b'II*\x00' + struct.pack('<I', ifd_off) + struct.pack('<H', n))
    # 欄を1つずつ取り出して書いていく繰り返し（for：一覧の物を1つずつ順に取り出して同じ処理をする）
    for tag, typ, cnt, v in tags:
        # 欄の番号が273（データの位置）なら
        if tag == 273:
            # 値を、上で計算した圧縮データの位置に入れ替える
            v = data_off
        # 欄を12バイトで書き足す：番号・型・個数を詰め、値は短い数（型3）なら2バイト＋0で、長い数なら4バイトで詰める
        b += struct.pack('<HHI', tag, typ, cnt) + (struct.pack('<HH', v, 0) if typ == 3 else struct.pack('<I', v))
    # 「次の欄の一覧は無い」の0を4バイトで書き、その後ろに圧縮データをそのままつなぐ
    b += struct.pack('<I', 0) + raw
    # 組み立てたバイト列を、io.BytesIO（バイト列をファイルのように見せる入れ物）にして PIL で画像として開く
    im = Image.open(io.BytesIO(bytes(b)))
    # 画像の中身を実際に解く（PIL は開いただけでは解かないので、ここで解く。壊れていればここで例外になる）
    im.load()
    # グレー（L）に変えて、numpy の数の表にする
    a = np.array(im.convert('L'))
    # BlackIs1 が true なら
    if black1:
        # 白黒を反対にする（255 から引くと、黒0が白255に、白255が黒0になる）
        a = 255 - a
    # グレーの画像を返す
    return a
```

【関数 _image】（55〜96行目）

```python
# 関数 _image の始まり。PDFの読み手 p と画像のオブジェクトの番号 n を受け取り、グレーの画像を返す
def _image(p: Pdf, n: int) -> np.ndarray:
    # 説明の文（docstring）：番号 n の画像のオブジェクトを解き、グレー画像（uint8）にして返す。CCITT・JPEG・Flate（または圧縮なし）だけ扱い、それ以外の形は PdfErr
    """番号 n の画像のオブジェクトを解き、グレー画像（uint8）にして返す。CCITT・JPEG・Flate（または圧縮なし）だけ扱い、それ以外の形は PdfErr"""
    # 番号 n のオブジェクトの辞書の文字を取り出す
    d = p.head(n)
    # 辞書に「/Subtype /Image」（画像という印）が無ければ（rb'…' はバイト列に使う正規表現、\s* は空白0個以上）
    if not re.search(rb'/Subtype\s*/Image', d):
        # 「画像ではない」として PdfErr を出す
        raise PdfErr('画像ではない')
    # 辞書から幅（Width）と高さ（Height）を数で取り、整数にする
    w, h = int(p.num(d, b'Width')), int(p.num(d, b'Height'))
    # 1画素の1色を何ビットで書くか（BitsPerComponent）を取る。無ければ8
    bpc = int(p.num(d, b'BitsPerComponent', 8))
    # 色の形（ColorSpace。グレーか RGB か等）を取り、別のオブジェクトを指していればその中身にする。無ければ空のバイト列
    cs = p.deref(p.val(d, b'ColorSpace')) or b''
    # 圧縮の形の名前の一覧（例：CCITTFaxDecode）を取る
    fl = _filters(p, d)
    # 画像の圧縮されたままのデータ（ストリーム）を取り出す
    raw = p.stream(n)
    # 解読設定（DecodeParms）を取り、別のオブジェクトを指していればその中身にする
    parms = p.deref(p.val(d, b'DecodeParms'))
    # 解読設定が「[」で始まる（圧縮の段ごとに設定が並ぶ配列）なら
    if parms and parms.startswith(b'['):
        # 「複数の解読設定」として PdfErr を出す（扱わない形）
        raise PdfErr('複数の解読設定')
    # 圧縮の形が CCITT（FAX の白黒の圧縮）だけなら
    if fl == [b'CCITTFaxDecode']:
        # 上の _ccitt で解く
        a = _ccitt(raw, w, h, parms, p)
    # 圧縮の形が DCT（JPEG）だけなら
    elif fl == [b'DCTDecode']:
        # OpenCV でグレーとして解く（np.frombuffer はバイト列を数の表として見る書き方）
        a = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
        # 解けなかった（None が返った）なら
        if a is None:
            # 「JPEGを解読できない」として PdfErr を出す
            raise PdfErr('JPEGを解読できない')
    # 圧縮の形が Flate だけ、または圧縮なし（空の一覧）なら
    elif fl in ([b'FlateDecode'], []):
        # 解読設定があれば（予測という前処理付きの Flate など）
        if parms:
            # 「予測付きのFlateは扱わない」として PdfErr を出す
            raise PdfErr('予測付きのFlateは扱わない')
        # Flate なら zlib で解き、圧縮なしならそのまま使う
        buf = zlib.decompress(raw) if fl else raw
        # 色の数を決める：色の形に RGB があれば3、Gray があれば1、どちらも無ければ0
        ch = 3 if b'RGB' in cs else 1 if b'Gray' in cs else 0
        # 色の数が0（扱えない色の形）なら
        if not ch:
            # 「色の形が扱えない」として PdfErr を出す
            raise PdfErr('色の形が扱えない')
        # 1色が8ビットなら
        if bpc == 8:
            # バイト列を数の表として見て、幅×高さ×色の数の分だけ取り（[: n] は頭から n 個を取るスライス）、高さ×幅×色の形に並べ直す
            a = np.frombuffer(buf, np.uint8)[: w * h * ch].reshape(h, w, ch)
        # そうでなく1色が1ビットの白黒なら
        elif bpc == 1 and ch == 1:
            # 1行ずつに分けて、1バイトを8つの点に広げ（unpackbits）、幅の分だけ取り（[:, :w] は全部の行の左から w 個）、0/1 を 255 倍して黒0・白255 にする
            a = np.unpackbits(np.frombuffer(buf, np.uint8).reshape(h, -1), axis=1)[:, :w] * 255
        # それ以外のビット数なら
        else:
            # 「色の深さが扱えない」として PdfErr を出す
            raise PdfErr('色の深さが扱えない')
        # RGB ならグレーに変え、グレーなら高さ×幅の2次元の表に形を直す
        a = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY) if ch == 3 else a.reshape(h, w)
    # CCITT・JPEG・Flate・圧縮なしのどれでもなければ
    else:
        # 「圧縮の形が扱えない」と、その形の名前を付けて PdfErr を出す（repr は中身を見える形の文字にする）
        raise PdfErr('圧縮の形が扱えない ' + repr(fl))
    # 解いた画像の高さが辞書の高さより小さい、または幅が違えば
    if a.shape[0] < h or a.shape[1] != w:
        # 「大きさが合わない」として PdfErr を出す
        raise PdfErr('大きさが合わない')
    # 高さを辞書の高さに切りそろえる（[:h] は上から h 行を取るスライス。余分な行を捨てる）
    a = a[:h]
    # Decode（色の読み替えの指定）を取り、別のオブジェクトを指していればその中身にする
    dec = p.deref(p.val(d, b'Decode'))
    # Decode が [1 0]（または [1.0 0.0] など。正規表現で形を確かめる）＝白黒を反対に読む指定なら
    if dec and re.fullmatch(rb'\[\s*1(\.0*)?\s+0(\.0*)?\s*\]', dec.strip()):
        # 白黒を反対にする（255 から引く）
        a = 255 - a
    # 画像を、メモリの上で切れ目なく並んだ形（ascontiguousarray）にして返す（後の OpenCV の処理が受け付けやすい形）
    return np.ascontiguousarray(a)
```

【関数 _content】（99〜116行目）

```python
# 2026-10-10：使っていない引数 inh（親から受け継いだ値）を外した（結果は変わらない）
# 関数 _content の始まり。PDFの読み手 p・ページの辞書の文字 d を受け取り、ページの描き方の命令の文字（バイト列）を返す
def _content(p: Pdf, d: bytes) -> bytes:
    # 説明の文（docstring）：ページの辞書 d の中身（/Contents）のストリームを解いてつないだ文字列を返す。画像などを指す物は飛ばす。Flate 以外の圧縮は PdfErr
    """ページの辞書 d の中身（/Contents）のストリームを解いてつないだ文字列を返す。画像などを指す物は飛ばす。Flate 以外の圧縮は PdfErr"""
    # ページの辞書から Contents（描き方の命令が入ったストリームを指す値）を取り出す
    c = p.val(d, b'Contents')
    # その中の「N 0 R」（別のオブジェクトを指す書き方）を全部探して、指す番号の一覧を作る（findall：型に合う所を全部探す。[int(x) for x in …] は一覧の物を1つずつ整数にして新しい一覧を作る書き方＝内包表記。値が無ければ空のバイト列で探す）
    refs = [int(x) for x in re.findall(rb'(\d+)\s+\d+\s+R', c or b'')]
    # つないだ結果を入れる空のバイト列を用意する
    out = b''
    # 指す番号を1つずつ取り出す繰り返し
    for n in refs:
        # その番号のオブジェクトの辞書の文字を取る
        h = p.head(n)
        # 辞書に XObject（画像などの部品）や Subtype の印があれば、描き方の命令ではないので（行末のコメント：中身の配列が別の物を指している）
        if re.search(rb'/Type\s*/XObject|/Subtype', h):  # 中身の配列が別の物を指す
            # 飛ばして次の番号へ（continue：繰り返しの残りを飛ばして次に進む）
            continue
        # そのオブジェクトの圧縮されたままのデータを取り出す
        raw = p.stream(n)
        # 圧縮の形の一覧を取る
        fl = _filters(p, h)
        # Flate だけなら
        if fl == [b'FlateDecode']:
            # zlib で解く
            raw = zlib.decompress(raw)
        # それ以外の圧縮の形が付いていれば
        elif fl:
            # 「中身の圧縮が扱えない」として PdfErr を出す
            raise PdfErr('中身の圧縮が扱えない')
        # 解いた命令を、改行を挟んで後ろにつなぐ
        out += raw + b'\n'
    # つないだ命令を返す
    return out
```

【関数 pages】（119〜163行目）

```python
# 関数 pages の始まり。PDFの場所 path を受け取り、ページごとのグレー画像の一覧を返す（ocr/pages.py の PageReader.load_pages が呼ぶ）
def pages(path: str) -> list[np.ndarray]:
    # 説明の文（docstring）：ページごとのグレー画像の一覧。扱えない形なら PdfErr を出す
    """ページごとのグレー画像の一覧。扱えない形なら PdfErr を出す"""
    # PDFファイルを丸ごとバイト列で読む（'rb' はバイトのまま読む指定）
    data = open(path, 'rb').read()
    # PDFの読み手を作る（ここでオブジェクトを全部拾う。1つも無ければ PdfErr）
    p = Pdf(data)
    # 結果のページの画像を入れる空の一覧を用意する
    res = []
    # ページを1つずつ、(ページのオブジェクトの番号, 親から受け継いだ値) の組で取り出す繰り返し
    for n, inh in p.pages():
        # ページの辞書の文字を取る
        d = p.head(n)
        # ページの回転（Rotate）を取り、無ければ0。小数でも整数にし、360 で割った余りにする（% は割った余り。-90 は 270 になる）
        rot = int(float(p.deref(inh.get(b'Rotate')) or 0)) % 360
        # ページの大きさ（MediaBox）を取る。無ければ空のバイト列
        mb = p.deref(inh.get(b'MediaBox')) or b''
        # MediaBox の中の数（符号・小数を含む）を正規表現で全部探し、小数の一覧にする（内包表記）
        mbv = [float(x) for x in re.findall(rb'[-+]?\d*\.?\d+', mb)]
        # 数が4つ（左下の横・縦、右上の横・縦）でなければ
        if len(mbv) != 4:
            # 「MediaBoxが読めない」として PdfErr を出す
            raise PdfErr('MediaBoxが読めない')
        # ページの幅と高さを、右上から左下を引いて求める
        pw, ph = mbv[2] - mbv[0], mbv[3] - mbv[1]
        # ページの部品の一覧（Resources）を取る。無ければ空のバイト列
        rs = p.deref(inh.get(b'Resources')) or b''
        # その中の XObject（画像などの部品の名前の一覧）を取り、別のオブジェクトを指していればその中身にする
        xo = p.deref(p.val(rs, b'XObject')) or b''
        # 「/名前 N 0 R」を全部探して、部品の名前 → オブジェクトの番号 の辞書を作る（{…: … for …} は辞書を作る内包表記。finditer は型に合う所を1つずつ取り出す）
        names = {m.group(1): int(m.group(2)) for m in re.finditer(rb'/([^\s/<>\[\]()]+)\s+(\d+)\s+\d+\s+R', xo)}
        # 上の _content で、ページの描き方の命令をつないで取る
        cont = _content(p, d)
        # 命令の中の「/名前 Do」（その名前の部品を描く命令）を全部探して、描く部品の名前の一覧にする（\b は語の切れ目）
        dos = re.findall(rb'/([^\s/<>\[\]()]+)\s+Do\b', cont)
        # 描く命令がちょうど1つでない、またはその名前が部品の一覧に無ければ
        if len(dos) != 1 or dos[0] not in names:
            # 「1ページに画像が1枚ではない」として PdfErr を出す
            raise PdfErr('1ページに画像が1枚ではない')
        # 命令の中に文字を書く命令（Tj・TJ）があれば
        if re.search(rb'\bTj\b|\bTJ\b', cont):
            # 「文字を含むページ」として PdfErr を出す
            raise PdfErr('文字を含むページ')
        # 置き方：cm を全部掛け合わせ、まっすぐ・ページ全体に置かれていることを確かめる
        # 置き方の計算を、何もしない形（単位行列：3×3 の対角だけ1の表）から始める
        M = np.eye(3)
        # 命令の中の「6つの数 cm」（置き方の指定）を順に全部探す繰り返し（6つの数を1つずつ正規表現で拾う）
        for m in re.finditer(rb'([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+cm\b', cont):
            # 6つの数を小数にして a・b・c・dd・e・f に入れる（( … for …) は1つずつ作る書き方）
            a, b, c, dd, e, f = (float(x) for x in m.groups())
            # その置き方の表を、これまでの置き方に掛け合わせる（@ は表どうしの掛け算）
            M = np.array([[a, b, 0], [c, dd, 0], [e, f, 1]]) @ M
        # 掛け合わせた結果から、横の倍率 a・傾き b と c・縦の倍率 dd・横の位置 e・縦の位置 f を取り出す
        a, b, c, dd, e, f = M[0, 0], M[0, 1], M[1, 0], M[1, 1], M[2, 0], M[2, 1]
        # 傾きがある（b か c が 0.001 を超える）、または倍率が0以下（裏返し）なら
        if abs(b) > 1e-3 or abs(c) > 1e-3 or a <= 0 or dd <= 0:
            # 「画像がまっすぐ置かれていない」として PdfErr を出す
            raise PdfErr('画像がまっすぐ置かれていない')
        # 画像の幅・高さがページの幅・高さと3%より多く違う、または位置がページの左下と3%より多くずれていれば
        if abs(a - pw) > 0.03 * pw or abs(dd - ph) > 0.03 * ph or abs(e - mbv[0]) > 0.03 * pw or abs(f - mbv[1]) > 0.03 * ph:
            # 「画像がページ全体に置かれていない」として PdfErr を出す
            raise PdfErr('画像がページ全体に置かれていない')
        # 描く部品の番号の画像のオブジェクトを、上の _image で解いてグレー画像にする
        im = _image(p, names[dos[0]])
        # 回転が90度なら
        if rot == 90:
            # 画像を右回りに90度回す
            im = cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE)
        # 回転が180度なら
        elif rot == 180:
            # 画像を180度回す
            im = cv2.rotate(im, cv2.ROTATE_180)
        # 回転が270度なら
        elif rot == 270:
            # 画像を左回りに90度回す
            im = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
        # それ以外の0でない回転（例 45度）なら
        elif rot:
            # 「回転の値が扱えない」として PdfErr を出す
            raise PdfErr('回転の値が扱えない')
        # このページの画像を結果の一覧に足す
        res.append(im)
    # ページが1つも取れなかったら
    if not res:
        # 「ページが無い」として PdfErr を出す
        raise PdfErr('ページが無い')
    # ページごとのグレー画像の一覧を返す
    return res
```

【関数 scaled】（166〜172行目）

```python
# 関数 scaled の始まり。画像 im と幅 width（既定は RENDER_WIDTH＝4000）を受け取り、大きさをそろえた画像を返す
def scaled(im: np.ndarray, width: int = RENDER_WIDTH) -> np.ndarray:
    # 説明の文（docstring）：今までの描き直し（render.ps1）と同じ大きさにそろえる。縦長は幅4000、横長は幅4000×1.4142
    """今までの描き直し（render.ps1）と同じ大きさにそろえる：縦長は幅 RENDER_WIDTH（4000）、横長は幅4000×LANDSCAPE_RATIO（1.4142）"""
    # 画像の高さと幅を取る（shape[:2] は大きさの頭の2つ＝高さ・幅）
    h, w = im.shape[:2]
    # 目標の幅を決める：横長（幅＞高さ）なら 4000×1.4142 を四捨五入した 5657、縦長なら 4000
    tw = int(round(width * LANDSCAPE_RATIO)) if w > h else width
    # もう目標の幅なら
    if w == tw:
        # そのまま返す
        return im
    # 縦横の比を保って目標の幅に縮める・広げる（cv2.resize は (幅, 高さ) の順に渡す）。広げるときは滑らかにつなぐ方法（LINEAR）、縮めるときは面積で平均する方法（AREA）を使う
    return cv2.resize(im, (tw, int(round(h * tw / w))), interpolation=cv2.INTER_LINEAR if tw > w else cv2.INTER_AREA)
```

【直接動かしたときだけ動く所（if __name__ == '__main__':）】（175〜191行目）

```python
# このファイルを直接動かしたときだけ、下を動かす（import されたときは動かない。調べ物の道具としての使い方）
if __name__ == '__main__':
    # 画面の出し先を用意する（settings/logging.json の「道具の画面」のとおり）
    setup_tool()
    # 命令の引数を読むための部品 sys を読み込む
    import sys
    # 時間を測る部品 time を読み込む
    import time
    # 入口が環境変数（OCR_BOOK）に入れた台帳フォルダの場所を返す関数 book_dir_from_env を読み込む（2026-10-19 足した）
    from common.config import book_dir_from_env
    # 見張りと同じ「詳しい記録_日付.log」を台帳フォルダに足す関数 add_detail を読み込む（2026-10-19 足した）
    from common.logsetup import add_detail

    # 台帳フォルダに詳しい記録を足す。画面に出ない細かい記録（DEBUG）と、扱えなかった PDF の理由・道筋が残る。この道具は設定.json を読まないので、環境変数の台帳フォルダを使う。環境変数が無ければ何もしない。足せないときは理由を「注意」で出して続ける
    add_detail(book_dir_from_env())  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く（設定.json を読まない道具なので、環境変数の台帳フォルダを使う）

    # 渡されたPDFの場所を1つずつ取り出す繰り返し（sys.argv[1:] は動かしたときに後ろに書いた引数の一覧）
    for f in sys.argv[1:]:
        # 始めた時刻を覚える
        t = time.time()
        # 受け止めた失敗を入れる一覧 caught を空で作る（BaseException は、どんな失敗の知らせも入る型）
        caught: list[BaseException] = []
        # 字下げの中でどんな種類の例外（失敗の知らせ。Exception）が起きても、止めずに受け止めて caught に足し（caught.append は一覧に1つ足す関数）、with の外の次の行へ進む。行末のとおり 2026-10-19 に try/except の書き方をやめてこの形にした
        with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            # そのPDFのページの画像を全部取り出す
            ps = pages(f)
            # PDFの場所・ページの数・各ページの大きさ・かかった秒を「情報」で記録に出す（f'…{…}' は {} の中の値を埋め込む文字の書き方）
            logger.info(f'{f} {len(ps)} {[x.shape for x in ps]} {time.time() - t:.2f}秒')
        # 失敗を受け止めていたら
        if caught:
            # 「扱えない」とその理由を「注意」で記録に出し、次のPDFへ進む。logger.opt(exception=caught[0]) は、受け止めた最初の失敗の道筋（どこで失敗したか）も記録に付ける書き方（行末のとおり 2026-10-19 に足した）
            logger.opt(exception=caught[0]).warning(f'{f} 扱えない {caught[0]}')  # どこで失敗したか（道筋）も出す（2026-10-19）
```

====

## (9) karimen/ocr/pdf/parse.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

PDF ファイルの中身を、外の部品を使わずに自分で読む「小さな読み手」です。PDF は中身が決まった書き方の文字とデータで並んだファイルなので、その書き方の決まりに沿って、必要な所（ページの一覧・ページの大きさ・ページに置かれた画像のデータ）だけを拾います。拾った物を使って、隣の image.py がスキャン画像を取り出します。

ここで読み方が分からない形に出会ったら、PdfErr という知らせを出します。知らせを受けた ocr/pages.py は、Windows の部品（render.ps1）で PDF を画像に描き直す道に切り替えます。つまり、ここで止まっても読み取りそのものは止まりません。

【PDF の中身の作り（このファイルを読むのに要る分だけ）】

・オブジェクト※：PDF の中身の1つ1つの部品。「12 0 obj …中身… endobj」のように、番号を付けて並んでいる
・辞書※：「<< /Type /Page /MediaBox [0 0 595 842] … >>」のように、「/名前 値」を並べて << >> で囲んだ書き方。部品の性質を書く
・ストリーム※：画像や描き方の命令などの大きなデータ。辞書の後ろの「stream」と「endstream」の間に、たいてい圧縮して入れる。長さは辞書の /Length に書く
・参照（N 0 R）※：「12 0 R」は「12番のオブジェクトを見よ」という意味。値を別のオブジェクトに置いて指すときに使う
・ページの木※：目次の頭（Catalog）→ ページをまとめる枝（/Type /Pages）→ ページ（/Type /Page）と、木の形でページが並ぶ。回転・部品の一覧・大きさは、枝に書いた値を下のページが受け継ぐ（ページに書けばそちらが勝つ）
・追記※：PDF は直すとき、ファイルの後ろに同じ番号のオブジェクトを書き足すことがある。後ろの物が新しい

※ オブジェクト・辞書・ストリーム・参照・ページの木・追記：上のとおり。どれも PDF の決まり（PDF の仕様）の言葉。
※ 正規表現：文字やバイトの並びの「型」を書いて、それに合う所を探す仕組み。このファイルは PDF をバイト列（文字になる前の0〜255の数の並び）のまま扱うので、rb'…' という「バイト列用の正規表現」を使う。
※ 例外（PdfErr）：処理の途中で「これ以上は進めない」と知らせて止める仕組み。呼んだ側が受け止めて、別の道に切り替えられる。

### 開発者向け：中にある物

【定数】

・OBJ：「番号 世代 obj」を探す正規表現（読み込んだときに1回だけ作る）。前が数字でないことも条件にして、「112 0 obj」の途中の「12 0 obj」に合わないようにしている

【クラス PdfErr（例外）】

・意味：このPDFは直接取り出せない形、という知らせ。中身は名前だけ（Exception を受け継いだだけ）
・出す所：このファイル（Pdf の各関数・_objects の結果が空のとき）と image.py（扱えない圧縮・色・置き方など）
・受け止める所：ocr/pages.py の PageReader.load_pages。PdfErr に限らずどんな例外でも受け止め、理由の全文と道筋を「注意」で記録に出してから、Windows の部品の描き直し（render）に切り替える。試験 tests/test_ocr_render_fixes.py が、PdfErr を出したときに描き直しに切り替わり、記録に理由が出ることを確かめている

【関数 _objects(data)】

・入力：PDF のバイト列
・出力：辞書。番号 → [辞書の文字, オブジェクトの中身の全体, データの始まりの位置]。ストリームの無いオブジェクトは [中身の全体, None, None]
・同じ番号が2回出てきたら、後の物で上書き（追記が勝つ）
・副作用：無し
・呼ばれる所：Pdf.__init__

【クラス Pdf】（寿命：PDF 1本を読む間だけ。image.py の pages が PDF ごとに作り、終われば捨てる）

・持つ物：data（PDF のバイト列）、o（_objects の結果。番号 → [辞書の文字, オブジェクトの中身 or None, ストリームの始まりの位置 or None]）
・__init__(data)：オブジェクトを全部拾う。1つも無ければ PdfErr（オブジェクトが無い）
・head(n)：番号 n の辞書の文字（ストリームがあれば、その手前まで）。番号が無いと KeyError（PdfErr ではない）
・val(d, key)：辞書の文字 d から /key の値を、文字のまま返す。<< >> は深さを数えて閉じるまで、[ ] は最初の ] まで、参照は「N 0 R」のまま、名前・数・true・false はその語だけ。無ければ None
・deref(v)：v が参照なら指す先の辞書の文字（前後の空白を除く）。指す先が無ければ PdfErr（参照先が無い）。参照でなければ v のまま、None は None
・ref(v)：v が参照なら指す先の番号、そうでなければ None
・num(d, key, default)：値を小数（float）にして返す。参照ならたどる。無ければ default
・stream(n)：番号 n のストリームの中身を、/Length の長さ分だけ、圧縮されたまま返す。ストリームが無い・長さが無い・長さが合わない（ファイルが途中で切れている等）ときは PdfErr
・pages()：Catalog からページの木をたどり、(ページの番号, 親から受け継いだ /Rotate・/Resources・/MediaBox) の一覧を並び順で返す。Catalog が無い・木の深さが20を超えるときは PdfErr。中の walk は自分で自分を呼んで木を下る
・副作用：どれも無し（読むだけ）
・呼ばれる所：image.py の pages・_image・_ccitt・_content（Pdf の関数をここから呼ぶ）

【関数 _filters(p, d)】

・入力：Pdf の読み手と、辞書の文字
・出力：/Filter（圧縮の形）の名前の一覧（例 [b'FlateDecode']）。無ければ空の一覧
・副作用：無し
・呼ばれる所：image.py の _image・_content（名前が「_」で始まる＝ファイルの中だけで使う印だが、image.py が読み込んで使っている）

### くせ・気を付ける点

・_objects の説明の文は、前は「番号→(辞書の文字列, ストリームの中身 or None)」の2つと書いてあったが、実際に入れるのは [辞書の文字, 中身の全体, データの始まりの位置] の3つ。2026-10-10 に説明の文を実際に合わせた（コードの動きは変えていない）
・val は辞書の文字の中で、最初に見つかった /key を使う。入れ子の辞書の中に同じ名前があると、そちらを拾うことがある。配列は最初の ] までなので、入れ子の配列は途中で切れる
・head(n) は番号が無いと PdfErr ではなく KeyError になる（例：Catalog に Pages が無いとき）。呼んだ側の ocr/pages.py はどんな例外でも描き直しに切り替えるので、結果は同じ

### ［有力だが確認が必要］コードの作りから考えた動き

理由：コードを読んで考えた動きで、その形の実物の PDF を流して確かめていないため。どの場合も、呼んだ側（ocr/pages.py）はどんな例外でも Windows の部品での描き直しに切り替えるので、読み取りは止まらない作り。

・「endobj」は、オブジェクトの始まりから後ろで最初に見つかった物を終わりとみなす。圧縮したデータの中にたまたま同じバイトの並びがあると、中身が途中で切れ、stream() が「長さが合わない」で PdfErr を出す（コードから読める動き。描き直しに切り替わるので読み取りは止まらない）
・PDF の暗号化・オブジェクトをまとめて圧縮する形（オブジェクトストリーム）には対応していない。その形の PDF は Catalog・ページ・データが読めずに PdfErr か別の例外になり、描き直しに回ると考えられる（コードの作りから考えた動きで、実物の PDF では確かめていない）

### コードと1行ずつの解説

全部で 161 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜11行目）

```python
# 説明の文（docstring：ファイルの頭の説明の文字。動く処理ではない）の1行目：PDFの中身（オブジェクト・辞書・ストリーム・ページの木）を読む小さな読み手で、2026-10-09 に image.py から分け、中身は元のまま
"""PDFの中身（オブジェクト・辞書・ストリーム・ページの木）を読む小さな読み手（2026-10-09 image.py から分けた。中身は元のまま）。
# 説明の文の終わり：image.py が、ここで読んだページから画像を取り出す
image.py が、ここで読んだページから画像を取り出す"""

# 正規表現（文字やバイトの並びの「型」で探す仕組み）の部品 re を読み込む
import re
# 型の検査の道具が動くときだけ True になる印 TYPE_CHECKING を読み込む
from typing import TYPE_CHECKING

# 型の検査の道具が読むときだけ、下の行を読む（動かすときは読まないので、動きには関わらない）
if TYPE_CHECKING:
    # 「どんな型でもよい」を表す Any を読み込む（型の書き込みにだけ使う）
    from typing import Any


# PDFの中の「番号 世代 obj」（オブジェクトの始まりの印。例 12 0 obj）を探す型を、先に1回だけ作っておく（rb'…' はバイト列に使う正規表現。(?<![0-9]) は「前が数字でない」、\s+ は空白1個以上、\b は語の切れ目）
OBJ = re.compile(rb'(?<![0-9])(\d+)\s+(\d+)\s+obj\b')
```

【クラス PdfErr（説明文）】（14〜17行目）

```python
# クラス PdfErr の始まり。Python の例外（失敗の知らせ）の Exception を元にした、このPDF専用の知らせの種類
class PdfErr(Exception):
    # 説明の文（docstring）：このPDFは直接取り出せない形、という知らせ。呼んだ側は Windows の描き直しに切り替える
    """このPDFは直接取り出せない形、という知らせ（呼び出し側は Windows の描き直しに切り替える）"""

    # 中身は何も足さない（pass：何もしない、の印。名前だけを持つ知らせ）
    pass
```

【関数 _objects】（20〜42行目）

```python
# 関数 _objects の始まり。PDFのバイト列 data を受け取り、番号 → オブジェクトの中身 の辞書を返す
def _objects(data: bytes) -> 'dict[int, list[Any]]':
    # 説明の文（docstring）：番号→[辞書の文字列, ストリームがあれば中身全体 or None, ストリームの始まりの場所 or None] の3つの組。後に出てくる同じ番号（追記）が勝つ
    """番号→[辞書の文字列, ストリームがあれば中身全体 or None, ストリームの始まりの場所 or None] の3つの組。後に出てくる同じ番号（追記）が勝つ"""
    # 2026-10-10：説明を実際に合わせた（前は「2つの組」と書いていたが、入れているのは3つ）
    # 結果を入れる空の辞書を用意する
    out = {}
    # データの中の「番号 世代 obj」を、頭から1つずつ見つける繰り返し（finditer：型に合う所を1つずつ取り出す）
    for m in OBJ.finditer(data):
        # オブジェクトの番号を整数にする（group(1) は型の1つ目のかっこに合った所）
        num = int(m.group(1))
        # 「obj」の直後の位置を覚える（ここから中身）
        s = m.end()
        # そこから後ろで、最初の「endobj」（オブジェクトの終わりの印）の位置を探す
        e = data.find(b'endobj', s)
        # 見つからなければ（find は無いとき -1 を返す）
        if e < 0:
            # このオブジェクトは飛ばして次へ（continue：繰り返しの残りを飛ばして次に進む）
            continue
        # 「obj」と「endobj」の間を、このオブジェクトの中身として切り出す（data[s:e] は s から e の手前までを取るスライス）
        body = data[s:e]
        # 中身の中で「stream」（画像などのデータが入っている印）の位置を探す
        k = body.find(b'stream')
        # 見つかって、しかもその3バイト前が「end」でない（＝「endstream」の stream ではない）なら
        if k >= 0 and (body[k - 3 : k] != b'end'):
            # 「stream」の手前までを、辞書の文字として取る
            head = body[:k]
            # データの始まりを「stream」の6文字の直後にする
            st = k + 6
            # その直後が改行（\r\n の2バイト）なら
            if body[st : st + 2] == b'\r\n':
                # 改行の2バイトを飛ばす
                st += 2
            # そうでなく改行（\n か \r の1バイト）なら
            elif body[st : st + 1] in (b'\n', b'\r'):
                # 改行の1バイトを飛ばす
                st += 1
            # この番号に [辞書の文字, 中身の全体, データの始まりの位置] を入れる（同じ番号が後でまた出てきたら上書きされる＝後の追記が勝つ）
            out[num] = [head, body, st]
        # 「stream」が無いときは
        else:
            # この番号に [中身の全体, None, None] を入れる（None は「無い」の印）
            out[num] = [body, None, None]
    # 番号 → 中身 の辞書を返す
    return out
```

【クラス Pdf（説明文）】（45〜46行目）

```python
# クラス Pdf の始まり。PDFのバイト列から、番号でオブジェクトを引く読み手
class Pdf:
    # 説明の文（docstring）：PDFのバイト列から、番号でオブジェクトの辞書・ストリームを引く読み手
    """PDFのバイト列から、番号でオブジェクトの辞書・ストリームを引く読み手。"""
```

【クラス Pdf の関数 __init__】（48〜53行目）

```python
    # Pdf を作るときに動く関数（__init__）。PDFのバイト列 data を受け取る
    def __init__(self, data: bytes) -> None:
        # 説明の文（docstring）：PDFのバイト列を受け取り、オブジェクトを全部拾う。1つも無ければ PdfErr
        """PDFのバイト列を受け取り、オブジェクトを全部拾う。1つも無ければ PdfErr"""
        # バイト列を覚えておく
        self.data = data
        # 上の _objects でオブジェクトを全部拾い、番号 → 中身 の辞書を o として覚える
        self.o = _objects(data)
        # 1つも拾えなければ
        if not self.o:
            # 「オブジェクトが無い」として PdfErr を出す（raise：知らせを出して処理を止め、呼んだ側に渡す）
            raise PdfErr('オブジェクトが無い')
```

【クラス Pdf の関数 head】（55〜57行目）

```python
    # 関数 head の始まり。オブジェクトの番号 n を受け取り、辞書の文字を返す
    def head(self, n: int) -> bytes:
        # 説明の文（docstring）：番号 n のオブジェクトの辞書の文字列（ストリームがあれば、その手前まで）
        """番号 n のオブジェクトの辞書の文字列（ストリームがあれば、その手前まで）"""
        # 覚えた辞書から番号 n の組を取り、1つ目（辞書の文字）を返す（番号が無いときは KeyError という例外になる）
        return self.o[n][0]
```

【クラス Pdf の関数 val】（59〜87行目）

```python
    # 関数 val の始まり。辞書の文字 d と名前 key を受け取り、その値を文字（バイト列）のまま返す
    def val(self, d: bytes, key: bytes) -> bytes | None:
        # 説明の文（docstring）：辞書の文字列から key の値（文字列のまま）。参照（N 0 R）はそのまま返す
        """辞書の文字列から key の値（文字列のまま）。参照（N 0 R）はそのまま返す"""
        # 「/名前」の後ろが英数字で続かない（(?![A-Za-z0-9])：後ろに英数字が来ない）所を探し、後ろの空白まで含めて取る。/Width を探して /WidthX に合わないようにする
        m = re.search(rb'/' + key + rb'(?![A-Za-z0-9])\s*', d)
        # 見つからなければ
        if not m:
            # 「無い」の None を返す
            return None
        # 名前の後ろから最後までを、値の候補として取る（d[m.end():] は見つかった所の後ろから最後までのスライス）
        s = d[m.end() :]
        # 値が「<<」（中に辞書が入っている）で始まるなら
        if s.startswith(b'<<'):
            # かっこの深さを0から数える
            depth = 0
            # 見ている位置を0から始める
            i = 0
            # 最後まで1文字ずつ見ていく繰り返し（while：条件が合う間くり返す）
            while i < len(s):
                # その位置が「<<」なら
                if s.startswith(b'<<', i):
                    # 深さを1つ増やす
                    depth += 1
                    # 2文字進む
                    i += 2
                    # 次の位置へ（繰り返しの頭に戻る）
                    continue
                # その位置が「>>」なら
                if s.startswith(b'>>', i):
                    # 深さを1つ減らす
                    depth -= 1
                    # 2文字進む
                    i += 2
                    # 深さが0に戻った（最初の「<<」が閉じた）なら
                    if depth == 0:
                        # そこまでを値として返す
                        return s[:i]
                    # 次の位置へ
                    continue
                # どちらでもなければ1文字進む
                i += 1
            # 最後まで閉じなかったときは、残り全部を返す
            return s
        # 値が「[」（配列）で始まるなら
        if s.startswith(b'['):
            # 最初の「]」までを値として返す（中に配列が入れ子になっている形は考えていない）
            return s[: s.find(b']') + 1]
        # 値が「N 0 R」（別のオブジェクトを指す書き方＝参照）で始まるかを確かめる（re.match は頭から合うかを見る）
        m2 = re.match(rb'(\d+)\s+(\d+)\s+R', s)
        # 参照なら
        if m2:
            # 参照の文字（例 12 0 R）をそのまま返す
            return m2.group(0)
        # そうでなければ、名前（/で始まる語）・数・true・false のどれかで始まるかを確かめる
        m2 = re.match(rb'(/[^\s/<>\[\]()]+|[-+0-9.]+|true|false)', s)
        # 合えばその部分を返し、どれでもなければ None を返す
        return m2.group(1) if m2 else None
```

【クラス Pdf の関数 deref】（89〜99行目）

```python
    # 関数 deref の始まり。値 v が参照なら、指す先の中身に置き換える
    def deref(self, v: bytes | None) -> bytes | None:
        # 説明の文（docstring）：値が参照（N 0 R）なら参照先の辞書の文字列を返す。参照先が無ければ PdfErr。参照でなければ v のまま（None は None）
        """値が参照（N 0 R）なら参照先の辞書の文字列を返す。参照先が無ければ PdfErr。参照でなければ v のまま（None は None）"""
        # 値が無い（None）なら
        if v is None:
            # None のまま返す
            return None
        # 前後の空白を除いた値が、まるごと「N 0 R」の形かを確かめる（fullmatch：全体が型に合うか）
        m = re.fullmatch(rb'(\d+)\s+(\d+)\s+R', v.strip())
        # 参照なら
        if m:
            # 指す先の番号を整数にする
            n = int(m.group(1))
            # その番号のオブジェクトが無ければ
            if n not in self.o:
                # 「参照先が無い」と番号を付けて PdfErr を出す（f'…{n}' は値を埋め込む文字の書き方）
                raise PdfErr(f'参照先が無い {n}')
            # 指す先の辞書の文字を、前後の空白を除いて返す
            return self.o[n][0].strip()
        # 参照でなければ、値をそのまま返す
        return v
```

【クラス Pdf の関数 ref】（101〜104行目）

```python
    # 関数 ref の始まり。値 v が参照なら、指す先の番号を返す
    def ref(self, v: bytes | None) -> int | None:
        # 説明の文（docstring）：値が参照（N 0 R）なら参照先の番号、そうでなければ None
        """値が参照（N 0 R）なら参照先の番号、そうでなければ None"""
        # 値（無ければ空のバイト列）の前後の空白を除き、まるごと「N 0 R」の形かを確かめる
        m = re.fullmatch(rb'(\d+)\s+(\d+)\s+R', (v or b'').strip())
        # 参照なら指す先の番号を整数で返し、そうでなければ None を返す
        return int(m.group(1)) if m else None
```

【クラス Pdf の関数 num】（106〜111行目）

```python
    # 関数 num の始まり。辞書の文字 d・名前 key・無いときの値 default を受け取り、数を返す
    def num(self, d: bytes, key: bytes, default: float | None = None) -> 'Any':
        # 説明の文（docstring）：辞書の文字列 d から key の値を数（float）にして返す（参照ならたどる）。key が無ければ default
        """辞書の文字列 d から key の値を数（float）にして返す（参照ならたどる）。key が無ければ default"""
        # 名前の値を取り、参照なら指す先の中身にする
        v = self.deref(self.val(d, key))
        # 値が無ければ
        if v is None:
            # 無いときの値 default を返す
            return default
        # 値を小数（float）にして返す
        return float(v)
```

【クラス Pdf の関数 stream】（113〜125行目）

```python
    # 関数 stream の始まり。オブジェクトの番号 n を受け取り、データ（ストリーム）の中身を返す
    def stream(self, n: int) -> bytes:
        # 説明の文（docstring）：番号 n のオブジェクトのストリームの中身（/Length の長さ分、圧縮されたまま）。ストリーム・長さが無い、長さが合わないときは PdfErr
        """番号 n のオブジェクトのストリームの中身（/Length の長さ分、圧縮されたまま）。ストリーム・長さが無い、長さが合わないときは PdfErr"""
        # 番号 n の組を、辞書の文字・中身の全体・データの始まりの位置の3つに分けて取る
        head, body, st = self.o[n]
        # データが無いオブジェクトなら
        if body is None:
            # 「ストリームが無い」として PdfErr を出す
            raise PdfErr('ストリームが無い')
        # 辞書から長さ（Length）を数で取る（別のオブジェクトを指していればたどる）
        L = self.num(head, b'Length')
        # 長さが書かれていなければ
        if L is None:
            # 「長さが無い」として PdfErr を出す
            raise PdfErr('長さが無い')
        # 長さを整数にする
        L = int(L)
        # データの始まりから長さの分だけ切り出す
        raw = body[st : st + L]
        # 切り出した長さが書かれた長さと違う（ファイルが途中で切れている等）なら
        if len(raw) != L:
            # 「長さが合わない」として PdfErr を出す
            raise PdfErr('長さが合わない')
        # 圧縮されたままのデータを返す
        return raw
```

【クラス Pdf の関数 pages】（127〜153行目）

```python
    # 関数 pages の始まり。PDFのページを並び順に集めて返す
    def pages(self) -> 'list[tuple[int, dict[bytes, bytes]]]':
        # 説明の文（docstring）：Catalog（PDFの目次の頭）からページの木をたどり、(ページの番号, 親から受け継いだ /Rotate・/Resources・/MediaBox) の一覧を並び順で返す
        """Catalog からページの木をたどり、(ページの番号, 親から受け継いだ /Rotate・/Resources・/MediaBox) の一覧を並び順で返す。"""
        # 辞書に「/Type /Catalog」の印があるオブジェクトの番号を全部集める（内包表記：条件に合う物だけで新しい一覧を作る書き方）
        cat = [n for n, v in self.o.items() if re.search(rb'/Type\s*/Catalog', v[0])]
        # 1つも無ければ
        if not cat:
            # 「Catalogが無い」として PdfErr を出す
            raise PdfErr('Catalogが無い')
        # 一覧の最後の Catalog の Pages（ページの木の根を指す参照）から、根の番号を取る
        root = self.ref(self.val(self.head(cat[-1]), b'Pages'))
        # 見つけたページを入れる空の一覧を用意する
        out = []

        # 関数の中の関数 walk の始まり。木の中の番号 n・親から受け継いだ値 inh・深さ depth（既定0）を受け取り、下をたどる
        def walk(n: 'Any', inh: 'dict[bytes, bytes]', depth: int = 0) -> None:
            # 説明の文（docstring）：ページの木の n から下をたどり、ページを out に足す。inh は親から受け継いだ値（子の値で上書きする）
            """ページの木の n から下をたどり、ページを out に足す。inh は親から受け継いだ値（子の値で上書きする）"""
            # 深さが20を超えたら（木をどこまでも下っていかないための上限）
            if depth > 20:
                # 「ページの木が深すぎる」として PdfErr を出す
                raise PdfErr('ページの木が深すぎる')
            # 番号 n の辞書の文字を取る
            d = self.head(n)
            # 親から受け継いだ値を写して、自分用の辞書にする（親の辞書を書き換えないため）
            inh = dict(inh)
            # 回転（Rotate）・部品の一覧（Resources）・大きさ（MediaBox）の3つの名前を1つずつ見る繰り返し
            for k in (b'Rotate', b'Resources', b'MediaBox'):
                # この辞書でのその名前の値を取る
                v = self.val(d, k)
                # 書いてあれば
                if v is not None:
                    # 受け継いだ値をこの値で上書きする
                    inh[k] = v
            # この辞書が「/Type /Pages」（ページをまとめる枝）なら
            if re.search(rb'/Type\s*/Pages', d):
                # 子の一覧（Kids）を取り、参照なら指す先の中身にする
                kids = self.deref(self.val(d, b'Kids'))
                # 子の一覧の中の「N 0 R」を1つずつ取り出す繰り返し
                for m in re.finditer(rb'(\d+)\s+\d+\s+R', kids or b''):
                    # その子の番号から、深さを1つ増やして同じやり方で下をたどる（自分で自分を呼ぶ書き方）
                    walk(int(m.group(1)), inh, depth + 1)
            # そうでなく「/Type /Page」（ページそのもの。(?![s]) で Pages と区別する）なら
            elif re.search(rb'/Type\s*/Page(?![s])', d):
                # (ページの番号, 受け継いだ値) の組を結果の一覧に足す
                out.append((n, inh))

        # 根の番号から、受け継いだ値は空でたどり始める
        walk(root, {})
        # 並び順に集めたページの一覧を返す
        return out
```

【関数 _filters】（156〜161行目）

```python
# 関数 _filters の始まり。PDFの読み手 p と辞書の文字 d を受け取り、圧縮の形の名前の一覧を返す
def _filters(p: Pdf, d: bytes) -> list[bytes]:
    # 説明の文（docstring）：辞書の文字列 d の /Filter（圧縮の形）の名前の一覧。無ければ空
    """辞書の文字列 d の /Filter（圧縮の形）の名前の一覧。無ければ空"""
    # 辞書の Filter の値を取り、参照なら指す先の中身にする
    f = p.deref(p.val(d, b'Filter'))
    # 書いていなければ
    if f is None:
        # 空の一覧を返す（圧縮なし）
        return []
    # 「/名前」の名前の部分を全部探して一覧で返す（\w+ は英数字の続き。例 [b'FlateDecode']）
    return re.findall(rb'/(\w+)', f)
```

====

## (10) karimen/ocr/reread/__init__.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

「このフォルダ（reread）は、照合※のときに紙をもう一度読み直す部品の置き場」という説明の1行だけが書いてあります。Python では、フォルダに __init__.py があると、そのフォルダを部品のまとまり（パッケージ）として読み込めます。

※ 照合：読み取った文字を選手名簿や前後の行と照らし合わせて、正しいかを確かめる工程（match・judge のフォルダ）。

### 開発者向け：中にある物

・定数・クラス・関数は無い。説明の文（docstring）だけ。副作用なし
・コードから外した、前の説明の文の全文（フォルダの中の3つのファイルの役割と、照合は reader.py から読むこと）は docs/関数ごとの説明_ocr.md の「karimen/ocr/reread/__init__.py」にある

### コードと1行ずつの解説

全部で 1 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜1行目）

```python
# このフォルダの説明の文（docstring：ファイルの頭に書く説明の文字。動く処理ではない）。照合のときに紙を読み直す部品の置き場で、2026-10-10 に ocr フォルダから役割ごとに分けた（中身は変えていない）と書いてある
"""照合のときの読み直しの部品（2026-10-10 ocr フォルダから役割ごとに分けた。中身は変えていない）。"""
```

====

## (11) karimen/ocr/reread/rec.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

照合のときに、紙の一部（整理番号※の欄など）を読み直すための「文字読みの部品」を作るファイルです。部品の作り方と、その部品の細かい調整（読む画像の最低の幅）、それから「読みの確からしさが 0.7 より低い物は手がかりに使わない」という下限の値が入っています。

あわせて、場所探し※を速い OpenVINO※ で行えるかをファイルを読み込んだ瞬間に確かめ、使えないときはその理由と、どこで失敗したかの道筋を覚えておきます。見張りは起動のときにその理由を「注意」として記録に出し（道筋は記録の詳しい方に入れる）、読み取りはふつうの部品で続けます。

※ 整理番号：あっせん表で選手ごとに振られた1〜3桁の番号。現場はこの番号で入力している。
※ 場所探し（検出）：画像の中で文字が書いてある四角い範囲（箱）を見つける処理。見つけた箱の中の字を読むのが「文字読み（認識）」。
※ OpenVINO：Intel の CPU で学習済みのモデルを速く動かす部品。このプログラムでは場所探しに使う。
※ 環境変数：プログラムを起動するときに外から渡せる「名前＝値」の組。ファイルを書き換えずに値を変えられる。

### 開発者向け：中にある物

【定数（読み込んだ瞬間に1回だけ決まり、起動から終わりまで変わらない）】
・RECW：文字読みの最低幅（画素）。環境変数 OCR_RECW_X（設定.json の「照合の読み直しの文字読みの最低幅」から common/config.py が入れる）、無ければ 96。部品の既定 320 は小さな箱を広げすぎて遅い
・DETOV_PROBLEM：照合の読み直しで OpenVINO を使えない理由（使えるなら空）。watch/startup.py が起動のときに読み、空でなければ「照合の読み直しで OpenVINO を使えない」を「注意」で記録に出す（ev は openvino_missing）
・DETOV_TRACE：OpenVINO を使えなかったときの失敗の道筋（どこで失敗したか。後ろから2000字まで。使えるなら空。2026-10-19 に足した）。watch/startup.py が、上の「注意」の記録の詳しい方（trace）に入れる
・_caught：読み込んだときに受け止めた失敗を入れる一覧（このファイルの中だけで使う。失敗が無ければ空）
・_DETOV：場所探しを OpenVINO で行う追加の設定（{"Det.engine_type": EngineType.OPENVINO}）。環境変数 OCR_DET_ENGINE が openvino（既定）でないとき、または openvino を読み込めないときは空。reader.py の Rereader.name_engine が engine.name(_DETOV) に渡す
・RMIN：読みの確からしさの下限 0.7。cell.py の reread_car、match/race_cands.py・page_rows.py・page_missing.py が reader.py 経由または直接使う。似た字の読み違い（A→4、縦線→1 など）は確からしさが低く出るので使わない

【関数】
・_w(e)
　・入力：文字読みの部品（RapidOCR）
　・出力：同じ部品（文字読みに渡す画像の形を [3, 48, RECW] に書き換えた物）
　・副作用：渡された部品の中の値 text_rec.rec_image_shape を書き換える
　・呼ばれる所：make_rec、reader.py の Rereader.name_engine
・make_rec()
　・入力：なし
　・出力：欄の読み直しの部品（ocr/engine.py の rec の設定＝文字読みだけ・4スレッド。最低幅は RECW）
　・副作用：読み取り部品を1つ立ち上げる（重い。数秒かかる）
　・呼ばれる所：reader.py の Rereader.__init__（入口が Rereader を1つだけ作るので、1回だけ呼ばれる）

【読み込んだ瞬間に起きること】
・openvino_guard の読み込みで、OpenVINO の利用状況の送信を止める同意ファイルを書く（watch/startup.py が失敗の理由を記録に出す）
・openvino と rapidocr.EngineType の読み込みを試し、失敗は止めずに受け止めて（try/except ではなく common/catch.py の catch。2026-10-19）、理由を DETOV_PROBLEM に、道筋を DETOV_TRACE に残す

### コードと1行ずつの解説

全部で 39 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜24行目）

```python
# ファイルの説明の文（docstring）の始まり：照合のときの読み直しで使う文字読みの部品と、その小道具を置くファイル。2026-10-09 に reader.py から分けた（中身は元のまま）
"""照合のときの読み直しで使う文字読みの部品と、その小道具（2026-10-09 reader.py から分けた。中身は元のまま）。
# 説明の文の続き：make_rec は欄を読み直す部品を作る（Rereader が1つだけ作って持つ）。_w は文字読みの最低幅をそろえる。RMIN は読みの確からしさの下限
・make_rec：欄の読み直しの部品を作る（照合の読み直しの部品 Rereader が1つだけ作って持つ）。_w：文字読みの最低幅をそろえる。RMIN：読みの確からしさの下限
# 説明の文の続き：向きをそろえた画像を読み出すのはここではなく、PDF1本分の入れ物（common/job.py の PdfJob.color）だと書いてある。ここで説明の文が終わる
・向きをそろえた画像を読むのは、PDF1本の入れ物（common/job.py の PdfJob.color）"""

# os という部品（環境変数やファイルの場所を扱う Python 標準の道具）を読み込む
import os
# traceback（失敗の道筋＝どこで失敗したかの記録を、文字にする Python 標準の道具）を読み込む
import traceback
# openvino_guard を先に読み込む。読み込んだ瞬間に OpenVINO※の利用状況の送信を止める（送信機能が本体をもう1回動かしてメモリが2倍になるのを防ぐ）。noqa は「使っていない読み込み」と検査の道具に言われないための印
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
# 読み取り部品 RapidOCR（画像から文字を読む部品）を使えるように読み込む
from rapidocr import RapidOCR
# 読み取り部品の設定を1か所で決めているファイル（ocr/engine.py）を読み込む
from ocr import engine
# 失敗の受け止めの共通の形（common/catch.py）から catch を読み込む。catch は、記録の部品 loguru の受け止めの仕掛け（logger.catch）を、仕掛け自身の記録を出さない細かさ（0）にして包んだ物で、決めた種類の失敗だけを止めずに受け止める（2026-10-19 try/except の書き方をやめてこの形にした）
from common.catch import catch

# 照合で使う文字読みの最低幅（画素）を決める。環境変数 OCR_RECW_X があればその値、無ければ 96。int(...) は文字の "96" を数の 96 に直す。部品の既定 320 は小さな箱を横に広げすぎて遅いので小さくしている
RECW = int(os.environ.get('OCR_RECW_X', '96'))  # 照合で使う読み取り部品の最低幅（本体と同じ考え方。既定320は小さな箱を広げすぎて遅い）
# 照合の読み直しで OpenVINO を使えないときの理由を入れておく文字。まずは空（＝問題なし）にしておく
DETOV_PROBLEM = ''
# 使えなかったときの失敗の道筋（どこで失敗したか）を入れておく文字。まずは空にしておく。行末のとおり、見張りが起動の記録の詳しい方に出す（2026-10-19 に足した）
DETOV_TRACE = ''  # 使えなかったときの道筋（起動の記録の詳しい方に出す。2026-10-19）
# 受け止めた失敗を入れる一覧 _caught を空で作る（BaseException は、どんな失敗の知らせも入る型。頭の _ はこのファイルの中だけで使う印）
_caught: list[BaseException] = []
# 場所探しを OpenVINO で行う設定を、部品が入っていれば作る。字下げの中でどんな種類の失敗（Exception）が起きても、止めずに受け止めて _caught に足し（_caught.append は一覧に1つ足す関数）、with の外の次の行へ進む（with は中の処理の前後に決まった動きを付ける書き方）。行末のとおり 2026-10-19 に try/except の書き方をやめてこの形にした
with catch(Exception, _caught.append):  # 場所探しはOpenVINO（入っていれば）。読み取り本体と同じ。2026-10-19 try/except をなくす（精髄 04 I15）
    # 読み取り部品の中から「どの計算の道具で動かすか」を表す名前の一覧（EngineType）を読み込む
    from rapidocr import EngineType
    # openvino の部品そのものを読み込んでみる。入っていなければここで失敗し、受け止められて with の外へ進む
    import openvino  # noqa

    # 環境変数 OCR_DET_ENGINE（無ければ openvino）が openvino なら、場所探しを OpenVINO で行う設定の辞書（{名前: 値} の組）を作る。違えば空の辞書にする（1行の if … else … の書き方）
    _DETOV = {"Det.engine_type": EngineType.OPENVINO} if os.environ.get('OCR_DET_ENGINE', 'openvino') == 'openvino' else {}
# 上の3行のどこかで失敗を受け止めていたら（_caught が空でなければ）
if _caught:
    # 場所探しの追加の設定は空にする（ふつうの部品で場所探しをする。読み取りは続ける）
    _DETOV = {}
    # 使えない理由を「失敗の種類の名前: 中身」の文字にして残す（_caught[0] は受け止めた最初の失敗。f'…{…}…' は {} の中の値を文字に埋め込む書き方）。見張りの起動のときにこれを「注意」として記録に出す
    DETOV_PROBLEM = f'{type(_caught[0]).__name__}: {_caught[0]}'
    # 受け止めた失敗の道筋を文字にして残す。traceback.format_exception は失敗の道筋を行ごとの文字の一覧にする関数、''.join(…) はそれを1つの文字につなぐ書き方、[-2000:] は後ろから2000字だけを取り出す書き方（長すぎないように）
    DETOV_TRACE = ''.join(traceback.format_exception(_caught[0]))[-2000:]
```

【関数 _w】（27〜30行目）

```python
# 関数 _w の始まり。文字読みの部品 e を受け取り、同じ部品を返す
def _w(e: RapidOCR) -> RapidOCR:
    # 説明の文（docstring）：文字読みの部品の最低幅を RECW にそろえ、同じ部品を返す（部品の既定 320 は小さな箱を広げすぎて遅い）
    """文字読みの部品の最低幅を RECW にそろえ、同じ部品を返す（部品の既定320は小さな箱を広げすぎて遅い）"""
    # 文字読みに渡す画像の形を [色の数3, 高さ48, 最低幅 RECW] に書き換える。部品の中の値を直接変えている
    e.text_rec.rec_image_shape = [3, 48, RECW]
    # 書き換えた同じ部品を返す
    return e
```

【関数 make_rec】（33〜35行目）

```python
# 関数 make_rec の始まり。欄を読み直すための文字読みの部品を作って返す
def make_rec() -> RapidOCR:
    # 説明の文（docstring）：欄の読み直しの部品を作る。設定は ocr/engine.py の1か所で決める（2026-10-08）
    """欄の読み直しの部品を作る。設定は ocr/engine.py の1か所で決める（2026-10-08）"""
    # engine.rec() の設定（文字読みだけ・4スレッド）で RapidOCR を立ち上げ、_w で最低幅をそろえてから返す。立ち上げは重いので、Rereader が1回だけ呼ぶ
    return _w(RapidOCR(params=engine.rec()))
```

【定数 RMIN】（38〜39行目）

```python
# レース番号の手がかりに使う読みの確からしさの下限。似た字の読み違い（A→4、縦線→1 など）は確からしさが低く出るので使わない
# 読みの確からしさの下限を 0.7 に決める。照合（match・judge）や車番の読み直しが、これより低い読みを使わない
RMIN = 0.7
```

====

## (12) karimen/ocr/reread/cell.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

ページ全体を読んだときに読み違えやすい3つの欄を、その欄だけ切り抜いて「別の読み方」でもう一度読むファイルです。同じ紙を違う切り抜き方で読むので、もう1人の読み手として、ページ全体の読みと答えが合うかを照合で比べられます。2026-10-17 から、車の列のマスの中で数字がある場所を探す関数（car_digit_box）もここに置いています（読むのは reread_car）。

・整理番号の欄（reread_digits）：整理番号として拾った数字の箱のまわりを切り抜き、数字の大きさの字だけを残して読む
・車番※の欄（reread_car）：大きな車番の数字の箱だけを切り抜いて読む。枠番と車番が1つの箱に入ったとき（例「44」）は右半分を読む
・車の列のマスの数字の場所（car_digit_box）：ページ全体の読みで車番の箱が見つからない行のために、その行の「車」の列のマス（上下の横線のあいだ）を画像から探し、マスの中の数字を囲む箱を作る。読みは reread_car がする（2026-10-17）
・整理番号の枠（read_cell）：枠の罫線を消して数字だけを残し、「詰めて並べた1枚」と「1字ずつ」の2通りで読む

※ 車番：レースで選手が付ける番号（1〜9）。
※ 白黒にする（二値化）：画像の点を、明るさの境目より明るいか暗いかで白か黒の2つに分けること。境目は OTSU（大津の方法）で画像ごとに自動で決める。
※ かたまり（連結成分）：白黒にした画像で、黒い点（このファイルでは反転して白い点）が上下左右につながった1つの集まり。1つの字はふつう1つのかたまりになる。
※ NFKC：全角の数字を半角にするなど、見た目が同じ文字を1つの形にそろえる決まり。
※ 文字読みだけ（use_det=False）：場所探しをせず、渡した画像全体を1行の文字として読む呼び方。

### 開発者向け：中にある物

クラスは無い。定数は car_digit_box が使う9つ（CELL_SEARCH・CELL_NO_LINE・HLINE_LEN・VLINE_LEN・DIGIT_MIN_H・DIGIT_MAX・NEAR_Y・NEAR_X・NOISE_AREA。ファイルの頭。意味は下の「コードと1行ずつの解説」。2026-10-17）。読み込んでから終わりまで書き換えない。関数4つは、どれも「読むだけ」で副作用は無い（画像も入れ物も書き換えない。部品を呼ぶだけ）。部品 eng は Rereader.rec（rec.py の make_rec で作った、文字読みだけの部品）を呼ぶ側から受け取る。

【reread_digits(eng, g, grp, ax, ah)】
・入力：eng＝欄の読み直しの部品、g＝向きをそろえたページのグレー画像、grp＝整理番号として1つにまとめた数字の箱の組、ax＝その行の目印（登録番号＋期）の箱の左端、ah＝そのページの字の高さ（目印の箱の高さの中央値）
・出力：読み直した数字だけの文字（読めなければ空）
・やり方：組の高さの真ん中から上下0.9字ずつ、左は3字分・右は1.5字分（目印の手前まで）を切り抜く → 白黒 → 高さ0.4〜1.5字・幅1.5字未満・中心から半字以内のかたまりだけ残す → 元の箱に重なるかたまりから左右へ、間が1.3字以内の物だけつなぐ → 白地に黒で描き直し、余白15画素を付けて読む
・呼ばれる所：match/page_rows.py（2回目の読み seiri2。1回目と違えば「2回の読みが違う」として扱われる）

【reread_car(eng, g, item, ah)】
・入力：item＝車番の欄として見つかった箱（左の大きな数字）。ほかは上と同じ
・出力：車番1字（1〜9）。読めない・確からしさが RMIN（0.7）未満・最後の字が1〜9でないときは空
・やり方：箱を切り抜く（幅が高さの0.9倍より大きければ右半分）→ 余白20画素 → 高さ96画素にそろえて読む
・呼ばれる所：match/page_rows.py（車番の読みが並び順と違う・読めないときだけ。2026-10-17 から、car_digit_box が作った車の列のマスの箱を渡す呼び方も足した）

【car_digit_box(g, xa, xb, ya, pitch, h)】（2026-10-17 足した）
・入力：g＝向きをそろえたページのグレー画像、xa・xb＝車の列の左右（呼ぶ側で列の幅の0.3倍ずつ広げた物）、ya＝その行の目印の縦の真ん中、pitch＝行の間隔、h＝そのページの車番の数字の高さ
・出力：マスの中の数字を囲む箱（読み取りの箱と同じ形の辞書。'box' だけ）。見つからなければ None
・やり方：目印の上下1.2行を切り抜く → 白黒 → 列の幅の0.8倍以上続く横線と、数字の高さの1.5倍以上続く縦線を取り出す → 目印のすぐ上の横線とすぐ下の横線のあいだをマスにする（横線が無ければ目印の上下0.6行）→ 線を消し、高さ0.5〜1.5字・幅1.5字未満のかたまりのうち面積のいちばん大きい物を芯にする → 芯のまわり（上下0.3字・左右0.4字）に入るかたまりだけ足して囲む
・呼ばれる所：match/page_rows.py の car_cell（車の列に箱が無い・読み直しても並び順と違う行だけ）。ほかの3つと違い、照合は reader.py を通さず cell.py から直接読み込む（from ocr.reread.cell import car_digit_box）

【read_cell(eng, g, xa, xb, ycen, ah)】
・入力：xa・xb＝整理番号の枠の左右、ycen＝行の縦の中心。ほかは上と同じ
・出力：(A, B, 字の数)。A＝かたまりを詰めて並べた1枚の読み、B＝1字ずつの読みをつないだ物。どちらも1〜3桁の数字でなければ空、頭の0は取る。かたまりが4つ以上なら ('', '', 数)
・やり方：切り抜き → 白黒 → 縦横に1.6字以上続く線（罫線）を消す → 高さ0.33〜1.4字・幅0.08〜1.2字・中心から0.45字以内・面積が字の高さの2乗の0.025倍超・上下の端に触れない、の全部に合うかたまりだけ残す → 右端のかたまりから左へ、上端と下端が0.2字以内でそろい、間が1.6字以内の物だけつなぐ → 実際の数字の高さから余白と高さを決めて2通りで読む
・中の関数 comp_img(k)：かたまり k だけを黒にした画像。中の関数 rec(img)：余白10画素を付けて文字読みだけで読む
・呼ばれる所：match/page_rows.py（各行の _cell に入れる）

### くせ・気を付ける点

・前からある3つの関数の数字（0.9字・1.3字・1.6字・0.025 など）はどれも、名前の付いた定数ではなく式の中にそのまま書いてある（2026-10-17 に足した car_digit_box の数字は、ファイルの頭で名前を付けた）。コードのコメントによれば、どれも実際の紙（防府・松山・小松島・大宮・松阪 など）で読み違えた例から決めた値で、変えると読みが変わる
・画像 g が None（向きをそろえた画像が無い）のときの動きは、呼ぶ側（match/page_loop.py）で例外になり、そのページは人が打つ扱いになる（docs/開発の決まりと手順.md の「問題点」にある）

### コードと1行ずつの解説

全部で 197 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜14行目）

```python
# ファイルの説明の文（docstring）の始まり：整理番号・車番・整理番号の枠を、欄ごとに切り抜いて読み直すファイル。2026-10-09 に reader.py から分けた（中身は元のまま）
"""整理番号・車番・整理番号の枠を、欄ごとに切り抜いて読み直す（2026-10-09 reader.py から分けた。中身は元のまま）。
# 説明の文の続き：eng は欄を読み直す部品（Rereader.rec）で、呼ぶ側から受け取る。ここで説明の文が終わる
eng：欄の読み直しの部品（Rereader.rec）。呼ぶ側から受け取る"""

# re（正規表現※の道具。文字の並びの型で探したり消したりする）を読み込む
import re
# unicodedata（全角・半角などの文字の形をそろえる道具）を読み込む
import unicodedata
# cv2（OpenCV※。画像を切る・白黒にする・大きさを変える道具）を読み込む
import cv2
# numpy（数の表をまとめて計算する道具。画像はこの表で持つ）を np という短い名前で読み込む
import numpy as np
# 箱（読み取りで見つかった文字の四角）の縦の真ん中・左の端・右の端を出す小道具を読み込む（common/text.py。照合と共通）
from common.text import box_center_y, box_left, box_right
# 読みの確からしさの下限 RMIN（0.7）を rec.py から読み込む
from ocr.reread.rec import RMIN
# TYPE_CHECKING を読み込む。型の検査の道具が読むときだけ True になり、動かすときは False になる印
from typing import TYPE_CHECKING

# 型の検査のときだけ、下の2行を読み込む（動かすときは読み込まないので軽い）
if TYPE_CHECKING:
    # 型の名前 Any（どんな型でもよい、の意味）を読み込む（型の検査用）
    from typing import Any
    # 型の名前 RapidOCR を読み込む（型の検査用。動かすときは読み込まない）
    from rapidocr import RapidOCR
```

【車の列のマスを探す数（定数）】（17〜24行目。2026-10-17 足した）

```python
# ここから8行は car_digit_box が使う数。1行目は見出しのコメント（車の列のマスの数字を囲む関数で使う）
# 車の列のマスの数字を囲む（car_digit_box。2026-10-17）
# 横線を探す上下の範囲に名前を付ける（行末のとおり、目印から行の間隔の1.2倍まで）
CELL_SEARCH = 1.2  # 横線を探す上下の範囲（目印から、行の間隔の何倍まで）
# 横線が見つからないときのマスの上下に名前を付ける（目印から行の間隔の0.6倍まで）
CELL_NO_LINE = 0.6  # 横線が見つからないときのマスの上下（目印から、行の間隔の何倍まで）
# 横線とみなす長さに名前を付ける（探す帯の幅の0.8倍以上）
HLINE_LEN = 0.8  # 横線とみなす長さ（探す帯の幅の何倍以上か）
# 縦線とみなす長さに名前を付ける（車番の数字の高さの1.5倍以上。数字の縦棒を線と取り違えない）
VLINE_LEN = 1.5  # 縦線とみなす長さ（車番の数字の高さの何倍以上か。数字の縦棒を線と取り違えない）
# 数字のかたまりの高さの下限（0.5倍）と、高さ・幅の上限（1.5倍）に名前を付ける（左の2つの名前に右の2つの値を順に入れる書き方）
DIGIT_MIN_H, DIGIT_MAX = 0.5, 1.5  # 数字のかたまりの高さの下限・高さと幅の上限（車番の数字の高さの何倍か）
# 芯のかたまりにつなぐ範囲に名前を付ける（上下0.3倍・左右0.4倍）
NEAR_Y, NEAR_X = 0.3, 0.4  # 芯のかたまりにつなぐ範囲（上下・左右。車番の数字の高さの何倍か）
# つながないごみの点の面積の上限に名前を付ける（車番の数字の高さの2乗の0.002倍）
NOISE_AREA = 0.002  # つながないごみの点の面積の上限（車番の数字の高さの2乗の何倍か）
```

【関数 reread_digits】（27〜62行目）

```python
# 関数 reread_digits の始まり。部品 eng・ページのグレー画像 g・整理番号として拾った箱の組 grp・目印（登録番号＋期）の箱の左端 ax・字の高さ ah を受け取り、読み直した数字の文字を返す
def reread_digits(eng: 'RapidOCR', g: np.ndarray, grp: 'list[dict[str, Any]]', ax: float, ah: float) -> str:
    # 説明の文（docstring）：整理番号の箱のまわりを切り抜き、白黒にして数字の大きさの字だけ残し、文字認識だけ（場所探しなし）で読み直す
    """整理番号の箱のまわりを切り抜き、白黒にして数字の大きさの字だけ残し、文字認識だけで読み直す"""
    # 組の箱の縦の真ん中を平均して、切り抜きの縦の中心にする（sum(… for i in grp) は組の箱を1つずつ足していく書き方）
    yc_ = sum(box_center_y(i) for i in grp) / len(grp)
    # 切り抜く上端と下端を決める（中心から字の高さの0.9倍ずつ上下。上端は0より小さくしない）。int は小数を切り捨てて整数にする
    ya, yb = int(max(0, yc_ - 0.9 * ah)), int(yc_ + 0.9 * ah)
    # 切り抜く左端と右端を決める（左は組のいちばん左から字3つ分左、右は組のいちばん右から1.5字分右。ただし目印の箱の左端より手前で止める）
    xa, xb = int(max(0, min(box_left(i) for i in grp) - 3 * ah)), int(min(ax - 0.05 * ah, max(box_right(i) for i in grp) + 1.5 * ah))
    # 切り抜きが幅か高さで5画素に満たないときは
    if xb - xa < 5 or yb - ya < 5:
        # 読めないので空の文字を返す
        return ''
    # ページの画像から、その範囲を切り抜く（g[上:下, 左:右] は表の一部分を取り出す書き方）
    c = g[ya:yb, xa:xb]
    # 切り抜きを白黒にする。OTSU は明るさの境目を自動で決めるやり方、INV は字を白・地を黒に反転する指定。[1] は返ってきた2つのうち画像のほうを取る
    bw = cv2.threshold(c, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # 白い点がつながったかたまりを数える。n＝かたまりの数（0番は地）、lab＝画素ごとのかたまりの番号、st＝かたまりごとの[左, 上, 幅, 高さ, 面積]、cen＝かたまりの重心
    n, lab, st, cen = cv2.connectedComponentsWithStats(bw)
    # 数字の大きさのかたまりだけを残す（高さが字の0.4〜1.5倍・幅が1.5倍未満・重心が中心から半字以内）。[k for k in … if …] は条件に合う物だけを集めて一覧を作る書き方（内包表記）
    keep = [k for k in range(1, n) if 0.4 * ah < st[k, 3] < 1.5 * ah and st[k, 2] < 1.5 * ah and abs(cen[k][1] - (yc_ - ya)) < 0.5 * ah]
    # 残ったかたまりが1つも無ければ
    if not keep:
        # 空の文字を返す
        return ''
    # 残したかたまりを左から順に並べる（lambda k: st[k, 0] は「かたまり k の左端」を並べ替えの基準にする小さな関数）
    keep.sort(key=lambda k: st[k, 0])
    # 元の箱に重なるかたまりから左右へ、間が1.3字以内のものだけをつなぐ
    # 元の箱の左端・右端を、切り抜きの中の座標に直す（切り抜きの左端 xa を引く）
    gx0, gx1 = min(box_left(i) for i in grp) - xa, max(box_right(i) for i in grp) - xa
    # 元の箱と横で重なるかたまり（芯になるかたまり）だけを集める
    core = [k for k in keep if st[k, 0] + st[k, 2] > gx0 and st[k, 0] < gx1]
    # 芯が1つも無ければ
    if not core:
        # 空の文字を返す
        return ''
    # 芯のいちばん左といちばん右が、並べた一覧の何番目かを調べる
    lo, hi = keep.index(core[0]), keep.index(core[-1])
    # 芯の左隣のかたまりとの間が1.3字より狭いあいだは、左へ1つずつ広げる（while は条件が成り立つ間くり返す）
    while lo > 0 and st[keep[lo], 0] - (st[keep[lo - 1], 0] + st[keep[lo - 1], 2]) < 1.3 * ah:
        # 左へ1つ広げる
        lo -= 1
    # 同じように、芯の右隣のかたまりとの間が1.3字より狭いあいだは、右へ広げる
    while hi < len(keep) - 1 and st[keep[hi + 1], 0] - (st[keep[hi], 0] + st[keep[hi], 2]) < 1.3 * ah:
        # 右へ1つ広げる
        hi += 1
    # つないだ範囲のかたまりを取り出す（keep[lo : hi + 1] は lo 番目から hi 番目までを取り出す書き方）
    sel = keep[lo : hi + 1]
    # 切り抜きと同じ大きさの真っ白な画像を作る（255 は白）
    m = np.full_like(bw, 255)
    # つないだかたまりを1つずつ
    for k in sel:
        # そのかたまりの画素だけを黒（0）で描く（lab == k は「かたまり番号が k の画素」を選ぶ書き方）
        m[lab == k] = 0
    # 描いたかたまり全体の左端を求める
    X0 = min(st[k, 0] for k in sel)
    # 右端を求める（左＋幅のいちばん大きい物）
    X1 = max(st[k, 0] + st[k, 2] for k in sel)
    # 上端を求める
    Y0 = min(st[k, 1] for k in sel)
    # 下端を求める（上＋高さのいちばん大きい物）
    Y1 = max(st[k, 1] + st[k, 3] for k in sel)
    # 描いた範囲を切り出し、まわりに白い余白を15画素ずつ付ける（読み取り部品は余白のある画像のほうが読みやすい）
    crop = cv2.copyMakeBorder(m[Y0:Y1, X0:X1], 15, 15, 15, 15, cv2.BORDER_CONSTANT, value=255)
    # 白黒の1色の画像を3色（BGR）の形に直し、場所探しも向きの判定もせず、文字読みだけで読む
    r = eng(cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False, use_rec=True)
    # 読めた文字があれば最初の1つを NFKC（全角の数字を半角にするなど、文字の形をそろえるやり方）でそろえ、無ければ空にする。行末の pyright: ignore は型の検査の道具への印
    t = unicodedata.normalize('NFKC', r.txts[0]) if r.txts else ''  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
    # 数字以外の字を全部消して返す（re.sub(r'\D', '', t) は「数字でない字」を空に置き換える正規表現）
    return re.sub(r'\D', '', t)
```

【関数 reread_car】（65〜82行目）

```python
# 関数 reread_car の始まり。部品 eng・ページのグレー画像 g・車番の欄として見つかった箱 item・字の高さ ah を受け取り、読み直した車番（1字）を返す
def reread_car(eng: 'RapidOCR', g: np.ndarray, item: 'dict[str, Any]', ah: float) -> str:
    # 説明の文（docstring）：車番の欄（左の大きな数字）を読み直す（2026-10-04）。見つかった欄をそのまま切り抜き（2字並びなら右半分＝車番）
    """車番の欄（左の大きな数字）を読み直す（2026-10-04）。見つかった欄をそのまま切り抜き（2字並びなら右半分＝車番）、
    # 説明の文の続き：白い余白を付けて文字認識だけで読む。ページ全体の読みとは切り抜き方が違うので、もう1人の読み手になる。読めなければ空を返す
    白い余白を付けて文字認識だけで読む。ページ全体の読みとは切り抜き方が違うので、もう1人の読み手になる。読めなければ空"""
    # 箱の4つの角の横の位置（x）を集める
    xs = [p[0] for p in item['box']]
    # 箱の4つの角の縦の位置（y）を集める
    ys = [p[1] for p in item['box']]
    # 箱の左・右・上・下を整数で求める（左と上は0より小さくしない）。左辺の4つの名前に右辺の4つの値を順に入れる書き方
    x0_, x1_, y0_, y1_ = int(max(0, min(xs))), int(max(xs)), int(max(0, min(ys))), int(max(ys))
    # 箱の幅が高さの0.9倍より大きい（＝2字が並んでいる）なら
    if x1_ - x0_ > 0.9 * (y1_ - y0_):
        # 左端を箱の真ん中に動かし、右半分だけを使う（「44」のように枠番と車番が1つの箱に入ったとき、右が車番）。// は割り算の答えを整数に切り捨てる
        x0_ = (x0_ + x1_) // 2  # 「44」のように枠番と車番が1つの箱：右が車番
    # ページの画像から箱の範囲を切り抜く
    c = g[y0_:y1_, x0_:x1_]
    # 切り抜きが空か、高さ5画素未満か、幅3画素未満なら
    if c.size == 0 or c.shape[0] < 5 or c.shape[1] < 3:
        # 読めないので空を返す
        return ''
    # まわりに白い余白を20画素ずつ付ける
    c = cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    # 高さが96画素になるように、縦横の比を保って大きさを変える（幅は最低8画素）
    c = cv2.resize(c, (max(8, int(c.shape[1] * 96 / c.shape[0])), 96), interpolation=cv2.INTER_AREA)
    # 3色の形に直し、文字読みだけで読む
    r = eng(cv2.cvtColor(c, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False, use_rec=True)
    # 読めた文字が無いか、確からしさが RMIN（0.7）より低いなら
    if not r.txts or (r.scores and r.scores[0] < RMIN):  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
        # 使わずに空を返す
        return ''
    # 読めた文字の形をそろえ（NFKC）、数字以外の字を消す
    t = re.sub(r'\D', '', unicodedata.normalize('NFKC', r.txts[0]))  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
    # 残った数字の最後の1字が1〜9なら車番として返し、そうでなければ空を返す（t[-1] は文字の最後の1字）
    return t[-1] if t and t[-1] in '123456789' else ''
```

【関数 car_digit_box】（85〜124行目。2026-10-17 足した）

```python
# 関数 car_digit_box の始まり。グレー画像 g・車の列の左右 xa・xb・目印の縦の真ん中 ya・行の間隔 pitch・車番の数字の高さ h を受け取り、マスの中の数字を囲む箱（無ければ None）を返す
def car_digit_box(g: np.ndarray, xa: float, xb: float, ya: float, pitch: float, h: float) -> 'dict[str, Any] | None':
    # 説明の文（docstring）の1行目：車の列の、目印の高さ ya の行のマスの中の数字を囲む箱を返す。pitch は行の間隔、h は車番の数字の高さ
    """車の列（左右 xa〜xb）の、目印の高さ ya の行のマスの中の数字を囲む箱を返す（2026-10-17）。pitch：行の間隔、h：車番の数字の高さ。
    # 説明の文の2行目：マスは、目印の上と下のいちばん近い横線のあいだ（枠・車の列は格子で、横線のあいだの1行が1人の選手）。横線が無ければ目印の上下 CELL_NO_LINE 行
    マスは、目印の上と下にあるいちばん近い横線のあいだ（枠・車の列は格子で、横線のあいだの1行が1人の選手）。横線が無ければ目印の上下 CELL_NO_LINE 行。
    # 説明の文の3行目：マスの中の線を消し、数字の大きさのかたまりを囲む（ほかの読み直しと同じやり方）。見つからなければ None
    マスの中の線を消し、数字の大きさのかたまり（高さ DIGIT_MIN_H〜DIGIT_MAX 字）を囲む（reread_digits・read_cell と同じやり方）。見つからなければ None。
    # 説明の文の4行目：上下を決まったずれで切ると、選手の欄の高さが行ごとに違う紙で数字を切り、読み違えた（松阪 10/1 4R）。ここで説明の文が終わる
    （上下を「目印＋決まったずれ」で切ると、選手の欄の高さが行ごとに違う紙（松阪 10/1 4R）で数字を切り、「7」を「1」と読んだ）"""
    # 左右を整数にする（左は0より小さくしない）
    xa, xb = int(max(0, xa)), int(xb)
    # 切り抜く上端と下端を、目印の上下 CELL_SEARCH（1.2）行ずつにする（画像の上の端・下の端からはみ出さない）
    ya0, yb0 = int(max(0, ya - CELL_SEARCH * pitch)), int(min(g.shape[0], ya + CELL_SEARCH * pitch))
    # 切り抜きが幅か高さで5画素に満たないときは
    if xb - xa < 5 or yb0 - ya0 < 5:
        # 見つからないとして None を返す
        return None
    # 切り抜きを白黒にする（字と線を白・地を黒に反転。境目は OTSU で自動）
    bw = cv2.threshold(g[ya0:yb0, xa:xb], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # 横に列の幅の HLINE_LEN（0.8）倍以上続く線（横線）だけを取り出す（OPEN は、その形より小さい物を消す処理。最低3画素）
    hl = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(HLINE_LEN * (xb - xa))), 1)))
    # 縦に数字の高さの VLINE_LEN（1.5）倍以上続く線（縦線）だけを取り出す
    vl = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(3, int(VLINE_LEN * h)))))
    # 横線のある行（切り抜きの中の縦の位置）を集める。hl.max(axis=1) は行ごとの最大の値で、0でない行が横線のある行
    rows = np.nonzero(hl.max(axis=1))[0]
    # 目印より上の横線と、下の横線に分ける（ya - ya0 は切り抜きの中の目印の縦の位置）
    up, down = rows[rows < ya - ya0], rows[rows > ya - ya0]
    # マスの上端：目印のすぐ上の横線の1画素下。無ければ目印の CELL_NO_LINE（0.6）行上
    top = int(up.max()) + 1 if len(up) else int(max(0, ya - CELL_NO_LINE * pitch - ya0))
    # マスの下端：目印のすぐ下の横線。無ければ目印の CELL_NO_LINE 行下（画像の下の端まで）
    bot = int(down.min()) if len(down) else int(min(yb0, ya + CELL_NO_LINE * pitch) - ya0)
    # マスの高さが5画素に満たないときは
    if bot - top < 5:
        # 見つからないとして None を返す
        return None
    # 横線と縦線を消し、マスの上端〜下端だけを取り出す（行末の pyright: ignore は型の検査の道具への印）
    cell = cv2.subtract(bw, hl | vl)[top:bot]  # pyright: ignore[reportOperatorIssue]  OpenCV の型の定義に | が無い
    # 残った白い点のかたまりを数える（数・番号の画像・[左, 上, 幅, 高さ, 面積]・重心）
    n, lab, st, cen = cv2.connectedComponentsWithStats(cell)
    # 数字の大きさのかたまり（高さが数字の DIGIT_MIN_H〜DIGIT_MAX（0.5〜1.5）倍・幅が DIGIT_MAX 倍未満）だけを集める（0番は地なので除く）
    big = [k for k in range(1, n) if DIGIT_MIN_H * h < st[k, 3] < DIGIT_MAX * h and st[k, 2] < DIGIT_MAX * h]
    # 1つも無ければ
    if not big:
        # 見つからないとして None を返す
        return None
    # いちばん大きな数字のかたまりを芯にし、芯のまわり（上下 NEAR_Y 字・左右 NEAR_X 字）に入るかたまりだけ足す（FAX で「7」の横棒と縦棒が
    # 離れて写る。reread_digits と同じく、元のかたまりから近い物だけつなぐ）。離れた線の切れ端は足さない
    # 面積（st[k, 4]）のいちばん大きいかたまりを芯にする
    core = max(big, key=lambda k: st[k, 4])
    # 芯の左・上・右・下を覚える
    cx0, cy0, cx1, cy1 = st[core, 0], st[core, 1], st[core, 0] + st[core, 2], st[core, 1] + st[core, 3]
    # 足すかたまりの一覧を作る（ここから10行で1つの式）
    keep = [
        # かたまりの番号 k を
        k
        # 1番から順に調べる
        for k in range(1, n)
        # 面積が数字の高さの2乗の NOISE_AREA（0.002）倍より大きく（点のような汚れは足さない）
        if st[k, 4] > NOISE_AREA * h * h
        # 左の端が、芯の右の端＋NEAR_X（0.4）字より左で
        and st[k, 0] < cx1 + NEAR_X * h
        # 右の端が、芯の左の端−NEAR_X 字より右で
        and st[k, 0] + st[k, 2] > cx0 - NEAR_X * h
        # 上の端が、芯の下の端＋NEAR_Y（0.3）字より上で
        and st[k, 1] < cy1 + NEAR_Y * h
        # 下の端が、芯の上の端−NEAR_Y 字より下で
        and st[k, 1] + st[k, 3] > cy0 - NEAR_Y * h
        # 高さが数字の DIGIT_MAX（1.5）倍未満の物
        and st[k, 3] < DIGIT_MAX * h
    # 一覧を閉じる
    ]
    # 足したかたまり全体の左端と右端を、ページの座標に直して求める（切り抜きの左端 xa を足す）
    x0, x1 = xa + min(st[k, 0] for k in keep), xa + max(st[k, 0] + st[k, 2] for k in keep)
    # 上端と下端を、ページの座標に直して求める（切り抜きの上端 ya0 とマスの上端 top を足す）
    y0, y1 = ya0 + top + min(st[k, 1] for k in keep), ya0 + top + max(st[k, 1] + st[k, 3] for k in keep)
    # 読み取りの箱と同じ形（4つの角）の辞書にして返す（reread_car がこの 'box' を切り抜いて読む）
    return dict(box=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
```

【関数 read_cell】（127〜197行目）

```python
# 関数 read_cell の始まり。部品 eng・グレー画像 g・枠の左右 xa・xb・行の縦の中心 ycen・字の高さ ah を受け取り、(つないで読んだ数字, 1字ずつ読んだ数字, 字の数) を返す
def read_cell(eng: 'RapidOCR', g: np.ndarray, xa: float, xb: float, ycen: float, ah: float) -> tuple[str, str, int]:
    # 説明の文（docstring）：整理番号の枠を切り抜き、罫線を消して数字の大きさのかたまりだけ残し、2通りで読む
    """整理番号の枠を切り抜き、罫線を消して数字の大きさのかたまりだけ残し、2通りで読む。
    # 説明の文の続き：A＝かたまりを詰めて並べた1枚を読む、B＝かたまりを1字ずつ読む。両方の結果と字数を返す
    A：かたまりを詰めて並べた1枚を読む　B：かたまりを1字ずつ読む。両方の結果と字数を返す"""
    # 切り抜く上端と下端を決める（行の中心から字の高さの0.9倍ずつ。上端は0より小さくしない）
    ya, yb = int(max(0, ycen - 0.9 * ah)), int(ycen + 0.9 * ah)
    # 左右の端を整数にする（左は0より小さくしない）
    xa, xb = int(max(0, xa)), int(xb)
    # 切り抜きが幅か高さで5画素に満たないときは
    if xb - xa < 5 or yb - ya < 5:
        # 空・空・0字を返す
        return '', '', 0
    # ページの画像から枠の範囲を切り抜く
    c = g[ya:yb, xa:xb]
    # 切り抜きを白黒にする（字を白・地を黒に反転。境目は自動）
    bw = cv2.threshold(c, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # 罫線とみなす長さ L を決める（字の高さの1.6倍。最低3画素）
    L = max(3, int(1.6 * ah))
    # 縦に L 以上続く線と、横に L 以上続く線だけを取り出し、| で重ねる（morphologyEx の OPEN は「その形より小さい物を消す」処理。字は短いので消え、罫線だけが残る）
    lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, L))) | cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (L, 1)))  # pyright: ignore[reportOperatorIssue]  OpenCV の型の定義に | が無い
    # 白黒の画像から罫線を引き算して消す
    bw = cv2.subtract(bw, lines)
    # 残った白い点のかたまりを数える（数・番号の画像・[左, 上, 幅, 高さ, 面積]・重心）
    n, lab, st, cen = cv2.connectedComponentsWithStats(bw)
    # 切り抜きの上端・下端に触れるかたまりは除く：整理番号の数字は枠の真ん中にあり端に届かない。端に触れるのは左の大きな車番の切れ端や罫線
    # （2026-10-04 防府・松山・小松島：車番「3」の右端の切れ端を「1」と読み、22を122と読んで「桁落ちの疑い」で16行がAIに回った。16行とも元の読みが正しかった）
    # 切り抜きの高さを覚えておく
    H_ = bw.shape[0]
    # 残すかたまりの一覧を作り始める（下の数行の条件に全部合う物だけ。内包表記）
    keep = [
        # かたまりの番号 k を
        k
        # 1番から順に調べる（0番は地なので除く）
        for k in range(1, n)
        # 条件1：高さが字の高さの0.33倍より大きく1.4倍より小さい
        if 0.33 * ah < st[k, 3] < 1.4 * ah
        # 条件2：幅が字の高さの0.08倍より大きく1.2倍より小さい
        and 0.08 * ah < st[k, 2] < 1.2 * ah
        # 条件3：重心が行の中心から0.45字以内
        and abs(cen[k][1] - (ycen - ya)) < 0.45 * ah
        # 条件4：面積が字の高さの2乗の0.025倍より大きい（細い「1」「7」が落ちない値）
        and st[k, 4] > 0.025 * ah * ah  # 面積の下限：細い「1」「7」が落ちない値（松阪正メン12R：ah 129で「1」532画素・「7」648画素が0.04では落ちた）
        # 条件5：上端が切り抜きの上端から0.1字より下（上の端に触れていない）
        and st[k, 1] > 0.1 * ah
        # 条件6：下端が切り抜きの下端から0.1字より上（下の端に触れていない）
        and st[k, 1] + st[k, 3] < H_ - 0.1 * ah
    # ここで一覧を閉じる。端から0.1字以内も端とみなす（白黒にした境で1画素ずれるため）
    ]  # 端から0.1字以内も端とみなす（白黒にした境で1画素ずれる）
    # 残ったかたまりが無ければ
    if not keep:
        # 空・空・0字を返す
        return '', '', 0
    # かたまりを左から順に並べる
    keep.sort(key=lambda k: st[k, 0])
    # 右端のかたまりから左へ、間が1.6字以内のものだけをつなぐ（枠の右寄せの数字）
    # いちばん右のかたまりから始める（整理番号は枠の右に寄せて書かれている）
    sel = [keep[-1]]
    # 左へつなぐのは、右端の数字と上端・下端がそろう（0.2字以内）かたまりだけ。同じ字の大きさで横に並んで印刷されている。
    # 左の大きな車番の切れ端は高さがずれる（2026-10-04 大宮4R：車番「6」の切れ端を「1」と読み、76・77を176・177と読んだ）
    # 右端のかたまりの上端と下端を覚える
    t0_, b0_ = st[keep[-1], 1], st[keep[-1], 1] + st[keep[-1], 3]
    # 右から2番目のかたまりから左へ向かって1つずつ見る（reversed は逆の順に並べる、keep[:-1] は最後の1つを除いた一覧）
    for k in reversed(keep[:-1]):
        # 上端か下端が右端の数字と0.2字より大きくずれていれば
        if abs(st[k, 1] - t0_) > 0.2 * ah or abs(st[k, 1] + st[k, 3] - b0_) > 0.2 * ah:
            # つながず次へ進む（左の大きな車番の切れ端は高さがずれる）
            continue
        # いま選んだいちばん左のかたまりとの間が1.6字より狭ければ
        if st[sel[0], 0] - (st[k, 0] + st[k, 2]) < 1.6 * ah:
            # 左につなぐ（一覧の先頭に入れる）
            sel.insert(0, k)
        # 間が広ければ
        else:
            # そこで止める（break はくり返しをやめる）
            break
    # つないだかたまりが4つ以上なら（整理番号は3桁まで）
    if len(sel) > 3:
        # 空・空と、かたまりの数を返す
        return '', '', len(sel)
    # 余白と高さは、目印の箱の高さ（ah）ではなく実際の数字の高さから決める。目印の箱が下線まで含んで大きく取れたページ（松阪正メン12R：ah 129・数字67）で、
    # 数字が小さく写って「10」「17」「27」を読めなかった（2026-10-04）
    # つないだかたまりのいちばん高い高さを、実際の数字の高さとする
    hd_ = max(st[k, 3] for k in sel)
    # 左右に付ける余白を、数字の高さの0.35倍にする
    pad = int(0.35 * hd_)
    # 1字ずつの画像の高さを、数字の高さの1.6倍にそろえる
    H = int(1.6 * hd_)

    # 中の関数 comp_img の始まり。かたまり番号 k を受け取り、そのかたまりだけの画像を返す
    def comp_img(k: int) -> np.ndarray:
        # 説明の文（docstring）：かたまり k だけを黒、ほかを白にした画像（かたまりの外枠の大きさ）を返す
        """かたまり k だけを黒、ほかを白にした画像（かたまりの外枠の大きさ）を返す"""
        # かたまりの外枠を切り出し、かたまり k の画素は黒（0）、それ以外は白（255）にした画像を作る（np.where(条件, 合う時, 合わない時) の書き方）。astype(np.uint8) は画像の形（0〜255の整数）に直す
        m = np.where(lab[st[k, 1] : st[k, 1] + st[k, 3], st[k, 0] : st[k, 0] + st[k, 2]] == k, 0, 255).astype(np.uint8)
        # 作った画像を返す
        return m

    # 1字ずつの画像を入れる一覧を空で作る
    parts = []
    # つないだかたまりを左から順に
    for k in sel:
        # そのかたまりだけの画像を作る
        m = comp_img(k)
        # 高さをそろえるために上に足す白の幅を求める（上下で半分ずつ）
        top = (H - m.shape[0]) // 2
        # 上下左右に白い余白を付けて高さをそろえ、一覧に足す
        parts.append(cv2.copyMakeBorder(m, top, H - m.shape[0] - top, pad, pad, cv2.BORDER_CONSTANT, value=255))

    # 中の関数 rec の始まり。白黒の画像を受け取り、読んだ文字を返す
    def rec(img: np.ndarray) -> str:
        # 説明の文（docstring）：白い余白を付けて文字読みだけで読み、読んだ文字（NFKC でそろえた形）を返す。読めなければ空
        """白い余白を付けて文字読みだけで読み、読んだ文字（NFKC でそろえた形）を返す。読めなければ ''"""
        # まわりに白い余白を10画素ずつ付ける
        img = cv2.copyMakeBorder(img, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
        # 3色の形に直し、文字読みだけで読む
        r = eng(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False, use_rec=True)
        # 読めた文字があれば最初の1つを NFKC でそろえて返し、無ければ空を返す
        return unicodedata.normalize('NFKC', r.txts[0]) if r.txts else ''  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない

    # 読み方A：1字ずつの画像を横につないだ1枚（np.hstack は画像を横に並べてつなぐ）を読み、空白を消す
    A = rec(np.hstack(parts)).replace(' ', '')
    # 読み方B：1字ずつの画像を別々に読み、空白を消してつなぐ（''.join(…) は文字を間に何も入れずにつなぐ書き方）
    B = ''.join(rec(p_).replace(' ', '') for p_ in parts)
    # A が1〜3桁の数字だけなら頭の0を取り除き、そうでなければ空にする（整理番号は0で始まらない。頭の0は枠の線の読み違い）。re.fullmatch は全体がその型に合うかを見る
    A = A.lstrip('0') if re.fullmatch(r'\d{1,3}', A) else ''  # 整理番号は0で始まらない（頭の0は枠の線の読み。松阪10R9番 30を030）
    # B も同じように、1〜3桁の数字なら頭の0を取り、そうでなければ空にする
    B = B.lstrip('0') if re.fullmatch(r'\d{1,3}', B) else ''
    # A・B・つないだかたまりの数を返す
    return A, B, len(sel)
```

====

## (13) karimen/ocr/reread/reader.py

［コード・試験・記録で確かめた］

### 何のためのファイルか（素人向け）

照合のときに「もう一度読んで確かめたい所」を読み直す部品の入口です。照合（match・judge）は、このファイルの Rereader を1つ受け取り、必要な所だけ読み直させます。

・欄の読み直し：整理番号・車番・整理番号の枠（中身は cell.py。照合はこのファイルから読み込む）
・名前の帯の読み直し（band）：選手の行の帯を 1.5倍・1倍・2倍に拡大して読み、名簿と合うかを照合が確かめる
・ページの一部の読み直し（reocr）：見出しのレース番号・場名などの範囲を拡大して、場所探しから読み直す
・Tesseract※（3人目の読み手。TessReader）：整理番号の2回の読みが割れた行だけ、その数字の所を別の部品で読ませる

部品の立ち上げは重いので、見張りの起動のとき（warm）に1回だけ済ませて、終わるまで使い回します。

※ Tesseract：RapidOCR とは別に作られた文字読みの部品。別のプログラムとして動かし、画像を渡して答えの文字を受け取る。
※ 名前の帯：選手1人分の行のうち、名前・級班・年齢が並ぶ横長の範囲。
※ ハッシュ（指紋）：中身から計算した短い値。1か所でも違えば値が変わるので、同じ中身かを見分けられる。
※ 並行して動かす：いくつかの仕事を同時に進めること。Tesseract は1つずつ別のプログラムとして動くので、最大8つを同時に動かして待ち時間を減らす。

### 開発者向け：中にある物

【定数】
・IMG_KEEP＝8：照合で読み直すページの画像をメモリに持っておく枚数。超えたら全部捨てて持ち直す
・TESS_THREADS＝8：Tesseract を同時に動かす数の上限
・TESS_PAD＝12：Tesseract に渡す切り抜きのまわりの白い余白（画素）
・TESS_TIMEOUT（common/config.py から読み込む。既定 10.0 秒）：入口は設定.json の「Tesseractの待ち_秒」を Settings.tess_timeout から渡す。渡さないときの既定がこの値
・rec.py・cell.py から読み込んだ名前（make_rec・_DETOV・_w・RMIN・reread_digits・reread_car・read_cell）は、照合がこのファイルから読むために置いてある

【クラス TessReader（寿命：起動から終わりまで。Rereader が1つ持つ）】
・持つ物：path＝Tesseract の場所（設定.json の「Tesseractの場所」）、timeout＝1か所を読む待ちの秒、fails＝部品が失敗した回数（理由→回数の Counter）、first_trace＝fails に数えた失敗のうち、例外で失敗した最初の1件の道筋（traceback.format_exception で文字にした物の後ろ2000字。無ければ空。記録があふれないよう1件だけ。2026-10-19 に足した）
・__init__(path, timeout)：覚えるだけ（fails と first_trace は空にする）。副作用なし
・_fail(job, why, key, err=None)：失敗を理由ごとに数える。同じ PDF の中で同じ切り抜き（key＝PNG の sha1）は最初の1回だけ。err は例外で失敗したときのその例外（2026-10-19 に足した）で、数えたときに first_trace が空なら、その道筋を first_trace に覚える。job.tess_lock の鍵をかけて job.tess_seen・fails・first_trace を書き換える
・digits(job, crops)
　・入力：PDF1本の入れ物 job、数字の切り抜き画像の一覧
　・出力：読んだ数字の文字の一覧（切り抜きと同じ順・同じ数）。読めない・部品が無い・失敗は空
　・副作用：Tesseract を別のプログラムとして最大8つ同時に動かす。失敗（時間切れ・終了コードが0でない・動かせない）は fails に数える。理由の文は「時間切れ」「終了コード〇」「動かせない（失敗の種類: 中身）」（中身の文は 2026-10-19 に足した。許可が無い・部品の形が違う等を記録だけで見分けるため）。時間切れと動かせないは例外での失敗なので、その例外も _fail に渡す（最初の1件の道筋が first_trace に入る）。失敗の受け止めは try/except ではなく common/catch.py の catch（2026-10-19）
　・呼ばれる所：judge/entry_no.py（2回の読みが割れた行だけ）
・fails は、judge/result.py の Judge.take_tess_fails が写して空にし、見張りがページごとに記録に出す。first_trace も同じ時に Judge.tess_fail_trace へ移して空にする（2026-10-19）。見張り（watch/process_pdf.py の PdfProcessor.process、246行目）は、ページごとの「整理番号の3人目の読み手（Tesseract）が失敗した」の記録（区分 異常・ev は tess_fail）に、理由ごとの回数（fails）と一緒に tess_fail_trace を trace として渡す。trace が空でなければ、記録の詳しい方（記録_日付.jsonl の trace）に入る（watch/base/log.py の Recorder.log。コードで確かめた）

【クラス Rereader（寿命：起動から終わりまで）】
・作る所：watch/startup.py（見張りの起動の準備）と judge/result.py（一括の入口の照合の段）。どちらも Rereader(設定の Tesseract の場所, 待ちの秒) を1つだけ作り、Judge に渡す
・持つ物：rec＝欄の読み直しの部品（作るときに立ち上げる）、tess＝TessReader、_name＝名前の帯とページの一部の読み直しの部品（初めて使うときに作る）、_pages＝読み直すページの画像（最大 IMG_KEEP 枚）、_bands＝帯の読みの結果（同じ帯を2回読まない）
・__init__(tess_path, tess_timeout)：欄の読み直しの部品を立ち上げる（重い）
・warm()：字を書いた白い画像で rec・reocr・band を1回ずつ動かし、遅い1回目を起動のときに済ませる。最後に _pages と _bands を空にする。呼ばれる所：judge/result.py の Judge.warm（見張りの起動・試験の道具）
・name_engine()：名前の帯の部品を返す（初めてなら ocr/engine.py の name の設定で立ち上げる。OpenVINO が使えれば場所探しは OpenVINO）
・band(job, path, box)
　・入力：PDF1本の入れ物、向きをそろえた画像の場所、帯の範囲 [左, 上, 右, 下]
　・出力：倍率 1.5倍・1倍・2倍の順に、読んだ文字の一覧を1つずつ出す（呼ぶ側は合った時点で止められる）
　・副作用：_pages に画像を覚える（8枚を超えたら全部捨てる）、_bands に読みを覚える
　・呼ばれる所：judge/verdict.py（名前が名簿と合わない行の読み直し）
・reocr(img, xa, ya, xb, yb, scale)
　・入力：画像、範囲、拡大の倍率
　・出力：読んだ文字の一覧（箱はページの座標に戻した物。txt＝読んだ文字、score＝確からしさ、n＝NFKC でそろえた文字）
　・副作用：なし（部品を呼ぶだけ）
　・呼ばれる所：match/page_loop.py・match/page_race.py・match/race_cands.py（見出しのレース番号・場名・行の読み直し）

### くせ・気を付ける点

・band は、向きをそろえた画像が無いと img が None のまま切り抜こうとする。コードの行末の印のコメントは「照合の側で人に回る」と書くが、画像が無い場面を作ってこのファイルを動かす試験はまだ無い（docs/開発の決まりと手順.md の［現時点では不明］「画像が無いときの entry_no.py・reread/reader.py の動き」）。直すと動きが変わるので、構成とは別のプルリクエストで扱う決め（2026-10-09）
・_pages は IMG_KEEP（8枚）に達すると、古い物から1枚ずつではなく、全部まとめて捨ててから新しい画像を覚える

### コードと1行ずつの解説

全部で 155 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜30行目）

```python
# ファイルの説明の文（docstring）の始まり：照合のときの読み直しの部品。2026-10-08 に照合（extract.py）から分けて ocr に置き、2026-10-10 に Rereader・TessReader の2つのクラスにまとめた
"""照合のときの読み直しの部品（2026-10-08 構成の作り直しで照合（extract.py）から分け、紙を読む部品として ocr に置いた。2026-10-10 Rereader・TessReader にまとめた）。
# 説明の文の続き：中身は、欄の読み直し（整理番号・車番・整理番号の枠）、名前の帯の読み直し、ページの一部の読み直し、Tesseract※（3人目の読み手）
・欄の読み直し（整理番号・車番・整理番号の枠）、名前の帯の読み直し、ページの一部の読み直し、Tesseract（3人目の読み手）
# 説明の文の続き：読み取り部品は起動の準備（warm）で立ち上げて使い回す。設定は ocr/engine.py にある
・読み取り部品は起動の準備（warm）で立ち上げ、使い回す。設定は ocr/engine.py
# 説明の文の続き：入口（見張りの起動の準備・一括の入口の照合の段・試験の道具）が Rereader を1つだけ作り、照合へ渡す。ここで説明の文が終わる
・入口（見張りの起動の準備・一括の入口の照合の段・試験の道具）が Rereader を1つだけ作り、照合へ渡す"""

# os（ファイルがあるかを調べるなど、Python 標準の道具）を読み込む
import os
# gc（使い終わった物の片付け＝ごみの片付けを、決まった時に呼ぶ Python 標準の道具）を読み込む。名前の帯を読み直すたびに片付けるため（2026-11-04）
import gc
# re（正規表現※の道具）を読み込む
import re
# traceback（失敗の道筋＝どこで失敗したかの記録を、文字にする Python 標準の道具）を読み込む
import traceback
# collections（数を数える入れ物 Counter などがある Python 標準の道具）を読み込む
import collections
# cv2（OpenCV※。画像の道具）を読み込む
import cv2
# numpy（数の表の計算の道具。画像はこの表で持つ）を np という名前で読み込む
import numpy as np
# openvino_guard を読み取り部品より先に読み込み、OpenVINO の利用状況の送信を止める（送信機能による2重実行でメモリが2倍になるのを防ぐ）。noqa は検査の道具への印
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
# 読み取り部品 RapidOCR を読み込む
from rapidocr import RapidOCR
# 読み取り部品の設定を決めるファイル（ocr/engine.py）を読み込む
from ocr import engine
# PDF1本の間だけ覚える入れ物 PdfJob（common/job.py）を読み込む
from common.job import PdfJob
# 失敗の受け止めの共通の形（common/catch.py）から catch を読み込む。catch は、記録の部品 loguru の受け止めの仕掛け（logger.catch）を、仕掛け自身の記録を出さない細かさ（0）にして包んだ物で、決めた種類の失敗だけを止めずに受け止める（2026-10-19 try/except の書き方をやめてこの形にした）
from common.catch import catch
# 文字の形をそろえる小道具 normalize_text（NFKC でそろえる。None は空にする）を読み込む
from common.text import normalize_text
# Tesseract が1か所を読むのを待つ秒の既定値（common/config.py の TESS_TIMEOUT＝10.0秒）を読み込む
from common.config import TESS_TIMEOUT  # 1か所を読む待ちの既定の秒（2026-10-10 ここにあった同じ値の写しをやめ、設定の側の1か所を使う）
# 文字読みの部品を作る関数・OpenVINO の追加の設定・最低幅をそろえる関数・確からしさの下限を rec.py から読み込む。照合はこのファイルから RMIN を読むので、使っていなくても読み込んでおく（noqa: F401 は「使っていない読み込み」と言われないための印）
from ocr.reread.rec import make_rec, _DETOV, _w, RMIN  # noqa: F401  文字読みの部品と小道具（2026-10-09 rec.py へ分けた。RMIN は照合が ocr.reread.reader から読む）
# 欄ごとの読み直しの3つの関数を cell.py から読み込む。照合（match/page_rows.py）はこのファイル経由で読む
from ocr.reread.cell import reread_digits, reread_car, read_cell  # noqa: F401  欄ごとの読み直し（2026-10-09 cell.py へ分けた。照合が ocr.reread.reader から読む）
# 型の検査のときだけ True になる印 TYPE_CHECKING を読み込む
from typing import TYPE_CHECKING

# 型の検査のときだけ、下の2行を読み込む
if TYPE_CHECKING:
    # 型の名前 Any（どんな型でもよい）を読み込む
    from typing import Any
    # 型の名前 Iterator（1つずつ順に値を出す物）を読み込む
    from collections.abc import Iterator

# 照合で読み直すページの画像を、メモリに持っておく枚数を8枚に決める
IMG_KEEP = 8  # 照合で読み直すページの画像を、メモリに持っておく枚数
# Tesseract を同時に動かす数の上限を8に決める
TESS_THREADS = 8  # Tesseract を同時に動かす数の上限（2026-10-10 名前を付けた。値は前のまま）
# Tesseract に渡す切り抜きのまわりに付ける白い余白を12画素に決める
TESS_PAD = 12  # Tesseract に渡す切り抜きのまわりに付ける白い余白（画素。2026-10-10 名前を付けた）
```

【クラス TessReader（説明文）】（33〜38行目）

```python
# クラス TessReader の始まり（クラス：データと、それを使う関数をひとまとめにした型）
class TessReader:
    # 説明の文（docstring）：整理番号の3人目の読み手（2026-10-06）。RapidOCR とは別の部品の Tesseract で、2回の読みが割れた行だけ、その数字の所を読ませる
    """整理番号の3人目の読み手（2026-10-06）：Tesseract（RapidOCRとは別の部品）。2回の読みが割れた行だけ、その数字の所を読ませる。
    # 説明の文の続き：寿命は起動から終わりまで
    寿命：起動から終わりまで
    # 説明の文の続き：path は Tesseract の場所（設定.json の「Tesseractの場所」）、timeout は1か所を読む待ちの秒
    ・path：Tesseract の場所（設定.json の「Tesseractの場所」）。timeout：1か所を読む待ちの秒
    # 説明の文の続き：fails は、読めなかったのではなく部品が失敗した回数（理由→回数）。見張りがページごとに記録に出して空にする
    ・fails：読めなかったのではなく部品が失敗した回数（理由→回数）。見張りがページごとに記録に出して空にする
    # 説明の文の続き：first_trace は、fails に数えた失敗のうち、例外（失敗の知らせ）で失敗した最初の1件の道筋（どこで失敗したか）。記録の詳しい方に出す。記録があふれないよう1件だけ持つ（2026-10-19 に足した）。ここで説明の文が終わる
    ・first_trace：fails に数えた失敗のうち、例外で失敗した最初の1件の道筋（記録の詳しい方に出す。あふれないよう1件だけ。2026-10-19）"""
```

【クラス TessReader の関数 __init__】（40〜45行目）

```python
    # 作るときに動く関数 __init__ の始まり。Tesseract の場所と、待ちの秒（省けば既定値）を受け取る
    def __init__(self, path: str, timeout: float = TESS_TIMEOUT) -> None:
        # 説明の文（docstring）：Tesseract の場所と1か所を読む待ちの秒を覚え、失敗の数を空にする
        """Tesseract の場所と1か所を読む待ちの秒を覚え、失敗の数を空にする"""
        # Tesseract の場所を覚える
        self.path = path
        # 待ちの秒を覚える
        self.timeout = timeout
        # 失敗の理由ごとの回数を数える入れ物（Counter：まだ無い理由は0から数えられる辞書）を空で作る
        self.fails: collections.Counter[str] = collections.Counter()
        # 例外で失敗した最初の1件の道筋を入れる文字を、空にしておく（まだ失敗していない）
        self.first_trace = ''
```

【クラス TessReader の関数 _fail】（47〜57行目）

```python
    # 関数 _fail の始まり。PDF1本の入れ物 job・失敗の理由 why・切り抜きの指紋 key・例外で失敗したときのその例外 err（省くと無し＝None）を受け取り、失敗を数える
    def _fail(self, job: PdfJob, why: str, key: str | None, err: BaseException | None = None) -> None:
        # 説明の文（docstring）：部品の失敗を理由ごとに fails に数える。同じPDFの中で同じ切り抜きの失敗は最初の1回だけ数える（key が None なら毎回数える）
        """部品の失敗を理由（why）ごとに fails に数える。同じPDFの中で同じ切り抜き（key）の失敗は最初の1回だけ数える（key が None なら毎回数える）。
        # 説明の文の続き：err は例外で失敗したときの例外。数えた中で最初の1件の道筋を first_trace に覚える。ここで説明の文が終わる
        err：例外で失敗したときの例外。数えた中で最初の1件の道筋を first_trace に覚える"""
        # 並行して動く読み手どうしがぶつからないよう、job の鍵をかけてから数える（with を抜けると鍵は自動で外れる）
        with job.tess_lock:
            # 切り抜きの指紋があるときは
            if key is not None:
                # この PDF で前に数えた切り抜きなら
                if key in job.tess_seen:
                    # 数えずに戻る
                    return
                # 数えた切り抜きの指紋として覚える
                job.tess_seen.add(key)
            # その理由の回数を1つ増やす
            self.fails[why] += 1
            # 例外で失敗していて、まだ道筋を覚えていなければ（最初の1件だけ覚える）
            if err is not None and not self.first_trace:
                # その例外の道筋を文字にして覚える。traceback.format_exception は失敗の道筋を行ごとの文字の一覧にする関数、''.join(…) はそれを1つの文字につなぐ書き方、[-2000:] は後ろから2000字だけを取り出す書き方（長すぎないように）
                self.first_trace = ''.join(traceback.format_exception(err))[-2000:]
```

【クラス TessReader の関数 digits】（59〜90行目）

```python
    # 関数 digits の始まり。PDF1本の入れ物 job と、数字の切り抜きの一覧 crops を受け取り、読んだ数字の文字の一覧を返す
    def digits(self, job: PdfJob, crops: list[np.ndarray]) -> list[str]:
        # 説明の文（docstring）：数字の切り抜きの一覧を Tesseract で並行して読み、読んだ数字の文字の一覧を返す（読めない・部品が無い・失敗したときは空）
        """数字の切り抜き（画像）のリストを、Tesseractで並行して読む。読んだ数字の文字列のリスト（読めない・部品が無い・失敗したときは ''）。
        # 説明の文の続き：失敗（時間切れ・終了コードの誤り・動かせない）は空にしたうえで fails に数える（前は読めなかったのと同じ扱いで、どこにも残らなかった）
        失敗（時間切れ・終了コードの誤り・動かせない）は '' のうえで fails に数える（前は読めなかったのと同じ扱いで、どこにも残らなかった）。
        # 説明の文の続き：同じPDFの中で同じ切り抜きが何度失敗しても、数えるのは最初の1回だけ（記録に出す数を、そのページで増えた分にする）
        同じPDFの中で同じ切り抜きが何度失敗しても、数えるのは最初の1回だけ（記録に出す数を、そのページで増えた分にする）。
        # 説明の文の続き：部品が無いことは、見張りの起動のときに確かめて記録に出す。ここで説明の文が終わる
        部品が無いことは、見張りの起動のときに確かめて記録に出す"""
        # 切り抜きが無いか、Tesseract が決めた場所に無いなら
        if not crops or not os.path.exists(self.path):
            # 切り抜きと同じ数だけ空の文字を並べて返す（[''] * n は空の文字を n 個並べる書き方）
            return [''] * len(crops)
        # 別のプログラムを動かす道具 subprocess を読み込む
        import subprocess
        # いくつかを並行して動かす道具 concurrent.futures を読み込む
        import concurrent.futures
        # 中身から指紋（ハッシュ※）を作る道具 hashlib を読み込む
        import hashlib

        # 中の関数 one の始まり。切り抜き1つを受け取り、読んだ数字の文字を返す
        def one(c: np.ndarray) -> str:
            # 説明の文（docstring）：切り抜き1つに白い余白を付けて Tesseract で読み、数字だけの文字を返す。失敗したときは fails に数えて空
            """切り抜き1つに白い余白を付けて Tesseract で読み、数字だけの文字列を返す。失敗したときは fails に数えて ''"""
            # 切り抜きの指紋をまず「無し」にしておく（作れなかったときは毎回数える）
            key = None  # 切り抜きの指紋（同じ行は、どのページの照合でも同じ切り抜きになる）。作れなかったときは毎回数える
            # 受け止めた失敗を入れる一覧 caught を空で作る（BaseException は、どんな失敗の知らせも入る型）
            caught: list[BaseException] = []
            # 字下げの中でどんな種類の失敗（Exception）が起きても、止めずに受け止めて caught に足し（caught.append は一覧に1つ足す関数）、with の外の次の行へ進む（catch は common/catch.py の受け止めの仕掛け、with は中の処理の前後に決まった動きを付ける書き方）。行末のとおり 2026-10-19 に try/except の書き方をやめてこの形にした
            with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                # 切り抜きのまわりに白い余白を TESS_PAD（12画素）ずつ付ける
                c = cv2.copyMakeBorder(c, TESS_PAD, TESS_PAD, TESS_PAD, TESS_PAD, cv2.BORDER_CONSTANT, value=255)
                # 切り抜きを PNG の形のバイト列（ファイルの中身と同じ並び）にする
                png = cv2.imencode('.png', c)[1].tobytes()
                # PNG の中身から指紋（sha1 という計算で作る40字の英数字）を作る。同じ行はどのページの照合でも同じ切り抜きになるので、同じ指紋になる
                key = hashlib.sha1(png).hexdigest()
                # Tesseract を動かす。画像は標準入力（stdin）から渡し、答えは標準出力（stdout）で受け取る。--psm 7 は「1行の文字」として読む指定、whitelist は数字だけを読む指定。timeout 秒を過ぎたら打ち切る
                r = subprocess.run([self.path, 'stdin', 'stdout', '--psm', '7', '-c', 'tessedit_char_whitelist=0123456789'], input=png, capture_output=True, timeout=self.timeout)
            # 失敗を受け止めていたら
            if caught:
                # 受け止めた最初の失敗を e という名前で持つ（[0] は一覧の1つ目）
                e = caught[0]
                # 動かせない理由は、種類だけでなく中身の文まで出す（許可が無い・部品の形が違う等をログだけで見分ける。2026-10-19）
                # 待ちの秒を過ぎて打ち切られた（subprocess.TimeoutExpired）なら「時間切れ」、ほかの理由なら「動かせない（失敗の種類: 中身）」として数え、その失敗 e も渡す（最初の1件の道筋を覚えるため）。isinstance(e, 型) は e がその型かを確かめる書き方
                self._fail(job, '時間切れ' if isinstance(e, subprocess.TimeoutExpired) else f'動かせない（{type(e).__name__}: {e}）', key, e)
                # 空を返す
                return ''
            # Tesseract の終了コードが0でない（失敗した）なら
            if r.returncode != 0:  # 失敗したときの出力は読みとして使わない
                # 「終了コード〇」として数える
                self._fail(job, f'終了コード{r.returncode}', key)
                # 空を返す（失敗したときの出力は読みとして使わない）
                return ''
            # 出力を UTF-8 の文字に直し（直せないバイトは捨てる）、数字以外の字を消して返す
            return re.sub(r'\D', '', r.stdout.decode('utf-8', 'ignore'))

        # 切り抜きの数と8の小さいほうの数で並行して動かす仕組みを用意する（with を抜けると仕組みを片付ける）
        with concurrent.futures.ThreadPoolExecutor(min(TESS_THREADS, len(crops))) as ex:
            # 切り抜き1つずつに one を並行してかけ、結果を元の順のまま一覧にして返す（ex.map は一覧の1つずつに関数をかける）
            return list(ex.map(one, crops))
```

【クラス Rereader（説明文）】（93〜99行目）

```python
# クラス Rereader の始まり
class Rereader:
    # 説明の文（docstring）：照合のときの読み直しの部品をまとめて持つ。寿命は起動から終わりまで（部品の立ち上げは重いので1回だけ）
    """照合のときの読み直しの部品をまとめて持つ。寿命：起動から終わりまで（部品の立ち上げは重いので1回だけ）
    # 説明の文の続き：rec は欄の読み直しの文字読みの部品
    ・rec：欄の読み直しの文字読みの部品
    # 説明の文の続き：tess は Tesseract（3人目の読み手）
    ・tess：Tesseract（3人目の読み手）
    # 説明の文の続き：_name は名前の帯とページの一部の読み直しに使う部品（初めて使うときに作る。1つを共用してメモリを節約）
    ・_name：名前の帯と、ページの一部の読み直しに使う部品（初めて使うときに作る。1つを共用してメモリを節約）
    # 説明の文の続き：_pages は照合で読み直すページの画像（画像の場所→カラーの画像）。最大 IMG_KEEP 枚
    ・_pages：照合で読み直すページの画像（画像の場所 → カラーの画像）。最大 IMG_KEEP 枚
    # 説明の文の続き：_bands は名前の帯の読み直しの結果（(画像の場所, 帯, 倍率)→読んだ文字の一覧）。同じ帯を2回読まない。ここで説明の文が終わる
    ・_bands：名前の帯の読み直しの結果（(画像の場所, 帯, 倍率) → 読んだ文字の一覧）。同じ帯を2回読まない"""
```

【クラス Rereader の関数 __init__】（101〜107行目）

```python
    # 作るときに動く関数 __init__ の始まり。Tesseract の場所と待ちの秒を受け取る
    def __init__(self, tess_path: str, tess_timeout: float = TESS_TIMEOUT) -> None:
        # 説明の文（docstring）：欄の読み直しの部品と Tesseract の読み手を作る。名前の帯の部品は初めて使うときに作る
        """欄の読み直しの部品と Tesseract の読み手を作る。名前の帯の部品は初めて使うときに作る"""
        # 欄の読み直しの文字読みの部品を作る（ここで部品を立ち上げる）
        self.rec = make_rec()
        # Tesseract の読み手を作る
        self.tess = TessReader(tess_path, tess_timeout)
        # 名前の帯の部品は、まだ作らず「無し（None）」にしておく
        self._name = None
        # ページの画像を覚える入れ物（辞書）を空で作る
        self._pages: dict[str, np.ndarray | None] = {}
        # 名前の帯の読みの結果を覚える入れ物（辞書）を空で作る
        self._bands: dict[tuple[str, tuple[int, ...], float], list[str]] = {}
```

【クラス Rereader の関数 warm】（109〜119行目）

```python
    # 関数 warm の始まり。部品を先に1回動かして、最初の1回の遅さを起動のときに済ませる
    def warm(self) -> None:
        # 説明の文（docstring）：照合で使う部品を立ち上げ、遅い1回目を済ませる（見張りの起動時に呼ぶ）
        """照合で使う部品を立ち上げ、遅い1回目を済ませる（見張りの起動時に呼ぶ）"""
        # 縦120・横400画素の真っ白な3色の画像を作る（np.full は同じ値で埋めた表を作る）
        w = np.full((120, 400, 3), 255, np.uint8)
        # その画像に黒い字で「12345」を書き込む
        cv2.putText(w, '12345', (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 3)
        # 欄の読み直しの部品で、その画像を文字読みだけで読む（結果は使わない。立ち上げのため）
        self.rec(w, use_det=False, use_cls=False, use_rec=True)
        # ページの一部の読み直しを1回動かす（名前の帯の部品がここで作られる）
        self.reocr(w, 0, 0, 400, 120, 1.0)
        # 立ち上げのためだけの PdfJob を作る（帯の画像をメモリから渡すため）
        job = PdfJob()  # 立ち上げのためだけの入れ物（帯の画像をメモリから渡す）
        # 白い画像の1色分を、'__warm__' という名前の画像として入れ物に入れる（.copy() で別の写しにする）
        job.images['__warm__'] = w[:, :, 0].copy()
        # 名前の帯の読み直しを最後まで動かす（band は1つずつ値を出す作りなので、list(...) で3つの倍率とも出し切らせる）
        list(self.band(job, '__warm__', [0, 0, 400, 120]))
        # 立ち上げで覚えたページの画像を捨てる
        self._pages.clear()
        # 立ち上げで覚えた帯の読みを捨てる
        self._bands.clear()
```

【クラス Rereader の関数 name_engine】（121〜125行目）

```python
    # 関数 name_engine の始まり。名前の帯とページの一部の読み直しに使う部品を返す
    def name_engine(self) -> RapidOCR:
        # 説明の文（docstring）：名前の帯と、ページの一部の読み直しに使う部品を返す（初めて呼ばれたときに作る）
        """名前の帯と、ページの一部の読み直しに使う部品を返す（初めて呼ばれたときに作る）"""
        # まだ作っていなければ
        if self._name is None:
            # engine.name の設定（場所探しと文字読み・4スレッド。OpenVINO が使えれば場所探しは OpenVINO）で部品を立ち上げ、最低幅をそろえて覚える
            self._name = _w(RapidOCR(params=engine.name(_DETOV)))  # 設定は ocr\engine.py（2026-10-08）
        # 覚えている部品を返す
        return self._name
```

【クラス Rereader の関数 band】（127〜146行目）

```python
    # 関数 band の始まり。PDF1本の入れ物 job・画像の場所 path・帯の範囲 box を受け取り、倍率ごとの読みを1つずつ出す
    def band(self, job: PdfJob, path: str, box: list[int]) -> 'Iterator[list[str]]':
        # 説明の文（docstring）：行の帯を切り出し、1倍・1.5倍・2倍で読み直した文字を全部返す（名前・級班・年齢の照合用）
        """行の帯を切り出し、1倍・1.5倍・2倍で読み直した文字を全部返す（名前・級班・年齢の照合用）"""
        # このページの画像をまだ覚えていなければ
        if path not in self._pages:
            # 覚えている枚数が IMG_KEEP（8枚）以上なら
            if len(self._pages) >= IMG_KEEP:
                # 覚えている画像を全部捨てる（メモリを使いすぎないため）
                self._pages.clear()
            # 向きをそろえたページの画像をカラーで受け取って覚える（メモリに無ければディスクから読む。無ければ None）
            self._pages[path] = job.color(path)
        # 覚えた画像を取り出す
        img = self._pages[path]
        # 名前の帯の部品を受け取る（初めてならここで作る）
        name = self.name_engine()
        # 帯の範囲を左・上・右・下の4つに分ける
        x0_, y0_, x1_, y1_ = box
        # 画像から帯を切り出す（左と上は0より小さくしない）。画像が無いと None のまま失敗する（行末の印はそのことを型の検査の道具に伝える）
        c = img[max(0, y0_) : y1_, max(0, x0_) : x1_]  # pyright: ignore[reportOptionalSubscript]  画像が無いと None（照合の側で人に回る）
        # 倍率を1.5倍・1倍・2倍の順に試す。呼ぶ側は合った時点で止めるので、1.5倍で合えばそこで終わる
        for sc in (1.5, 1.0, 2.0):  # 1.5倍で合えばそこで終わり（呼び出し側が合った時点で止める）。合わなければ前と同じく3つの倍率をすべて読む
            # 覚えておくときの名前（画像の場所・帯の範囲・倍率の組）を作る
            k_ = (path, tuple(box), sc)
            # その組をまだ読んでいなければ
            if k_ not in self._bands:
                # 帯をその倍率に拡大して（INTER_CUBIC はなめらかに拡大するやり方）、場所探しと文字読みで読む
                r = name(cv2.resize(c, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC))
                # 読んだ文字を1つずつ NFKC でそろえた一覧にして覚える
                self._bands[k_] = [normalize_text(t) for t in (r.txts or [])]  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
                # 読んだ結果（大きな画像を含む入れ物）の名前を外す。覚えた文字の一覧は上で写してあるので、もう使わない
                del r
                # 2026-11-04 の訳の注釈の1行目（下の2行の注釈と gc.collect() で1組）
                # 2026-11-04 Python 3.14は大きな画像のゴミの片付けを溜める。照合の1回で帯を何十回も読み直すと片付けが追いつかず、
                # 2026-11-04 の訳の注釈の2行目（四日市の数字と、同じ片付けをしているほかの2か所）
                # 四日市 11/3 16:36 着の紙で帯114回に 2.5GB→4.5GB と増えて見張りが落ちた。1回ごとに片付けると 294MB→712MB で止まり、秒は変わらない（ocr/pages.py・judge/result.py と同じ片付け）
                # ごみの片付けを今すぐ1回する（読み直した帯の大きな画像を、次の帯を読む前にメモリから外す。控えにある帯を出すときは通らない）
                gc.collect()
            # 覚えた読みを1つ出す（yield：値を1つ出して、呼ぶ側が次をほしがるまでここで待つ書き方）
            yield self._bands[k_]
```

【クラス Rereader の関数 reocr】（148〜160行目）

```python
    # 関数 reocr の始まり。画像 img・範囲（左 xa・上 ya・右 xb・下 yb）・拡大の倍率 scale を受け取り、読んだ文字の一覧を返す
    def reocr(self, img: 'Any', xa: float, ya: float, xb: float, yb: float, scale: float) -> 'list[dict[str, Any]]':
        # 説明の文（docstring）：画像の一部を切り出して拡大し、文字の場所探し＋読み取りをやり直す。座標はページの座標に戻して返す
        """画像の一部を切り出して拡大し、文字の場所探し＋読み取りをやり直す。座標はページの座標に戻して返す"""
        # 名前の帯の部品を使う（同じ設定の部品なので1つを共用してメモリを節約する）
        full = self.name_engine()  # 名前の帯の読み直しと同じ設定の部品なので1つを共用（メモリ節約）
        # 左と上を整数にし、0より小さくしない
        xa, ya = max(0, int(xa)), max(0, int(ya))
        # 画像からその範囲を切り出す
        c = img[ya : int(yb), xa : int(xb)]
        # 切り出した中身が空なら
        if c.size == 0:
            # 空の一覧を返す
            return []
        # 切り出しを scale 倍に拡大する
        c = cv2.resize(c, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        # 場所探しと文字読みの両方で読む
        r = full(c)
        # 答えを入れる一覧を空で作る
        out = []
        # 見つかった箱・読んだ文字・確からしさを1つずつ組にして順に見る（zip は複数の一覧を同じ順番どうし組にする。箱が無いときは空として扱う）
        for b, t, sc in zip(r.boxes if r.boxes is not None else [], r.txts or [], r.scores or []):  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない
            # 箱の4つの角を、拡大前のページの座標に戻し（倍率で割って、切り出しの左上を足す）、文字・確からしさ・そろえた文字と一緒に一覧に足す
            out.append(dict(box=[[xa + float(x) / scale, ya + float(y) / scale] for x, y in b], txt=t, score=float(sc), n=normalize_text(t)))
        # ページの座標に戻した読みの一覧を返す
        return out
```

## (14) karimen/ocr/reread/race_box.py

［コード・試験で確かめた］

### 何のためのファイルか（素人向け）

見出しの「12R」のような「数字＋R」が1つの語として読めたとき、その語の箱を本当に信じてよいかを、別の2通りの読み方でもう一度確かめるファイルです。2026-10-17 に、見出しの読み直し（ocr/header_race.py）の中にあった同じ処理を、照合の段でも使えるようにここへ分けました（読み方は前のまま）。

やり方
・まず箱のまわりの形を見る。上下にはみ出す線や字（罫線・枠・汚れの縦線）があれば、信じない
・見出しの読み直しでは、箱の左に字があれば信じない（「12R」の頭の「1」を読み落として「2R」と読んだ恐れがあるため）
・照合の段では、箱の左に字があっても止めず、その字まで含めた幅でもう1回読み、番号が変わらないときだけ信じる（いわき平の「平 1R」の「平」で止めないため。「12R」なら「12」と読めて番号が変わるので止まる）
・箱を、灰色のまま（そのまま）と、白黒にして背の高い字だけ残して縮めた物の2通りで読み、どちらも同じ番号の「nR」と読めたら「信じてよい」と返す

使う所は2つです。見出しの読み直し（HeaderReader の _nr_reads。何も読めなかったページだけ）と、照合の段の確かめ待ちのページ（match/page_race.py。前後のページや発走時刻で決まらなかったページを、AI に回す前に機械で決めるための控え。docs/決めたこと.md の 9-10）。

※ 見出し：出走表のページの上の、レース番号や開催の名前が書いてある所。
※ 箱：読み取りの部品が見つけた、文字が書いてある四角い範囲。
※ 白黒にする（2値化）：画像の点を、明るさの境目で白か黒のどちらかにすること。境目は大津の方法（画像から自動で境目を決めるやり方）で決める。
※ 字のかたまり：白黒にした画像で、黒い点（このファイルでは反転して白い点）がつながっている1つのまとまり。数字1字はふつう1つのかたまりになる。
※ 文字読みだけ：場所探しをせず、渡した画像全体を1行の文字として読むこと。
※ 正規表現：「数字が1〜2個続いて、その後に R」のような文字の並びの型を書いて、合う所を探す書き方。

### 開発者向け：中にある物

クラスは無い。定数1つと関数2つ。どれも読むだけで、画像も入れ物も書き換えない（読みの部品を呼ぶだけ）。

【定数】
・SECOND_H＝64：2回目の読みで、字のかたまりを縮める高さ（画素）。2026-10-17 に ocr/header_race.py から移した（値は前のまま）。header_race.py も読み込んで使う

【関数】
・rec_text(eng)
　・入力：文字読みの部品（RapidOCR）
　・出力：切り抜き（BGR の画像）を文字読みだけで読み、読んだ最初の文字（NFKC でそろえた形。読めなければ空）を返す関数
　・副作用：なし（関数を作るだけ。読むのは返した関数を呼んだとき）
　・呼ばれる所：match/page_race.py（照合の読み直しの部品 Rereader.rec を渡す）、tests/test_race_before_ai.py
・nr_two_reads(read, g, w, left_read=False)
　・入力：read＝切り抜きを読んで文字を返す関数、g＝向きをそろえたページのグレー画像、w＝見出しの語 (番号, 左, 上, 右, 下)（番号は頭の0の無い文字）、left_read＝左に字があるときの扱い（False：止める／True：その字まで含めた幅でも読んで確かめる）
　・出力：True／False。形の確かめを通り、2通り（左の字まで含めた読みがあれば3通り）のどれもが同じ番号の「nR」と読めたら True
　・副作用：なし。read を2回か3回呼ぶ（そのたびに読み取りの部品が動く）
　・呼ばれる所：ocr/header_race.py の HeaderReader._nr_reads（left_read は False。read は HeaderReader.rec の読んだ文字だけを返す形）、match/page_race.py（left_read は True。確かめ待ちのページの rsure を決める）、tests/test_race_before_ai.py

【試験】
・tests/test_race_before_ai.py に nr_two_reads の試験が4本ある：「1R」は2通りとも 1 と読める／紙は「12R」で箱が「2R」だけのときは止まる／「1R」の左に数字でない黒いかたまりがあるとき、照合の段（left_read）では止めず、見出しの読み直しでは止める／紙は「7R」なのに番号が 1 のときは止まる。2026-10-19 にこの4本を流して、4本とも通った

### くせ・気を付ける点

・形の確かめの数（上下に 0.3字・左に 1.2字・右に 0.1字広げて切り抜く、高さ 0.4字未満のかたまりは見ない、左の字とみなす間 0.05字、読む切り抜きの余白 0.15字・20画素・8画素 など）は、名前の付いた定数ではなく式の中にそのまま書いてある（「字」は語の箱の高さ hb）。名前が付いているのは SECOND_H だけ
・左の字を探すのは、語の箱の左 1.2字までの切り抜きの中だけ。それより左の字は見ない
・形の確かめでは、上下の端に触れるかたまりが1つでもあれば、左右のどこにあっても False を返す（左の字の扱い（left_read）より先に見る）
・番号の読みの型は「頭に数字でない字があってもよい（いくつでも）＋数字1〜2字＋R」で、文字の頭から合わせる。左の字まで含めた読みが「平1R」なら 1 と読めて番号が変わらないので止まらない。読んだ文字の空白は消し、小文字は大文字にしてから合わせる
・どれか1つの読みでも型に合わない（「nR」と読めない）と False

### コードと1行ずつの解説

全部で 64 行。「# 」で始まる日本語の行が解説、それ以外はコードそのまま（もとからあるコメントの「#」の行もそのまま）。

【ファイルの頭（説明文・読み込み・定数）】（1〜18行目）

```python
# ファイルの説明の文（docstring：ファイルの頭に書く説明の文字。動く処理ではない）の始まり：見出しの「nR」の箱を、形を確かめてから2通りに読み直す。2026-10-17 に ocr/header_race.py の _nr_reads から分けた（読み方は前のまま）
"""見出しの「nR」の箱を、形を確かめてから2通りに読み直す（2026-10-17 ocr/header_race.py の _nr_reads から分けた。読み方は前のまま）。
# 説明の文の続き：nr_two_reads は、箱の形（上下にはみ出す線・字が無いか、左に字が無いか）を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の
・nr_two_reads：箱の形（上下にはみ出す線・字が無い、左に字が無い）を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の
# 説明の文の続き：「nR」と読めたかを返す。使うのは見出しの読み直し（HeaderReader.confirm_nr）と、照合の段の確かめ待ちのページ（match/page_race.py）
  「nR」と読めたか。見出しの読み直し（HeaderReader.confirm_nr）と、照合の段の確かめ待ちのページ（match/page_race.py）が使う
# 説明の文の続き：left_read（左の字の扱い）を True にすると、左に字があっても止めずに、その字まで含めた幅でもう1回読み、番号が変わらない（「12R」「11R」にならない）ことを確かめる
・left_read：左に字があれば止めずに、その字まで含めた幅でもう1回読み、番号が変わらない（「12R」「11R」にならない）ことを確かめる
# 説明の文の続き：これは照合の段の使い方で、いわき平の「平 1R」の「平」で止めないため。見出しの読み直しは、左に字があれば止める。ここで説明の文が終わる
  （照合の段。いわき平「平 1R」の「平」で止めない）。見出しの読み直しは左の字があれば止める"""

# re（正規表現※の道具。文字の並びの型で探す）を読み込む
import re
# cv2（OpenCV。画像を切る・白黒にする・大きさを変える道具）を読み込む
import cv2
# numpy（数の表をまとめて計算する道具。画像はこの表で持つ）を np という短い名前で読み込む
import numpy as np
# TYPE_CHECKING を読み込む。型の検査の道具が読むときだけ True になり、動かすときは False になる印
from typing import TYPE_CHECKING

# 型の検査のときだけ、下の2行を読み込む（動かすときは読み込まない。型の名前を書くためだけに使う）
if TYPE_CHECKING:
    # 型の名前 Callable（「呼ぶと値を返す関数」を表す型）を読み込む
    from collections.abc import Callable
    # 読み取り部品 RapidOCR の型の名前を読み込む
    from rapidocr import RapidOCR

# 文字の形をそろえる小道具 normalize_text（NFKC：全角の数字を半角にするなど、見た目が同じ文字を1つの形にそろえる。None は空にする）を読み込む（common/text.py）
from common.text import normalize_text

# 2回目の読みで、字のかたまりを縮める高さを64画素に決める（ocr/header_race.py から移した。値は前のまま）
SECOND_H = 64  # 2回目の読みで、字のかたまりを縮める高さ（画素。ocr/header_race.py から移した。値は前のまま）
```

【関数 rec_text（中に関数 read を作る）】（21〜28行目）

```python
# 関数 rec_text の始まり。文字読みの部品 eng を受け取り、「画像を受け取って文字を返す関数」を作って返す
def rec_text(eng: 'RapidOCR') -> 'Callable[[np.ndarray], str]':
    # 説明の文（docstring）：部品 eng で、切り抜きを文字読みだけで読んで文字（NFKC でそろえた形）を返す関数を作る（照合の段の読み直しの部品用）
    """文字読みの部品 eng で、切り抜きを文字読みだけで読んで文字（NFKC でそろえた形）を返す関数を作る（照合の段の読み直しの部品用）"""

    # 中の関数 read の始まり（関数の中で作る関数。外の eng を覚えたまま返せる）。切り抜きの画像 c を受け取り、読んだ文字を返す
    def read(c: np.ndarray) -> str:
        # 部品 eng で c を読む。場所探し（use_det）と向きの判定（use_cls）はせず、文字読み（use_rec）だけ
        r = eng(c, use_det=False, use_cls=False, use_rec=True)
        # 読めた文字があれば最初の1つを NFKC でそろえて返し、無ければ空を返す。行末の印は型の検査の道具への断り（部品の返り値の型が呼び方で決まり、検査では絞れない）
        return normalize_text(r.txts[0]) if r.txts else ''  # pyright: ignore[reportAttributeAccessIssue]  RapidOCR の返り値は呼び方で型が決まり、検査では絞れない

    # 作った関数 read を返す（呼ぶ側は、これを nr_two_reads の read に渡す）
    return read
```

【関数 nr_two_reads】（31〜64行目）

```python
# 関数 nr_two_reads の始まり。read（読む関数）・g（ページのグレー画像）・w（語の番号と箱）・left_read（左の字の扱い。省くと False）を受け取り、True か False を返す
def nr_two_reads(read: 'Callable[[np.ndarray], str]', g: np.ndarray, w: tuple[str, float, float, float, float], left_read: bool = False) -> bool:
    # 説明の文（docstring）の始まり：語 w=(番号, 左, 上, 右, 下) の形を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の「nR」と読めたか
    """見出しの語 w=(番号, 左, 上, 右, 下) の形を確かめ、灰色のままと白黒にした2通りで読み直して、どちらも同じ番号の「nR」と読めたか。
    # 説明の文の続き：read は切り抜き（BGR）を文字読みだけで読んで文字を返す関数。left_read は、左の字があれば、その字まで含めた幅の読みでも同じ番号かを確かめる。ここで説明の文が終わる
    read：切り抜き（BGR）を文字読みだけで読んで文字を返す。left_read：左の字があれば、その字まで含めた幅の読みでも同じ番号かを確かめる"""
    # w を、番号 no・左 x0・上 y_0・右 x1・下 y_1 の5つに分けて受け取る
    no, x0, y_0, x1, y_1 = w
    # 語の箱の高さ hb（下−上）。この後の広げる幅・高さはみな、この高さの何倍かで決める
    hb = y_1 - y_0
    # ページの画像の高さ H と幅 W（g.shape は画像の縦と横の大きさ）
    H, W = g.shape
    # 形を確かめる切り抜きの上 ea と下 eb：箱の上下に hb の 0.3倍ずつ広げる。画像の外に出ないよう、上は0より小さくせず、下は H より大きくしない。int(...) は小数を整数にする
    ea, eb = int(max(0, y_0 - 0.3 * hb)), int(min(H, y_1 + 0.3 * hb))
    # 同じ切り抜きの左 xa と右 xb：左へ hb の 1.2倍（左の字を見るため）、右へ 0.1倍広げる。画像の外に出ないようにする
    xa, xb = int(max(0, x0 - 1.2 * hb)), int(min(W, x1 + 0.1 * hb))
    # その範囲を切り出して白黒にする（cv2.threshold。THRESH_BINARY_INV は字を白・地を黒に反転、THRESH_OTSU は境目を大津の方法で自動で決める。[1] は返り値のうち画像の方）
    bw = cv2.threshold(g[ea:eb, xa:xb], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # 白黒の画像の字のかたまりを数え、かたまりごとの外枠と面積の表 st を受け取る（cv2.connectedComponentsWithStats。st の1行は [左, 上, 幅, 高さ, 面積]。ほかの返り値は使わないので _ で捨てる）
    _, _, st, _ = cv2.connectedComponentsWithStats(bw)
    # 語の左にある字のいちばん左の位置 xl。まずは None（＝まだ無い）にしておく（left_read のときだけ使う）
    xl = None  # 語の左の字のいちばん左（left_read のとき）
    # かたまりを1つずつ見る。st[1:] は0番目（地の部分）を飛ばした残り、s[:4] は [左, 上, 幅, 高さ] の4つで、それぞれ整数にして x・y・w_・h に入れる（x・y は切り抜きの中の位置）
    for x, y, w_, h in (tuple(int(v) for v in s[:4]) for s in st[1:]):
        # 高さが語の箱の 0.4倍より低いかたまり（点・小さな汚れ・小さな字）は
        if h < 0.4 * hb:
            # 見ないで次のかたまりへ進む
            continue
        # かたまりが切り抜きの上の端か下の端に触れている（bw.shape[0] は切り抜きの高さ）なら
        if y <= 0 or y + h >= bw.shape[0]:
            # 信じない（False を返して終わる）。行末のとおり、上下にはみ出す線・字（罫線・枠・汚れの縦線）があるということ
            return False  # 上下にはみ出す線・字（罫線・枠・汚れの縦線）
        # 見出しの読み直しの使い方（left_read が False）で、かたまりの右の端（ページの位置 xa + x + w_）が、語の箱の左の端より 0.05字分以上左にあれば（＝語の左に字がまるごとある）
        if not left_read and xa + x + w_ < x0 - 0.05 * hb:
            # 信じない（False を返して終わる）。行末のとおり、頭の「1」を読み落とした恐れがあるため
            return False  # 語の左に字がある（頭の1の読み落としの恐れ）
        # 照合の段の使い方（left_read が True）で、かたまりの左の端が語の箱の左の端より 0.05字分以上左から始まっていれば（行末のとおり、箱の左の端にかかる字も入る）
        if left_read and xa + x < x0 - 0.05 * hb:  # 語の箱より左から始まる字（箱の左の端にかかる字も入れる）
            # その字の左の端（ページの位置）を xl に覚える。前に覚えた物があれば、より左の方を残す（min は小さい方。1行の if … else … の書き方）
            xl = xa + x if xl is None else min(xl, xa + x)
    # 読み直す切り抜き c：語の箱の上下左右に hb の 0.15倍ずつ広げた範囲を、ページのグレー画像から切り出す（画像の外には出さない）
    c = g[int(max(0, y_0 - 0.15 * hb)) : int(min(H, y_1 + 0.15 * hb)), int(max(0, x0 - 0.15 * hb)) : int(min(W, x1 + 0.15 * hb))]
    # 1通り目 c1：灰色のままの c のまわりに白い余白を20画素ずつ付け（cv2.copyMakeBorder。BORDER_CONSTANT・value=255 は白一色で埋める）、読みの部品が受け取るカラー（BGR）の形に直す（cv2.cvtColor の COLOR_GRAY2BGR）
    c1 = cv2.cvtColor(cv2.copyMakeBorder(c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
    # 2通り目の準備：c を白黒にする（字を白・地を黒に反転。境目は大津の方法）
    b = cv2.threshold(c, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    # その字のかたまりを数え、かたまりの数 n・点ごとのかたまりの番号の表 lab・外枠の表 st を受け取る
    n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    # 高さ（st[k, 3]）が語の箱の 0.4倍以上のかたまりの点だけを「残す」印にする（np.isin は、lab の点ごとに、その番号が一覧に入っているかを True／False の表にする。番号0の地は入れない）
    keep = np.isin(lab, [k for k in range(1, n) if st[k, 3] >= 0.4 * hb])
    # 残す点を黒（0）、それ以外を白（255）にした画像 c2 を作る（astype(np.uint8) は True／False を 1／0 の数にする）
    c2 = 255 - keep.astype(np.uint8) * 255
    # c2 を、高さが SECOND_H（64画素）になる倍率で、縦横同じ割合に縮める（cv2.resize。INTER_AREA は縮めるときに字がつぶれにくい計算のしかた）
    c2 = cv2.resize(c2, None, fx=SECOND_H / c2.shape[0], fy=SECOND_H / c2.shape[0], interpolation=cv2.INTER_AREA)
    # c2 のまわりに白い余白を8画素ずつ付け、カラー（BGR）の形に直す
    c2 = cv2.cvtColor(cv2.copyMakeBorder(c2, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
    # 読む切り抜きの一覧 cs を、1通り目と2通り目の2つで作る
    cs = [c1, c2]
    # 語の左に字があった（xl を覚えた）とき。行末のとおり、「12R」の頭の「1」なら、左まで含めると「12」と読めて番号が変わる
    if xl is not None:  # 左の字まで含めた幅：「12R」の頭の「1」なら「12」と読めて番号が変わる
        # 3通り目 c3：上下は c と同じ、左は左の字の端 xl から hb の 0.1倍左、右は c と同じ所までを切り出す
        c3 = g[int(max(0, y_0 - 0.15 * hb)) : int(min(H, y_1 + 0.15 * hb)), int(max(0, xl - 0.1 * hb)) : int(min(W, x1 + 0.15 * hb))]
        # c3 に白い余白を20画素ずつ付けてカラー（BGR）の形に直し、読む切り抜きの一覧 cs に足す（append は一覧に1つ足す）
        cs.append(cv2.cvtColor(cv2.copyMakeBorder(c3, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR))
    # cs の切り抜きを1つずつ read で読み、空白を消して（replace）大文字にし（upper）、文字の頭から正規表現で合わせた結果を一覧 reads にする。型は「数字でない字が0個以上（\D*?）＋数字1〜2字（\d{1,2}。ここを取り出す）＋R」。合わなければ None
    reads = [re.match(r'\D*?(\d{1,2})R', read(c_).replace(' ', '').upper()) for c_ in cs]
    # 全部の読みが型に合い（None でない）、取り出した数字の頭の0を取った物（lstrip('0')）が番号 no と同じなら True、1つでも違えば False を返す（all は全部が真かを見る）
    return all(m and m.group(1).lstrip('0') == no for m in reads)
```

