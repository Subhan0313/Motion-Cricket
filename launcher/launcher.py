"""Motion Cricket for Windows: one window with Start, a QR code for the phone, an optional online tunnel, and the TV screen.

Run it with  python launcher/launcher.py  or build MotionCricket.exe with build_windows.bat.
The game server (server.py) runs inside this program, so nothing else needs to be installed on the PC.
"""
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.dirname(HERE), HERE):          # find server.py when run from source
    if p not in sys.path:
        sys.path.insert(0, p)

PORT = 8000
CLOUDFLARED_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
TUNNEL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def data_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "MotionCricket")
    os.makedirs(d, exist_ok=True)
    return d


def qr_matrix(text):
    import qrcode
    q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(text)
    q.make(fit=True)
    return q.get_matrix()


class Core:
    """Everything except the window, so it can be tested without a screen."""

    def __init__(self, port=PORT):
        self.port = port
        self.srv = None
        self.thread = None
        self.error = ""
        self.tunnel_proc = None
        self.tunnel_url = ""
        self.tunnel_msg = ""

    # ---- game server -------------------------------------------------
    def running(self):
        return self.thread is not None and self.thread.is_alive() and self.srv is not None and self.srv.started

    def start(self):
        if self.thread is not None and self.thread.is_alive():
            return True
        import uvicorn
        import server
        self.error = ""
        server.CONFIG["port"] = self.port
        server.CONFIG["scheme"] = "http"
        server.hub.peers = {"tv": None, "phone": None}
        server.start_discovery(self.port)
        cfg = uvicorn.Config(server.app, host="0.0.0.0", port=self.port, log_config=None, ws_max_size=65536)
        self.srv = uvicorn.Server(cfg)
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        for _ in range(80):
            if self.srv.started:
                return True
            if not self.thread.is_alive():
                break
            time.sleep(0.1)
        if not self.error:
            self.error = "Port %d is already in use. Close the other copy of the game and try again." % self.port
        return False

    def _serve(self):
        try:
            self.srv.run()
        except SystemExit:                   # uvicorn exits like this when the port is taken
            pass
        except Exception as e:
            self.error = "Could not start: %s" % e

    def stop(self):
        self.stop_tunnel()
        if self.srv is not None:
            self.srv.should_exit = True
        if self.thread is not None:
            self.thread.join(timeout=5)
        self.thread = None

    def peers(self):
        try:
            import server
            return server.hub.peers["tv"] is not None, server.hub.peers["phone"] is not None
        except Exception:
            return False, False

    def lan_address(self):
        try:
            import server
            return "%s:%d" % (server.lan_ip(), self.port)
        except Exception:
            return "127.0.0.1:%d" % self.port

    def phone_address(self):
        """What the phone app needs: the tunnel address if one is up, else the Wi-Fi address."""
        return self.tunnel_url or self.lan_address()

    # ---- tunnel ------------------------------------------------------
    def find_cloudflared(self):
        names = ["cloudflared.exe", "cloudflared"]
        dirs = [os.path.dirname(sys.executable if getattr(sys, "frozen", False) else HERE), HERE, data_dir()]
        for d in dirs:
            for n in names:
                f = os.path.join(d, n)
                if os.path.isfile(f):
                    return f
        for d in os.environ.get("PATH", "").split(os.pathsep):
            for n in names:
                f = os.path.join(d, n)
                if d and os.path.isfile(f):
                    return f
        return None

    def download_cloudflared(self, progress=None):
        dest = os.path.join(data_dir(), "cloudflared.exe")
        tmp = dest + ".part"
        req = urllib.request.Request(CLOUDFLARED_URL, headers={"User-Agent": "MotionCricket"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if progress and total:
                    progress(got * 100 // total)
        os.replace(tmp, dest)
        return dest

    def start_tunnel(self, progress=None):
        """Blocking: returns the https address, or "" (see tunnel_msg). Call from a worker thread."""
        if self.tunnel_proc is not None and self.tunnel_proc.poll() is None:
            return self.tunnel_url
        exe = self.find_cloudflared()
        if exe is None:
            self.tunnel_msg = "Downloading the tunnel tool (cloudflared)..."
            try:
                exe = self.download_cloudflared(progress)
            except Exception as e:
                self.tunnel_msg = "Could not download cloudflared: %s" % e
                return ""
        self.tunnel_msg = "Opening the tunnel..."
        self.tunnel_url = ""
        try:
            self.tunnel_proc = subprocess.Popen(
                [exe, "tunnel", "--no-autoupdate", "--url", "http://localhost:%d" % self.port],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, creationflags=NO_WINDOW)
        except OSError as e:
            self.tunnel_msg = "Could not run cloudflared: %s" % e
            return ""
        found = threading.Event()

        def reader():
            for line in self.tunnel_proc.stdout:
                m = TUNNEL_RE.search(line)
                if m and not self.tunnel_url:
                    self.tunnel_url = m.group(0)
                    found.set()
        threading.Thread(target=reader, daemon=True).start()
        if not found.wait(40):
            self.stop_tunnel()
            self.tunnel_msg = "The tunnel did not start (no internet?)."
            return ""
        self.tunnel_msg = "Tunnel is on. Anyone with this address can join, so stop it when you are done."
        return self.tunnel_url

    def stop_tunnel(self):
        p, self.tunnel_proc = self.tunnel_proc, None
        self.tunnel_url = ""
        if p is not None and p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        self.tunnel_msg = ""

    def open_tv(self):
        webbrowser.open("http://localhost:%d/" % self.port)


class App:
    BG, FG, GOLD, MUTED, OK, BAD = "#0b1a2b", "#e8f1ff", "#e9c46a", "#9db4d3", "#4cd964", "#ff6b6b"

    def __init__(self, core):
        import tkinter as tk
        self.tk = tk
        self.core = core
        self.root = tk.Tk()
        r = self.root
        r.title("Motion Cricket")
        r.configure(bg=self.BG)
        r.geometry("440x640")
        r.resizable(False, False)
        r.protocol("WM_DELETE_WINDOW", self.close)

        tk.Label(r, text="MOTION CRICKET", font=("Segoe UI", 20, "bold"), fg=self.GOLD, bg=self.BG).pack(pady=(14, 0))
        self.status = tk.Label(r, text="Server is off", font=("Segoe UI", 11), fg=self.MUTED, bg=self.BG)
        self.status.pack(pady=(2, 8))

        self.btn_start = self.button("START GAME SERVER", self.on_start, big=True)
        self.btn_tv = self.button("Open TV screen", self.core.open_tv)
        self.btn_tv.config(state="disabled")

        tk.Label(r, text="Phone address (Wi-Fi)", font=("Segoe UI", 9), fg=self.MUTED, bg=self.BG).pack(pady=(10, 0))
        self.addr = tk.Label(r, text="-", font=("Consolas", 16, "bold"), fg=self.FG, bg=self.BG)
        self.addr.pack()
        self.qr = tk.Canvas(r, width=190, height=190, bg="white", highlightthickness=0)
        self.qr.pack(pady=8)
        self.hint = tk.Label(r, text="In the phone app: Find my PC, or Scan QR.", font=("Segoe UI", 9),
                             fg=self.MUTED, bg=self.BG, wraplength=400)
        self.hint.pack()

        self.btn_tunnel = self.button("Start online tunnel (play away from home Wi-Fi)", self.on_tunnel)
        self.btn_tunnel.config(state="disabled")
        self.tmsg = tk.Label(r, text="", font=("Segoe UI", 9), fg=self.MUTED, bg=self.BG, wraplength=400)
        self.tmsg.pack()
        self.peers = tk.Label(r, text="", font=("Segoe UI", 11, "bold"), fg=self.FG, bg=self.BG)
        self.peers.pack(pady=(10, 0))
        tk.Label(r, text="If Windows asks about the firewall, press Allow (private networks).",
                 font=("Segoe UI", 8), fg=self.MUTED, bg=self.BG, wraplength=400).pack(side="bottom", pady=8)
        self.shown_qr = None
        self.busy = False
        self.tick()

    def button(self, text, cmd, big=False):
        b = self.tk.Button(self.root, text=text, command=cmd, bg="#e9c46a" if big else "#2c4a70",
                           fg="#222" if big else "white", relief="flat", bd=0, cursor="hand2",
                           font=("Segoe UI", 13 if big else 10, "bold"), padx=14, pady=10 if big else 7,
                           activebackground="#f4d98a" if big else "#3d6494")
        b.pack(fill="x", padx=28, pady=4)
        return b

    def draw_qr(self, text):
        if text == self.shown_qr:
            return
        self.shown_qr = text
        self.qr.delete("all")
        if not text:
            return
        try:
            m = qr_matrix(text)
        except Exception:
            return
        n = len(m)
        cell = max(1, 190 // n)
        off = (190 - cell * n) // 2
        for y, row in enumerate(m):
            for x, v in enumerate(row):
                if v:
                    self.qr.create_rectangle(off + x * cell, off + y * cell, off + (x + 1) * cell,
                                             off + (y + 1) * cell, fill="black", width=0)

    def on_start(self):
        if self.core.running():
            self.core.stop()
            self.shown_qr = None
        elif not self.busy:
            self.busy = True
            self.btn_start.config(state="disabled", text="Starting...")

            def work():
                self.core.start()
                self.busy = False
            threading.Thread(target=work, daemon=True).start()

    def on_tunnel(self):
        if self.busy:
            return
        if self.core.tunnel_proc is not None:
            self.core.stop_tunnel()
            return
        self.busy = True
        self.btn_tunnel.config(state="disabled", text="Starting tunnel...")

        def work():
            self.core.start_tunnel()
            self.busy = False
        threading.Thread(target=work, daemon=True).start()

    def tick(self):
        c = self.core
        up = c.running()
        self.btn_start.config(state="normal" if not self.busy else "disabled",
                              text=("STOP SERVER" if up else "START GAME SERVER") if not self.busy or up else "Starting...")
        self.btn_tv.config(state="normal" if up else "disabled")
        self.btn_tunnel.config(state="normal" if up and not self.busy else "disabled",
                               text="Stop online tunnel" if c.tunnel_proc is not None
                               else "Start online tunnel (play away from home Wi-Fi)")
        if up:
            self.status.config(text="Server is running", fg=self.OK)
            addr = c.phone_address()
            self.addr.config(text=addr)
            self.draw_qr(addr)
        else:
            self.status.config(text=c.error or "Server is off", fg=self.BAD if c.error else self.MUTED)
            self.addr.config(text="-")
            self.draw_qr("")
        self.tmsg.config(text=c.tunnel_msg)
        tv, ph = c.peers() if up else (False, False)
        self.peers.config(text=("TV screen: %s     Phone: %s" % ("connected" if tv else "waiting",
                                                              "connected" if ph else "waiting")) if up else "")
        self.root.after(500, self.tick)

    def close(self):
        try:
            self.core.stop()
        finally:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    core = Core()
    if "--no-gui" in sys.argv:           # for testing: start the server and wait
        core.start()
        print("running on", core.phone_address())
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            core.stop()
        return
    App(core).run()


if __name__ == "__main__":
    main()
