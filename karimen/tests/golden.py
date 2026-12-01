"""見本（直す前の結果）と比べる道具（2026-10-08 リファクタリングPR1）。
目的：リファクタリングの前と後で、出てきた物が1文字も変わっていないことを確かめる。違えば、どのファイルのどの行かを出す。
使い方
・python golden.py 出力フォルダA 出力フォルダB      → 2つを比べ、違うファイルと行を出す（同じなら「差0」）。終了コード 0=同じ／1=違う
・python golden.py --manifest 出力フォルダ            → ファイルごとの指紋の一覧を出す
比べ方（出力フォルダの中の全部のファイル。下の「外す物」以外）
・結果のCSV・向きをそろえた画像・受付控え・読込済のPDF：1バイトずつ（BOM・改行・列・行の順番まで）
・毎回変わってよい物だけを、決まった印に置き換えてから比べる：日時（2026-10-08 12:34:56 など）、所要秒（「12.3秒」）、
  出力フォルダ・コードのフォルダの場所（実行する場所が違っても同じに見えるように）、記録のファイル名の日付、
  記録に出すプログラムの版・空きメモリ・使用メモリ・工程ごとの秒（2026-10-08 から記録に出す）
・台帳.csv：受付日時・所要秒の列を空にしてから比べる。ページの読み取り結果（p01.json など）：sec（秒）だけ外す。
  AIの答えの控え（ai_cache.json）：並び順だけ外す（同時に送った問い合わせの返ってきた順で変わるため。中身は1文字ずつ比べる）
・外す物：生存.txt（時刻だけ）、名簿づくり_日付.txt、詳しい記録_日付.log、watch_console.txt（画面に出た物。記録_日付.txt と同じ内容）、_launch.py・設定.json（試験の道具が作る物）、
  .見張り中.lock、cache_fault（わざと壊す試験の途中の物。結果は summary.txt に出る）"""

import sys
import os
import re
import json
import csv
import io
import glob
import hashlib
import difflib

SKIP_NAMES = {'生存.txt', 'watch_console.txt', '_launch.py', '設定.json', '.見張り中.lock', 'test_config.json'}
SKIP_DIRS = {'cache_fault', '固定データの写し'}  # 固定データの写し：照合の試験が画像の場所だけ書き替えて写したページの読み（2026-10-15）
# 本番の紙の行の箱（*.rows.json）に出る画像の場所（2026-10-15）。前は写す前の本番の作業フォルダ（シンボリックリンクで固定データへつないでいた）、
# 今は固定データの cache を指す。どちらも同じ印にして、前の出力とも比べられるようにする（試験のデータの置き場は test_config.json から読む）
OLD_PAGES = '/home/aokei/ocr_test/karimen/cache/'
# 詳しい記録_日付.log（2026-10-19 足した）：部品の表示の順と時刻が毎回変わり、前の版の出力には無いので比べから外す
SKIP_RE = [re.compile(r'名簿づくり_\d{8}\.txt$'), re.compile(r'詳しい記録_\d{8}\.log$')]
T_DATETIME = re.compile(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(\.\d+)?')  # 記録・台帳の日時
T_CLOCK = re.compile(r'(?<!\d)\d{2}:\d{2}(:\d{2})?(?!\d)')  # summary.txt などの時刻
T_SEC = re.compile(r'\d+(\.\d+)?秒')  # 所要秒（「12.3秒」）
T_DATE8 = re.compile(r'(?<!\d)20\d{6}(?!\d)')  # ファイル名・フォルダ名の日付（20261008）
T_VER = re.compile(r'版 [0-9a-f]{7}')  # 記録の起動の行のプログラムの版（2026-10-08 から出す。直すたびに変わる）
T_MEM = re.compile(r'(空きメモリ|使用メモリ) [0-9.]+GB')  # 記録の空きメモリ・使用メモリ（2026-10-08 から出す。毎回変わる）
# 試験を流した日（2026-10-09 足した。別の日に流しても見本と比べられるように）
T_DAYDIR = re.compile(r'([/\\])20\d{6}([/\\])')  # 受付控え・読込済の日付のフォルダ（.../recv/20261009/...）
T_DAYCLOCK = re.compile(r'(?<!\d)\d{4}-\d{2}-\d{2}(?= \d{2}:\d{2})')  # summary.txt・fault_結果.txt の行の頭の日付（時刻の前）
T_PARTS = re.compile(
    r'^\S+ \S+ \| (TRACE|DEBUG|INFO|SUCCESS|WARNING|ERROR|CRITICAL) *\| '
)  # 部品の表示の行（2026-10-10 から日時で始まる「道具の画面」の形。出る順番が毎回変わりうるので画面の比べから外す）


def _rel_name(rel: str) -> str:
    """記録_20261008.txt・読込済の日付フォルダなど、名前に入る今日の日付を印に置き換える（別の日に流しても比べられるように）"""
    return T_DATE8.sub('<日付>', rel)


def _text(s: str, roots: dict[str, str]) -> str:
    """文字の中の、毎回変わってよい物を印に置き換える。roots は {場所: 印}"""
    for p, tag in roots.items():
        s = s.replace(p, tag)
        if p.startswith('/mnt/') and len(p) > 6:  # 記録には Windows の書き方（C:\\...）でも出る
            s = s.replace(p[5].upper() + ':\\' + p[7:].replace('/', '\\'), tag)
    s = T_DATETIME.sub('<日時>', s)
    s = T_DAYDIR.sub(r'\1<日付>\2', s)
    s = T_VER.sub('版 <版>', s)
    s = T_MEM.sub(r'\1 <メモリ>', s)
    s = T_SEC.sub('<秒>', s)
    return s


def page_roots() -> dict[str, str]:
    """本番の紙のページの画像の場所（前の場所と、固定データの cache）を同じ印にする {場所: 印} を返す"""
    import testcfg

    r = {OLD_PAGES: '<固定データのページ>/'}
    data = testcfg.load().get('試験のデータの置き場')  # 試験の場所の一覧に無いとき（golden.py の試験の仮の一覧など）は前の場所だけ
    if data:
        r[os.path.join(os.path.realpath(data), 'cache') + '/'] = '<固定データのページ>/'
    return r


def normalize(path: str, rel: str, roots: dict[str, str]) -> bytes | None:
    """1ファイルを、比べる形（bytes）にする。外す物は None"""
    base = os.path.basename(rel)
    if base in SKIP_NAMES or any(r.search(base) for r in SKIP_RE) or SKIP_DIRS & set(rel.split(os.sep)):
        return None
    raw = open(path, 'rb').read()
    if base == '台帳.csv':
        rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
        head = rows[0] if rows else []
        for r in rows[1:]:
            for col in ('受付日時', '所要秒'):
                if col in head and head.index(col) < len(r):
                    r[head.index(col)] = '<外した>'
        out = io.StringIO()
        csv.writer(out, lineterminator='\n').writerows(rows)
        return _text(out.getvalue(), roots).encode()
    if base == 'AI使用量.json':
        # AIの使用量：日ごとの数を、試験を流した日の名前で持つ。日付の名前だけを印にして、数は1文字ずつ比べる
        J = json.loads(raw.decode('utf-8-sig'))
        J = {('<日付>' if re.fullmatch(r'\d{4}-\d{2}-\d{2}', k) else k): v for k, v in J.items()} if isinstance(J, dict) else J
        return json.dumps(J, ensure_ascii=False, sort_keys=True).encode()
    if base == 'ai_cache.json':
        # AIの答えの控え：中身（問い合わせの指紋→答え）は1文字ずつ比べるが、並び順は外す。
        # 並び順は同時に送った問い合わせの返ってきた順で毎回変わり（2026-10-08 実測）、引くときは指紋で引くので結果に関係しないため
        return json.dumps(json.loads(raw), ensure_ascii=False, sort_keys=True).encode()
    if re.fullmatch(r'p\d+\.json', base):
        J = json.loads(raw)
        J.pop('sec', None)
        return _text(json.dumps(J, ensure_ascii=False, sort_keys=True), roots).encode()
    if base.endswith('.jsonl'):
        out = []
        for ln in raw.decode('ascii').splitlines():
            e = json.loads(ln)
            # 2026-10-19：読み取り開始の待った秒（wait_sec。11a49fc で足した）も外す。そのときの混み具合で変わり、同じ版を2回流しても違ったため
            for k in ('time', 'sec', 'first', 'secs', 'ver', 'mem_gb', 'used_gb', 'wait_sec'):
                e.pop(k, None)  # 時刻・秒・版・メモリは毎回変わる
            out.append(_text(json.dumps(e, ensure_ascii=False, sort_keys=True), roots))
        return '\n'.join(out).encode()
    if base.endswith(('.txt', '.json')) and not base.endswith('.rows.json') and base != 'ai_cache.json':
        s = _text(raw.decode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'), roots)
        if base in ('summary.txt', 'oni_結果.txt', 'fault_結果.txt'):
            s = T_DAYCLOCK.sub('<日付>', s)
            s = T_CLOCK.sub('<時刻>', s)
        bom = b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b''
        return bom + s.encode()  # BOM と改行（CRLF）はそのまま残して比べる
    if base.endswith('.rows.json'):
        return _text(raw.decode('utf-8'), roots).encode()
    return raw  # CSV・画像・PDF：1バイトずつ


def manifest(root: str, code: str | None = None) -> dict[str, tuple[str, str, dict[str, str]]]:
    """出力フォルダの全部のファイルを {名前: 比べる形の指紋} にする"""
    root = os.path.realpath(root)  # 置き場を指す印（シンボリックリンク）のときは、本当の場所で置き換える（中に書かれているのは本当の場所のため）
    roots = {root: '<出力>'}
    if code:
        roots[os.path.realpath(code)] = '<コード>'
    roots.update(page_roots())
    m = {}
    for dp, dns, fns in os.walk(root):
        dns.sort()
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, root)
            b = normalize(p, rel, roots)
            if b is not None:
                m[_rel_name(rel)] = (hashlib.sha256(b).hexdigest(), p, roots)
    return m


def compare(a: str, b: str, code_a: str | None = None, code_b: str | None = None, show: int = 20) -> list[str]:
    """2つの出力フォルダを比べる。違いの一覧（文字列）を返す。空なら差0"""
    import testlog  # 受け止めの形（catch）だけを使う（読み込んだだけでは表示の出し先を変えない）

    A, B = manifest(a, code_a), manifest(b, code_b)
    out = []
    for k in sorted(set(A) - set(B)):
        out.append(f'片方にしか無い（{a}）: {k}')
    for k in sorted(set(B) - set(A)):
        out.append(f'片方にしか無い（{b}）: {k}')
    for k in sorted(set(A) & set(B)):
        if A[k][0] == B[k][0]:
            continue
        out.append(f'中身が違う: {k}')
        # 2026-10-19 try/except をなくす（精髄 04 I15）。文字として読めないファイル（UnicodeDecodeError）は catch（logger.catch）で受け、前と同じ1行にする
        caught: list[BaseException] = []
        with testlog.catch(UnicodeDecodeError, caught.append):
            ta = normalize(A[k][1], k, A[k][2]).decode('utf-8-sig').splitlines()  # pyright: ignore[reportOptionalMemberAccess]  外すファイル（None）は manifest に入らない
            tb = normalize(B[k][1], k, B[k][2]).decode('utf-8-sig').splitlines()  # pyright: ignore[reportOptionalMemberAccess]  外すファイル（None）は manifest に入らない
            d = list(difflib.unified_diff(ta, tb, 'A', 'B', lineterm='', n=0))
            out += ['    ' + ln for ln in d[:show]] + (['    …ほか%d行' % (len(d) - show)] if len(d) > show else [])
        if caught:
            out.append('    （文字ではないファイル。1バイトずつ違う）')
    return out


def console_lines(root: str, code: str | None = None) -> dict[str, list[str]]:
    """通しの試験の画面の表示（watch_console.txt）のうち、見張りの記録と同じ行（「日時 | 」で始まる行と区切りの線）と、
    名簿づくりの記録（名簿づくり_日付.txt）を、毎回変わる物を印に置き換えて返す（2026-10-08：画面の出し方と名簿づくりを触った段の確かめ用）。
    部品の警告（[RapidOCR] など。2026-10-10 からは「時刻 | WARNING | 部品:関数:行 | 本文」の形）は出る順番が毎回変わりうるので外す"""
    root = os.path.realpath(root)
    roots = {root: '<出力>'}
    if code:
        roots[os.path.realpath(code)] = '<コード>'
    out = {}
    f = os.path.join(root, 'watch_console.txt')
    if os.path.exists(f):
        out['画面'] = [
            _text(ln, roots)
            for ln in open(f, encoding='utf-8', errors='replace').read().splitlines()
            if (T_DATETIME.match(ln) and ' | ' in ln[:25] and not T_PARTS.match(ln)) or ln.startswith('─' * 10)
        ]
    for g in sorted(glob.glob(os.path.join(root, 'book', '名簿づくり_*.txt'))):
        out['名簿づくり'] = [_text(ln, roots) for ln in open(g, encoding='utf-8').read().splitlines()]
    return out


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import testlog
    from loguru import logger

    testlog.setup(values='--manifest' in sys.argv)  # 表示は loguru で（指紋の一覧は本文だけ。比べた結果は「道具の画面」の形）
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opts: dict[str, str] = dict(a[2:].split('=', 1) if '=' in a else (a[2:], '1') for a in sys.argv[1:] if a.startswith('--'))  # pyright: ignore[reportCallIssue, reportArgumentType, reportAssignmentType]  --名前=値 を2つに分けた物と、値の無い --名前 の組
    if 'console' in opts:  # python golden.py 出力A 出力B --console [--code-a= --code-b=]
        A, B = console_lines(args[0], opts.get('code-a')), console_lines(args[1], opts.get('code-b'))
        bad = 0
        for k in sorted(set(A) | set(B)):
            if A.get(k) == B.get(k):
                logger.info(f'{k}：同じ（{len(A.get(k, []))}行）')
                continue
            bad = 1
            logger.warning(f'{k}：違う\n' + '\n'.join('    ' + ln for ln in list(difflib.unified_diff(A.get(k, []), B.get(k, []), 'A', 'B', lineterm='', n=0))[:20]))
        sys.exit(bad)
    if 'manifest' in opts:
        for k, v in manifest(args[0], opts.get('code')).items():
            testlog.value(f'{v[0]} {k}')  # 指紋の一覧（本文だけ。見本づくりに使う）
        sys.exit(0)
    diff = compare(args[0], args[1], opts.get('code-a'), opts.get('code-b'))
    n = len(manifest(args[0], opts.get('code-a')))
    if diff:
        logger.warning(f'違うファイル {sum(not ln.startswith(" ") for ln in diff)}本（比べたファイル {n}本）\n' + '\n'.join(diff))  # diff はファイルの見出しの行と、字下げした違いの行が混ざった一覧
    else:
        logger.info(f'差0（比べたファイル {n}本がすべて同じ）')
    sys.exit(1 if diff else 0)
