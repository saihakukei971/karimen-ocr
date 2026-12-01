"""1ファイルの行数の検査（2026-10-08 リファクタリングPR1）。開発の基準：1ファイル200行が目安、最悪でも300〜350行。
使い方: check_lines.py ファイル...   （記録しようとしているPythonのファイルを渡す。例: ~/ocr_test/rapid/venv/bin/python tools/check_lines.py karimen/*.py karimen/*/*.py）
・350行を超えたら止める（終了コード1）。200行を超えたら知らせるだけ（止めない）
・今すでに350行を超えているファイルは、下の「分け終わるまで止めない一覧」に入れてあり、知らせるだけにする。
  リファクタリングで分け終わったら一覧から外す（一覧は減る一方で、足さない）"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'karimen'))
from loguru import logger
from common.logsetup import setup_tool

setup_tool()

LIMIT_STOP, LIMIT_WARN = 350, 200
NOT_YET = set()  # 分け終わるまで止めない一覧（2026-10-08 に extract.py 1,030行・watcher.py 367行を分け終え、空になった）

bad = 0
for f in sys.argv[1:]:
    n = sum(1 for _ in open(f, encoding='utf-8', errors='replace'))
    key = f.replace(os.sep, '/')
    if n > LIMIT_STOP and key not in NOT_YET:
        logger.error(f'止めた: {f} は {n}行（{LIMIT_STOP}行まで）。役割ごとにファイルを分けてください')
        bad = 1
    elif n > LIMIT_WARN:
        logger.warning(f'知らせ: {f} は {n}行（目安は{LIMIT_WARN}行）' + ('。分け終わるまで止めない一覧に入っている' if key in NOT_YET else ''))
logger.info(f'行数を数えた: {len(sys.argv[1:])}本（{LIMIT_STOP}行を超えて止めた物 {"あり" if bad else "なし"}）')
sys.exit(bad)
