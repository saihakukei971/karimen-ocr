"""OpenVINO の利用状況の送信を止める（読み取り部品より先に import すること）。
送信機能は Linux では子プロセスを作り、Python 3.14 ではその子プロセスが本体を頭からもう1回動かす
→ メモリが2倍になり WSL が落ちた（2026-10-02）。同意ファイルに 0 を書くと送信しない（opt_in_out --opt_out と同じ）。
環境変数 OPENVINO_TELEMETRY=0 は効かない（部品のソースで確認）"""

import os
import sys
import traceback
from common.catch import catch

PROBLEM = ''
TRACE = ''  # 止められなかったときの道筋（起動の記録の詳しい方に出す。2026-10-19）
if sys.platform != 'win32':
    _f = os.path.join(os.path.expanduser('~'), 'intel', 'openvino_telemetry')
    _caught: list[BaseException] = []
    with catch(OSError, _caught.append):  # 2026-10-19 try/except をなくす（精髄 04 I15）
        if not os.path.exists(_f) or open(_f).read().strip() != '0':
            os.makedirs(os.path.dirname(_f), exist_ok=True)
            with open(_f, 'w') as fw:
                fw.write('0')
    if _caught:
        PROBLEM = f'{type(_caught[0]).__name__}: {_caught[0]}'
        TRACE = ''.join(traceback.format_exception(_caught[0]))[-2000:]
