"""PDFの中身（オブジェクト・辞書・ストリーム・ページの木）を読む小さな読み手（2026-10-09 image.py から分けた。中身は元のまま）。
image.py が、ここで読んだページから画像を取り出す"""

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any


OBJ = re.compile(rb'(?<![0-9])(\d+)\s+(\d+)\s+obj\b')


class PdfErr(Exception):
    """このPDFは直接取り出せない形、という知らせ（呼び出し側は Windows の描き直しに切り替える）"""

    pass


def _objects(data: bytes) -> 'dict[int, list[Any]]':
    """番号→[辞書の文字列, ストリームがあれば中身全体 or None, ストリームの始まりの場所 or None] の3つの組。後に出てくる同じ番号（追記）が勝つ"""
    # 2026-10-10：説明を実際に合わせた（前は「2つの組」と書いていたが、入れているのは3つ）
    out = {}
    for m in OBJ.finditer(data):
        num = int(m.group(1))
        s = m.end()
        e = data.find(b'endobj', s)
        if e < 0:
            continue
        body = data[s:e]
        k = body.find(b'stream')
        if k >= 0 and (body[k - 3 : k] != b'end'):
            head = body[:k]
            st = k + 6
            if body[st : st + 2] == b'\r\n':
                st += 2
            elif body[st : st + 1] in (b'\n', b'\r'):
                st += 1
            out[num] = [head, body, st]
        else:
            out[num] = [body, None, None]
    return out


class Pdf:
    """PDFのバイト列から、番号でオブジェクトの辞書・ストリームを引く読み手。"""

    def __init__(self, data: bytes) -> None:
        """PDFのバイト列を受け取り、オブジェクトを全部拾う。1つも無ければ PdfErr"""
        self.data = data
        self.o = _objects(data)
        if not self.o:
            raise PdfErr('オブジェクトが無い')

    def head(self, n: int) -> bytes:
        """番号 n のオブジェクトの辞書の文字列（ストリームがあれば、その手前まで）"""
        return self.o[n][0]

    def val(self, d: bytes, key: bytes) -> bytes | None:
        """辞書の文字列から key の値（文字列のまま）。参照（N 0 R）はそのまま返す"""
        m = re.search(rb'/' + key + rb'(?![A-Za-z0-9])\s*', d)
        if not m:
            return None
        s = d[m.end() :]
        if s.startswith(b'<<'):
            depth = 0
            i = 0
            while i < len(s):
                if s.startswith(b'<<', i):
                    depth += 1
                    i += 2
                    continue
                if s.startswith(b'>>', i):
                    depth -= 1
                    i += 2
                    if depth == 0:
                        return s[:i]
                    continue
                i += 1
            return s
        if s.startswith(b'['):
            return s[: s.find(b']') + 1]
        m2 = re.match(rb'(\d+)\s+(\d+)\s+R', s)
        if m2:
            return m2.group(0)
        m2 = re.match(rb'(/[^\s/<>\[\]()]+|[-+0-9.]+|true|false)', s)
        return m2.group(1) if m2 else None

    def deref(self, v: bytes | None) -> bytes | None:
        """値が参照（N 0 R）なら参照先の辞書の文字列を返す。参照先が無ければ PdfErr。参照でなければ v のまま（None は None）"""
        if v is None:
            return None
        m = re.fullmatch(rb'(\d+)\s+(\d+)\s+R', v.strip())
        if m:
            n = int(m.group(1))
            if n not in self.o:
                raise PdfErr(f'参照先が無い {n}')
            return self.o[n][0].strip()
        return v

    def ref(self, v: bytes | None) -> int | None:
        """値が参照（N 0 R）なら参照先の番号、そうでなければ None"""
        m = re.fullmatch(rb'(\d+)\s+(\d+)\s+R', (v or b'').strip())
        return int(m.group(1)) if m else None

    def num(self, d: bytes, key: bytes, default: float | None = None) -> 'Any':
        """辞書の文字列 d から key の値を数（float）にして返す（参照ならたどる）。key が無ければ default"""
        v = self.deref(self.val(d, key))
        if v is None:
            return default
        return float(v)

    def stream(self, n: int) -> bytes:
        """番号 n のオブジェクトのストリームの中身（/Length の長さ分、圧縮されたまま）。ストリーム・長さが無い、長さが合わないときは PdfErr"""
        head, body, st = self.o[n]
        if body is None:
            raise PdfErr('ストリームが無い')
        L = self.num(head, b'Length')
        if L is None:
            raise PdfErr('長さが無い')
        L = int(L)
        raw = body[st : st + L]
        if len(raw) != L:
            raise PdfErr('長さが合わない')
        return raw

    def pages(self) -> 'list[tuple[int, dict[bytes, bytes]]]':
        """Catalog からページの木をたどり、(ページの番号, 親から受け継いだ /Rotate・/Resources・/MediaBox) の一覧を並び順で返す。"""
        cat = [n for n, v in self.o.items() if re.search(rb'/Type\s*/Catalog', v[0])]
        if not cat:
            raise PdfErr('Catalogが無い')
        root = self.ref(self.val(self.head(cat[-1]), b'Pages'))
        out = []

        def walk(n: 'Any', inh: 'dict[bytes, bytes]', depth: int = 0) -> None:
            """ページの木の n から下をたどり、ページを out に足す。inh は親から受け継いだ値（子の値で上書きする）"""
            if depth > 20:
                raise PdfErr('ページの木が深すぎる')
            d = self.head(n)
            inh = dict(inh)
            for k in (b'Rotate', b'Resources', b'MediaBox'):
                v = self.val(d, k)
                if v is not None:
                    inh[k] = v
            if re.search(rb'/Type\s*/Pages', d):
                kids = self.deref(self.val(d, b'Kids'))
                for m in re.finditer(rb'(\d+)\s+\d+\s+R', kids or b''):
                    walk(int(m.group(1)), inh, depth + 1)
            elif re.search(rb'/Type\s*/Page(?![s])', d):
                out.append((n, inh))

        walk(root, {})
        return out


def _filters(p: Pdf, d: bytes) -> list[bytes]:
    """辞書の文字列 d の /Filter（圧縮の形）の名前の一覧。無ければ空"""
    f = p.deref(p.val(d, b'Filter'))
    if f is None:
        return []
    return re.findall(rb'/(\w+)', f)
