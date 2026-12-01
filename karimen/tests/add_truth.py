"""届いた紙の結果を、人が確かめたあとで正解（truth_all.csv）に足す（2026-10-04）。足した紙は鬼テストの場面にも自動で入る（oni.py）。
使い方: add_truth.py PDF名（拡張子なし） [--確かさ 人が紙で確認] [--直す R-車番=整理番号/登録番号 ...] [--置き換え]
・材料は 仮メンOCR_試作\\2_読取結果\\PDF名.csv（車番と登録番号のある行。人が打つ行で番号が空のものは --直す で値を入れる）
・人が確認シートで見て違っていた行は --直す で正しい値にする（例：--直す 4-1=55/14231）
・整理番号が空の行は「場とRのみ」として足す（整理番号は採点しない）
・足す前に truth_all.csv の控えを logs\\truth_控え\\ に取る。同じPDF名がすでにあれば止まる（--置き換え で入れ替え）"""

import sys
import os
import csv
import shutil
import time
import re
import testlog  # 表示は loguru で出す（print は使わない）
from loguru import logger

testlog.setup()  # 表示の出し先（settings/logging.json の「道具の画面」の形）
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(HERE, 'truth_all.csv')  # karimen の直下（道具は tests へ移した）
a = sys.argv[1:]
if not a or a[0].startswith('-'):
    testlog.stop(f'使い方が違う。{__doc__}')
stem = a[0].replace('.pdf', '').replace('.csv', '')
kakusa = a[a.index('--確かさ') + 1] if '--確かさ' in a else '人が紙で確認'  # 足す行の確かさの既定（2026-10-10 に言葉を替えた。前に足した行の値は試験のデータなので変えない）
fix = {}
if '--直す' in a:
    for x in a[a.index('--直す') + 1 :]:
        if x.startswith('--'):
            break
        m = re.fullmatch(r'(\d+)-(\d+)=(\d*)/(\d{5})', x)
        if not m:
            testlog.stop(f'--直す の形が違う: {x}（例 --直す 4-1=55/14231）')
        fix[(m[1], m[2])] = (m[3], m[4])
import testcfg  # 結果のCSVの置き場は test_config.json から読む（2026-10-08 直書きをやめた）

src = f"{testcfg.get('結果の置き場')}/{stem}.csv"
if not os.path.exists(src):
    testlog.stop(f'結果のCSVが無い: {src}')
rows = [r for r in csv.DictReader(open(src, encoding='utf-8-sig')) if r.get('車番') and r.get('R')]
old = list(csv.DictReader(open(T, encoding='utf-8-sig')))
cols = list(old[0].keys())
if any(r['ファイル'] == stem for r in old):
    if '--置き換え' not in a:
        testlog.stop(f'すでに正解にある（--置き換え で入れ替え）: {stem}')
    old = [r for r in old if r['ファイル'] != stem]
new = []
for r in rows:
    s, g = fix.get((r['R'], r['車番']), (r['整理番号'], r['登録番号']))
    if not re.fullmatch(r'\d{5}', g or ''):
        testlog.stop(f"登録番号が空の行（--直す で入れる）: {r['R']}R {r['車番']}番車")
    new.append(dict(ファイル=stem, 場=r['場'], R=r['R'], 車番=r['車番'], 整理番号=s, 登録番号=g, 確かさ=kakusa if s else '場とRのみ'))
bk = os.path.join(HERE, 'logs', 'truth_控え')
os.makedirs(bk, exist_ok=True)
shutil.copy2(T, os.path.join(bk, f'truth_all_{time.strftime("%Y%m%d_%H%M%S")}.csv'))
with open(T, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(old + new)
logger.success(f'足した: {stem} {len(new)}行（直した行{len(fix)}）。正解は合計{len(old) + len(new)}行')
