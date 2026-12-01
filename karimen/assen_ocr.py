"""あっせん表（出場あっせん選手一覧表）のPDFを読み、整理番号↔登録番号の対応表CSVを作る。
使い方: assen_ocr.py PDF [...] -o 出力.csv --conf 設定.json（Windowsの一時フォルダ・手元の名簿DB・DBの取り出し文は設定.json から読む）
・1行＝「整理番号 登録番号 氏名 年齢 府県 期」。5桁の登録番号の左隣（同じ高さ）の1〜3桁を整理番号とする
・同じ行の名前が選手名簿と合う組だけ「名簿一致」。手書きの差し替えなどで読めない行は「要確認」
・予備選手は整理番号なしで出る
・対応表の行が1行も作れなかったときは、見出しの行だけの CSV を書き、理由と対処を出して終了コード1で終わる（2026-10-10。一括の入口は、あっせん表なしで続ける）"""

from loguru import logger
from common.catch import catch
from common.logsetup import add_detail, setup_tool, stop, stop_reasons
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # 型の注釈だけで使う（実行のときは読み込まない）
    from typing import Any

import sys
import os
import re
import csv
import json
import sqlite3
import contextlib
import collections
import cv2

# 2026-10-10：送信機能の止めを読み取り部品より先に読む（決まりの順。前は rapidocr を先に読んでいた）
import openvino_guard  # noqa  読み取り部品より先に（送信機能による2重実行を防ぐ）
from rapidocr import RapidOCR

from common import config  # 端末ごとに変わる場所（設定.json）
from common.text import normalize_name, normalize_text, box_center_y, box_left, box_right, box_height  # 文字・名前のそろえ方と箱の位置の小道具（照合と同じ物。2026-10-24 古い字の表も1つに）
from ocr import engine  # 読み取り部品の設定（2026-10-10 ここにあった設定を ocr/engine.py の assen へ移した）
from ocr.pages import render  # PDF を Windows の部品で画像に描き直す（2026-10-10 ここにあった PowerShell の呼び出しの写しをまとめた）

# 出力の CSV の列（2026-10-10 列を決めておく。前は1行目の行から列を取り、行が0のとき IndexError で落ちた。並びは前の行の並びと同じ）
FIELDS = ['場', '開催日程', 'ファイル', '整理番号', '登録番号', '名簿の選手名', '読取名', '判定']
# 手元のDBから選手名簿と場名を取り出す文（設定.json の項目）。基幹DBの表の名前をコードに書かないため、設定から読む（2026-10-10）
SQL_PLAYERS = 'あっせん表_手元のDBの取り出し文_選手'
SQL_PLACES = 'あっせん表_手元のDBの取り出し文_場名'
HEAD_Y = 500  # ページの上からこの高さ（画素）までを見出しとして、場名と開催日程を探す（2026-10-10 名前を付けた。値は前のまま）
REG_MIN, REG_MAX = 10000, 19999  # 登録番号として扱う5桁の範囲（2026-10-10 名前を付けた。値は前のまま）
HIT_OK = 0.6  # 名前の字がこの割合以上合えば「名簿一致」（2026-10-10 名前を付けた。値は前のまま）


def parse_args(argv: list[str]) -> tuple[str, str, list[str]]:
    """引数（PDF … -o 出力.csv --conf 設定.json）を (出力の場所, 設定.json の場所, PDF の一覧) にする。足りなければ使い方を出して止める"""
    if '-o' not in argv or '--conf' not in argv:
        stop(f'使い方が違う。{__doc__}')
    out = argv[argv.index('-o') + 1]
    conf = argv[argv.index('--conf') + 1]
    return out, conf, [a for a in argv if a not in ('-o', out, '--conf', conf)]


def db_queries(raw: 'dict[str, Any]', path: str) -> tuple[str, str]:
    """設定.json の中身 raw から、手元のDBの取り出し文（選手・場名）を読む。無い・選手の文に ? が1つでないときは、理由と対処を出して止める（SystemExit）"""
    miss = [k for k in (SQL_PLAYERS, SQL_PLACES) if not str(raw.get(k) or '').strip()]
    if miss:
        raise SystemExit(
            f'設定.json（{path}）に、あっせん表の道具が手元のDBから名簿を取り出す文が無い: {"・".join(miss)}。'
            f'対処: 設定.json に足す（「{SQL_PLAYERS}」は 登録番号・選手名・最後の出走日 を返す文で、現役とみなす出走日の所を ? にする。「{SQL_PLACES}」は場名を返す文）'
        )
    players, places = str(raw[SQL_PLAYERS]), str(raw[SQL_PLACES])
    if players.count('?') != 1:
        raise SystemExit(f'設定.json（{path}）の「{SQL_PLAYERS}」に ? が {players.count("?")} 個ある。対処: 現役とみなす出走日を入れる所だけを ? 1つで書く')
    return players, places


def load_roster(work_db: str, players: str, places: str, since: str) -> tuple[dict[int, str], list[str]]:
    """手元のDB（読むだけで開く）から、登録番号→選手名と、場名の一覧（長い順）を作る。since：現役とみなす出走日（取り出し文の ? に入れる）"""
    # 2026-10-19 try/finally をなくす（精髄 04 I15）。読み終えたら（途中で失敗しても）with を出るときに閉じる（前の finally と同じ）
    with contextlib.closing(sqlite3.connect(f"file:{work_db}?mode=ro", uri=True)) as db:  # 設定.json の「名簿_手元のDB」（読むだけで開く）
        names = {int(sc): nm for sc, nm, dt in db.execute(players, (since,))}
        place_list = sorted({r[0] for r in db.execute(places)}, key=len, reverse=True)
    return names, place_list


def read_page(its: 'list[dict[str, Any]]', pdf: str, names: dict[int, str], places: list[str]) -> tuple[str, str, int, list[dict[str, str]]]:
    """1ページの読んだ文字の箱から、(場名, 開催日程, 見つけた5桁の数, 出力の行の一覧) を作る（中身は前のまま。2026-10-10 関数に分けた）"""
    rows: list[dict[str, str]] = []
    for i in its:
        i['n'] = normalize_text(i['txt'])
    head = ''.join(i['n'] for i in its if box_center_y(i) < HEAD_Y)
    place = next((p for p in places if p + '競輪' in head.replace(' ', '') or p in head.replace(' ', '')), '')
    m = re.search(r'(\d{1,2})月\s*(\d{1,2})日\s*~\s*(\d{1,2})月\s*(\d{1,2})日', head)
    span = f'{m.group(1)}/{m.group(2)}-{m.group(3)}/{m.group(4)}' if m else ''
    n_found = 0
    for rg in its:
        t = rg['n']
        for m5 in re.finditer(r'(?<!\d)(\d{5})(?!\d)', t):
            reg = m5.group(1)
            h = box_height(rg)
            n_found += 1
            if int(reg) < REG_MIN or int(reg) > REG_MAX:
                continue
            before = t[: m5.start()]
            mb = re.search(r'(\d{1,3})\D{0,2}$', before)
            if mb:
                seiri = mb.group(1)
            else:
                line = [i for i in its if abs(box_center_y(i) - box_center_y(rg)) < 0.6 * h and i is not rg]
                left = [i for i in line if box_right(i) <= box_left(rg) + 0.3 * h and box_left(rg) - box_right(i) < 2.5 * h and re.fullmatch(r'\d{1,3}', i['n'].replace(' ', ''))]
                seiri = max(left, key=box_right)['n'].replace(' ', '') if left else ''
            line = [i for i in its if abs(box_center_y(i) - box_center_y(rg)) < 0.6 * h and i is not rg]
            right = sorted([i for i in line if box_left(i) >= box_right(rg) - 0.3 * h and box_left(i) - box_right(rg) < 6 * h], key=box_left)
            nmtxt = normalize_name(t[m5.end() :] + ''.join(i['n'] for i in right))
            dbn = normalize_name(names.get(int(reg), ''))
            hit = (sum(ch in nmtxt[:10] for ch in dbn) / len(dbn)) if dbn else 0
            rows.append(
                dict(
                    場=place,
                    開催日程=span,
                    ファイル=os.path.basename(pdf),
                    整理番号=seiri,
                    登録番号=reg,
                    名簿の選手名=names.get(int(reg), ''),
                    読取名=nmtxt[:12],
                    判定='名簿一致' if hit >= HIT_OK else ('名簿にない番号' if not dbn else '名前が合わない'),
                )
            )
    return place, span, n_found, rows


def read_pdf(eng: RapidOCR | None, pdf: str, win_tmp: str, names: dict[int, str], places: list[str]) -> list[dict[str, str]]:
    """PDF 1本を画像にし（Windows の一時フォルダの assen の下）、ページごとに読んで出力の行を返す。"""
    name = os.path.splitext(os.path.basename(pdf))[0].replace(' ', '_')
    # 2026-10-19 try/except をなくす（精髄 04 I15）。画像にできない PDF（RuntimeError）は catch（logger.catch）で受け、前と同じ「異常」を出して飛ばす
    caught: list[BaseException] = []
    pngs: list[str] = []
    with catch(RuntimeError, caught.append):
        pngs = render(win_tmp, pdf, name, sub='assen')
    if caught:
        # 2026-10-19 道筋と続け方も出す（前は文だけで、どこで落ちたか・その後どうしたかが分からなかった）
        logger.opt(exception=caught[0]).error(f'{pdf} を画像にできない: {caught[0]}（このPDFは飛ばし、ほかのPDFは続ける）')
        return []
    out: list[dict[str, str]] = []
    for f in pngs:
        jf = f.replace('.png', '.json')
        if os.path.exists(jf):
            with open(jf) as fr:
                its: list[dict[str, Any]] = json.load(fr)
        else:
            if eng is None:
                raise RuntimeError(f'読み取り部品が無いのに、読んでいないページがある: {f}')
            r = eng(cv2.imread(f))  # pyright: ignore[reportArgumentType]  読めない画像は部品が例外を出す（元のまま）
            its = [dict(box=[[float(x), float(y)] for x, y in b], txt=s, score=float(c)) for b, s, c in zip(r.boxes, r.txts, r.scores)]  # pyright: ignore[reportArgumentType, reportAttributeAccessIssue]  場所探しと文字読みを両方行う設定なので、答えは boxes・txts・scores を持つ
            with open(jf, 'w') as fw:
                json.dump(its, fw, ensure_ascii=False)
        place, span, n_found, rows = read_page(its, pdf, names, places)
        out += rows
        # 見つけた5桁の数を出す（2026-10-10 数を数えるためだけに作っていた入れ物 regs をやめ、数そのものを出す。表示は前と同じ）
        logger.info(f'{name} {place} {span} 登録番号 {n_found}')
    return out


def write_csv(path: str, rows: list[dict[str, str]]) -> None:
    """出力の CSV（BOM付き UTF-8）を書く。行が0でも見出しの行だけの CSV を書き、「注意」を出す（前は IndexError で落ちた）"""
    with open(path, 'w', encoding='utf-8-sig', newline='') as fw:
        w = csv.DictWriter(fw, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    if not rows:
        logger.warning(f'登録番号を1つも読めなかったので、見出しの行だけの CSV を書いた: {path}')


def main(argv: list[str]) -> int:
    """入口：引数と設定.json を読み、手元のDBの名簿を作り、PDF を順に読んで CSV を書き、場と判定ごとの数を出す。行が0なら1、あれば0を返す"""
    setup_tool()
    out_path, conf, pdfs = parse_args(argv)
    with stop_reasons():
        s = config.Settings.load(conf)
        win_tmp = config.need('OCR_WINTMP')  # 設定.json の「Windowsの一時フォルダ」
        work_db = config.need('OCR_WORKDB')
        players, places = db_queries(s.raw, s.path)
    add_detail(s.book_dir)  # 2026-10-19 見張りと同じ詳しい記録を台帳フォルダに書く
    eng = RapidOCR(params=engine.assen())
    names, place_list = load_roster(work_db, players, places, s.active_since)
    rows: list[dict[str, str]] = []
    for pdf in pdfs:
        rows += read_pdf(eng, pdf, win_tmp, names, place_list)
    write_csv(out_path, rows)
    # 2026-10-10：行が0のときは終了コード1にする（前は0で終わり、一括の入口が見出しの行だけの対応表を照合に渡していた）
    if not rows:
        logger.error(
            f'あっせん表の PDF {len(pdfs)}本から、対応表の行を1行も作れなかった（終了コード1）。'
            '対処: 上の「画像にできない」「登録番号 0」の行を見て、渡した PDF があっせん表か・字が読める濃さかを確かめる'
        )
        return 1
    logger.info(f"{collections.Counter((o['場'], o['判定']) for o in rows)}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
