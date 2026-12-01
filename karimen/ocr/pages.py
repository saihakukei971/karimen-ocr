"""仮メンFAXのPDFを1ページずつ画像にし、向きをそろえて、RapidOCRで文字と位置を読み、JSONに保存する（前の ocr_pages.py。2026-10-08 ocr フォルダへ移した）。
使い方: python -m ocr.pages PDF [出力dir]   （karimen の中で動かす）
・PDF→画像：PDFの中のスキャン画像を直接取り出す（ocr/pdf/image.py。1ファイル0.1秒以下）。扱えない形のPDFだけ Windows 標準の PDF 部品（render.ps1）で描き直す。
  描き直しの台本 render.ps1 は、Windows の一時フォルダに無い・中身が違うときに、プログラムの置き場（karimen の中）の render.ps1 から写してから呼ぶ（2026-10-10）
・向き：文字の場所探しは1回だけ。長い箱を約24個「そのまま」と「逆さ」で読み比べて向きを決め、その向きで全部の箱を読む
  （逆さの紙でも読み取りは1回分の時間で済む）。横長のページは先に左回りに90度回して縦長にしてから同じことをする。
  決まらないときだけ、さらに90度回して1回やり直す
・見張りの起動の準備（watch/startup.py）が PageReader を1つだけ作り、PDFごとの処理（watch/process_pdf.py）が load_pages() と ocr_image() を呼ぶ。
  読み取り部品は1回だけ立ち上げて使い回す（2026-10-10 説明を直した。前は「見張り（watcher.py）が作る」と書いていた）
・PDF を描き直す PowerShell の呼び出しは render の1か所だけ（あっせん表の道具 assen_ocr.py も、置き場を変えてここを呼ぶ）"""

from loguru import logger
from common.logsetup import add_detail, setup_tool, stop_reasons
from common.catch import catch, chained
import sys
import os
import json
import time
import glob
import subprocess
import threading
import gc
import cv2
from ocr.pdf import image as pdfimg  # PDFからページの画像を取り出す（前の pdfimg.py。2026-10-08 ocr フォルダへ移し、2026-10-10 ocr/pdf フォルダへ移した）
from ocr.page_engine import PageEngine  # ページ全体を読む部品（2026-10-09 page_engine.py へ分けた）
from ocr.orient import read_oriented  # 向きをそろえて読む（2026-10-09 orient.py へ分けた）
from common.job import PdfJob  # PDF1本の間だけ覚える物（向きをそろえた画像・裏で保存しているスレッド）
from common import image_io  # 画像の読み書き（日本語を含む場所でも読み書きできる形。2026-10-08）
from common.fileio import write_then_replace
from ocr.pdf.image import RENDER_WIDTH  # 縦長のページの幅（画素）。直接取り出した画像をそろえる幅と同じ値を1か所で決める（2026-10-10）
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    import numpy as np


SCRIPT_NAME = 'render.ps1'
SCRIPT_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), SCRIPT_NAME)


def wslpath_to_win(p: str) -> str:
    """WSL の場所を Windows の場所に直す（wslpath -w を呼ぶ。PowerShell に渡すため）。
    2026-10-10 名前を winpath から変えた：見張りの記録の watch/base/log.py にも同じ名前で中身の違う物（/mnt/ の形を文字で直すだけ）があり、まぎれるため"""
    return subprocess.run(['wslpath', '-w', p], capture_output=True, text=True).stdout.strip()


def ensure_script(win_tmp: str, src: str = SCRIPT_SRC) -> str:
    """描き直しの台本（render.ps1）を Windows の一時フォルダ win_tmp に用意する。写したら写した訳（「無い」「中身が違う」「読めない（種類: 文）」）、
    もう同じ中身があれば何もせず ''（2026-10-19 前は True・False。写した訳を起動の記録に出すため）。
    副作用：win_tmp が無ければ作る。写すときは一時ファイルに書いてから置き替える（書きかけの台本を PowerShell に読ませない）
    （2026-10-10。前は手で置いた台本をそのまま呼んでいて、一時フォルダの掃除で消えると、画像を直接取り出せない PDF が読めなくなった）"""
    dst = os.path.join(win_tmp, SCRIPT_NAME)
    caught: list[BaseException] = []
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        with open(src, 'rb') as f:
            want = f.read()
    if caught:
        e = caught[0]
        raise RuntimeError(f'描き直しの台本の元が読めないので、PDFを画像にできません: {src}（{type(e).__name__}: {e}）。対処: プログラムの置き場に karimen\\render.ps1 があるか確かめる') from e
    caught = []
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        with open(dst, 'rb') as f:
            have = f.read()
        if have == want:
            return ''
        why = '中身が違う'
    bad = None  # 読めなかった例外（無いのは失敗ではないので入れない）
    if caught:
        e = caught[0]
        why = '無い' if isinstance(e, FileNotFoundError) else f'読めない（{type(e).__name__}: {e}）'
        bad = None if isinstance(e, FileNotFoundError) else e
    caught = []
    with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        os.makedirs(win_tmp, exist_ok=True)
        with write_then_replace(dst) as tmp, open(tmp, 'wb') as fw:
            fw.write(want)
    if caught:
        e = caught[0]
        raise RuntimeError(
            f'描き直しの台本（render.ps1）が Windows の一時フォルダに{why}ので写そうとしたが、写せないので、PDFを画像にできません: {src} → {dst}（{type(e).__name__}: {e}）。'
            '対処: 設定.json の「Windowsの一時フォルダ」の場所と、そこに書けるかを確かめる'
        ) from e
    logger.opt(exception=bad).warning(f'描き直しの台本（render.ps1）が Windows の一時フォルダに{why}ので、プログラムの置き場の物を写した: {src} → {dst}')
    return why


def render(win_tmp: str, pdf: str, key: str, sub: str = 'pdf', width: int = RENDER_WIDTH) -> list[str]:
    """PDFを1ページずつPNGにする（Windowsの部品。直接取り出せないPDFのときだけ使う）。PNGのパス一覧を返す。
    PowerShell の呼び出しはここの1か所だけ（2026-10-10 あっせん表の道具にあった写しをまとめた）。画像が1枚もできなければ RuntimeError"""
    imgdir = os.path.join(win_tmp, sub, key)
    if not glob.glob(imgdir + '/p*.png'):
        os.makedirs(imgdir, exist_ok=True)
        ensure_script(win_tmp)
        r = subprocess.run(
            [
                'powershell.exe',
                '-NoProfile',
                '-ExecutionPolicy',
                'Bypass',
                '-File',
                wslpath_to_win(os.path.join(win_tmp, SCRIPT_NAME)),
                '-pdf',
                wslpath_to_win(pdf),
                '-outdir',
                wslpath_to_win(imgdir),
                '-width',
                str(width),
            ],
            capture_output=True,
        )
        # 失敗の見分け：終了コードが0でも、画像が1枚もできなければ失敗（PowerShell は render.ps1 が無いときも終了コード0を返し、
        # 前は0ページの PDF として黙って「対象外」になった。2026-10-10 試験で見つけた）
        if r.returncode or not glob.glob(imgdir + '/p*.png'):
            # PowerShell の出す文は Windows の文字コード（日本語の Windows では CP932）。前は UTF-8 として読もうとして UnicodeDecodeError で落ち、
            # 本当の理由が記録に出なかった（2026-10-10 試験で見つけた）。読めない字は置き換える。エラーの文（標準エラー出力）があればそれを、無ければ出力を出す
            # （出力には PowerShell のあいさつの文が入るので、混ぜると末尾がそれで埋まる）
            said = (r.stderr.strip() or r.stdout.strip()).decode('cp932', errors='replace')
            raise RuntimeError(f'PDFを画像にできません（PowerShell の終了コード {r.returncode}・できた画像0枚）: {said[-500:]}')
    return sorted(glob.glob(imgdir + '/p*.png'))


class PageReader:
    """PDFをページの画像にし、向きをそろえて読み、ページの読み（JSON）と向きをそろえた画像を置く。寿命：起動から終わりまで
    ・engine：ページ全体を読む部品（PageEngine。初めて使うときに立ち上げる）
    ・everyone：向きの判定に使う名簿の全選手（Roster.everyone。名簿を読み直すと中身が入れ替わる）
    ・win_tmp：Windows の一時フォルダ（描き直しの置き場。設定.json の「Windowsの一時フォルダ」）"""

    def __init__(self, win_tmp: str, everyone: set[int]) -> None:
        """ページ全体を読む部品の入れ物（立ち上げは初めて読むとき）・向きの判定に使う名簿の全選手・Windows の一時フォルダを持つ"""
        self.engine = PageEngine()
        self.everyone = everyone
        self.win_tmp = win_tmp

    def load_pages(self, pdf: str, key: str) -> 'tuple[list[tuple[str, Any]], str]':
        """ページ名とグレー画像（今までの描き直しと同じ大きさ）の組の一覧。(一覧, 取り出し方) を返す"""
        caught: list[BaseException] = []
        with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            ims = pdfimg.pages(pdf)
            return [(f'p{k:02d}', pdfimg.scaled(im)) for k, im in enumerate(ims, 1)], '直接'
        if caught:  # 直接取り出せたときは上で返すので、ここに来るのは受け止めたときだけ
            e = caught[0]
            # 直接取り出せなかった理由の全文と道筋（どこで起きたか）を「注意」で出す（2026-10-10。前は台帳のメモに頭の40字だけで、道筋は残らなかった）。
            # 台帳のメモ（返す取り出し方の文）は前のまま
            logger.opt(exception=e).warning(f'PDFの画像を直接取り出せないので、Windows の部品で描き直す: {pdf}（{type(e).__name__}: {e}）')
            with chained(e):  # 描き直しの失敗はそのまま上へ。記録の道筋に最初の失敗（直接取り出せなかった理由）も付ける（2026-10-19）
                pngs = render(self.win_tmp, pdf, key)
            return [(os.path.splitext(os.path.basename(f))[0], image_io.imread(f, cv2.IMREAD_GRAYSCALE)) for f in pngs], f'描き直し({str(e)[:40]})'

    def ocr_image(self, job: PdfJob, gray: 'np.ndarray', name: str, out: str, pdf: str) -> int:
        """1ページ分のグレー画像を読み、out に name.json と向きをそろえた画像を置く。目印の数を返す。
        向きをそろえた画像は job に入れ、照合がディスクから読み直さずに使う（保存は裏で行い、job.flush() で書き終わりを待つ）"""
        jf = f'{out}/{name}.json'
        if os.path.exists(jf):
            return json.load(open(jf))['anchors']
        t = time.time()
        deg, im, its, n = read_oriented(self.engine, gray, self.everyone)
        rimg = f'{out}/{name}_rot.png'
        job.images[rimg] = im  # このPDFの間だけ持つ
        th = threading.Thread(target=_save, args=(rimg, im))
        th.start()
        job.writers.append(th)  # 画像の保存は裏で行う（待たない）
        with write_then_replace(jf) as tmp, open(tmp, 'w') as fw:
            json.dump(dict(pdf=pdf, page=name, img=rimg, rot=deg, shape=list(im.shape) + [3], sec=time.time() - t, anchors=n, items=its), fw, ensure_ascii=False)
        gc.collect()  # Python 3.14は大きな画像のゴミの片付けを溜める。毎ページ片付けないとメモリが1ページ約43MBずつ増えてWSLが落ちる（2026-10-02実測）
        return n


def _save(path: str, im: 'np.ndarray') -> None:
    """向きをそろえた画像を PNG（圧縮1）で path に書く。一時ファイルに書いてから置き替える（裏のスレッドで動く）"""
    with write_then_replace(path, '.tmp.png') as tmp:
        image_io.imwrite(tmp, im, [cv2.IMWRITE_PNG_COMPRESSION, 1])


if __name__ == '__main__':
    setup_tool()
    PDF = os.path.abspath(sys.argv[1])
    OUT = (
        sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cache', os.path.splitext(os.path.basename(PDF))[0])
    )  # 作業フォルダは前と同じ karimen\cache（2026-10-08 ocr フォルダへ移したので1つ上）
    os.makedirs(OUT, exist_ok=True)
    from common.config import Settings
    from data.roster import Roster

    with stop_reasons():
        _s = Settings.from_env()  # 入口が環境変数に入れた場所
    add_detail(_s.book_dir)  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く
    reader = PageReader(_s.win_tmp, Roster(_s.roster_file).everyone)  # 向きの判定に使う名簿
    job = PdfJob()
    pages, how = reader.load_pages(PDF, os.path.splitext(os.path.basename(PDF))[0])
    for name, g in pages:
        t = time.time()
        n = reader.ocr_image(job, g, name, OUT, PDF)
        logger.info(f'{name} 目印{n} {time.time() - t:.1f}秒 {how}')
    job.flush()
