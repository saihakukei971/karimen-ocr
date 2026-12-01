"""仮メンFAXの見張り（試作）。未分類フォルダを一定間隔で見て、新しく置かれた仮メンのPDFを読み、結果のCSVを置く。
使い方: watcher.py 設定.json   （設定.json の場所は必ず渡す。起動.bat が渡す。止めるときは Ctrl+C か、画面を閉じる）
決まりごと
・読むときは写しを「受付控え」に取ってから読む。読み終わったら元のPDFを「読込済フォルダ」へ移す（設定に書いたときだけ。読めなかったPDFは未分類に残す）
・PDFの大きさが3秒あけても変わらず、PDFの終わりの印（%%EOF）があるときだけ読む（書き込み途中を読まない）
・同じ中身のPDF（名前を変えた写しを含む）がまた入ったら、もう一度読んで結果を出し直す（2026-10-05 から。何回でも試験できるように）。
  台帳に指紋（中身から計算した値）を残して見分け、記録に「前に読んだPDFと同じ中身」と出す
・仮メンでないPDF（「登録番号5桁＋期」が1つも見つからない）は、結果を作らず台帳に「対象外」と書くだけ
・読み取り部品は起動時に1回だけ立ち上げて使い回す（2回目以降が速い）
・同時に2つ起動しても、2つ目はすぐ終わる（鍵ファイル）
・一定間隔ごとに「生存.txt」に時刻を書く（止まったことに気づくための印。通知は後で追加）
・選手名簿（名簿.csv）：起動時と毎日「名簿_毎日の更新時刻」に、make_roster.py を別の処理として動かして作り直す（読み取りは止めない）。
  名簿.csv が置き換わったら、ファイルとファイルの間で読み直す。名簿が無ければ読み取りを始めない（2026-10-03）
中身（2026-10-08 構成の作り直しで分けた）：起動と繰り返し watch/loop.py・起動の準備 watch/startup.py・未分類を1回見る watch/intake.py・
PDF1本の処理 watch/process_pdf.py・台帳と移動 watch/base/ledger.py・名簿の毎日の作り直し watch/base/roster_daily.py・
記録と環境の情報 watch/base/log.py・見張りの設定 watch/base/config.py。ここ（入口）では設定.json を読んでフォルダを用意するだけ"""

import sys
import os


def main() -> None:
    """設定.json を読んでフォルダを用意し、見張りを始める"""
    HERE = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, HERE)
    from common.logsetup import setup_tool, stop_reasons
    from common.config import Settings  # 端末ごとに変わる場所を読んで確かめる所
    from watch.base.config import WatchConfig  # 見張りの設定（フォルダの場所・間隔・名簿）

    setup_tool()
    with stop_reasons():
        if len(sys.argv) < 2:
            raise SystemExit('設定.json の場所が渡されていない。使い方: watcher.py 設定.json（起動.bat が渡す）')
        settings = Settings.load(sys.argv[1])  # 場所の項目を確かめ、環境変数にも入れる（名簿づくりなど別の処理にも渡る）
        cfg = WatchConfig.from_settings(settings, HERE, sys.argv[1])
        cfg.make_dirs()
        from watch.loop import RECYCLE_EXIT, Watcher

        w = Watcher(settings, cfg)
        w.run()
        if w.recycle:  # 2026-11-04 メモリのために自分で終わった：起動.bat がこの番号を見て起動し直す
            raise SystemExit(RECYCLE_EXIT)


# 本体は「直接動かしたとき」だけ動かす（部品の子プロセスに読み直されたときは何もしない。Python 3.14 の子プロセスの作り方（forkserver）でも本体が2重に動かない形）
if __name__ == '__main__':
    main()
