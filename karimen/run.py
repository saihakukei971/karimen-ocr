"""仮メンFAXの読み取りを一括で行う入口。
使い方: run.py 入力フォルダ 出力フォルダ --conf 設定.json [--assen あっせん表.csv] [--use-assen-folder]
・入力フォルダの直下と「仮メン」フォルダ（日付ごとのフォルダに分けてあっても拾う）のPDFを仮メンとして読む
・あっせん表は既定では使わない。--assen で対応表を渡すか、--use-assen-folder を付けたときだけ入力フォルダの「あっせん表」フォルダのPDFを読んで対応表を作る
・場所（名簿・開催場マスタ・Tesseract など）は設定.json から読む。一時フォルダ（TMPDIR）は部品の環境（env.sh）から受け取る
・入力フォルダのPDFのうち、出力フォルダにまだ結果が無いものだけを処理する（二重処理しない）
・PDF 1つごとに「<PDF名>.csv」を出力フォルダに置く。書き込みは一時ファイル→名前変更で行い、書きかけを置かない
・元のPDFは動かさない・消さない
・最後に「処理N本・成功・失敗・飛ばした・秒」を出す。1本でも失敗があれば終了コード1（2026-10-10。前は失敗があっても0で、開始・終了も出さなかった）"""

from loguru import logger
from common.logsetup import add_detail, setup_tool, stop, stop_reasons
import sys
import os
import glob
import time
import subprocess
import shutil
import json

HERE = os.path.dirname(os.path.abspath(__file__))
from common import config  # 端末ごとに変わる場所（設定.json）
from common.fileio import write_then_replace

PY = sys.executable  # 今動いている python（部品一式の python）で各段を動かす


def read_assen_folder(IN: str, CONF: str) -> list[str]:
    """--use-assen-folder のとき：入力フォルダの「あっせん表」フォルダのPDFを読んで対応表を作り、照合の段へ渡す引数を返す。読めなければ空（照合なしで続ける）"""
    AD = os.path.join(IN, 'あっせん表')
    if not glob.glob(os.path.join(AD, '*.pdf')):
        return []
    acsv = os.path.join(HERE, 'assen.csv')
    r = subprocess.run(
        [PY, os.path.join(HERE, 'assen_ocr.py')] + sorted(glob.glob(os.path.join(AD, '*.pdf'))) + ['-o', acsv, '--conf', CONF],
        capture_output=True,
        text=True,
        env=dict(os.environ, PYTHONWARNINGS='ignore'),
    )
    if r.returncode == 0:
        return ['--assen', acsv]
    # 2026-10-10：理由は道具の画面（標準の出力）に出るので、標準の出力も見せる（前は標準のエラー出力だけで、理由が見えなかった）
    logger.warning(f'あっせん表を読めませんでした（整理番号の照合なしで続けます） {(r.stderr + r.stdout)[-300:]}')
    return []


def read_one(pdf: str, OUT: str, assen: list[str], env: dict[str, str]) -> bool | None:
    """PDF1本を、ページを読む段 → 見出しの読み直しの段 → 照合の段の順に別の処理で動かし、結果の CSV を出力フォルダに置く。"""
    name = os.path.splitext(os.path.basename(pdf))[0]
    dst = os.path.join(OUT, name + '.csv')
    if os.path.exists(dst):
        return None
    cache = os.path.join(HERE, 'cache', name)
    # 読み取り済み（見出しの読み直しまで済んだ）キャッシュがあれば、重い読み取りはやり直さない
    done = glob.glob(os.path.join(cache, 'p*.json')) and all('race_no' in json.load(open(j)) for j in glob.glob(os.path.join(cache, 'p*.json')))
    steps = ([] if done else [['ocr.pages', pdf, cache], ['ocr.header_race', cache]]) + [['judge.result', cache, '-o', os.path.join(cache, 'result.csv')] + assen]
    r = None
    for step in steps:
        r = subprocess.run([PY, '-m', step[0]] + step[1:], capture_output=True, text=True, env=env, cwd=HERE)
        if r.returncode:
            logger.error(f'失敗 {name} {step[0]} {(r.stderr + r.stdout)[-800:]}')
            return False
    with write_then_replace(dst) as tmp:
        shutil.copy(os.path.join(cache, 'result.csv'), tmp)
    # 2026-10-10：照合の段の表示が空でも落ちないようにした（前は1行目を取りにいって IndexError で止まった）
    head = r.stdout.splitlines()[:1] if r is not None else []
    logger.info(head[0] if head else f'{name} 照合の段の表示が無い（結果の CSV は置いた: {dst}）')
    return True


def main(argv: list[str]) -> int:
    """一括の読み取りの入口。引数を読み、対象のPDFを1本ずつ読み、最後にまとめの行を出す。失敗が1本でもあれば1、無ければ0を返す"""
    setup_tool()
    args = [a for a in argv if a != '--use-assen-folder']
    if '--conf' not in args:
        stop(f'使い方が違う。{__doc__}')
    i = args.index('--conf')
    CONF = args[i + 1]
    del args[i : i + 2]
    with stop_reasons():
        s = config.Settings.load(CONF)  # 場所の項目を確かめ、環境変数にも入れる（各段の別の処理に渡る）
    add_detail(s.book_dir)  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く（各段の別の処理も、環境変数の台帳フォルダで同じ所に書く）
    if len(args) < 2:
        stop(f'使い方が違う。{__doc__}')
    assen = []
    if '--assen' in args:
        i = args.index('--assen')
        assen = ['--assen', args[i + 1]]
        del args[i : i + 2]
    IN, OUT = args[0], args[1]
    os.makedirs(OUT, exist_ok=True)
    # あっせん表は自動では使わない（2026-10-02：武雄であっせん表側の読み違いと一致して、誤った整理番号を確定にした。単体運用が既定）
    if '--use-assen-folder' in argv and not assen:
        assen = read_assen_folder(IN, CONF)
    env = dict(os.environ, PYTHONWARNINGS='ignore')  # 場所の設定（OCR_…）と一時フォルダは、今の環境からそのまま渡す
    # 「仮メン」フォルダは日付ごとのフォルダ（例：仮メン\20261001）に分けてあっても拾う
    pdfs = sorted(glob.glob(os.path.join(IN, '*.pdf')) + glob.glob(os.path.join(IN, '仮メン', '**', '*.pdf'), recursive=True))
    t0 = time.time()
    logger.info(f'一括の読み取りを始める: 入力 {IN}・出力 {OUT}・PDF {len(pdfs)}本（結果がもう有る物は飛ばす）')
    got = [read_one(pdf, OUT, assen, env) for pdf in pdfs]
    ok, ng, skip = got.count(True), got.count(False), got.count(None)
    summary = f'一括の読み取りを終えた: 処理{ok + ng}本・成功{ok}本・失敗{ng}本・飛ばした{skip}本・{time.time() - t0:.1f}秒'
    if ng:
        logger.error(summary + '。対処: 上の「失敗」の行の理由を見る')
        return 1
    logger.info(summary)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
