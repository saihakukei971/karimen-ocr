"""鬼テスト：本番と同じ部品・同じ順番（PDFの画像→向き・読み取り→見出し→照合→AI）で、場面を変えて流し、正解と比べる。
使い方: oni.py [場面名 ...]   （無ければ全部）。結果は logs/oni_結果.txt に追記
・ページの読み取りは（ファイル・ページ・画質の変え方）ごとに1回だけ行い、cache_oni に残す（同じページを何度も読まない）
・場面ごとに、読み取ったページを並べた1つのPDFの扱いにして、照合とAIを本番どおりに通す
・採点：自動確定した行の「場・R・車番・整理番号・登録番号」の誤り／警告なしの抜け／場が決まらなかった行"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import sys
import os
import glob
import json
import csv
import shutil
import time
import re
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # コード（1つ上の karimen）
import numpy as np
import cv2
import testcfg  # noqa: E402
from loguru import logger  # 表示は loguru で出す（print は使わない）

testcfg.set_env()  # 部品を読み込む前に、試験の場所を入れる（単独で動かしたとき用。照合の試験からは入っている）
from ocr import pages as ocr_pages, header_race as header_pass
from ocr.pdf import image as pdfimg
from judge import result as extract
from judge.ai.check import AiChecker
from common.config import Settings
from common.job import PdfJob

# 部品（本番と同じく1回だけ作って使う）。照合の試験から呼ぶときは、照合の試験の側が自分の照合の入口を JUDGE に入れる（部品を2つ立ち上げない）
JUDGE: extract.Judge | None = None
AI: AiChecker | None = None  # AIの確かめ（作らなければAIでの確かめはしない）
_PARTS: dict[str, object] = {}  # 読み取り（PageReader）と見出しの読み直し（HeaderReader）。読み取り済みでないページがあるときだけ作る


def judge() -> extract.Judge:
    """照合の入口を返す（まだ無ければ、本番と同じ設定で作り、その後は同じ物を使う）"""
    global JUDGE
    if JUDGE is None:
        JUDGE = extract.build(Settings.from_env())
    return JUDGE


def readers() -> tuple[ocr_pages.PageReader, header_pass.HeaderReader]:
    """ページの読み取りの部品（PageReader）と見出しの読み直しの部品（HeaderReader）を返す（まだ無ければ、このときに作る）"""
    if not _PARTS:
        _PARTS['pages'] = ocr_pages.PageReader(Settings.from_env().win_tmp, judge().roster.everyone)
        _PARTS['header'] = header_pass.HeaderReader()
    return _PARTS['pages'], _PARTS['header']  # pyright: ignore[reportReturnType]  入れた物の型は上の2行で決まっている


# 場所は test_config.json から読む（2026-10-08 リファクタリングPR1：直書きをやめ、写しのフォルダや固定した試験のデータでも流せるようにした）
HERE = testcfg.get('試験のデータの置き場')
CO = HERE + '/cache_oni'  # 正解の表と、読み取り済みのページの置き場
LOGD = testcfg.get('試験の出力の置き場')  # 結果の記録（oni_結果.txt）の置き場
K = testcfg.get('試験のPDFの置き場')
S = dict(
    SA='_2026_10_01_09_18_12_212284',
    SB='_2026_10_01_10_52_33_212284',
    SC='_2026_10_01_11_00_00_212284',
    OM='_2026_10_01_12_31_42_212284',
    MZ1='_2026_10_01_16_47_50_212315',
    MZ2='_2026_10_01_17_01_15_212315',
    KW='_2026_10_01_17_19_17_212315',
    TK='_2026_10_02_12_07_05_212284',
    MD='松戸1003仮番組',
    IW='_2026_10_03_12_00_31_212284',
    MY='_2026_10_03_13_49_59_212284',
    MS='_2026_10_03_15_02_49_212284',
    MZ3='_2026_10_03_15_44_54_212315',
    NT='_2026_10_03_23_02_51_212284',
)
VEN = dict(SA='佐世保', SB='佐世保', SC='佐世保', OM='大宮', MZ1='松阪', MZ2='松阪', KW='川崎', TK='武雄', MD='松戸', IW='いわき平', MY='松山', MS='松山', MZ3='松阪', NT='武雄')


def P(stem: str) -> str:
    """紙の名前 stem のPDFの場所を返す（松戸は test_config.json の「松戸のPDF」。ほかは試験のPDFの置き場から探し、無ければ読込済の置き場から探す。見つからなければ IndexError）"""
    if stem.startswith('松戸'):
        return testcfg.get('松戸のPDF')
    return find_pdfs(stem)[0]


def find_pdfs(stem: str) -> list[str]:
    """松戸以外の紙の名前 stem のPDFの候補（試験のPDFの置き場、無ければ読込済の置き場から探す。見つからなければ空。2026-10-19 P から分けた）"""
    return glob.glob(K + '/**/' + stem + '.pdf', recursive=True) or glob.glob(testcfg.get('読込済の置き場') + '/**/' + stem + '*.pdf', recursive=True)


o, r9, r18 = 'orig', 'rot90', 'rot180'
SCN = {
    '1_混在A': [('MZ3', 1, o), ('IW', 1, o), ('MZ3', 2, o), ('IW', 3, o), ('MZ3', 3, o), ('MY', 1, o), ('IW', 2, o), ('TK', 1, o)],
    '2_混在B': [('SA', 1, o), ('MS', 6, o), ('SA', 2, o), ('OM', 1, o), ('MS', 7, o), ('KW', 1, o), ('OM', 2, o)],
    '3_挟み撃ち': [('MZ2', 1, o), ('MS', 8, o), ('MZ2', 2, o), ('IW', 3, o), ('MZ2', 3, o), ('MS', 12, o), ('MZ2', 4, o), ('MD', 3, o), ('MZ2', 5, o)],
    '4_向き': [('SC', 1, r18), ('MY', 1, r18), ('IW', 4, r9), ('MZ1', 2, o), ('MS', 1, r18), ('TK', 2, r9)],
    '5_JPEG': [('MZ3', 1, 'jpeg'), ('IW', 1, 'jpeg'), ('MZ3', 2, 'jpeg'), ('IW', 3, 'jpeg'), ('MZ3', 3, 'jpeg'), ('MY', 1, 'jpeg'), ('IW', 2, 'jpeg'), ('TK', 1, 'jpeg')],
    '6_低解像度': [('SA', 1, 'low'), ('MS', 6, 'low'), ('SA', 2, 'low'), ('OM', 1, 'low'), ('MS', 7, 'low'), ('KW', 1, 'low'), ('OM', 2, 'low')],
    '7_汚れ': [('SB', 1, 'noise'), ('MZ3', 2, 'noise'), ('MS', 9, 'noise'), ('IW', 2, 'noise'), ('TK', 3, 'noise')],
    '8_ゴミ': [('MZ3', 4, o), ('MD', 1, o), ('SA', 1, o), ('MZ1', 3, o), ('OM', 1, o)],
    '9_仮と正': [('MY', 1, o), ('MS', 12, o), ('MZ3', 1, o)],
    '11_斜め2度': [('SA', 1, 'skew+2'), ('MZ3', 1, 'skew-2'), ('MS', 6, 'skew+2'), ('IW', 1, 'skew-2'), ('TK', 2, 'skew+2'), ('OM', 1, 'skew-2')],
    '12_斜め4度': [('SA', 1, 'skew+4'), ('MZ3', 1, 'skew-4'), ('MS', 6, 'skew+4'), ('IW', 1, 'skew-4'), ('TK', 2, 'skew+4'), ('OM', 1, 'skew-4')],
    '13_45度と左90度': [('SA', 1, 'skew+45'), ('MZ3', 1, 'skew-45'), ('IW', 1, 'rot270'), ('MS', 6, 'rot270'), ('SA', 2, 'rot90'), ('MZ3', 2, 'rot90')],
    '14_ナイター武雄': [('NT', 1, o), ('NT', 2, o)],  # 2026-10-04 きれいな紙で車番「4」を「0」と読み1Rが全員人に回った（同じページを1つのPDFに重ねると重なりの検査で人に回るので、場面を分ける）
    '15_ナイター逆さ': [('NT', 1, r18), ('NT', 2, r18)],
    '16_ナイター画質': [('NT', 1, 'jpeg'), ('NT', 2, 'low')],
    '10_大量': [('MS', n, o) for n in range(1, 13)] + [('MZ3', n, o) for n in (1, 2, 3)],
}


def variant(g: np.ndarray, v: str) -> np.ndarray | None:
    """グレーの画像 g を、画質の変え方 v のとおりに変えて返す。
    skew+2・skew-4 など：その角度だけ傾ける。rot90・rot270・rot180：右に90度・左に90度・180度回す。jpeg：画質60のJPEGにして戻す。
    low：0.55倍に縮めて元の大きさに戻し、白黒にする。noise：点の汚れとFAXの縦横のすじを足す（写しに書く）。それ以外（orig）：そのまま"""
    if v.startswith('skew'):  # 紙が少し傾いてスキャンされた（左右の斜め）。skew+2 / skew-4 など
        a = float(v[4:])
        h, w = g.shape
        M = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0)
        return cv2.warpAffine(g, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=255)
    if v == 'rot90':
        return cv2.rotate(g, cv2.ROTATE_90_CLOCKWISE)
    if v == 'rot270':
        return cv2.rotate(g, cv2.ROTATE_90_COUNTERCLOCKWISE)
    if v == 'rot180':
        return cv2.rotate(g, cv2.ROTATE_180)
    if v == 'jpeg':
        return cv2.imdecode(cv2.imencode('.jpg', g, [cv2.IMWRITE_JPEG_QUALITY, 60])[1], cv2.IMREAD_GRAYSCALE)
    if v == 'low':
        h, w = g.shape
        s = cv2.resize(g, (int(w * 0.55), int(h * 0.55)), interpolation=cv2.INTER_AREA)
        return cv2.threshold(cv2.resize(s, (w, h), interpolation=cv2.INTER_LINEAR), 160, 255, cv2.THRESH_BINARY)[1]
    if v == 'noise':
        rng = np.random.default_rng(1)
        g = g.copy()
        m = rng.random(g.shape)
        g[m < 0.003] = 0
        g[m > 0.997] = 255
        for _ in range(6):  # FAXの縦横のすじ
            if rng.random() < 0.5:
                y = rng.integers(0, g.shape[0])
                g[y : y + 3, :] = 0
            else:
                x = rng.integers(0, g.shape[1])
                g[:, x : x + 2] = 0
        return g
    return g


PC = {}


def page_dir(key: str, n: int, v: str) -> str:
    """紙 key の n ページ目を、画質の変え方 v で読み取ったページの読みのフォルダを返す。
    cache_oni に読み取り済み（p01.json）があればそれを使い、無ければPDFから画像を作って変え、読み取りと見出しの読み直しをして残す"""
    d = f'{CO}/pages/{S[key]}__p{n:02d}__{v}'
    if glob.glob(d + '/p01.json'):
        return d
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    if S[key] not in PC:
        PC.clear()
        PC[S[key]] = pdfimg.pages(P(S[key]))
    g = variant(pdfimg.scaled(PC[S[key]][n - 1]), v)
    pr, hr = readers()
    job = PdfJob()
    pr.ocr_image(job, g, 'p01', d, f'{S[key]}.pdf')  # pyright: ignore[reportArgumentType]  g は画質を変えた画像。変え方が jpeg のときは JPEG にして読み戻すので、読み戻しに失敗すると None（鬼テストの紙ではこれまで起きていない。起きればここで例外になり試験が止まる）
    job.flush()
    hr.run_dir(job, d)
    return d


# 正解：ファイル・R・車番 → 行。ページ→R はそのファイルを単独で読んだときの結果から
truth = list(csv.DictReader(open(HERE + '/truth_all.csv', encoding='utf-8-sig')))
TP = collections.defaultdict(list)
if os.path.exists(HERE + '/truth_pages.csv'):
    for _r in csv.DictReader(open(HERE + '/truth_pages.csv', encoding='utf-8-sig')):
        TP[_r['ファイル']].append(_r)
# 日々の紙（2026-10-04）：add_truth.py で正解に足した紙のうち、上の S に無いものを、そのままのページで1場面ずつ自動で足す
for _st in sorted({r['ファイル'] for r in truth} - set(S.values())):
    if not _st.startswith('松戸') and not find_pdfs(_st):  # 2026-10-19 try/except をなくす（精髄 04 I15）。P が IndexError にする「PDF が見つからない紙」を先に条件で分けて飛ばす
        logger.debug(f'日々の紙の PDF が試験のPDFの置き場・読込済の置き場に無いので、わざと壊す試験の場面に足さない: {_st}')  # 照合の試験の出力を崩さないよう DEBUG
        continue
    _k = 'D' + _st[-17:]
    S[_k] = _st
    VEN[_k] = next(r['場'] for r in truth if r['ファイル'] == _st)
    # 載っているページは、確かめ済みのページ→R の表（truth_pages.csv：正解の登録番号で引いた表）から。無ければ本番の結果から
    # （2026-10-04：本番の古い結果でRが空・ページが抜けた紙（いわき平3R・小松島1R）は、直したあとの正しい確定を誤りに数えた）
    _pg = sorted({int(r['ページ'][1:]) for r in TP.get(_st, [])})
    if not _pg:
        _rc = f"{testcfg.get('結果の置き場')}/{_st}.csv"
        if not os.path.exists(_rc):
            continue
        _pg = sorted({int(r['ページ'][1:]) for r in csv.DictReader(open(_rc, encoding='utf-8-sig')) if r.get('ページ', '').startswith('p')})
    SCN['日々_' + _st] = [(_k, n, o) for n in _pg]


def page_R(stem: str) -> dict[str, str]:
    """紙 stem のページごとのレース番号（{'p01': '1', ...}）を返す。確かめ済みの表（truth_pages.csv）にあればそこから、
    無ければ本番の結果のCSV（無ければ cache_bench の r2.csv）で、ページごとにいちばん多いレース番号を使う。どれも無ければ空"""
    if TP.get(stem):
        return {r['ページ']: r['R'] for r in TP[stem]}
    for f in [f"{testcfg.get('結果の置き場')}/{stem}.csv"] + glob.glob(f'{HERE}/cache_bench/k0_{stem}/r2.csv'):
        if os.path.exists(f):
            c = collections.defaultdict(collections.Counter)
            for r in csv.DictReader(open(f, encoding='utf-8-sig')):
                if r['R']:
                    c[r['ページ']][r['R']] += 1
            return {p: x.most_common(1)[0][0] for p, x in c.items()}
    return {}


PR = {k: page_R(s) for k, s in S.items()}


def run(name: str, pages: list[tuple[str, int, str]]) -> tuple[collections.Counter[str], list[tuple[Any, ...]]]:
    """場面 name を流す：pages（紙・ページ・画質の変え方の並び）の読みを1本のPDFの扱いに並べ、本番と同じく照合とAI（AI があるときだけ）を通し、正解と比べる。
    結果の行を画面と logs/oni_結果.txt に出し、(数えた物, 確定の誤りと警告なしの抜けの一覧) を返す"""
    t0 = time.time()
    d = f'{CO}/scn/{name}'
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for k, (key, n, v) in enumerate(pages, 1):
        J = json.load(open(page_dir(key, n, v) + '/p01.json'))
        J['page'] = f'p{k:02d}'
        J['pdf'] = f'{name}.pdf'
        json.dump(J, open(f'{d}/p{k:02d}.json', 'w'), ensure_ascii=False)
    t1 = time.time()
    judge().forget()
    job = PdfJob()  # 場面は1本のPDFの扱い。本番（watch/process_pdf.py）と同じく、PDFごとに新しい入れ物を作る（前のPDFの覚え（AIの答えなし・Tesseract の失敗）を持ち越さない）
    out = d + '/result.csv'
    judge().main([d, '-o', out], job)
    if AI is not None:
        AI.run(out, d, job, lambda m: None)
    rows = list(csv.DictReader(open(out, encoding='utf-8-sig')))
    c = collections.Counter()
    bad = []
    exp = []  # このPDFに載っている選手の正解
    for k, (key, n, v) in enumerate(pages, 1):
        R = PR[key].get(f'p{n:02d}')
        exp += [dict(t, ページ=f'p{k:02d}') for t in truth if t['ファイル'] == S[key] and R and t['R'] == R]
    byreg = collections.defaultdict(list)
    for t in exp:
        byreg[t['登録番号']].append(t)
    for r in rows:
        if not r['登録番号']:
            continue
        ok = r['判定'].startswith('確定')
        c['確定' if ok else '要確認'] += 1
        if not r['場']:
            c['場が決まらない'] += 1
        if not ok:
            continue
        ts = [t for t in byreg.get(r['登録番号'], []) if t['ページ'] == r['ページ']]
        if not ts:
            bad.append(('正解に無い選手を確定', r['ページ'], r['登録番号']))
            continue
        t = ts[0]
        for col in ('場', 'R', '車番', '登録番号') + (('整理番号',) if t['整理番号'] else ()):
            if str(r[col]) != str(t[col]):
                bad.append((col + 'の誤り', r['ページ'], r['登録番号'], r['選手名'], '出た', r[col], '正解', t[col]))
    outp = {(r['ページ'], r['登録番号']) for r in rows if r['登録番号']}
    warnp = {r['ページ'] for r in rows if not r['登録番号'] or re.search('抜けの疑い|並びが紙と合わない|選手数', r.get('理由', ''))}
    # 同じページ・同じ車番に要確認の行があれば、人が紙を見るので警告ありに数える（登録番号を読み違えた行など）
    carq = {(r['ページ'], r['車番']) for r in rows if r['登録番号'] and not r['判定'].startswith('確定')}
    for t in exp:
        if (t['ページ'], t['登録番号']) not in outp:
            w = t['ページ'] in warnp or (t['ページ'], t['車番']) in carq
            c['抜け(警告あり)' if w else '抜け(警告なし)'] += 1
            if not w:
                bad.append(('警告なしの抜け', t['ページ'], t['登録番号'], t['場'], t['R'] + 'R'))
    msg = (
        f"[{name}] {len(pages)}ページ 正解{len(exp)}人 確定{c['確定']} 要確認{c['要確認']} 場が決まらない{c['場が決まらない']} "
        f"抜け(警告あり){c['抜け(警告あり)']} 抜け(警告なし){c['抜け(警告なし)']} 確定の誤り{len([b for b in bad if b[0] != '警告なしの抜け'])} "
        f"読み取り{t1 - t0:.0f}秒 照合とAI{time.time() - t1:.0f}秒"
    )
    logger.info(msg)
    for b in bad:
        logger.info(f'     {b}')  # 前の print('    ', b) と同じ並び（空白5つ＋中身）。照合の試験はこの頭の形で行を拾う
    os.makedirs(LOGD + '/logs', exist_ok=True)
    with open(LOGD + '/logs/oni_結果.txt', 'a') as fo:
        fo.write(time.strftime('%H:%M ') + msg + '\n' + ''.join(f'    {b}\n' for b in bad))
    return c, bad


if __name__ == '__main__':
    import testlog

    testlog.setup()  # 表示を loguru で画面へ出す（照合の試験から読み込まれたときは、照合の試験が用意する）
    os.makedirs(CO + '/pages', exist_ok=True)
    os.makedirs(CO + '/scn', exist_ok=True)
    readers()[0].engine.get()(np.full((200, 600, 3), 255, np.uint8))
    judge().warm()
    C = json.load(open(testcfg.get('現場の設定'), encoding='utf-8-sig'))
    os.makedirs(LOGD + '/logs/oni_book', exist_ok=True)
    AI = AiChecker.setup(C, LOGD + '/logs/oni_book', Settings.from_env().ai_key_file, judge().roster)
    names = sys.argv[1:] or list(SCN)
    for nm in names:
        run(nm, SCN[nm])
