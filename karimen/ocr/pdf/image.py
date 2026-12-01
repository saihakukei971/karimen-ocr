"""PDFから各ページのスキャン画像を直接取り出す（前の pdfimg.py。2026-10-08 ocr フォルダへ移した。Windowsで画像に描き直すより速い。追加の導入なし）。
対象：スキャナー・複合機が作る「1ページ＝画像1枚」のPDF（CCITT G3/G4・JPEG・Flate）。
それ以外の形（文字のPDF、1ページに画像が複数、画像が斜めに置かれている等）は PdfErr を出す → 呼び出し側（ocr/pages.py）は Windows の部品での描き直しを使う
（2026-10-10 説明を直した。前は「None を返す」と書いていたが、前から PdfErr を出す作り）。
ページの回転（/Rotate）は反映済みの向きで返す。返り値：ページごとの白黒（グレー）画像 numpy uint8 の一覧"""

from loguru import logger
from common.logsetup import setup_tool
from common.catch import catch
import re
import io
import zlib
import struct
import numpy as np
import cv2
from PIL import Image

from ocr.pdf.parse import PdfErr, Pdf, _filters  # PDFの中身を読む部分（2026-10-09 parse.py へ分けた）

# 画像の大きさの決まり（2026-10-10 名前を付けた。値は前のまま。描き直し（ocr/pages.py の render）と、ここの scaled の両方がこれを使う）
RENDER_WIDTH = 4000
LANDSCAPE_RATIO = 1.4142
CCITT_COLUMNS = 1728


def _ccitt(raw: bytes, w: int, h: int, parms: bytes | None, p: Pdf) -> np.ndarray:
    """CCITT G3/G4 の圧縮データに TIFF の頭を付けて PIL で解き、グレー画像にして返す。parms：解読設定（/DecodeParms）。"""
    K = int(p.num(parms, b'K', 0)) if parms else 0
    cols = int(p.num(parms, b'Columns', CCITT_COLUMNS)) if parms else CCITT_COLUMNS
    rows = int(p.num(parms, b'Rows', 0) or 0) if parms else 0
    black1 = bool(parms and (p.val(parms, b'BlackIs1') or b'') == b'true')
    if cols != w:
        raise PdfErr('幅が合わない')
    H = rows or h
    comp, opt_tag, opt = (4, 293, 0) if K < 0 else (3, 292, (1 if K > 0 else 0))
    tags = [(256, 4, 1, w), (257, 4, 1, H), (258, 3, 1, 1), (259, 3, 1, comp), (262, 3, 1, 0), (273, 4, 1, 0), (277, 3, 1, 1), (278, 4, 1, H), (279, 4, 1, len(raw)), (opt_tag, 4, 1, opt)]
    tags.sort()
    ifd_off = 8
    n = len(tags)
    data_off = ifd_off + 2 + n * 12 + 4
    b = bytearray(b'II*\x00' + struct.pack('<I', ifd_off) + struct.pack('<H', n))
    for tag, typ, cnt, v in tags:
        if tag == 273:
            v = data_off
        b += struct.pack('<HHI', tag, typ, cnt) + (struct.pack('<HH', v, 0) if typ == 3 else struct.pack('<I', v))
    b += struct.pack('<I', 0) + raw
    im = Image.open(io.BytesIO(bytes(b)))
    im.load()
    a = np.array(im.convert('L'))
    if black1:
        a = 255 - a
    return a


def _image(p: Pdf, n: int) -> np.ndarray:
    """番号 n の画像のオブジェクトを解き、グレー画像（uint8）にして返す。CCITT・JPEG・Flate（または圧縮なし）だけ扱い、それ以外の形は PdfErr"""
    d = p.head(n)
    if not re.search(rb'/Subtype\s*/Image', d):
        raise PdfErr('画像ではない')
    w, h = int(p.num(d, b'Width')), int(p.num(d, b'Height'))
    bpc = int(p.num(d, b'BitsPerComponent', 8))
    cs = p.deref(p.val(d, b'ColorSpace')) or b''
    fl = _filters(p, d)
    raw = p.stream(n)
    parms = p.deref(p.val(d, b'DecodeParms'))
    if parms and parms.startswith(b'['):
        raise PdfErr('複数の解読設定')
    if fl == [b'CCITTFaxDecode']:
        a = _ccitt(raw, w, h, parms, p)
    elif fl == [b'DCTDecode']:
        a = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
        if a is None:
            raise PdfErr('JPEGを解読できない')
    elif fl in ([b'FlateDecode'], []):
        if parms:
            raise PdfErr('予測付きのFlateは扱わない')
        buf = zlib.decompress(raw) if fl else raw
        ch = 3 if b'RGB' in cs else 1 if b'Gray' in cs else 0
        if not ch:
            raise PdfErr('色の形が扱えない')
        if bpc == 8:
            a = np.frombuffer(buf, np.uint8)[: w * h * ch].reshape(h, w, ch)
        elif bpc == 1 and ch == 1:
            a = np.unpackbits(np.frombuffer(buf, np.uint8).reshape(h, -1), axis=1)[:, :w] * 255
        else:
            raise PdfErr('色の深さが扱えない')
        a = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY) if ch == 3 else a.reshape(h, w)
    else:
        raise PdfErr('圧縮の形が扱えない ' + repr(fl))
    if a.shape[0] < h or a.shape[1] != w:
        raise PdfErr('大きさが合わない')
    a = a[:h]
    dec = p.deref(p.val(d, b'Decode'))
    if dec and re.fullmatch(rb'\[\s*1(\.0*)?\s+0(\.0*)?\s*\]', dec.strip()):
        a = 255 - a
    return np.ascontiguousarray(a)


# 2026-10-10：使っていない引数 inh（親から受け継いだ値）を外した（結果は変わらない）
def _content(p: Pdf, d: bytes) -> bytes:
    """ページの辞書 d の中身（/Contents）のストリームを解いてつないだ文字列を返す。画像などを指す物は飛ばす。Flate 以外の圧縮は PdfErr"""
    c = p.val(d, b'Contents')
    refs = [int(x) for x in re.findall(rb'(\d+)\s+\d+\s+R', c or b'')]
    out = b''
    for n in refs:
        h = p.head(n)
        if re.search(rb'/Type\s*/XObject|/Subtype', h):  # 中身の配列が別の物を指す
            continue
        raw = p.stream(n)
        fl = _filters(p, h)
        if fl == [b'FlateDecode']:
            raw = zlib.decompress(raw)
        elif fl:
            raise PdfErr('中身の圧縮が扱えない')
        out += raw + b'\n'
    return out


def pages(path: str) -> list[np.ndarray]:
    """ページごとのグレー画像の一覧。扱えない形なら PdfErr を出す"""
    data = open(path, 'rb').read()
    p = Pdf(data)
    res = []
    for n, inh in p.pages():
        d = p.head(n)
        rot = int(float(p.deref(inh.get(b'Rotate')) or 0)) % 360
        mb = p.deref(inh.get(b'MediaBox')) or b''
        mbv = [float(x) for x in re.findall(rb'[-+]?\d*\.?\d+', mb)]
        if len(mbv) != 4:
            raise PdfErr('MediaBoxが読めない')
        pw, ph = mbv[2] - mbv[0], mbv[3] - mbv[1]
        rs = p.deref(inh.get(b'Resources')) or b''
        xo = p.deref(p.val(rs, b'XObject')) or b''
        names = {m.group(1): int(m.group(2)) for m in re.finditer(rb'/([^\s/<>\[\]()]+)\s+(\d+)\s+\d+\s+R', xo)}
        cont = _content(p, d)
        dos = re.findall(rb'/([^\s/<>\[\]()]+)\s+Do\b', cont)
        if len(dos) != 1 or dos[0] not in names:
            raise PdfErr('1ページに画像が1枚ではない')
        if re.search(rb'\bTj\b|\bTJ\b', cont):
            raise PdfErr('文字を含むページ')
        # 置き方：cm を全部掛け合わせ、まっすぐ・ページ全体に置かれていることを確かめる
        M = np.eye(3)
        for m in re.finditer(rb'([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+([-+0-9.]+)\s+cm\b', cont):
            a, b, c, dd, e, f = (float(x) for x in m.groups())
            M = np.array([[a, b, 0], [c, dd, 0], [e, f, 1]]) @ M
        a, b, c, dd, e, f = M[0, 0], M[0, 1], M[1, 0], M[1, 1], M[2, 0], M[2, 1]
        if abs(b) > 1e-3 or abs(c) > 1e-3 or a <= 0 or dd <= 0:
            raise PdfErr('画像がまっすぐ置かれていない')
        if abs(a - pw) > 0.03 * pw or abs(dd - ph) > 0.03 * ph or abs(e - mbv[0]) > 0.03 * pw or abs(f - mbv[1]) > 0.03 * ph:
            raise PdfErr('画像がページ全体に置かれていない')
        im = _image(p, names[dos[0]])
        if rot == 90:
            im = cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE)
        elif rot == 180:
            im = cv2.rotate(im, cv2.ROTATE_180)
        elif rot == 270:
            im = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
        elif rot:
            raise PdfErr('回転の値が扱えない')
        res.append(im)
    if not res:
        raise PdfErr('ページが無い')
    return res


def scaled(im: np.ndarray, width: int = RENDER_WIDTH) -> np.ndarray:
    """今までの描き直し（render.ps1）と同じ大きさにそろえる：縦長は幅 RENDER_WIDTH（4000）、横長は幅4000×LANDSCAPE_RATIO（1.4142）"""
    h, w = im.shape[:2]
    tw = int(round(width * LANDSCAPE_RATIO)) if w > h else width
    if w == tw:
        return im
    return cv2.resize(im, (tw, int(round(h * tw / w))), interpolation=cv2.INTER_LINEAR if tw > w else cv2.INTER_AREA)


if __name__ == '__main__':
    setup_tool()
    import sys
    import time
    from common.config import book_dir_from_env
    from common.logsetup import add_detail

    add_detail(book_dir_from_env())  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く（設定.json を読まない道具なので、環境変数の台帳フォルダを使う）

    for f in sys.argv[1:]:
        t = time.time()
        caught: list[BaseException] = []
        with catch(Exception, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
            ps = pages(f)
            logger.info(f'{f} {len(ps)} {[x.shape for x in ps]} {time.time() - t:.2f}秒')
        if caught:
            logger.opt(exception=caught[0]).warning(f'{f} 扱えない {caught[0]}')  # どこで失敗したか（道筋）も出す（2026-10-19）
