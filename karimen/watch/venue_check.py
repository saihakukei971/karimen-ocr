"""見張りの起動のときの開催場マスタの確かめ（2026-10-19 watch/startup.py から分けた。startup.py が1ファイル350行を超えるため）。
・開催場マスタを読み、使えない（無い・列が足りない・場が0件・読めない・UTF-8 でない）なら理由と対処を記録に出して見張りを止める
・読めたら場の数とFAXの番号の数を起動の記録に出す。別の行に同じ書き方・同じFAXの番号があれば「注意」も出す"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from common.config import Settings
    from data.venues import VenueMaster

import traceback
from common.catch import catch, chained
from watch.base.log import Recorder, winpath


def _bad_byte(path: str) -> int:
    """UTF-8 として読めない最初のバイトが、ファイルの頭から何バイト目か（1から数える。全部読めれば0）。
    読む部品の知らせる位置は読んだ区切りの中の位置なので、ファイル全体で数え直す"""
    with open(path, 'rb') as f:
        raw = f.read()
    caught: list[BaseException] = []
    with catch(UnicodeDecodeError, caught.append):  # 読めない所を探すための受け止め（読めれば何もしない）
        raw.decode('utf-8')
    e = caught[0] if caught else None
    return e.start + 1 if isinstance(e, UnicodeDecodeError) else 0


def check_venues(settings: 'Settings', rec: Recorder) -> 'VenueMaster':
    """開催場マスタを読んで確かめ、場の数とFAXの番号の数を起動の記録に出して返す（2026-10-10）。別の行に同じ書き方・FAXの番号があれば「注意」も出す"""
    from data.venues import VenueMaster, VenueMasterError

    caught: list[BaseException] = []
    with catch((VenueMasterError, OSError, UnicodeDecodeError), caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        venues = VenueMaster(settings.venue_master)
    if caught:
        e = caught[0]
        with chained(e):  # 受け止めた後に起きた例外にも、最初の失敗の道筋をつなぐ（2026-10-19）
            # 2026-10-19 読めない（OSError）・UTF-8 でない（UnicodeDecodeError）ときも、なぜと対処を出し、詳しい記録に道筋を残す（使えない形の文には前から対処が入っている）
            if isinstance(e, VenueMasterError):
                why = str(e)
            elif isinstance(e, UnicodeDecodeError):
                why = (
                    f'UTF-8 で読めない（頭から{_bad_byte(settings.venue_master)}バイト目: {e.reason}）: {settings.venue_master}。'
                    '対処: 開催場マスタ.csv を UTF-8 で保存し直す（Excel なら「CSV UTF-8（コンマ区切り）」で保存）'
                )
            else:
                why = f'{type(e).__name__}: {e}。対処: 開催場マスタのファイルが開けるか（ほかで開いていないか・権限）を確かめる'
            tb = ''.join(traceback.format_exception(e))[-2000:]
            rec.log(f'開催場マスタが使えないので、見張りを止める。理由: {why}', 区分='異常', 工程='起動', 対象='', ev='venue_bad', path=settings.venue_master, trace=tb)
            raise SystemExit(1) from e
    nf = len(venues.faxmap)
    rec.log(
        f'開催場マスタを読んだ: {winpath(settings.venue_master)}（{venues.n_places}場・FAXの番号{nf}個）'
        + ('。FAXの番号が1つも無いので、見出しの場名が読めない紙は送り元の番号で開催場を決められない。対処: 開催場マスタに「FAXの送り元の番号」を書く' if nf == 0 else ''),
        区分='注意' if nf == 0 else '正常',
        工程='起動',
        対象='',
        ev='venue_loaded',
        places=venues.n_places,
        fax=nf,
    )
    # 2026-10-10：別の行に同じ書き方・同じFAXの番号があれば「注意」で知らせる（止めない。後の行の場で読む動きは前のまま）
    if venues.dups:
        rec.log(
            '開催場マスタの別の行に、同じ書き方・同じFAXの番号がある（後の行の場で読む。見張りは止めない）: '
            + '・'.join(f'{k_}「{v_}」{a_}→{b_}' for k_, v_, a_, b_ in venues.dups)
            + '。対処: 開催場マスタ.csv の重なっている行を直し、見張りを起動し直す',
            区分='注意',
            工程='起動',
            対象='',
            ev='venue_dup',
            dups=[dict(種類=k_, 値=v_, 前の場=a_, 後の場=b_) for k_, v_, a_, b_ in venues.dups],
        )
    return venues
