"""見張りの設定（フォルダの場所・見張りの間隔・名簿の場所と毎日の更新時刻）を1か所に置く（2026-10-10。前は watch/base/env.py のモジュールの変数）。
・入口（watcher.py）が設定.json（common/config.py の Settings）から1回だけ作り、見張りの部品へ渡す。作った後は書き換えない"""

import dataclasses
import os
from common.catch import catch, chained
from watch.base.log import winpath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from common.config import Settings


NEEDED_DIRS = ('未分類フォルダ', '読取結果フォルダ', '受付控えフォルダ', '台帳フォルダ')
OPTIONAL = {
    '見張りの書き込み待ち_秒': 'write_wait_sec',
    '見張りの終わりの印の待ち_回数': 'eof_tries',
    '見張りの読み直し_回数': 'fail_tries',
    '見張りの読んだ直後の間隔_秒': 'after_read_sec',
    '名簿が読めないときの作り直しの間隔_秒': 'roster_retry_sec',
    '名簿が古いと知らせる日数': 'roster_old_days',
    '見張りのメモリの注意_MB': 'mem_warn_mb',
    '1本の時間の注意_秒': 'slow_pdf_sec',
    '見張りの起動し直し_MB': 'recycle_mb',
}


@dataclasses.dataclass(frozen=True)
class WatchConfig:
    """見張りの設定。寿命：起動から終わりまで"""

    here: str  # プログラムの置き場（karimen）
    conf_path: str  # 設定.json の場所（起動の bat が渡したまま。名簿づくりにもそのまま渡す）
    in_dir: str  # 未分類フォルダ（見張る所）
    out_dir: str  # 読取結果フォルダ
    recv_dir: str  # 受付控えフォルダ（読む前の PDF の写し）
    book_dir: str  # 台帳フォルダ（台帳・記録・AI使用量・生存.txt）
    done_dir: str  # 読込済フォルダ（読み終わった元の PDF の移し先。空なら移さない）
    cache_dir: str  # 作業フォルダ（ページの読みと画像）
    ledger_file: str  # 台帳.csv
    interval: float  # 見張りの間隔の秒
    roster_file: str  # 名簿.csv
    roster_time: str  # 名簿の毎日の更新時刻（HH:MM）
    # 運用で変えうる待ちと回数（設定.json に書けば変えられる。書かなければ下の既定の値。2026-10-10 コードの直書きから出した。値は前と同じ）
    write_wait_sec: float = 3.0
    eof_tries: int = 3
    fail_tries: int = 3
    after_read_sec: float = 1.0
    roster_retry_sec: float = 60.0
    roster_old_days: float = 3.0
    # しきい値の「注意」（2026-10-10 足した。既定は決めた値）
    mem_warn_mb: float = 3600.0
    slow_pdf_sec: float = 300.0
    # 2026-11-04 手が空いた回に使用メモリがこの MB を超えていたら、見張りが自分で終わり、起動.bat が起動し直す（0 なら起動し直さない）。
    # 紙を読むたびにメモリが積み上がり減らないため（11/4 の記録で 1.3GB→3.2GB、50分読まなくても 3.1GB のまま）。
    # 2048 にする訳：これまでで最悪の紙（四日市 13 ページ）でも1本で約1.6GB 増えるので、2.0GB から読んでも上限 4,500MB まで余裕が残る
    recycle_mb: float = 2048.0

    @classmethod
    def from_settings(cls, s: 'Settings', here: str, conf_path: str) -> 'WatchConfig':
        """設定.json の中身から作る。必ず要るフォルダの4項目が無いときは、足りない項目と直し方を出して止める（2026-10-10。前は KeyError で直し方が出なかった）。
        書かなくてよい待ちと回数の項目（OPTIONAL）は、書いてあれば使い、無ければ上の欄の既定の値（既定の値はここに2回書かない。2026-10-10 前は欄と読む所の2か所に同じ値を書いていた）"""
        c = s.raw
        miss = [k for k in NEEDED_DIRS if not c.get(k)]
        if miss:
            raise SystemExit(f'設定.json（{conf_path}）に項目が無い: {"・".join(miss)}。対処: 設定.json に足す（項目の説明は README の「設定.json の全項目」）')
        fields = {f.name: f for f in dataclasses.fields(cls)}
        opt: dict[str, Any] = {name: type(fields[name].default)(c[key]) for key, name in OPTIONAL.items() if key in c}
        book = c['台帳フォルダ']
        return cls(
            here=here,
            conf_path=conf_path,
            in_dir=c['未分類フォルダ'],
            out_dir=c['読取結果フォルダ'],
            recv_dir=c['受付控えフォルダ'],
            book_dir=book,
            done_dir=c.get('読込済フォルダ', ''),
            cache_dir=c.get('作業フォルダ', os.path.join(here, 'cache')),
            ledger_file=os.path.join(book, '台帳.csv'),
            interval=float(c.get('見張りの間隔_秒', 5)),
            roster_file=s.roster_file,
            roster_time=str(c.get('名簿_毎日の更新時刻', '05:00')),
            **opt,
        )

    def make_dirs(self) -> None:
        """書き込むフォルダを用意し（無ければ作る）、小さなファイルを書いて消して、書けるかを確かめる（2026-10-10）。"""
        if not os.path.isdir(self.in_dir):
            raise SystemExit(f'未分類フォルダが無い: {winpath(self.in_dir)}。対処: 設定.json の「未分類フォルダ」の場所を確かめる（見張りはこのフォルダを作らない）')
        for name, d in (('未分類フォルダ', self.in_dir), ('読取結果フォルダ', self.out_dir), ('受付控えフォルダ', self.recv_dir), ('台帳フォルダ', self.book_dir), ('作業フォルダ', self.cache_dir)) + (
            (('読込済フォルダ', self.done_dir),) if self.done_dir else ()
        ):
            probe = os.path.join(d, f'.書けるかの確かめ_{os.getpid()}.tmp')
            caught: list[BaseException] = []
            with catch(OSError, caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
                os.makedirs(d, exist_ok=True)
                with open(probe, 'w', encoding='utf-8') as f:
                    f.write('書けるかの確かめ（見張りの起動のとき。すぐ消す）')
                os.remove(probe)
            if caught:
                e = caught[0]
                with chained(e):
                    raise SystemExit(
                        f'{name}に書けない: {winpath(d)}（{type(e).__name__}: {e}）。'
                        f'対処: フォルダがあるか・読み取り専用になっていないか・ほかのソフトが開いたままでないかを確かめる。場所が違うなら設定.json の「{name}」を直す'
                    ) from e
