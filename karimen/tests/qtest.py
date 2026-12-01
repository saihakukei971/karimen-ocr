"""直す前と後を同じ条件で比べる（AIなし）。使い方: qtest.py コードのフォルダ 出力フォルダ [部分...]
部分: rescore（正解269人×3向き） oni（鬼テスト全場面） prod（本番の作業フォルダのうち正解のある紙） fault（わざと壊す試験）
2026-10-08 リファクタリングPR1で直したこと
・場所は test_config.json から読む（直書きをやめた）。入力は本番から写して固定した試験のデータ（正解の表・読み取り済みのページ・名簿・開催場マスタ）
・名簿と開催場マスタの場所を、読み取りの部品を読み込む前に環境変数で渡す（前は本番の名簿.csv を読んでいて、毎朝の書き換えで結果が揺れた）
・鬼テストの読み取り済みのページは、出力フォルダへ写してから使う（前は本番の cache_oni を共有していて、直した版が書き換えるおそれがあった）
・summary.txt は毎回書き直す（前は追記で、2回目の中身が混ざった）。わざと壊す試験の作業も出力フォルダの中で行う"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any, NoReturn
    from collections.abc import Callable

import sys
import os
import csv
import glob
import collections
import re
import time
import json
import subprocess
import shutil

CODE, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
PARTS = sys.argv[3:] or ['rescore', 'oni', 'prod', 'fault']
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import testcfg
import testlog
from loguru import logger

testlog.setup()  # 表示は loguru で出す（settings/logging.json の「道具の画面」の形。print は使わない）

CFG = testcfg.load()
testcfg.stop_if_images_missing(CFG['試験のデータの置き場'])  # 画像が読めないまま流すと、黙って違う結果になる（2026-10-09）
testcfg.set_env()  # 名簿・開催場マスタ・Tesseract などの場所（読み取りの部品を読み込む前に入れる）
os.environ['KARIMEN_TODAY'] = CFG['試験の今日']  # 年齢を数える日を固定する（見本と同じ日。わざと壊す試験の子の処理にも渡る）
sys.path.insert(0, CODE)
os.chdir(CODE)
sys.argv = ['x']
# わざと壊す試験（子の処理）は、重い部品を読み込む前のいちばん最初に流し、結果は最後の同じ位置に書く（2026-10-08：
# 親が照合の部品を持ったまま子を起動すると、空きメモリが足りなくなり試験が止まり続けた）
FK = [p.split(':', 1)[1] for p in PARTS if p.startswith('fault:')]  # fault:car0 のように壊し方を1つずつ選べる
FAULT_OUT = None
if 'fault' in PARTS or FK:
    tc = os.path.join(OUT, 'test_config.json')
    json.dump(dict(CFG, 試験の出力の置き場=OUT), open(tc, 'w', encoding='utf-8'), ensure_ascii=False)  # 作業と記録は出力フォルダの中に
    FAULT_OUT = subprocess.run(
        [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fault_test.py')] + FK,
        capture_output=True,
        text=True,
        cwd=CODE,
        env=dict(os.environ, KARIMEN_TEST_CONFIG=tc, KARIMEN_CODE=CODE),
    ).stdout
import numpy as np  # noqa: F401  （前と同じ順番で読み込む）
from ocr import pages as ocr_pages  # noqa: F401  （前と同じ順番で読み込むために残す）
from judge import result as extract  # noqa: F401
from judge.ai.check import AiChecker
from judge.ai.send.gemini import GeminiSender
from common.config import Settings
from common.job import PdfJob

JUDGE = extract.build(Settings.from_env())  # 照合の入口（本番と同じく1回だけ作って使う）
JOB = PdfJob()  # 照合だけを流すので、向きをそろえた画像はメモリに無い（前と同じくディスクから読む）

MAIN = CFG['試験のデータの置き場']  # 名前は前のまま（MAIN）。中身は固定した試験のデータ
SUMMARY = os.path.join(OUT, 'summary.txt')
STAGED = '固定データの写し'  # 本番の紙・正解の紙のページの読みを、画像の場所を書き替えて写す所（出力フォルダの中。2026-10-15。正解の紙は 2026-10-19 から）
testlog.to_file(SUMMARY)  # 試験の結果のまとめ（見本と1文字ずつ比べるので本文だけ。毎回作り直す）


def P(*a: object) -> None:
    """結果の1行を、画面と summary.txt の両方に出す（並べ方は前の print と同じ：値の間に空白1つ）"""
    logger.bind(file=SUMMARY).info(' '.join(str(x) for x in a))


class Down:
    """AIの送り口の身代わり。送ると必ず通信の失敗を起こす（AIなしの試験）"""

    class models:
        """送り口の中の、問い合わせを送る所（generate_content）"""

        @staticmethod
        def generate_content(*a: Any, **k: Any) -> NoReturn:
            """どの問い合わせも送らずに、通信の失敗（ConnectionError）を起こす"""
            raise ConnectionError('AIなしの試験')


JUDGE.warm()  # 照合の部品だけ立ち上げる。ページ全体を読む部品（いちばん大きい）はここでは使わないので立ち上げない（2026-10-08：立ち上げたまま
# わざと壊す試験の子の処理を起動すると、空きメモリが足りなくなり試験が止まった。鬼テストで読み取り済みでないページがあれば、そのとき立ち上がる）
C = json.load(open(CFG['現場の設定'], encoding='utf-8-sig'))
os.makedirs(OUT + '/book', exist_ok=True)
AI = AiChecker.setup(C, OUT + '/book', Settings.from_env().ai_key_file, JUDGE.roster)
AI.client = GeminiSender(Down())  # AIには送らない（送ると必ず失敗する身代わり。2026-10-19 から Gemini の送り口に入れて渡す）


def quiet(f: Callable[..., Any], *a: object) -> Any:
    """照合を、途中の表示を画面に出さずに流す。表示のうち「失敗」を含む行だけを結果に出す"""
    with testlog.capture() as got:
        r = f(*a)
    for ln in got:
        if '失敗' in ln:
            P('  !!', ln)
    return r


# 2026-10-19：本番の紙・正解の紙も、鬼テスト（oni.py）と同じく、照合の前に今の版で見出しの読み直し（ocr/header_race.py）をやり直す。
# 前は固定データ（10/13 作成）のページの読みのまま照合し、見出しの読み直しの直しが測れなかった（佐世保 10/01 09:18 の6Rの7人は、今の版なら確定するのに人に回っていた）
_HR: list[Any] = []  # 見出しの読み直しの部品（初めて使うときに1つだけ作る）


def reread_head(src: str, dst: str) -> str:
    """固定データのページのフォルダ src を dst へ写し（testcfg.stage_pages）、今の版で見出しの読み直しをやり直す。固定データは書き替えない。dst を返す"""
    pd = testcfg.stage_pages(src, dst)
    if not _HR:
        from ocr import header_race

        _HR.append(header_race.HeaderReader())
    quiet(_HR[0].run_dir, PdfJob(), pd, None, True)
    return pd


P('== 開始', time.strftime('%H:%M:%S'), CODE)
if 'rescore' in PARTS:
    gt = {(r['ファイル'], r['R'], r['車番']): r for r in csv.DictReader(open(MAIN + '/truth.csv', encoding='utf-8-sig'))}
    CLEAN = {'_2026_10_01_09_18_12_212284', '_2026_10_01_10_52_33_212284', '_2026_10_01_11_00_00_212284', '_2026_10_01_12_31_42_212284', '_2026_10_01_17_19_17_212315'}
    for name in ('m0', 'm180', 'm90'):
        st = collections.defaultdict(collections.Counter)
        for stem in sorted({k[0] for k in gt}):
            d = f'{MAIN}/cache_bench/{name}_{stem}'
            if not glob.glob(d + '/p*.json'):
                continue
            o = f'{OUT}/rescore/{name}_{stem}.csv'
            os.makedirs(os.path.dirname(o), exist_ok=True)
            pd = reread_head(d, os.path.join(OUT, STAGED, f'{name}_{stem}'))  # 2026-10-19 写しで見出しを読み直してから照合する（前は固定データをそのまま照合）
            t0 = time.time()
            rows = quiet(JUDGE.main, [pd, '-o', o], JOB)
            s = st['きれい' if stem in CLEAN else '汚い']
            s['秒'] += time.time() - t0  # pyright: ignore[reportArgumentType]  数えの入れ物（Counter）に秒（小数）も足している
            for r in rows:
                g = gt.get((stem, str(r.get('R', '')), str(r.get('車番', ''))))
                ok = r['判定'].startswith('確定')
                s['確定' if ok else '要確認'] += 1
                if ok and (not g or g['整理番号'] != r['整理番号'] or g['登録番号'] != r['登録番号']):
                    s['誤り'] += 1
                    P('  誤り', name, stem, r['R'], r['車番'], r['整理番号'], g and g['整理番号'])
            s['正解'] += sum(1 for k in gt if k[0] == stem)
            warn = [r for r in rows if not r.get('登録番号') and '読み取れ' in r.get('理由', '')]
            warn += [dict(R=r.get('R', ''), 車番='') for r in rows if re.search(r'抜けの疑い|並びが紙と合わない', r.get('理由', ''))]
            # 2026-10-19：結果に居るかは、鬼テスト（oni.py）と同じく正解の選手の登録番号で見る。前は「R番号＋車番」で照らし、R番号を読み違えた要確認の行を抜けと数え、
            # 別の選手の行がその R番号・車番に入れば居ると数えた。居ないときは、同じ R番号・車番に要確認の行があれば警告ありに数える（登録番号を読み違えた行など）
            outreg = {str(r['登録番号']) for r in rows if r.get('登録番号')}
            carq = {(str(r.get('R', '')), str(r.get('車番', ''))) for r in rows if r.get('登録番号') and not r['判定'].startswith('確定')}
            for k in [k for k in gt if k[0] == stem and str(gt[k]['登録番号']) not in outreg]:
                w = (k[1], k[2]) in carq or any((not str(r.get('R', '')) or str(r.get('R')) == k[1]) and (not str(r.get('車番', '')) or str(r.get('車番')) == k[2]) for r in warn)
                s['抜け(警告あり)' if w else '抜け(警告なし)'] += 1
                if not w:
                    P('  警告なしの抜け', name, stem, k[1] + 'R', k[2] + '番車')
        for g_, s in st.items():
            P(f"[{name}] {g_}: 確定{s['確定']}/{s['正解']} 要確認{s['要確認']} 確定の誤り{s['誤り']} 抜け(警告あり){s['抜け(警告あり)']} 抜け(警告なし){s['抜け(警告なし)']} 照合{s['秒']:.0f}秒")
if 'prod' in PARTS:
    truth = collections.defaultdict(dict)
    for r in csv.DictReader(open(MAIN + '/truth_all.csv', encoding='utf-8-sig')):
        truth[r['ファイル']][(r['R'], r['車番'])] = r
    tot = collections.Counter()
    for d in sorted(glob.glob(MAIN + '/cache/*__*/')):
        stem = os.path.basename(d.rstrip('/')).split('__')[0]
        if stem not in truth or not glob.glob(d + 'p*.json'):
            continue
        o = f'{OUT}/prod/{stem}.csv'
        os.makedirs(os.path.dirname(o), exist_ok=True)
        # ページの読みを出力フォルダへ写し、画像の場所を固定データの中にして照合する（2026-10-15。前は固定データの場所のまま渡し、
        # 画像は写す前の本番の作業フォルダに置いたシンボリックリンクを通って読んでいた）。写した物は見本と比べない（golden.py の SKIP_DIRS）
        pd = reread_head(d, os.path.join(OUT, STAGED, os.path.basename(d.rstrip('/'))))  # 2026-10-19 写した後に見出しを読み直す
        t0 = time.time()
        rows = quiet(JUDGE.main, [pd, '-o', o], JOB)
        sec = time.time() - t0
        T = truth[stem]
        c = collections.Counter()
        bad = []
        for r in rows:
            if not r.get('登録番号'):
                continue
            ok = r['判定'].startswith('確定')
            c['確定' if ok else '要確認'] += 1
            if not ok:
                continue
            t = T.get((str(r['R']), str(r['車番'])))
            if not t or t['登録番号'] != r['登録番号'] or (t['整理番号'] and t['整理番号'] != r['整理番号']) or (t['場'] and t['場'] != r['場']):
                bad.append((r['ページ'], r['R'], r['車番'], r['整理番号'], r['登録番号'], t and (t['R'], t['車番'], t['整理番号'], t['登録番号'])))
        # 2026-10-19：結果に居るかは、鬼テスト（oni.py）と同じく正解の選手の登録番号で見る。前は「R番号＋車番」で照らし、松山10/03 13:48 12R（R番号が読めない）・
        # 松阪10/03 16:38 12R（2Rと読んだ）の16人を、要確認の行があるのに抜け(警告なし)と数えた。居ないときは、同じ R番号・車番に要確認の行があれば警告ありに数える
        outreg = {str(r['登録番号']) for r in rows if r.get('登録番号')}
        carq = {(str(r.get('R', '')), str(r.get('車番', ''))) for r in rows if r.get('登録番号') and not r['判定'].startswith('確定')}
        warn = [r for r in rows if not r.get('登録番号')] + [dict(R=r.get('R', ''), 車番='') for r in rows if re.search(r'抜けの疑い|並びが紙と合わない|選手数', r.get('理由', ''))]
        for k in T:
            if str(T[k]['登録番号']) in outreg:
                continue
            w = k in carq or any((not str(r.get('R', '')) or str(r.get('R')) == k[0]) and (not str(r.get('車番', '')) or str(r.get('車番')) == k[1]) for r in warn)
            c['抜け(警告あり)' if w else '抜け(警告なし)'] += 1
        c['正解'] = len(T)
        c['誤り'] = len(bad)
        tot.update(c)
        tot['秒'] += sec  # pyright: ignore[reportArgumentType]  数えの入れ物（Counter）に秒（小数）も足している
        P(f"[prod_{stem}] 正解{c['正解']} 確定{c['確定']} 要確認{c['要確認']} 確定の誤り{c['誤り']} 抜け(警告あり){c['抜け(警告あり)']} 抜け(警告なし){c['抜け(警告なし)']} 照合{sec:.1f}秒")
        for b in bad:
            P('    誤り', b)
    P(
        f"[prod_合計] 正解{tot['正解']} 確定{tot['確定']} 要確認{tot['要確認']} 確定の誤り{tot['誤り']} "
        f"抜け(警告あり){tot['抜け(警告あり)']} 抜け(警告なし){tot['抜け(警告なし)']} 照合{tot['秒']:.0f}秒"
    )
if 'oni' in PARTS:
    import oni

    S_ = OUT + '/oni'
    os.makedirs(S_ + '/scn', exist_ok=True)
    if not os.path.exists(S_ + '/pages'):
        shutil.copytree(MAIN + '/cache_oni/pages', S_ + '/pages')
    oni.CO = S_
    oni.JUDGE = JUDGE  # 鬼テストも同じ照合の入口を使う（前と同じく部品を2つ立ち上げない）
    oni.AI = AI  # AIの確かめも同じ物（送ると必ず失敗する身代わり）を使う
    oni.LOGD = OUT
    os.makedirs(OUT + '/logs', exist_ok=True)
    for nm in oni.SCN:
        with testlog.capture() as got:
            oni.run('AI停止_' + nm, oni.SCN[nm])
        for ln in got:
            if ln.startswith('[') or ln.startswith('     (') or '失敗' in ln:
                P(ln)
if FAULT_OUT is not None:
    for ln in FAULT_OUT.splitlines():
        if ln.startswith('[') or ln.startswith('     ('):
            P(ln)
P('== 終わり', time.strftime('%H:%M:%S'))
