"""説明（docstring）と型の注釈を足しただけで、プログラムの意味が変わっていないかを確かめる（2026-10-10）。"""

import ast
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'karimen'))
from loguru import logger
from common.logsetup import setup_tool

setup_tool()


def strip(src: str) -> str:
    """プログラムの文から、docstring・型の注釈・TYPE_CHECKING の中身を外した構文の木を、比べられる文字にして返す"""
    t = ast.parse(src)
    for n in ast.walk(t):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            b = n.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) and isinstance(b[0].value.value, str):
                n.body = b[1:] or [ast.Pass()]
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            n.returns = None
            for a in n.args.posonlyargs + n.args.args + n.args.kwonlyargs + [x for x in (n.args.vararg, n.args.kwarg) if x]:
                a.annotation = None

    class T(ast.NodeTransformer):
        """値の無い型の注釈を消し、TYPE_CHECKING の if と typing の import を外す"""

        def visit_AnnAssign(self, n: ast.AnnAssign) -> ast.AST | None:
            """値の無い型の注釈（x: int）は消し、値のある物（x: int = 1）は代入（x = 1）にする"""
            if n.value is None:
                return None
            return ast.Assign(targets=[n.target], value=n.value)

        def visit_If(self, n: ast.If) -> ast.AST | None:
            """if TYPE_CHECKING: の塊を消す（型の注釈のためだけの import）"""
            self.generic_visit(n)
            if isinstance(n.test, ast.Name) and n.test.id == 'TYPE_CHECKING':
                return None
            return n

        def visit_ImportFrom(self, n: ast.ImportFrom) -> ast.AST | None:
            """from typing import の TYPE_CHECKING・Any を外す（全部外れたら import ごと消す）"""
            if n.module == 'typing':
                n.names = [a for a in n.names if a.name not in ('TYPE_CHECKING', 'Any')]
                if not n.names:
                    return None
            return n

    t = T().visit(t)
    for n in ast.walk(t):
        for fld in ('body', 'orelse', 'finalbody'):
            b = getattr(n, fld, None)
            if isinstance(b, list):
                setattr(n, fld, [x for x in b if x is not None] or ([ast.Pass()] if fld == 'body' else []))
    return ast.dump(t, include_attributes=False)


rev = sys.argv[1]
files = sys.argv[2:] or sorted(set(subprocess.run(['git', 'ls-files', 'karimen/*.py', 'karimen/**/*.py'], capture_output=True, text=True, cwd=ROOT).stdout.split()))
bad = 0
for f in files:
    old = subprocess.run(['git', 'show', f'{rev}:{f}'], capture_output=True, cwd=ROOT).stdout.decode('utf-8')
    new = open(os.path.join(ROOT, f), encoding='utf-8').read()
    if strip(old) != strip(new):
        bad += 1
        logger.warning(f'違う: {f}')
logger.info(f'説明と型を外して同じ {len(files) - bad} 本・違う {bad} 本')
sys.exit(1 if bad else 0)
