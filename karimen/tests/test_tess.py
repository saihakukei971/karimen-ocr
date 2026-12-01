"""整理番号の3人目の読み手（Tesseract）が動くかの確かめ（watch/startup.py の tess_problem）の試験（2026-10-09）。
読み手の部品は、部品が無いと何も言わずに空の答えを返すので、見張りの起動のときに確かめて、使えなければ記録に「異常」を出す"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from pathlib import Path
    from types import ModuleType
    from common.job import PdfJob

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from watch import startup  # noqa: E402


def test_missing(tmp_path: Path) -> None:
    """部品の場所にファイルが無いとき・場所が空のときは「部品が無い」で始まる理由を返すことを確かめる"""
    assert startup.tess_problem(str(tmp_path / 'tesseract')).startswith('部品が無い')  # pyright: ignore[reportOptionalMemberAccess]  無い・動かない場合の試験なので理由の文字が返る
    assert startup.tess_problem('').startswith('部品が無い')  # pyright: ignore[reportOptionalMemberAccess]  無い・動かない場合の試験なので理由の文字が返る


def test_broken(tmp_path: Path) -> None:
    """部品が終了コード127で終わるときは「動かない（終了コード 127: …」、動かす許可の無いファイルのときは「動かせない（PermissionError」で始まる理由を返すことを確かめる"""
    bad = tmp_path / 'tesseract'
    bad.write_text('#!/bin/sh\necho "error while loading shared libraries" >&2\nexit 127\n')
    bad.chmod(0o755)
    assert startup.tess_problem(str(bad)).startswith('動かない（終了コード 127: error while loading shared libraries')  # pyright: ignore[reportOptionalMemberAccess]  無い・動かない場合の試験なので理由の文字が返る
    noexec = tmp_path / 'tess2'
    noexec.write_text('x')
    noexec.chmod(0o644)
    assert startup.tess_problem(str(noexec)).startswith('動かせない（PermissionError')  # pyright: ignore[reportOptionalMemberAccess]  無い・動かない場合の試験なので理由の文字が返る


def test_ok(tmp_path: Path) -> None:
    """版を出して正しく終わる部品のときは None（問題なし）を返すことを確かめる"""
    good = tmp_path / 'tesseract'
    good.write_text('#!/bin/sh\necho "tesseract 5.5.3"\n')
    good.chmod(0o755)
    assert startup.tess_problem(str(good)) is None


def _reread() -> tuple[ModuleType, type[PdfJob]]:
    """読み直しの部品（ocr/reread/reader.py）とPDF1本の入れ物（PdfJob）を、使うときに読み込んで返す"""
    sys.path.insert(0, os.path.join(HERE, 'tests'))
    from ocr.reread import reader as reread
    from common.job import PdfJob

    return reread, PdfJob


def _script(tmp_path: Path, name: str, body: str) -> str:
    """tmp_path に、中身が body のシェルの台本 name を動かせる形で作り、その場所を返す（Tesseract の身代わり）"""
    p = tmp_path / name
    p.write_text('#!/bin/sh\n' + body + '\n')
    p.chmod(0o755)
    return str(p)


def test_each_read_failure_is_counted(tmp_path: Path) -> None:
    """1か所ごとの読みの失敗（時間切れ・終了コードの誤り）は '' を返したうえで fails に数える。読めた所は数えない"""
    import numpy as np

    rr, PdfJob = _reread()
    crop = np.full((30, 60), 255, np.uint8)
    rows = [np.full((30, 60), v, np.uint8) for v in (250, 200, 150)]  # 行ごとに違う切り抜き
    job = PdfJob()
    t = rr.TessReader(_script(tmp_path, 'ok', 'cat >/dev/null; echo " 1 2"'))
    assert t.digits(job, [crop, crop]) == ['12', '12'] and not t.fails
    t = rr.TessReader(_script(tmp_path, 'bad', 'cat >/dev/null; echo 99; echo "Error in pixReadMem" >&2; exit 1'))
    assert t.digits(job, rows) == ['', '', '']  # 失敗したときの出力（99）は使わない
    assert t.fails == {'終了コード1': 3}
    t = rr.TessReader(_script(tmp_path, 'slow', 'sleep 3; echo 12'), timeout=0.5)
    assert t.digits(job, [crop]) == [''] and t.fails == {'時間切れ': 1}


def test_failure_counted_once_per_pdf(tmp_path: Path) -> None:
    """照合は1ページ読むごとに前のページの行も読み直す。同じ切り抜きの失敗は、同じPDFの中では最初の1回だけ数える
    （1ページ目 a・2ページ目 a,b・3ページ目 a,b,c で、ページごとに記録に出る数が 1・1・1）。新しいPDF（新しい入れ物）では数え直す"""
    import numpy as np

    rr, PdfJob = _reread()
    t = rr.TessReader(_script(tmp_path, 'bad', 'cat >/dev/null; exit 1'))
    a, b, c = (np.full((30, 60), v, np.uint8) for v in (255, 200, 150))
    job = PdfJob()
    per_page = []
    for crops in ([a], [a, b], [a, b, c]):
        assert t.digits(job, crops) == [''] * len(crops)
        per_page.append(sum(t.fails.values()))
        t.fails.clear()  # 見張りはページごとに記録に出して空にする
    assert per_page == [1, 1, 1], per_page
    assert t.digits(PdfJob(), [a]) == [''] and t.fails == {'終了コード1': 1}  # 次のPDF


def test_bad_crop_goes_on_as_before(tmp_path: Path) -> None:
    """画像にできない切り抜きは、前と同じく「動かせない」で空の答えにして続ける（照合を止めない）。指紋が作れないので毎回数える"""
    import numpy as np

    rr, PdfJob = _reread()
    t = rr.TessReader(_script(tmp_path, 'ok', 'cat >/dev/null; echo 12'))
    job = PdfJob()
    bad = 'x'  # 画像ではない物（縁取りの部品が失敗する）
    assert t.digits(job, [bad, np.full((30, 60), 255, np.uint8)]) == ['', '12'] and t.digits(job, [bad]) == ['']
    assert sum(t.fails.values()) == 2 and all(k.startswith('動かせない') for k in t.fails)
