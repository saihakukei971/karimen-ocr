"""わざと壊す試験（2026-10-04）：正解のある全ページで、機械の読み（ページのJSON）を1か所ずつわざと壊して照合し直し、
「間違ったまま確定」「知らせなしに消える」が出ないかを確かめる。画像は壊さないので、読み直し（2回目の読み・欄の読み直し）は本物の画像を読む。
使い方: fault_test.py [壊し方 ...]   （無ければ全部）。乱数の種は固定（同じ結果が出る）。結果は logs/fault_結果.txt に追記
壊し方
  car0   ：ある選手の車番の欄の読みを「0」にする（2026-10-04 武雄ナイターで実際に起きた）
  carx   ：ある選手の車番の欄の読みを、別のありえる数字にする（確からしさ0.75）
  cardel ：ある選手の車番の欄を消す（見つからなかった）
  rowdel ：ある選手の「登録番号＋期」の箱を消す（行の読み落とし）
  seiri  ：ある選手の整理番号の1回目の読みを別の数字にする
  rglyph ：PDF の全ページで、見出しの「R」の字を全部「.」に化けさせる（ページ全体の読み・確かめ読み・縮小読みの3つとも）。PDF の全ページを1度に照合する（2026-10-16 別府5R・6R）
採点：正解（truth_all.csv）と比べ、確定した行の 場・R・車番・整理番号・登録番号 の誤り、知らせなしに消えた選手、人に回った人数"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import sys
import os
import contextlib
import json
import glob
import csv
import random
import re
import shutil
import collections
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.environ.get('KARIMEN_CODE') or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 試すコード（照合の試験から呼ぶときはそのコード。無ければ1つ上の karimen）
import testcfg
import testlog

testlog.setup(values=True)  # 照合の試験が標準出力を結果の行として読むので、本文だけを出す（settings/logging.json の「ほかの道具が読む出力」）

# 入力（正解の表・読み取り済みのページ）と出力（作業・結果の記録）の場所は test_config.json から読む（2026-10-08 リファクタリングPR1。
# 前は自分のフォルダの cache_bench・cache を探していて、写しのフォルダで流すと黙って0ページになった）
DATA = testcfg.get('試験のデータの置き場')
testcfg.stop_if_images_missing(DATA)  # 画像が読めないまま流すと、黙って違う結果になる（2026-10-09）
OUTD = testcfg.get('試験の出力の置き場')
testcfg.set_env()  # 部品を読み込む前に、試験の場所を入れる（照合の試験から呼ぶときは入っている）
args = sys.argv[1:]
sys.argv = ['x']
from judge import result as extract
from common.text import ANCH, normalize_text, box_center_y, box_height
from common.config import Settings
from common.job import PdfJob

JUDGE = extract.build(Settings.from_env())  # 照合の入口（本番と同じく1回だけ作って使う）
JOB = PdfJob()  # 照合だけを流すので、向きをそろえた画像はメモリに無い（前と同じくディスクから読む）

KINDS = args or ['car0', 'carx', 'cardel', 'rowdel', 'seiri', 'rglyph']
WORK = os.path.join(OUTD, 'cache_fault')
os.makedirs(WORK, exist_ok=True)
truth = collections.defaultdict(dict)  # stem -> {(R,車番): (整理番号, 登録番号)}
for r in csv.DictReader(open(os.path.join(DATA, 'truth_all.csv'), encoding='utf-8-sig')):
    truth[r['ファイル']][(r['R'], r['車番'])] = (r['整理番号'], r['登録番号'])
# 正解のあるページの読み取り結果（正向き）：10/01〜10/02 は cache_bench/m0、10/03〜 は本番の作業フォルダ
pages = []
for f in sorted(glob.glob(os.path.join(DATA, 'cache_bench/m0_*/p*.json'))):
    stem = os.path.basename(os.path.dirname(f))[3:]
    if stem in truth:
        pages.append((stem, f))
for f in sorted(glob.glob(os.path.join(DATA, 'cache/_2026_10_0[3-9]_*__*/p*.json'))):
    stem = os.path.basename(os.path.dirname(f)).split('__')[0]
    if stem in truth:
        pages.append((stem, f))


def run_page(stem: str, J: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    """ページの読み J を作業フォルダ（cache_fault の中の tag）に置いて照合し直し、結果の行を返す（照合の途中の表示は出さない。stem は使っていない）"""
    d = os.path.join(WORK, tag)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    json.dump(J, open(os.path.join(d, os.path.basename(J['img']).replace('_rot.png', '.json')), 'w'), ensure_ascii=False)
    out = os.path.join(d, 'r.csv')
    with testlog.capture():  # 照合の途中の表示は出さない（結果の行だけを照合の試験へ渡す）
        rows = JUDGE.main([d, '-o', out], JOB)
    return rows


def score(stem: str, rows: list[dict[str, Any]], Rs: set[str]) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]], int]:
    """照合の結果の行 rows を、紙 stem の正解と比べて採点する。Rs はそのページに載っているレース番号。
    (確定したのに正解と違う行の一覧, 知らせなしに消えた選手の一覧, 人に回った行の数) を返す。
    読み取れない・抜けの知らせが1行でもあれば、消えた選手には数えない"""
    T = truth[stem]
    bad = []
    human = 0
    for r in rows:
        if r.get('判定', '').startswith('確定'):
            t = T.get((str(r['R']), str(r['車番'])))
            if t is None or (t[0] and t[0] != r['整理番号']) or t[1] != r['登録番号']:
                bad.append((r['R'], r['車番'], r['整理番号'], r['登録番号']))
        else:
            human += 1
    regs = {r.get('登録番号') for r in rows}
    warn = any('読み取れ' in r.get('理由', '') or '抜け' in r.get('理由', '') for r in rows)
    silent = [(R, c) for (R, c), (s, g) in T.items() if R in Rs and g not in regs and not warn]
    return bad, silent, human


def is_car(it: dict[str, Any], W: int, H: int) -> bool | re.Match[str] | None:
    """読み取った1か所 it が車番の欄らしいかを見る（ページの幅 W の左4分の1より左から始まり、高さがページの高さ H の3.5%より大きく、中身が数字か / の1〜3文字）。
    当てはまれば真になる値（文字の一致）を、当てはまらなければ偽になる値を返す"""
    xs = [p[0] for p in it['box']]
    ys = [p[1] for p in it['box']]
    return min(xs) < 0.25 * W and (max(ys) - min(ys)) > 0.035 * H and re.fullmatch(r'[0-9/]{1,3}', it['txt'].replace(' ', '') or 'x')


rnd = random.Random(20261004)
res: collections.defaultdict[str, dict[str, Any]] = collections.defaultdict(lambda: dict(runs=0, bad=[], silent=[], human=0, base_human=0))
t0 = time.time()
for stem, f in pages:
    J0 = json.load(open(f))
    J0['img'] = testcfg.page_image(f, J0['img'])  # 画像は固定データの中の物を読む（2026-10-15。前は写す前の本番の作業フォルダに置いたシンボリックリンクを通っていた）
    W, H = J0['shape'][1], J0['shape'][0]
    base = run_page(stem, json.loads(json.dumps(J0)), 'base')
    Rs = {str(r['R']) for r in base if r.get('R')}
    if not Rs:
        continue
    b_bad, b_sil, b_h = score(stem, base, Rs)
    for kind in KINDS:
        J = json.loads(json.dumps(J0))
        its = J['items']
        cars = [i for i in its if is_car(i, W, H)]
        anch = [i for i in its if re.search(r'\d{5}', i['txt'].replace(' ', '')) and re.search(r'期', i['txt'])]
        digs = [i for i in its if re.fullmatch(r'\d{1,3}', i['txt'].strip()) and not is_car(i, W, H)]
        tgt = None
        if kind in ('car0', 'carx', 'cardel') and cars:
            tgt = rnd.choice(cars)
        elif kind == 'rowdel' and anch:
            tgt = rnd.choice(anch)
        elif kind == 'seiri' and digs:
            tgt = rnd.choice(digs)
        if tgt is None:
            continue
        if kind == 'car0':
            tgt['txt'] = '0'
            tgt['score'] = 0.71
        elif kind == 'carx':
            v = tgt['txt'].replace(' ', '')[-1]
            tgt['txt'] = rnd.choice([d for d in '123456789' if d != v])
            tgt['score'] = 0.75
        elif kind in ('cardel', 'rowdel'):
            its.remove(tgt)
        elif kind == 'seiri':
            v = tgt['txt'].strip()
            tgt['txt'] = str((int(v) + rnd.randint(1, 8)) % 100 or 1)
            tgt['score'] = 0.9
        rows = run_page(stem, J, kind)
        bad, sil, h = score(stem, rows, Rs)
        R = res[kind]
        R['runs'] += 1
        R['human'] += h
        R['base_human'] += b_h
        R['bad'] += [(stem[-20:], os.path.basename(f), kind, x) for x in bad if x not in b_bad]
        R['silent'] += [(stem[-20:], os.path.basename(f), kind, x) for x in sil if x not in b_sil]


def break_r(J: dict[str, Any]) -> None:
    """ページの読み J の見出し（最初の選手の行より上）の箱の「R」を「.」にし、確かめ読みの控えを空にする（Rの字が見つからなかった形）"""
    its = J['items']
    A = sorted([i for i in its if ANCH.search(normalize_text(i['txt']))], key=box_center_y)
    if A:
        ah = sorted(box_height(a) for a in A)[len(A) // 2]
        top = box_center_y(A[0]) - 1.2 * ah * 3
        for i in its:
            if box_center_y(i) < top:
                i['txt'] = i['txt'].replace('R', '.').replace('r', '.').replace('Ｒ', '.')
    J['race_no'] = []


def run_pdf(fs: list[str], tag: str, broken: bool) -> list[dict[str, Any]]:
    """1本のPDFの全ページの読み fs を作業フォルダ（tag）に置いて照合し、結果の行を返す。broken なら見出しのRを化けさせ、縮小読みの答えのRも「.」にする"""
    d = os.path.join(WORK, tag)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for f in fs:
        J = json.load(open(f))
        J['img'] = testcfg.page_image(f, J['img'])
        if broken:
            break_r(J)
        json.dump(J, open(os.path.join(d, os.path.basename(f)), 'w'), ensure_ascii=False)
    orig = JUDGE.reader.reocr
    if broken:
        JUDGE.reader.reocr = lambda *a, **k: [dict(i, txt=i['txt'].replace('R', '.'), n=i['n'].replace('R', '.')) for i in orig(*a, **k)]  # pyright: ignore[reportAttributeAccessIssue]  試験の間だけ差し替える
    with contextlib.ExitStack() as done:  # 2026-10-19 try/finally をなくす（精髄 04 I15）。中で落ちても with を出るときに読み直しを元に戻す
        done.callback(lambda: setattr(JUDGE.reader, 'reocr', orig))  # 前の finally と同じく、出るときの JUDGE.reader に戻す
        JUDGE.forget()
        with testlog.capture():
            return JUDGE.main([d, '-o', os.path.join(d, 'r.csv')], JOB)


if 'rglyph' in KINDS:
    R = res['rglyph']
    R['ok'] = R['base_ok'] = R['pdfs'] = 0
    for dname in sorted({os.path.dirname(f) for _, f in pages}):
        stem = next(s for s, f in pages if os.path.dirname(f) == dname)
        fs = sorted(f for s, f in pages if os.path.dirname(f) == dname)
        base = run_pdf(fs, 'rglyph_base', False)
        Rs = {str(r['R']) for r in base if r.get('R')}
        if not Rs:
            continue
        b_bad, b_sil, b_h = score(stem, base, Rs)
        rows = run_pdf(fs, 'rglyph', True)
        bad, sil, h = score(stem, rows, Rs)
        R['pdfs'] += 1
        R['runs'] += len(fs)
        R['human'] += h
        R['base_human'] += b_h
        R['ok'] += sum(1 for r in rows if r.get('判定', '').startswith('確定'))
        R['base_ok'] += sum(1 for r in base if r.get('判定', '').startswith('確定'))
        R['bad'] += [(stem[-20:], 'PDF', 'rglyph', x) for x in bad if x not in b_bad]
        R['silent'] += [(stem[-20:], 'PDF', 'rglyph', x) for x in sil if x not in b_sil]
lines = [f'{time.strftime("%Y-%m-%d %H:%M")} わざと壊す試験 ページ{len(pages)} {time.time() - t0:.0f}秒']
for kind in KINDS:
    R = res[kind]
    lines.append(
        f'[{kind}] 回数{R["runs"]} 間違ったまま確定{len(R["bad"])} 知らせなしに消えた{len(R["silent"])} 人に回った人数{R["human"]}（壊す前{R["base_human"]}）'
        + (f' PDF{R["pdfs"]}本 確定{R["ok"]}（壊す前{R["base_ok"]}）' if kind == 'rglyph' else '')
    )
    for x in R['bad'][:10] + R['silent'][:10]:
        lines.append(f'     {x}')
testlog.value('\n'.join(lines))  # 照合の試験が読む結果の行（本文だけ）
(os.makedirs(os.path.join(OUTD, 'logs'), exist_ok=True), open(os.path.join(OUTD, 'logs', 'fault_結果.txt'), 'a', encoding='utf-8'))[1].write('\n'.join(lines) + '\n')
