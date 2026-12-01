"""照合・読み取り・見張りが共通で使う物（2026-10-08 構成の作り直しで分けた）。
・config.py：端末ごとに変わる場所を設定.json から読む（Settings）
・job.py：PDF1本の間だけ覚える物（PdfJob。向きをそろえた画像・AIの答えなし・Tesseract の失敗を数えた切り抜き）
・text.py：文字の正規化と、読み取りの箱の位置の小道具
・image_io.py：画像の読み書き（日本語を含む場所でも読み書きできる形）
・fileio.py：書きかけを置かない書き方（一時ファイルに書いてから名前を付け替える write_then_replace）
・logsetup.py：見張り以外の入口の表示を loguru で出す用意（setup_tool）と、止まる理由の出し方（stop・stop_reasons）
（2026-10-10：一覧に fileio.py・logsetup.py を足した）"""
