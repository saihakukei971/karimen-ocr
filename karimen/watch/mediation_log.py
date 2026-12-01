"""整理番号のマスタ（あっせんの表。data/mediation.py）の記録を書く（2026-10-22）。照らすのは照合の後半4（judge/mediation_check.py）。
・起動したとき：読んだファイル・照らす選手の数・いちばん新しい開催を1行。無ければ「整理番号の照合は飛ばして続ける」と置き場・作り方を1行。読めなければ理由と対処を注意で
・ファイルが置き換わったとき：読み直して1行。読めなければ前の表のまま、理由と対処を注意で（同じファイルは1回だけ）
・ページごと：照らした人数と一致の数を1行。表に載っていない選手は、何R・何番車・登録番号と「照らせなかった」を1行ずつ
・紙1本ごと：照らせなかったページ（表が無い・その開催が取り込まれていない・場や日付が読めない）を、場・日付・訳ごとに1行
・合わなかった行は、人が確かめる行（watch/check_text.py の row_text）に出る。ここでは数だけ書く"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any
    from data.mediation import Mediation
    from data.schedule import Schedule
    from watch.base.log import Recorder

import datetime
import os
from watch.base.log import winpath
from judge.mediation_check import SKIP_NO_RIDER, SKIP_NO_SEIRI, NOT_LISTED

HOW = (
    '設定.json の「名簿_DBの控えのファイル」に毎朝の DB のバックアップの場所を書いて 名簿更新.bat を押す（見張りが起動時と毎朝、名簿と一緒に作る。2026-10-26）か、'
    'DB 側の端末で 名簿\\名簿書き出し_DB側.bat を動かす（名簿と一緒に、同じフォルダへ あっせん_DB書き出し.tsv を書き出す）'
)
DAY_SEC = 86400


def loaded(rec: 'Recorder', med: 'Mediation') -> None:
    """起動したときの1行：読めた・無い・読めない"""
    if med.ok():
        rec.log(f'整理番号のマスタ（あっせんの表）を読んだ: {winpath(med.loaded_path)}（{med.note()}）', 工程='起動', 対象='', ev='mediation_loaded', rows=med.counts.get('行', 0))
    elif not os.path.exists(med.path):
        rec.log(
            f'整理番号のマスタ（あっせんの表）が無いので、整理番号の照合は飛ばして続ける（ほかの確かめは今のまま）。置き場: {winpath(med.path)}。作り方: {HOW}',
            工程='起動',
            対象='',
            ev='mediation_missing',
        )
    else:
        rec.log(
            f'整理番号のマスタ（あっせんの表）が読めないので、整理番号の照合は飛ばして続ける（ほかの確かめは今のまま）: {winpath(med.path)}。'
            f'理由: {med.error or "照らす選手（正あっせんで整理番号のある選手）が0人"}。対処: {HOW}をもう一度',
            区分='注意',
            工程='起動',
            対象='',
            ev='mediation_bad',
            why=med.error,
        )


def reload_if_changed(rec: 'Recorder', med: 'Mediation', bad: 'dict[str, float]') -> None:
    """ファイルが置き換わっていれば読み直して1行出す（見張りの頭で毎回呼ぶ）。読めなければ前の表のまま、同じファイルの知らせは1回だけ（bad に更新時刻を覚える）"""
    if not med.changed():
        return
    if med.reload():
        rec.log(f'新しい整理番号のマスタ（あっせんの表）に入れ替えた: {winpath(med.path)}（{med.note()}）', 工程='名簿', 対象='', ev='mediation_reload', rows=med.counts.get('行', 0))
    elif bad.get('mtime') != med.tried:  # 2026-10-22 更新時刻は読み直しの中で1回だけ取る（前の書きかけは、ここでもう1回取り、間でファイルが消えると例外になった）
        bad['mtime'] = med.tried
        rec.log(
            f'新しい整理番号のマスタ（あっせんの表）が読めないので、前の表のまま使う（前の表が無ければ整理番号の照合は飛ばす）: {winpath(med.path)}。理由: {med.error}。対処: {HOW}をもう一度',
            区分='注意',
            工程='名簿',
            対象='',
            ev='mediation_reload_fail',
            why=med.error,
        )


def stale(rec: 'Recorder', med: 'Mediation', days: float, now: float) -> None:
    """表が無い・days 日以上古いときに「注意」で1行出す（呼び元 watch/base/roster_daily.py が1日1回だけ呼ぶ。2026-10-26。
    前は起動の「正常」の1行と紙1本ごとの「飛ばした」だけで、10/24 22:48 から照合が飛んでいたのに、知らせの区分では出なかった）"""
    if not os.path.exists(med.path):
        rec.log(
            f'整理番号のマスタ（あっせんの表）が無いので、整理番号の照合を飛ばしている。置き場: {winpath(med.path)}。作り方: {HOW}',
            区分='注意',
            工程='名簿',
            対象='',
            ev='mediation_old',
        )
    elif now - os.path.getmtime(med.path) > days * DAY_SEC:
        rec.log(
            f'整理番号のマスタ（あっせんの表）が{days:g}日以上古い（{med.note()}）。新しい開催の整理番号は照らせず、照合を飛ばす。対処: {HOW}',
            区分='注意',
            工程='名簿',
            対象='',
            ev='mediation_old',
        )


def page_lines(info: 'dict[str, Any] | None') -> 'list[tuple[str, str]]':
    """ページごとの文 (区分, 文)：照らした人数と一致の数・表に載っていない選手。照らした人も載っていない人もいなければ空"""
    if not info:
        return []
    out = []
    if info['照らした']:
        ng = f'・{info["違う"]}人は合わない（下の人が確かめる行）' if info['違う'] else ''
        alt = f'・{info["別の読み"]}人は読みが表と違うが機械の別の読みが表と同じ（AIの答えが表の番号なら確定）' if info['別の読み'] else ''
        how = f'（{info["決め方"]}）' if info.get('決め方') else ''  # 2026-10-27 日付の無い紙を日目と届いた日で照らしたとき、決めた日と決め方
        out.append(('注意' if info['違う'] else '正常', f'整理番号を表と照らした：{info["照らした"]}人中{info["一致"]}人一致{ng}{alt}{how}'))
    for R, car, reg, kind in info['載っていない']:
        why = '表に載っていない選手なので' if kind == NOT_LISTED else f'表では{kind}の選手（整理番号を照らす正あっせんでない）なので'
        out.append(('正常', f'{R or "?"}R {car}番車（登録番号{reg}）：{why}整理番号を照らせなかった（確定か要確認かは今の決まりのまま）'))
    return out


def skipped(rec: 'Recorder', N: int, pages: 'dict[tuple[str, str], dict[str, Any]]') -> None:
    """紙1本の終わりに、整理番号の照合を飛ばしたページを、場・日付・訳ごとに1行ずつ出す（選手が載っていない・整理番号が読めないだけのページは出さない）"""
    groups: dict[tuple[str, str, str], list[str]] = {}
    for (_, pg), v in sorted(pages.items()):
        if v['照らした'] or not v['照らせない'] or v['訳'] in (SKIP_NO_RIDER, SKIP_NO_SEIRI):
            continue
        groups.setdefault((v['場'] or '場名なし', v['日付'] or '日付なし', v['訳']), []).append(pg)
    for (plc, day, why), pgs in groups.items():
        # 2026-10-22 ユーザーの書いた順（場・日付／整理番号の照合を飛ばした／訳）にそろえた
        rec.log(f'{plc}・{day}（{"・".join(pgs)}）／整理番号の照合を飛ばした（ほかの確かめは今のまま）／{why}', 工程='照合', ページ=f'{N}/{N}', ev='mediation_skip', pages=len(pgs))


SCHEDULE_HOW = 'DB 側で DB の予定表（表の名前 nvis_mediation_races）を書き出し、名簿と同じフォルダに 予定表_DB書き出し.csv として置く'


def schedule_loaded(rec: 'Recorder', sched: 'Schedule') -> None:
    """起動したときの1行（予定表。2026-10-26）：読めた・無い・読めない"""
    if sched.state == 'loaded':
        new_ = f'{sched.newest.month}/{sched.newest.day}' if sched.newest else 'なし'
        mt_ = sched.mtime.strftime('%m/%d %H:%M') if sched.mtime else '不明'
        old_ = sched.newest is None or sched.newest < datetime.date.today()
        rec.log(
            f'DB の予定表を読んだ: {winpath(sched.path)}（{sched.counts.get("使った行", 0)}レース・読めない行{sched.counts.get("読めない行", 0)}'
            f'・いちばん新しいレースの日 {new_}・ファイルの更新 {mt_}）'
            + (f'。今日のレースが入っていない（書き出しが古い）ので、今日の紙は予定表で確かめられない。対処: {SCHEDULE_HOW}' if old_ else ''),
            区分='注意' if old_ else '正常',
            工程='起動',
            対象='',
            ev='schedule_loaded',
        )
    elif sched.state == 'bad':
        rec.log(
            f'DB の予定表が読めないので、R番号を予定表で確かめずに続ける（AI の確かめは今のまま）: {winpath(sched.path)}。理由: {sched.why}。対処: {SCHEDULE_HOW}',
            区分='注意',
            工程='起動',
            対象='',
            ev='schedule_bad',
        )
    else:
        rec.log(
            f'DB の予定表が無いので、R番号を予定表で確かめずに続ける（AI の確かめは今のまま）。置き場: {winpath(sched.path)}。作り方: {SCHEDULE_HOW}',
            区分='注意',  # 2026-10-26 本番で予定表の段が効いていないことを現場に見えるように（あっせんが無いときと同じく注意）
            工程='起動',
            対象='',
            ev='schedule_missing',
        )


def schedule_reload_if_changed(rec: 'Recorder', judge: 'Any') -> None:
    """DB の予定表のファイルが置き換わっていれば読み直し、照合の入口（judge.schedule）を入れ替えて1行出す（見張りの頭で毎回呼ぶ。2026-10-26）。
    名簿づくりが毎朝バックアップから作り直すので、起動のときに1回読むだけでは、その日の紙に新しい予定表が効かない。読めなければ注意で1行（前の表は使わない）"""
    from data.schedule import Schedule

    if not judge.schedule.changed():
        return
    judge.schedule = Schedule(judge.schedule.path)
    s = judge.schedule
    if s.state == 'loaded':
        new_ = f'{s.newest.month}/{s.newest.day}' if s.newest else 'なし'
        rec.log(f'新しい DB の予定表に入れ替えた: {winpath(s.path)}（{s.counts.get("使った行", 0)}レース・いちばん新しいレースの日 {new_}）', 工程='名簿', 対象='', ev='schedule_reload')
    else:
        rec.log(
            f'新しい DB の予定表が読めないので、R番号を予定表で確かめずに続ける: {winpath(s.path)}。理由: {s.why}。対処: {SCHEDULE_HOW}', 区分='注意', 工程='名簿', 対象='', ev='schedule_reload_fail'
        )


def schedule_pages(rec: 'Recorder', N: int, notes: 'dict[tuple[str, str], tuple[str, str]]') -> None:
    """紙1本の終わりに、R番号の確かめ待ちのページを予定表と照らした結果を1ページ1行（決めた・食い違った・確かめなかった（訳）。2026-10-26）"""
    for (_, pg), (lv, t) in sorted(notes.items()):
        rec.log(t, 区分=lv, 工程='照合', ページ=f'{int(pg[1:])}/{N}' if pg[1:].isdigit() else '', ev='schedule_page')
