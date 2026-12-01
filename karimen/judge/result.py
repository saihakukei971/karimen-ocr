"""読み取り（ocr/pages.py）のJSONから仮メンの行を取り出し、選手名簿で照合して CSV に書く（照合の入口。前の extract.py。2026-10-08 judge へ移した）。様式（位置）に決め打ちしない。
使い方: python -m judge.result JSONdir [JSONdir ...] -o 出力.csv   （karimen の中で動かす。名簿・開催場マスタの場所は入口が入れた環境変数から読む）
考え方:
  ・「登録番号5桁＋期」を1選手1行の目印にする（どの様式にも必ず印刷されている）
  ・目印のすぐ上〜同じ高さの帯の中で、名前・級班・年齢・整理番号を探す
  ・登録番号を選手名簿で引き、名前と（級班か年齢）が帯の中の文字と合えば「確定」。合わなければ「要確認」
  ・確定した行の選手名は名簿の正しい字で出す（OCRの字は使わない）
中身（2026-10-08 構成の作り直しで分けた）
  ・前半（ページごと）：match/page_loop.py → page_race.py → page_rows.py → page_missing.py（読み直しの部品は ocr/reread/reader.py、名簿との照らし合わせは data/names.py）
  ・後半（PDF全体）：judge/file_race.py（場名・R番号）→ judge/entry_no.py（整理番号）→ judge/verdict.py（確定か要確認か）
  ・ここには入口（Judge.main）と結果の書き出しだけを置く。見張り・一括の入口の照合の段・試験の道具は、Judge を1つ作って使う"""

from loguru import logger
from common.logsetup import add_detail, setup_tool, stop_reasons
import sys
import csv
import json
import collections
import gc
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
from match.page_loop import PageMatcher
from match.page_race import RACE_WAIT_SPLIT  # 確認待ち(割れ)の理由（2026-10-22。行の控えに割れた候補を書く行の見分け）
from judge import file_race, race_group, entry_no, verdict, mediation_check, schedule_check, roster_place
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any
    from common.config import Settings
    from common.job import PdfJob
    from data.roster import Roster
    from data.venues import VenueMaster
    from data.mediation import Mediation
    from data.schedule import Schedule
    from ocr.reread.reader import Rereader

COLS = [
    '状態',
    '元ファイル',
    'ページ',
    '向き',
    '場',
    '日付',
    '日目',
    'R',
    '車番',
    '整理番号',
    '登録番号',
    '期',
    '選手名',
    '級班',
    '年齢',
    '判定',
    '入力に使う番号',
    'R番号の決め方',
    '整理番号の決め方',
    '整理番号照合',
    '整理番号の注意',
    '理由',
    '裏付け',
    '読取文字',
    '整理番号確度',
    '送り元FAX',
]


def drop_nonrace(rows: 'list[dict[str, Any]]', unread: 'list[dict[str, Any]]') -> 'tuple[list[dict[str, Any]], set[tuple[str, str]]]':
    """出走表ではないページ（印 _nonrace の付いた行・読み取れなかった行の控えのあるページ）の行を除いた行と、そのページ (元ファイル, ページ) を返す。
    外したページは記録に1行ずつ出す（黙って捨てない。2026-10-26）"""
    nonrace = {(x['元ファイル'], x['ページ']): x['_nonrace'] for x in rows + unread if x.get('_nonrace')}
    for (f_, pg_), w_ in sorted(nonrace.items()):
        logger.info(f'出走表ではないページ（「{w_}」の字がある）なので、結果に行を出さない {f_} {pg_}')
    return [r for r in rows if (r['元ファイル'], r['ページ']) not in nonrace], set(nonrace)


class Judge:
    """照合の入口：ページの読みから選手の行を作り、確定か要確認かを決めて CSV に書く。寿命：起動から終わりまで
    ・roster・reader：名簿（Roster）と読み直しの部品（Rereader）。後半（整理番号・判定）でも使う
    ・matcher：照合の前半（PageMatcher。同じページを2回照合しない控えと、ページの失敗を持つ）
    ・mediation・venues：あっせんの表（data/mediation.py）と開催場マスタ（場コード）。後半4（judge/mediation_check.py）で整理番号を照らす（2026-10-22）
    ・schedule：予定表（data/schedule.py）。後半1の後（judge/schedule_check.py）で、R番号の確かめ待ちのページを紙の発走時刻で照らす（2026-10-26）
    ・schedule_counts・schedule_pages：最後の run で予定表と照らした数と、ページごとの記録の文（(元ファイル, ページ) → (区分, 文)。見張りが紙1本の終わりに出す）
    ・mediation_pages：最後の run で照らした数と訳（(元ファイル, ページ) → dict）。見張りが最後のページの後に記録に出す"""

    def __init__(self, roster: 'Roster', venues: 'VenueMaster', reader: 'Rereader', mediation: 'Mediation | None' = None, schedule: 'Schedule | None' = None) -> None:
        """名簿と読み直しの部品を覚え、照合の前半（PageMatcher）を作る。あっせんの表・予定表を渡さなければ、ファイルの無い空の表（照らさない＝今と同じ）"""
        from data.mediation import Mediation
        from data.schedule import Schedule

        self.roster = roster
        self.reader = reader
        self.venues = venues
        self.mediation = mediation if mediation is not None else Mediation('')
        self.schedule = schedule if schedule is not None else Schedule('')
        self.schedule_counts: dict[str, int] = {}
        self.schedule_pages: dict[tuple[str, str], tuple[str, str]] = {}
        self.mediation_pages: dict[tuple[str, str], dict[str, Any]] = {}
        self.matcher = PageMatcher(roster, venues, reader)
        self.tess_fail_trace = ''  # 前の take_tess_fails で受け取った、Tesseract が例外で失敗した最初の1件の道筋（無ければ ''。2026-10-19）

    @property
    def errors(self) -> list[tuple[str, str, str, str]]:
        """ページの処理で失敗したもの (PDF, ページ, エラーの種類と文, 詳しいエラー)。見張りが照合の前に空にして、後で記録に出す"""
        return self.matcher.errors

    def forget(self) -> None:
        """照合の途中の結果の控えを空にする（名簿を入れ替えたとき）"""
        self.matcher.forget()

    def warm(self) -> None:
        """照合で使う部品を立ち上げ、遅い1回目を済ませる（見張りの起動時に呼ぶ）"""
        self.reader.warm()

    def take_tess_fails(self) -> dict[str, int]:
        """整理番号の3人目の読み手（Tesseract）が失敗した回数（理由 → 回数）を受け取り、数え直しのために空にする。失敗が無ければ空の辞書
        （2026-10-10 開発の基準との照合で足した。前は見張りが読み直しの部品の中の数（reader.tess.fails）を直接読んで空にしていた）"""
        fails = dict(self.reader.tess.fails)
        self.reader.tess.fails.clear()
        # 2026-10-19 例外で失敗した最初の1件の道筋も同じ時に受け取って空にし、tess_fail_trace に入れる（見張りが記録の詳しい方に出す）
        self.tess_fail_trace, self.reader.tess.first_trace = self.reader.tess.first_trace, ''
        return fails

    def main(self, argv: 'list[str]', job: 'PdfJob') -> 'list[dict[str, Any]]':
        """1回分の照合（一括の入口・道具から、引数の形で呼ぶ口）。argv は「JSONdir [...] -o 出力.csv [--assen あっせん表.csv] [--status 状態] [--quiet]」。行のリストを返す。
        job：PDF1本の入れ物（PdfJob。向きをそろえた画像をメモリから使う）。照合そのものは run が行う"""
        args = list(argv)
        OUT = args[args.index('-o') + 1]
        ASSEN = args[args.index('--assen') + 1] if '--assen' in args else ''
        STATUS = args[args.index('--status') + 1] if '--status' in args else ''
        QUIET = '--quiet' in args  # 見張りから呼ぶとき：見張りの画面に途中の表示を出さない（見張りが分かる言葉で記録を出す 2026-10-06）
        dirs = [a for a in args if a not in ('-o', OUT, '--assen', ASSEN, '--status', STATUS, '--quiet')]
        return self.run(dirs, OUT, STATUS, QUIET, job, ASSEN)

    def run(self, dirs: 'list[str]', out: str, status: str, quiet: bool, job: 'PdfJob', assen: str = '') -> 'list[dict[str, Any]]':
        """1回分の照合（見張りから、引数の形を組み立てずに呼ぶ口。2026-10-10 開発の基準との照合で main から分けた。中身は前の main のまま）。"""
        # あっせん表（任意）：assen_ocr.py の出力CSV。場ごとに 整理番号→登録番号。名簿と一致した組だけ使う
        AS = collections.defaultdict(dict)
        if assen:
            for r in csv.DictReader(open(assen, encoding='utf-8-sig')):
                if r['判定'] == '名簿一致' and r['整理番号']:
                    AS[r['場']][r['整理番号'].lstrip('0')] = r['登録番号']
        rows = []
        unread = []
        self.matcher.run(job, dirs, assen, rows, unread, quiet)  # 前半：ページごとに選手の行を作る
        # 後半1：場名・R番号を補い・確かめる。同じ送りのページで場名を補った後に、選手の顔ぶれとあっせんの表で場名を決める・確かめる段を挟む（2026-11-03）
        file_race.run(rows, lambda rs: roster_place.run(rs, self.mediation, self.venues.codes))
        self.schedule_counts, self.schedule_pages = schedule_check.run(rows, self.schedule, self.venues.codes)  # 後半1の後：決まらなかった R番号を予定表と照らす（2026-10-26）
        entry_no.run(rows, self.reader, job)  # 後半2：整理番号を確かめる
        verdict.run(rows, unread, AS, self.roster, self.reader, job)  # 後半3：確定か要確認かを決め、読み取れなかった行を足す
        self.mediation_pages = mediation_check.run(rows, self.mediation, self.venues.codes)  # 後半4：あっせんで整理番号を照らし、合わない行を要確認に下げる（2026-10-22）
        # 出走表ではないページ（TSUHOU の題の紙。match/page_loop.py が印 _nonrace を付けた行と、読み取れなかった行の控え）の行を外す（2026-10-26・10-29）。
        # 同じ送りのほかのページの場名・R番号の補いの元には使い、結果の CSV と AI の確かめには出さない。外したページは記録に1行ずつ出す（黙って捨てない）
        rows, nonrace = drop_nonrace(rows, unread)
        self.mediation_pages = {k: v for k, v in self.mediation_pages.items() if k not in nonrace}
        self.schedule_pages = {k: v for k, v in self.schedule_pages.items() if k not in nonrace}  # 2026-10-31 結果から外すページに「人が確かめる」の記録を出さない
        rows.sort(key=lambda r: (r['元ファイル'], r['ページ'], int(r.get('車番') or 0)))
        with open(out + '.rows.json', 'w') as fj:
            json.dump(
                [
                    dict(
                        行=n,
                        img=r['_img'],
                        box=r['_box'],
                        rbox=(r.get('_rbox') if not r.get('_split') or RACE_WAIT_SPLIT in r['理由'] else None),
                        ralt=r.get('_ralt', ''),
                        head=r.get('_head', ''),
                        headoff=r.get('_headoff', ''),
                        page=r['ページ'],
                        car=r.get('車番', ''),
                        # 2026-10-22 確認待ち(割れ)のまま残った行だけ、割れた候補と、同じ組のページの発走時刻を書く（前後のページ・発走時刻で埋まった行は、箱も候補も前と同じく書かない）
                        **({'split': r['_split'], 'stimes': _split_times(rows, r)} if r.get('_split') and RACE_WAIT_SPLIT in r['理由'] else {}),
                        # 2026-10-22 あっせんで照らせた選手だけ、表の整理番号を書く（AI の確かめは、この番号でしか確定にしない）。照らせない行にはこの項目を書かない（前と同じ中身）
                        **({'md': r['_md']} if r.get('_md') else {}),
                        # 2026-10-26 予定表で R が引けた行だけ、予定表の R を書く（AI の答えがこの R と食い違えば人へ。judge/ai/rows.py）
                        **({'ms': r['_ms']} if r.get('_ms') else {}),
                    )
                    for n, r in enumerate(rows)
                ],
                fj,
                ensure_ascii=False,
            )
        for r in rows:
            r['状態'] = status or '完了'
        with open(out, 'w', encoding='utf-8-sig', newline='') as fo:  # 必ず閉じて書き切る
            w = csv.DictWriter(fo, fieldnames=COLS, extrasaction='ignore')
            w.writeheader()
            w.writerows(rows)
        k = collections.Counter(r['判定'] for r in rows)
        if not quiet:
            logger.info(f"全{len(rows)}行 " + ' '.join(f'{a}{b}' for a, b in k.items()) + f" -> {out}")
        for r in rows:
            if r['判定'] == '要確認' and not quiet:
                logger.info(
                    f" 要確認 {r['元ファイル'][-22:]} {r['ページ']} {r.get('R', '')}R{r.get('車番', '')} {r.get('登録番号', '')} {r.get('選手名', '')} {r['理由']} {r.get('読取文字', '')[:30]}"
                )

        gc.collect()  # Python 3.14は大きな画像のゴミの片付けを溜める。毎ページ片付けないとメモリが1ページ約43MBずつ増えてWSLが落ちる（2026-10-02実測）
        return rows


def _split_times(rows: 'list[dict[str, Any]]', r0: 'dict[str, Any]') -> 'dict[str, int]':
    """確認待ち(割れ)の行 r0 と同じPDF・同じ場・同じ送り元のページの、ページ → 発走時刻（分）。読めたページだけ。
    結果の CSV には発走時刻の欄が無いので、割れの行の場所（.rows.json）にだけ書き、AI の確かめ（judge/ai/race_split.py の _split_order）が読む（2026-10-22）"""
    return {r['ページ']: r['_stime'] for r in race_group.group_rows(rows, r0['元ファイル'], r0['場'], r0.get('送り元FAX', '')) if r.get('_stime') is not None}


def build(settings: 'Settings') -> Judge:
    """設定（common.config.Settings）から照合の入口を作る（一括の入口の照合の段・試験の道具が使う）"""
    from data.roster import Roster
    from data.venues import VenueMaster
    from data.mediation import Mediation
    from data.schedule import Schedule
    from ocr.reread.reader import Rereader

    return Judge(
        Roster(settings.roster_file), VenueMaster(settings.venue_master), Rereader(settings.tesseract, settings.tess_timeout), Mediation(settings.mediation_file), Schedule(settings.schedule_file)
    )


if __name__ == '__main__':
    setup_tool()
    from common.config import Settings
    from common.job import PdfJob

    with stop_reasons():
        _s = Settings.from_env()
    add_detail(_s.book_dir)  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く
    with stop_reasons():
        _judge = build(_s)
    _judge.main(sys.argv[1:], PdfJob())
