"""コード解説（docs/コード解説/*.md）の引用が、今のコードと一字一句同じかと、コードの全部の行を覆っているかを確かめる。
使い方: ~/ocr_test/rapid/venv/bin/python tools/check_code_docs.py [docs/コード解説/NN_*.md ...]（リポジトリの直下で動かす。省くと全部）。合えば終了コード0"""

import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # リポジトリの直下（tools の1つ上）
sys.path.insert(0, os.path.join(ROOT, 'karimen'))  # 表示の用意（karimen/common/logsetup.py）を読むため
from loguru import logger  # 表示は loguru で出す（print は使わない）
from common.logsetup import setup_tool  # 表示の出し先（settings/logging.json の「道具の画面」）

setup_tool()
HEAD = re.compile(r'^## \(\d+\) (\S+\.py)\s*$')  # 節の見出し「## (n) karimen/…/ファイル.py」
FENCE = re.compile(r'^```')


def blocks(md: str) -> dict[str, list[list[str]]]:
    """資料を読み、ファイルの場所 → そのファイルの節にある python の引用の塊（行の一覧）の一覧を返す"""
    out: dict[str, list[list[str]]] = {}
    cur, inside, buf = None, False, []
    for ln in open(md, encoding='utf-8').read().split('\n'):
        m = HEAD.match(ln)
        if m and not inside:
            cur = m.group(1)
            out.setdefault(cur, [])
            continue
        if FENCE.match(ln):
            if inside:
                if cur:
                    out[cur].append(buf)
                inside, buf = False, []
            elif ln.strip() == '```python':
                inside, buf = True, []
            continue
        if inside:
            buf.append(ln)
    return out


def check(md: str) -> int:
    """資料1本を確かめ、合わない数を返す。引用の中の、コードに無い「#」の行を解説の行とみなし、残りの行がコードの行と順に一字一句同じかを見る。
    あわせて、引用の塊の数だけ、解説の行が無いコードの行（すぐ上に解説の無い行）と、どの引用にも入っていないコードの行を数える"""
    bad = 0
    for path, bls in blocks(md).items():
        src_p = os.path.join(ROOT, path)
        if not os.path.isfile(src_p):
            logger.error(f'{md}: コードが無い: {path}')
            bad += 1
            continue
        src = open(src_p, encoding='utf-8').read().split('\n')
        covered: set[int] = set()
        pos = 0  # コードの中の、次に合わせる行の場所（引用はファイルの上から順なので、かたまりをまたいで続きから照らす）
        for b in bls:
            prev_note = False  # すぐ上の行が解説の行か
            for ln in b:
                if not ln.strip():
                    continue
                # コードの次の行と同じなら引用の行。違って「#」で始まるなら解説の行
                j = next((k for k in range(pos, len(src)) if src[k] == ln), None)
                if j is not None and (not ln.lstrip().startswith('#') or src[j] == ln):
                    if not ln.lstrip().startswith('#') and not prev_note:
                        logger.warning(f'{md}: {path}:{j + 1} の行のすぐ上に解説が無い: {ln.strip()[:60]}')
                        bad += 1
                    covered.add(j)
                    pos = j + 1
                    prev_note = False
                elif ln.lstrip().startswith('#'):
                    prev_note = True
                else:
                    logger.error(f'{md}: {path} に、引用の行が順どおりに見つからない: {ln.strip()[:80]}')
                    bad += 1
        miss = [k + 1 for k, s in enumerate(src) if s.strip() and not s.lstrip().startswith('#') and k not in covered]
        if miss:
            logger.error(f'{md}: {path} の {len(miss)}行がどの引用にも入っていない（例 {miss[:8]} 行目）')
            bad += 1
    return bad


mds = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, 'docs', 'コード解説', '*.md')))
total = sum(check(m) for m in mds)
logger.info(f'コード解説 {len(mds)}本を確かめた。合わない所 {total}')
sys.exit(1 if total else 0)
