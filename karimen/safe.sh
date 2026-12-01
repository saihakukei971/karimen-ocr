#!/bin/bash
# OCRをメモリ上限つきで動かす（超えたらOCRだけが止まり、WSL本体は落ちない）。使い方: safe.sh 上限(例 4G) コマンド...
LIM=$1; shift
exec systemd-run --user --scope --quiet -p MemoryMax=$LIM -p MemorySwapMax=0 choom -n 1000 -- "$@"
