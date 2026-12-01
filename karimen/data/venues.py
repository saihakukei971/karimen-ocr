"""開催場マスタ（2026-10-08 構成の作り直しで照合（extract.py）から分けた。2026-10-10 VenueMaster にまとめた）。
・開催場マスタ.csv（人が直せる表）：正式名・別の書き方・FAXの送り元の番号。場所は設定.json の「開催場マスタ」
・マスタが無い・列が足りない・場が0件のときは、理由と対処を付けた VenueMasterError で止める（2026-10-10。前はマスタが無いと
  黙って内蔵の場名の一覧に切り替わり、FAXの番号の表が空のまま動いていた。内蔵の一覧は消した）
・入口が VenueMaster(場所) で1回だけ作り、照合へ渡す（読み込んだだけではマスタを読まない）"""

import csv
import os
import re

COL_NAME = '正式名'
COL_ALIAS = '別の書き方（;で区切る）'
COL_FAX = 'FAXの送り元の番号（;で区切る）'
COL_CODE = '場コード'  # 基幹DBの競輪場コード（2桁）。あっせんの表（data/mediation.py）を場で引くときに使う。無い表でも動く（2026-10-22）
NEEDED_COLS = (COL_NAME, COL_ALIAS, COL_FAX)


class VenueMasterError(ValueError):
    """開催場マスタが使えない（無い・列が足りない・場が0件）。文に理由と対処が入る"""


class VenueMaster:
    """開催場マスタ。寿命：作ってから終わりまで（見張りは起動から終わりまで1つを使う）
    ・alias：書き方 → 正式名（1文字の別名は持たない）
    ・faxmap：FAXの送り元の番号（数字だけ） → 正式名
    ・codes：正式名 → 場コード（2桁。「場コード」の列が空・無い場は入れない。2026-10-22）
    ・dups：別の行に同じ書き方・同じFAXの番号があった所 (種類「書き方」か「FAXの番号」, 値, 前の行の正式名, 後の行の正式名)。後の行が勝つ（2026-10-10）"""

    def __init__(self, path: str) -> None:
        """開催場マスタ（CSV）を読んで、書き方 → 正式名・FAXの番号 → 正式名の表を作る。無い・列が足りない・場が0件なら VenueMasterError"""
        # 開催場マスタ（人が直せるCSV）：正式名・別の書き方・FAXの送り元の番号（2026-10-03）
        self.path = path
        self.alias: dict[str, str] = {}
        self.faxmap: dict[str, str] = {}
        self.codes: dict[str, str] = {}
        self.dups: list[tuple[str, str, str, str]] = []
        # 2026-10-10：同じ書き方・同じFAXの番号が別の行にあるのを覚える（前は黙って後の行で上書きした。上書きの動きは前のまま）
        seen: dict[tuple[str, str], tuple[int, str]] = {}  # (種類, 値) → (最後に入れた行の番号, その行の正式名)
        fix = '対処: 設定.json の「開催場マスタ」の場所と、開催場マスタ.csv の中身を確かめる（README の「開催場を足す」）'
        if not os.path.isfile(path):
            raise VenueMasterError(f'開催場マスタが無い: {path}。{fix}')
        with open(path, encoding='utf-8-sig', newline='') as f:
            rd = csv.DictReader(f)
            miss = [c for c in NEEDED_COLS if c not in (rd.fieldnames or [])]
            if miss:
                raise VenueMasterError(f'開催場マスタに列が無い: {"・".join(miss)}（{path}）。{fix}')
            names = set()
            for n_, r_ in enumerate(rd):
                nm_ = (r_.get(COL_NAME) or '').strip()
                if not nm_:
                    continue
                names.add(nm_)
                code_ = (r_.get(COL_CODE) or '').strip()
                if code_.isdigit():
                    self.codes[nm_] = code_.zfill(2)
                for a_ in [nm_] + [x.strip() for x in (r_.get(COL_ALIAS) or '').split(';')]:
                    if len(a_) >= 2:
                        self._note_dup('書き方', a_, nm_, n_, seen)
                        self.alias[a_] = nm_  # 1文字の別名は使わない（「平」は「平塚」にも出る）
                for f_ in (r_.get(COL_FAX) or '').split(';'):
                    f_ = re.sub(r'\D', '', f_)
                    if f_:
                        self._note_dup('FAXの番号', f_, nm_, n_, seen)
                        self.faxmap[f_] = nm_
        if not names:
            raise VenueMasterError(f'開催場マスタに場が1つも無い（0件）: {path}。{fix}')
        self.n_places = len(names)

    def _note_dup(self, kind: str, val: str, name: str, row: int, seen: 'dict[tuple[str, str], tuple[int, str]]') -> None:
        """種類 kind の値 val が前の別の行にもあれば、(種類, 値, 前の行の正式名, 今の行の正式名 name) を dups に足す（同じ行の中の重なりは数えない）"""
        prev = seen.get((kind, val))
        if prev is not None and prev[0] != row:
            self.dups.append((kind, val, prev[1], name))
        seen[(kind, val)] = (row, name)

    def find_places(self, txt: str) -> set[str]:
        """文字列の中の開催場（正式名）の集まり。他の名前の一部になっている名前は除く"""
        hit = [a for a in self.alias if a in txt]
        hit = [a for a in hit if not any(a != b and a in b for b in hit)]
        return {self.alias[a] for a in hit}
