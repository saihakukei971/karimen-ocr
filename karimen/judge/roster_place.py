"""照合の後半1の中（同じ送りのページで場名を補った後。judge/file_race.py の run が呼ぶ）：場名を、読んだ選手の顔ぶれとあっせんの表（data/mediation.py）で決める・確かめる（2026-11-03）。
・同じ送りのページの補いでも場名が決まらなかったページ（見出しに無く、左の余白の手書きだけ。四日市 11/3 16:36 着の13ページ）は、ページで読んだ登録番号の選手の過半が入る開催が
  ちょうど1つなら、その開催の場にし、「場名が読めない」の理由を外す。手書きは読まない（左の余白は 2026-10-17 から読まない決め）。
  同じ送りのページで補えた場名は、今までどおりそのまま（顔ぶれで決めた行の印を付けないので、表に居ない選手の行も今の決まりのまま）
・刷られた場名や、見出しの上の探し直しで拾った場名が、顔ぶれの開催の場と違うページは、場名を変えずに人へ回す理由を足す
  （四日市 11/3 の 3R・11R：先頭の選手の行を読み落とし、その選手の近走成績の「10.22 熊本」「10.17 高知」を見出しの上の探し直しで場名に拾った）
・顔ぶれで場を決めた行は、あっせんの表で整理番号を照らせたときだけ確定にできる（照らせない行は judge/mediation_check.py が人へ回す）。
  場を決めた選手の顔ぶれと、別に読んだ整理番号がその開催の表と合うことを、確定の条件にする
・届いた日（FAX の PDF の名前）が無い・読めた選手が MIN_RIDERS 人より少ない・過半の入る開催が無い／2つ以上・場コードが開催場マスタに無いときは何もしない（今と同じ）"""

import datetime
import re
from loguru import logger
from data.mediation import real_day
from judge.mediation_check import ARRIVED_DAY, DAYS_BEFORE
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from data.mediation import Mediation

MIN_RIDERS = 3  # 顔ぶれで場を決めるのに要る、ページで読めた選手の数（1〜2人の読みの偶然で場を決めない）
REASON_CONFLICT = '場名と選手のあっせんの開催の場が食い違う'  # 刷られた・拾った場名が顔ぶれの開催の場と違う行の理由の頭（後ろに「(読み/顔ぶれ)」）
HOW = '場名が紙に無いので、読んだ選手{n}人中{k}人が入る {d} 初日の{p}の開催（あっせんの表）から場を決めた'
REG5 = re.compile(r'\d{5}')
NO_PLACE = '場名が読めない'  # 同じ送りのページで場名を補えなかった行に judge/file_race.py の _fill_place が足す理由（顔ぶれで場を決めたら外す）


def _arrived(f: str) -> 'datetime.date | None':
    """FAX の PDF の名前の届いた日。名前に無い（スキャン・付け替えた名前）・暦に無い日なら None"""
    m = ARRIVED_DAY.search(f or '')
    return real_day(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def meet_of(regs: 'set[int]', med: 'Mediation', got: datetime.date) -> 'tuple[str, datetime.date, int] | None':
    """届いた日 got に開催中か、got から DAYS_BEFORE 日以内に始まる開催のうち、選手 regs の過半が表に入る開催がちょうど1つなら (場コード, 初日, 入っている人数)。
    無い・2つ以上なら None（同じ選手が続けて2つの開催にあっせんされていても、過半が2つにそろうことは無い前提。そろえば決めない）"""
    hits = []
    for code, spans in med.spans.items():
        for d0, d1, key in spans:
            if d0 - datetime.timedelta(days=DAYS_BEFORE) <= got <= d1:
                k = sum(1 for g in regs if g in med.table.get(key, {}))
                if k * 2 > len(regs):
                    hits.append((code, d0, k))
    return hits[0] if len(hits) == 1 else None


def run(rows: 'list[dict[str, Any]]', med: 'Mediation', codes: 'dict[str, str]') -> 'dict[tuple[str, str], str]':
    """ページごとに、顔ぶれの開催の場で空の場名を埋め、食い違う場名の行に理由を足す。(元ファイル, ページ) → 記録の文 を返す（何もしなかったページは入らない）"""
    out: dict[tuple[str, str], str] = {}
    if not med.ok():
        return out
    names: dict[str, set[str]] = {}
    for nm, c in codes.items():
        names.setdefault(c, set()).add(nm)
    pages: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in rows:
        if not r.get('_nonrace'):  # 出走表ではないページ（先頭誘導選手通報書など）の行は数えない
            pages.setdefault((r['元ファイル'], r['ページ']), []).append(r)
    for (f, pg), rs in pages.items():
        got = _arrived(f)
        regs = {int(r['登録番号']) for r in rs if r.get('車番') and REG5.fullmatch(r.get('登録番号') or '')}
        if got is None or len(regs) < MIN_RIDERS:
            continue
        hit = meet_of(regs, med, got)
        if hit is None:
            continue
        code, d0, k = hit
        if len(names.get(code, ())) != 1:  # 場コードが開催場マスタに無い・2つの場に同じコード：場名にできない
            logger.info(f'顔ぶれの開催の場コード{code}が開催場マスタで1つの場に決まらないので、場名を決めなかった {f[-40:]} {pg}')
            continue
        place = next(iter(names[code]))
        read = {r['場'] for r in rs if r['場']}
        if not read:
            out[(f, pg)] = HOW.format(n=len(regs), k=k, d=f'{d0.month}/{d0.day}', p=place)
            for r in rs:
                r['場'] = place
                r['_place_roster'] = out[(f, pg)]
                r['理由'] = ';'.join(x for x in (r.get('理由') or '').split(';') if x and x != NO_PLACE)  # 同じ送りの補いで決まらず付いた「場名が読めない」を外す
            logger.info(f'{out[(f, pg)]} {f[-40:]} {pg}')
        elif read != {place}:
            why = f'{REASON_CONFLICT}({"・".join(sorted(read))}/{place})'
            out[(f, pg)] = f'{why}。読んだ選手{len(regs)}人中{k}人が {d0.month}/{d0.day} 初日の{place}の開催に入るので、このページの{len(rs)}行を人へ回す'
            for r in rs:
                r['理由'] = ';'.join([x for x in (r.get('理由') or '').split(';') if x] + [why])
            logger.info(f'{out[(f, pg)]} {f[-40:]} {pg}')
    return out
