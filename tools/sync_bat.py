"""Copy the phone bat page out of server.py into the Android app's assets, so the app always matches the server."""
import os
import re
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(root, "server.py"), encoding="utf-8").read()
m = re.search(r'BAT_HTML = r"""(.*?)"""', src, re.S)
if not m:
    sys.exit("BAT_HTML not found in server.py")
out = os.path.join(root, "android", "app", "src", "main", "assets", "bat.html")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w", encoding="utf-8", newline="\n").write(m.group(1))
print("wrote", out, len(m.group(1)), "bytes")
