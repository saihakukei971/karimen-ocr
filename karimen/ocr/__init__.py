"""紙を読む部品（2026-10-08 構成の作り直しで分けた）。
・pdf/：PDFからページの画像を取り出す（image.py。前の pdfimg.py）と、PDFの中身（オブジェクト・ページの木）を読む（parse.py。image.py が使う）
・pages.py：向きをそろえて、文字と位置を読む（前の ocr_pages.py）
・page_engine.py：ページ全体を読む部品（1つだけ）と設定／orient.py：向きをそろえて読む。どちらも pages.py が使う
・header_race.py：見出しのレース番号を読み直す（前の header_pass.py）
・engine.py：読み取り部品の設定（スレッド数など）を1か所で決める
・reread/：照合のときの読み直し（reader.py：欄・名前の帯・ページの一部・Tesseract）。
  rec.py：読み直しの文字読みの部品（1つだけ）と小道具／cell.py：欄ごと（整理番号・車番・整理番号の枠）の読み直し。どちらも reader.py から読める
・2026-10-10 1フォルダのファイルの数の決まりで、PDF（pdf/）と読み直し（reread/）をフォルダに分けた（中身は変えていない）"""
