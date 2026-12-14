#!/usr/bin/env python3
"""Standalone lotuskit websocket client: python lkcli.py "<script as>".
Requires the websocket server active in-game (L+R+ZL+ZR+plus+minus combo)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import lotuskit

def main():
    script = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else sys.stdin.read()
    if not script.strip():
        print("usage: lkcli.py <script>")
        return 1
    lk = lotuskit.LotuskitClient(timeout=5.0)
    if not lk.connect():
        print("NO CONNECT")
        return 2
    res = lk.exec(script, wait_s=4.0)
    print(f"sent={res['sent']} msgs={res['msgs'][:6]} errs={res['errs'][:6]}")
    lk.close()
    return 0

if __name__ == "__main__":
    sys.exit(main())
