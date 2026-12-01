"""照合の前半：ページごとに選手の行を作る部品（2026-10-08 構成の作り直しで照合（extract.py）から分けた）。
・page_loop.py：ページを回す入口と1段目（目印）　・page_race.py：2段目（R番号・場名）　・page_rows.py：3段目（選手の行）
・race_cands.py：2段目のうち、R番号の手がかりを見出しから集める所（2026-10-19 page_race.py から分けた）
・page_missing.py：4段目（見落とし）。読み直しの部品は ocr/reread/reader.py、名簿との照らし合わせは data/names.py
・page_context.py：4つの段をまたぐページの入れ物（PageContext）"""
