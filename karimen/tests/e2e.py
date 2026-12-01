"""通しの試験（2026-10-08 リファクタリングPR1）：本番と同じ見張り（watcher.py）に、決まったPDFの組を読ませ、出てきた物を全部残す。
目的：リファクタリングの前と後で、結果のCSV・台帳・記録の文章が1文字も変わらないことを確かめる材料を作る（比べるのは golden.py）。
使い方: e2e.py コードのフォルダ 出力フォルダ
決まりごと
・本番のフォルダには一切書かない。未分類・結果・受付控え・台帳・読込済・作業フォルダ・名簿は、全部「出力フォルダ」の中に作る
・PDFは見張りを起動する前に全部置く（置いている途中に見張りが見て、読む順番が回ごとに変わるのを防ぐ）
・AIは本番の作業フォルダにある答えの控え（ai_cache.json）だけを使う。控えに無い問い合わせは送らずに失敗させる（送信0件・0円、毎回同じ結果）
・見張りは Ctrl+C と同じ合図で止める（記録に「見張りを止めた」の行が出る）。止める相手は自分が起動した処理の番号だけ（名前で探して止めない）
・本番優先：本番の未分類フォルダにPDFがある間は始めない（guard.sh を通して流す）"""

import sys
import os
import json
import glob
import datetime
import zoneinfo
import shutil
import signal
import subprocess
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import testcfg
import testlog
from loguru import logger

testlog.setup()  # 表示は loguru で出す（settings/logging.json の「道具の画面」の形。print は使わない）

CODE, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
CFG = testcfg.load()
DATA = CFG['試験のデータの置き場']  # 本番の作業フォルダ（cache）と正解のファイルがある所
PY = CFG['部品のpython']
ENTRY = CFG['見張りの入口']  # 見張りの入口（コードのフォルダから見た場所。リファクタリングで名前が変わったら test_config.json だけ直す）
SAFE = CFG['メモリの上限の道具']  # メモリの上限をかけて動かす道具（本番の起動.bat と同じ safe.sh 4500M）
TIMEOUT = 3600  # 1時間で終わらなければ止めて失敗にする（見張りが固まったときに試験が永久に待たないため）

# 1. 出力フォルダは新しく作る。前の回の出力が残っていたら消さずに止める（試験の出力は消さない決まり。2026-10-10。前は消してから作っていた）
if os.path.exists(OUT):
    testlog.stop(f'出力のフォルダがもうある: {OUT}。前の試験の出力は消さないので、毎回新しい名前のフォルダを渡す')
D = {k: os.path.join(OUT, k) for k in ('in', 'out', 'recv', 'book', 'done', 'roster', 'wintmp')}
# 2026-10-10：Windows の一時フォルダは、本番と同じ場所でなく出力の中の wintmp にする（前は本番の場所の描き直しの台本を書き替え、
# 前の回の状態で起動の記録が変わった）。描き直しの部品そのものは試験で動かさないので、Windows から見える場所でなくてよい
D['cache'] = os.path.join(OUT, 'cache_e2e')
# Windowsの部品で描き直したPDFの画像は、毎回同じにならない（2026-10-08 実測：同じPDFを2回描き直すと5,006画素違い、読み取った文字が変わった）。
# そのため、固定した試験のデータの render\ にある1回分の描き直しの画像を、毎回 wintmp\pdf へ写して使い回させる（名前は「作業フォルダの名前＋PDF」）
_rd = os.path.join(DATA, 'render')
for g in glob.glob(os.path.join(_rd, '*')):
    shutil.copytree(g, os.path.join(D['wintmp'], 'pdf', 'cache_e2e_' + os.path.basename(g)))
for d in D.values():
    os.makedirs(d, exist_ok=True)  # wintmp は上で描き直しの画像を写したときにできている

# 2. 試験のPDFを決める（読込済の日付フォルダの中身全部。名前の順）
pdfs = []
for day in CFG['通しの試験のPDF']:
    pdfs += sorted(glob.glob(os.path.join(CFG['読込済の置き場'], day, '*.pdf')))
if not pdfs:
    testlog.stop('試験のPDFが1本もありません。test_config.json の「通しの試験のPDF」と「読込済の置き場」を確かめてください')

# 3. 名簿は固定した写しをさらに写して使う（見張りの名簿づくりが本番の名簿.csv や固定した写しを書き換えないように）
shutil.copy2(CFG['名簿'], os.path.join(D['roster'], '名簿.csv'))
# 写しの更新日時は決まった値にする（2026-10-16）。記録の「〇〇に作成」と「名簿が3日以上古い」は名簿のファイルの更新日時で決まるため、
# 固定した写しを端末へ写した時刻や流した日で記録が変わっていた（デスク 10/13 13:55・ノート 10/03 22:09）。値はノートの見本と同じ
ROSTER_MTIME = datetime.datetime(2026, 10, 3, 22, 9, tzinfo=zoneinfo.ZoneInfo('Asia/Tokyo')).timestamp()
os.utime(os.path.join(D['roster'], '名簿.csv'), (ROSTER_MTIME, ROSTER_MTIME))

# 4. AIの答えの控えを、固定した作業フォルダの写しから同じ名前のフォルダへ写す（フォルダの名前＝PDFの名前＋中身の指紋の先頭8桁）
seeded = 0
for f in glob.glob(os.path.join(DATA, 'cache', '*', 'ai_cache.json')):
    dst = os.path.join(D['cache'], os.path.basename(os.path.dirname(f)))
    os.makedirs(dst, exist_ok=True)
    shutil.copy2(f, dst)
    seeded += 1

# 5. 見張りの設定（本番の設定.json と同じ項目。場所だけ出力フォルダの中にする）
conf = {
    "未分類フォルダ": D['in'],
    "読取結果フォルダ": D['out'],
    "受付控えフォルダ": D['recv'],
    "台帳フォルダ": D['book'],
    "見張りの間隔_秒": 5,
    "読込済フォルダ": D['done'],
    "AIで読み直す": True,
    "AIの1日の上限_円": 100,
    "作業フォルダ": D['cache'],
    "名簿ファイル": os.path.join(D['roster'], '名簿.csv'),
    "開催場マスタ": CFG['開催場マスタ'],  # 固定した写し
    "Tesseractの場所": CFG['Tesseractの場所'],
    "Windowsの一時フォルダ": D['wintmp'],
    "AIのキーのファイル": CFG['AIのキーのファイル'],
    "名簿_置き場のファイル": os.path.join(D['roster'], 'none.tsv'),
    "名簿_毎日の更新時刻": "05:00",
}
cf = os.path.join(OUT, '設定.json')
json.dump(conf, open(cf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# 6. PDFを先に全部置く
for p in pdfs:
    shutil.copy2(p, D['in'])

# 7. 見張りを起動する。AIの送信口を「控えに無ければ失敗」に差し替えてから、watcher.py を本番と同じく __main__ として動かす
launcher = os.path.join(OUT, '_launch.py')
open(launcher, 'w', encoding='utf-8').write(f'''import sys, runpy
from google import genai
class _NoSend:
    """AIへの送信を止める身代わり。控え（ai_cache.json）に無い問い合わせだけがここに来て、送らずに失敗する"""
    def __init__(self, *a, **k): self.models = self
    def generate_content(self, *a, **k): raise ConnectionError('試験のためAIへは送らない（控えに無い問い合わせ）')
genai.Client = _NoSend
sys.argv = [{os.path.join(CODE, ENTRY)!r}, {cf!r}]
sys.path.insert(0, {CODE!r})
runpy.run_path({os.path.join(CODE, ENTRY)!r}, run_name='__main__')
''')
env = dict(os.environ, PYTHONWARNINGS='ignore', KARIMEN_TODAY=CFG['試験の今日'])  # 年齢を数える日も見本と同じ日に固定する（場所は設定.json から見張りが読む）
for ln in open(CFG['部品の環境']):  # 部品の環境（env.sh の export 行）を、本番の起動と同じく入れる
    if ln.startswith('export '):
        for kv in ln[7:].split():
            k, v = kv.split('=', 1)
            env[k] = v.replace('$R', os.path.dirname(CFG['部品の環境']))
log = open(os.path.join(OUT, 'watch_console.txt'), 'w', encoding='utf-8')
# 2026-10-19：台本の中で & を付けて流すと SIGINT が「無視」のまま渡り、見張りに止める合図が届かず60秒後に強制で止めていた
# （記録に「見張りを止めた」が出ず、見本と合わない）。見張りを起動する前に SIGINT をふつうの扱いに戻す（起動した見張りは既定の扱いで始まる）
signal.signal(signal.SIGINT, signal.default_int_handler)
proc = subprocess.Popen(['bash', os.path.join(CODE, SAFE), '4500M', PY, launcher], cwd=CODE, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)


# 8. 全部のPDFの読み取りが終わるまで待つ（プログラム用の記録で「読み取り終了」「失敗3回」「壊れている」を数える）
def finished() -> int:
    """見張りのプログラム用の記録（記録_*.jsonl）から、読み終わったPDF（読み取り終了・壊れている・3回目の失敗）の数を数えて返す"""
    n = 0
    for f in glob.glob(os.path.join(D['book'], '記録_*.jsonl')):
        for ln in open(f, encoding='ascii'):
            e = json.loads(ln)
            if e.get('ev') in ('read_end', 'broken_pdf') or (e.get('ev') == 'read_fail' and e.get('n', 0) >= 3):
                n += 1
    return n


t0 = time.time()
while finished() < len(pdfs):
    if proc.poll() is not None:
        testlog.stop(f'見張りが途中で終わった（終了コード{proc.returncode}）。{OUT}/watch_console.txt を見てください')
    if time.time() - t0 > TIMEOUT:
        os.killpg(proc.pid, signal.SIGKILL)
        testlog.stop(f'{TIMEOUT}秒たっても終わらないので止めた')
    time.sleep(2)
time.sleep(6)  # 読込済への移動が次の回の見張りで行われるので、1回分待つ

# 9. 見張りを Ctrl+C と同じ合図で止め、終わるのを待つ
os.killpg(proc.pid, signal.SIGINT)
# 2026-10-19 try/except をなくす（精髄 04 I15）。時間切れ（TimeoutExpired）は catch（logger.catch）で受け、前と同じく強制で止めて落ちた試験にする
caught: list[BaseException] = []
with testlog.catch(subprocess.TimeoutExpired, caught.append):
    proc.wait(timeout=60)
if caught:
    with testlog.chained(caught[0]):  # 下の強制の止め・止まる理由の道筋に、時間切れをつなぐ
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        # 2026-10-19：強制で止めた回は記録の最後の「見張りを止めた」が無く、見本と比べられないので、落ちた試験として止める
        testlog.stop('止める合図から60秒たっても見張りが止まらないので、強制で止めた（記録に「見張りを止めた」が出ないため、見本とは比べられない）')
logger.info(f'通しの試験：PDF{len(pdfs)}本・AIの控え{seeded}件・{time.time() - t0:.0f}秒 → {OUT}')
