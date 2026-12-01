"""照合の後半1の段の1つ：送り元の番号が2段で刷られて1枚だけの組になったページの R を、すぐ隣のページから埋める（2026-11-06 judge/file_race.py が350行に届いたので分けた）。
judge/file_race.py の run が、前後のページから埋める段の後に呼ぶ"""

from loguru import logger
from common.text import RACE_MAX
from judge.race_group import group_pages, sender_key
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any


def run(rows: 'list[dict[str, Any]]', sure_races: 'Callable[[list[dict[str, Any]], str, list[str]], dict[str, int]]') -> None:
    """R番号が読めず、送り元の番号が2段で刷られて1枚だけの組になったページ（2026-11-06）：2段のうちの1つの番号だけで刷られたページがファイルの中ですぐ隣にあり、
    その R から1つずれた番号と Rの左の手がかりが同じときだけ埋める。組（group_rows）はつながない（訳と小倉 11/05 23:32 の例は judge/race_group.py の sender_key の上）。
    sure_races：R の決まったページ（「Rの左」の手がかりだけの確かめ待ちを除く）を返す関数（judge/file_race.py の _sure_races。file_race を読み込み返さないため渡してもらう）"""
    for f, plc in sorted({(r['元ファイル'], r['場']) for r in rows if r['場']}):
        mine = [r for r in rows if r['元ファイル'] == f and r['場'] == plc]
        order = sorted({r['ページ'] for r in rows if r['元ファイル'] == f})  # ファイルの中の全部のページの順（すぐ隣を見るため。別の場のページも数に入れる）
        for pg in sorted({r['ページ'] for r in mine}):
            prs = [r for r in mine if r['ページ'] == pg]
            s_ = prs[0].get('送り元FAX', '')
            k_ = sender_key(mine, s_)
            # 自分の番号の組がこの1ページだけのときだけ（自分の組にほかのページがあれば、その並びで決める道 file_race._fill_from_neighbors に任せる。
            # 見直しで、送り直し2枚（Rの左4・8R）の1枚目を、自分の組の並び（7）と食い違うのに隣の別の送りの 3R から 4 と決めていた）
            if k_ == s_ or any(r['R'] for r in prs) or group_pages(rows, f, plc, s_) != [pg]:
                continue
            pages = group_pages(rows, f, plc, k_)
            known = sure_races(rows, f, pages)  # R の決まったページ（「Rの左」の手がかりだけの確かめ待ちを除く。judge/file_race.py の _sure_races）
            i = order.index(pg)
            guesses = {known[q] + (1 if j < i else -1) for j, q in ((j, order[j]) for j in (i - 1, i + 1) if 0 <= j < len(order)) if q in known}
            weak = prs[0].get('_weakR', '') or ''  # このページの Rの左の弱い手がかり
            g = next(iter(guesses)) if len(guesses) == 1 else 0
            if 1 <= g <= RACE_MAX and weak == str(g):
                for r in prs:
                    r['R'] = str(g)
                    r['理由'] = ';'.join(x for x in r['理由'].split(';') if not x.startswith('R番号')).strip(';')
                    r['R番号の決め方'] = '前後のページから'
                logger.info(f'2段に刷られた送り元の番号のページを、すぐ隣の {k_} のページの R から {g}R と決めた（Rの左も{g}） {f[-40:]} {pg} 送り元{s_}')
            else:
                got_ = sorted(guesses) or '無し'
                logger.info(f'2段に刷られた送り元の番号のページは、すぐ隣の {k_} のページから R を決めない（隣から決まる R {got_}・Rの左 {weak or "無し"}） {f[-40:]} {pg} 送り元{s_}')
