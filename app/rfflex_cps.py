#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André (RF-FLEX)
"""RF-FLEX CPS: the RadioFoundry installer and codeplug editor with RF-FLEX firmware, on this computer.

    python3 rfflex_cps.py                 start the app (a local server and a browser window)
    python3 rfflex_cps.py --no-browser    start only the server (http://127.0.0.1:8417/)
    python3 rfflex_cps.py --update        get the newest RF-FLEX release and stop

The pages need Chrome, Chromium or Edge (WebUSB and Web Serial). The app opens one of them in its own window with its
own profile, so the radio permissions and the saved codec copy stay between starts. The app stops when that window
closes. Only the Python standard library is used.
"""
import argparse
import datetime
import hashlib
import http.server
import io
import json
import mimetypes
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

VERSION = "1.0.0"
REPO = "mattencode/rf-flex"
HOST, PORT = "127.0.0.1", 8417		# fixed: the browser keeps permissions and the codec copy per address
API_LATEST = "https://api.github.com/repos/%s/releases/latest" % REPO
SITE_ASSET = "rf-flex-cps-site-"		# the release asset: rf-flex-cps-site-<tag>.zip
KEEP_SITES = 3
CHECK_EVERY_S = 6 * 3600		# the automatic check at start; the start page's button always checks
IDLE_STOP_S = 45			# our browser closed and no page pinged for this long: stop

APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)

MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
	".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
	".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".woff2": "font/woff2", ".woff": "font/woff",
	".ttf": "font/ttf", ".bin": "application/octet-stream", ".zip": "application/zip", ".txt": "text/plain; charset=utf-8",
	".md": "text/plain; charset=utf-8", ".ico": "image/x-icon", ".wasm": "application/wasm", ".pdf": "application/pdf"}

# every page pings the app, so the app knows when the last window closed
PING = b'<script>setInterval(()=>fetch("/api/cps/ping",{cache:"no-store"}).catch(()=>{}),20000);fetch("/api/cps/ping").catch(()=>{});</script>'


def data_dir():
	if os.name == "nt":
		base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
		return os.path.join(base, "RF-FLEX-CPS")
	base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
	return os.path.join(base, "rf-flex-cps")


DATA = data_dir()
SITES = os.path.join(DATA, "sites")


def log(*a):
	line = " ".join(str(x) for x in a)
	try:
		print(line, flush=True)
	except Exception:
		pass
	try:
		os.makedirs(DATA, exist_ok=True)
		with open(os.path.join(DATA, "rf-flex-cps.log"), "a", encoding="utf-8") as f:
			f.write("%s %s\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), line))
	except Exception:
		pass


def message(text):
	"""Tell the user something when there is no window to say it in"""
	log(text)
	if os.name == "nt":
		try:
			import ctypes
			ctypes.windll.user32.MessageBoxW(None, text, "RF-FLEX CPS", 0x40)
			return
		except Exception:
			pass
	for cmd in (["zenity", "--info", "--title=RF-FLEX CPS", "--no-wrap", "--text=" + text], ["notify-send", "RF-FLEX CPS", text]):
		if shutil.which(cmd[0]):
			try:
				subprocess.Popen(cmd)
				return
			except Exception:
				pass


# ---------------------------------------------------------------------------------------------------------------------
# the site versions: data/sites/<tag>/ (rfflex-site.json in each)

def site_info(d):
	try:
		with open(os.path.join(d, "rfflex-site.json"), encoding="utf-8") as f:
			return json.load(f)
	except Exception:
		return None


_SITES_CACHE = [None, []]


def sites():
	"""The site versions on this computer, newest first (read again only when data/sites/ changes)"""
	try:
		key = os.stat(SITES).st_mtime_ns
	except OSError:
		key = None
	if key is not None and _SITES_CACHE[0] == key:
		return _SITES_CACHE[1]
	out = []
	if os.path.isdir(SITES):
		for name in os.listdir(SITES):
			d = os.path.join(SITES, name)
			info = site_info(d)
			if info and os.path.isfile(os.path.join(d, "index.html")):
				out.append((info.get("published") or "", name, d, info))
	out.sort(reverse=True)
	_SITES_CACHE[:] = [key, [(d, info) for _, _, d, info in out]]
	return _SITES_CACHE[1]


def unpack(zbytes, expect_tag=None):
	"""Unpack a site zip into data/sites/<tag>/ (a new directory, then renamed: never half written)"""
	z = zipfile.ZipFile(io.BytesIO(zbytes))
	for n in z.namelist():
		if n.startswith("/") or ".." in n.split("/") or ":" in n:
			raise ValueError("unsafe path in the zip: %s" % n)
	info = json.loads(z.read("rfflex-site.json"))
	tag = info["tag"]
	if expect_tag and tag != expect_tag:
		raise ValueError("the zip is for %s, not for %s" % (tag, expect_tag))
	final = os.path.join(SITES, tag)
	if os.path.isdir(final) and site_info(final):
		return final
	tmp = final + ".nieuw"
	shutil.rmtree(tmp, ignore_errors=True)
	os.makedirs(tmp)
	z.extractall(tmp)
	shutil.rmtree(final, ignore_errors=True)
	os.replace(tmp, final)
	return final


def bundled():
	"""The site the app came with, unpacked on its first start"""
	for d in sorted({APP_DIR, BUNDLE_DIR}):
		for name in sorted(os.listdir(d)):
			if not (name.startswith(SITE_ASSET) and name.endswith(".zip")):
				continue
			try:
				tag = name[len(SITE_ASSET):-4]
				if not os.path.isdir(os.path.join(SITES, tag)):
					with open(os.path.join(d, name), "rb") as f:
						unpack(f.read())
					log("unpacked the bundled site:", tag)
			except Exception as e:
				log("could not unpack the bundled site:", e)


def prune():
	for d, _ in sites()[KEEP_SITES:]:
		shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------------------------------------------------
# GitHub releases

def http_get(url, accept=None, timeout=60):
	req = urllib.request.Request(url, headers={"User-Agent": "rf-flex-cps/" + VERSION,
		**({"Accept": accept} if accept else {})})
	with urllib.request.urlopen(req, timeout=timeout) as r:
		return r.read()


STATE = {"busy": False, "error": None, "latest": None, "checked": 0.0}
LOCK = threading.Lock()


def latest_release():
	j = json.loads(http_get(API_LATEST, "application/vnd.github+json", 30))
	assets = {a["name"]: a["browser_download_url"] for a in j.get("assets", [])}
	tag = j["tag_name"]
	return {"tag": tag, "title": j.get("name") or tag, "published": j.get("published_at") or "",
		"url": j.get("html_url"), "site": assets.get("%s%s.zip" % (SITE_ASSET, tag)), "sums": assets.get("SHA256SUMS")}


def checked_recently():
	"""True when the last check is less than CHECK_EVERY_S old: its answer is then the newest release"""
	p = os.path.join(DATA, "last-check.json")
	try:
		if time.time() - os.path.getmtime(p) < CHECK_EVERY_S:
			with open(p, encoding="utf-8") as f:
				STATE["latest"] = json.load(f)
			return True
	except (OSError, ValueError):
		pass
	return False


def update():
	"""Get the newest release's site (with its firmware) when this computer doesn't have it yet"""
	with LOCK:
		if STATE["busy"]:
			return
		STATE["busy"], STATE["error"] = True, None
	try:
		rel = latest_release()
		STATE["latest"], STATE["checked"] = rel, time.time()
		with open(os.path.join(DATA, "last-check.json"), "w", encoding="utf-8") as f:
			json.dump(rel, f)
		if os.path.isdir(os.path.join(SITES, rel["tag"])) and site_info(os.path.join(SITES, rel["tag"])):
			log("the newest release is already on this computer:", rel["tag"])
			return
		if not rel["site"] or not rel["sums"]:
			raise ValueError("release %s has no site file" % rel["tag"])
		sums = {}
		for line in http_get(rel["sums"]).decode().splitlines():
			p = line.split()
			if len(p) == 2:
				sums[p[1].lstrip("*")] = p[0].lower()
		name = "%s%s.zip" % (SITE_ASSET, rel["tag"])
		data = http_get(rel["site"], timeout=300)
		got = hashlib.sha256(data).hexdigest()
		if sums.get(name) != got:
			raise ValueError("the checksum of %s does not match" % name)
		unpack(data, rel["tag"])
		prune()
		log("downloaded the new release:", rel["tag"])
	except urllib.error.HTTPError as e:
		STATE["error"] = ("GitHub returned error %d. Is the repository %s public?" % (e.code, REPO)) if e.code in (403, 404) else \
			"GitHub returned error %d." % e.code
		log("update failed:", e)
	except (urllib.error.URLError, socket.timeout, TimeoutError) as e:
		STATE["error"] = "No connection to GitHub. The firmware on this computer stays in use."
		log("update failed:", e)
	except Exception as e:
		STATE["error"] = "Download failed: %s" % e
		log("update failed:", repr(e))
	finally:
		STATE["busy"] = False


def status():
	cur = sites()
	local = None
	if cur:
		info = cur[0][1]
		local = {k: info.get(k) for k in ("tag", "date", "upstream", "upstream_date", "flash_percent", "ram_percent", "published")}
		local["upstream_short"] = (info.get("upstream") or "")[:8]
	return {"app": VERSION, "local": local, "latest": STATE["latest"], "busy": STATE["busy"], "error": STATE["error"]}


# ---------------------------------------------------------------------------------------------------------------------
# the server

LAST_PING = [time.time()]


# The installer asks a build service for every image (POST builds, then GET builds/<id>, its manifest and its image).
# RF-FLEX CPS has no build service: it answers from the release images in the site, for a selection that is exactly
# the features of one of them.
SAFE = set("abcdefghijklmnopqrstuvwxyz0123456789_-")


def release_images(board):
	"""The release images of one radio in the current site: [(manifest, manifest path, image path)]"""
	cur = sites()
	if not cur or not board or not set(board) <= SAFE:
		return []
	d = os.path.join(cur[0][0], "firmware", board)
	out = []
	if os.path.isdir(d):
		for name in sorted(os.listdir(d)):
			if not name.endswith(".json"):
				continue
			try:
				with open(os.path.join(d, name), encoding="utf-8") as f:
					m = json.load(f)
				img = os.path.join(d, os.path.basename(m["image"]["file"]))
			except (OSError, ValueError, KeyError, TypeError):
				continue
			if m.get("board") == board and os.path.isfile(img):
				out.append((m, os.path.join(d, name), img))
	return out


def build_id(m):
	return hashlib.sha256(("%s:%s" % (m.get("board"), m.get("version"))).encode()).hexdigest()[:16]


def build_answer(bid):
	return {"id": bid, "status": "done", "manifest": "builds/%s/manifest.json" % bid, "image": "builds/%s/image.bin" % bid}


def find_build(bid):
	cur = sites()
	if not cur:
		return None
	firmware = os.path.join(cur[0][0], "firmware")
	for board in (os.listdir(firmware) if os.path.isdir(firmware) else []):
		for m, mpath, ipath in release_images(board):
			if build_id(m) == bid:
				return m, mpath, ipath
	return None


def request_build(body):
	"""(HTTP status, answer) for POST builds"""
	board = body.get("board") if isinstance(body.get("board"), str) else ""
	want = set(body.get("features") or [])
	images = release_images(board)
	if not images:
		return 404, {"detail": "RF-FLEX CPS has no firmware for this radio. It installs RF-FLEX on the Baofeng DM-1701 only."}
	if body.get("options"):
		return 400, {"detail": "This radio has no build options in RF-FLEX CPS."}
	ref = body.get("ref")
	for m, _, _ in sorted(images, key=lambda x: (x[0].get("version") != ref, -(x[0].get("git_time") or 0))):
		if set(filter(None, str(m.get("features", "")).split(","))) == want:
			return 200, build_answer(build_id(m))
	return 400, {"detail": "RF-FLEX CPS has no build service. It installs only the build “%s”, with English as the "
		"start language." % (images[-1][0].get("variant") or "full").capitalize()}


class Handler(http.server.BaseHTTPRequestHandler):
	server_version = "rf-flex-cps"
	protocol_version = "HTTP/1.1"

	def log_message(self, fmt, *a):
		pass

	def send(self, code, body, ctype="application/json; charset=utf-8", extra=None, cache="no-store"):
		self.send_response(code)
		self.send_header("Content-Type", ctype)
		self.send_header("Content-Length", str(len(body)))
		self.send_header("Cache-Control", cache)
		for k, v in (extra or {}).items():
			self.send_header(k, v)
		self.end_headers()
		if self.command != "HEAD":
			self.wfile.write(body)

	def json(self, code, obj):
		self.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

	def do_HEAD(self):
		self.do_GET()

	def do_GET(self):
		path = urllib.parse.urlparse(self.path).path
		if path == "/api/cps/ping":
			LAST_PING[0] = time.time()
			return self.json(200, {"ok": True})
		if path == "/api/cps/status":
			LAST_PING[0] = time.time()
			return self.json(200, status())
		if path.startswith("/api/rf/builds/"):
			return self.build_files(path[len("/api/rf/builds/"):])
		if path.startswith("/api/"):
			return self.json(404, {"detail": "Not available in RF-FLEX CPS."})
		cur = sites()
		if not cur:
			return self.send(503, "<!doctype html><meta charset=utf-8><title>RF-FLEX CPS</title><p>There is no site yet. "
				"Start the app with an internet connection.</p>".encode(), "text/html; charset=utf-8")
		root = cur[0][0]
		rel = urllib.parse.unquote(path).lstrip("/")
		if rel == "":
			return self.send(302, b"", "text/plain", {"Location": "/index.html"})
		full = os.path.realpath(os.path.join(root, rel))
		if not (full == os.path.realpath(root) or full.startswith(os.path.realpath(root) + os.sep)):
			return self.send(403, b"")
		if os.path.isdir(full):
			if not path.endswith("/"):
				return self.send(301, b"", "text/plain", {"Location": path + "/"})
			full = os.path.join(full, "index.html")
		if not os.path.isfile(full):
			return self.send(404, b"<!doctype html><meta charset=utf-8><p>Not found.</p>", "text/html; charset=utf-8")
		ext = os.path.splitext(full)[1].lower()
		st = os.stat(full)
		etag = '"%s-%x-%x"' % (os.path.basename(root), st.st_mtime_ns, st.st_size)
		if self.headers.get("If-None-Match") == etag:
			return self.send(304, b"", MIME.get(ext) or "application/octet-stream", {"ETag": etag}, cache="no-cache")
		with open(full, "rb") as f:
			body = f.read()
		if ext == ".html":
			body = body.replace(b"</body>", PING + b"\n</body>", 1)
		self.send(200, body, MIME.get(ext) or mimetypes.guess_type(full)[0] or "application/octet-stream", {"ETag": etag},
			cache="no-cache")

	def do_POST(self):
		path = urllib.parse.urlparse(self.path).path
		n = int(self.headers.get("Content-Length") or 0)
		raw = self.rfile.read(n) if n else b""
		if path == "/api/rf/builds" and self.command == "POST":
			try:
				body = json.loads(raw or b"{}")
			except ValueError:
				body = None
			if not isinstance(body, dict):
				return self.json(400, {"detail": "The request is not valid."})
			return self.json(*request_build(body))
		if path == "/api/cps/update":
			threading.Thread(target=update, daemon=True).start()
			time.sleep(0.2)
			return self.json(202, status())
		return self.json(404, {"detail": "Not available in RF-FLEX CPS."})

	do_PATCH = do_POST

	def build_files(self, rest):
		"""GET builds/<id>, builds/<id>/manifest.json, builds/<id>/image.bin"""
		bid, _, what = rest.partition("/")
		found = find_build(bid)
		if not found:
			return self.json(404, {"detail": "There is no such build."})
		if what == "":
			return self.json(200, build_answer(bid))
		if what not in ("manifest.json", "image.bin"):
			return self.json(404, {"detail": "Not available in RF-FLEX CPS."})
		with open(found[1] if what == "manifest.json" else found[2], "rb") as f:
			body = f.read()
		self.send(200, body, "application/json; charset=utf-8" if what == "manifest.json" else "application/octet-stream")


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
	daemon_threads = True
	allow_reuse_address = False


def ours_running():
	try:
		with urllib.request.urlopen("http://%s:%d/api/cps/status" % (HOST, PORT), timeout=2) as r:
			return "app" in json.loads(r.read())
	except Exception:
		return False


# ---------------------------------------------------------------------------------------------------------------------
# the browser

def find_browser():
	"""Chrome, Chromium or Edge (WebUSB and Web Serial): (path, kind)"""
	if os.name == "nt":
		pf = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
		for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe",
			    r"Chromium\Application\chrome.exe"):
			for base in pf:
				if base and os.path.isfile(os.path.join(base, rel)):
					return os.path.join(base, rel), "win"
		return None, None
	if sys.platform == "darwin":
		for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
			  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
			  "/Applications/Chromium.app/Contents/MacOS/Chromium"):
			if os.path.isfile(p):
				return p, "mac"
		return None, None
	for name in ("google-chrome", "google-chrome-stable", "microsoft-edge", "microsoft-edge-stable", "chromium",
		     "chromium-browser"):
		p = shutil.which(name)
		if p:
			snap = os.path.realpath(p).startswith("/snap/") or os.path.realpath(p) == "/usr/bin/snap"
			return p, "snap" if snap or p.startswith("/snap/") else "linux"
	return None, None


def open_window(url):
	exe, kind = find_browser()
	if not exe:
		import webbrowser
		webbrowser.open(url)
		message("No Chrome, Chromium or Edge found. The page opened in your default browser. "
			"Installing and programming work only in Chrome, Chromium or Edge.")
		return None
	if kind == "snap":	# a snap can only write in its own directory
		profile = os.path.expanduser("~/snap/chromium/common/rf-flex-cps")
	else:
		profile = os.path.join(DATA, "browser")
	os.makedirs(profile, exist_ok=True)
	args = [exe, "--app=" + url, "--user-data-dir=" + profile, "--no-first-run", "--no-default-browser-check",
		"--window-size=1280,900", "--lang=en-US"]
	log("browser:", exe)
	proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
	if kind == "win" and getattr(sys, "frozen", False):
		threading.Thread(target=taskbar_identity, args=(proc,), daemon=True).start()
	return proc


# Windows: the browser window gets the app's taskbar identity (the ID of the Start menu shortcut, the app's icon file,
# and the app as the program a pinned button starts). Without it the taskbar shows the page's 16-pixel icon, enlarged.
APP_ID = "RFFLEX.CPS"


def taskbar_identity(proc):
	try:
		import ctypes
		from ctypes import wintypes
		ole32, shell32, user32 = ctypes.windll.ole32, ctypes.windll.shell32, ctypes.windll.user32

		class GUID(ctypes.Structure):
			_fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

		class PROPERTYKEY(ctypes.Structure):
			_fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

		class PROPVARIANT(ctypes.Structure):	# only the string form (VT_LPWSTR)
			_fields_ = [("vt", wintypes.WORD), ("r1", wintypes.WORD), ("r2", wintypes.WORD), ("r3", wintypes.WORD),
				("pwsz", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]

		def guid(s):
			g = GUID()
			ole32.CLSIDFromString(ctypes.c_wchar_p("{%s}" % s), ctypes.byref(g))
			return g

		iid = guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")	# IPropertyStore
		fmt = guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")	# System.AppUserModel.*
		exe = sys.executable
		ico = os.path.join(APP_DIR, "rf-flex.ico")
		values = [(2, '"%s"' % exe),				# RelaunchCommand
			(4, "RF-FLEX CPS"),				# RelaunchDisplayNameResource
			(3, (ico if os.path.isfile(ico) else exe) + ",0"),	# RelaunchIconResource
			(5, APP_ID)]					# ID: last, as it regroups the button
		SetValue = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))
		Commit = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p)
		Release = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)
		shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
		user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
		user32.IsWindowVisible.argtypes = [wintypes.HWND]
		user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
		user32.GetWindow.restype = wintypes.HWND
		EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
		ole32.CoInitialize(None)

		def tag(hwnd):
			store = ctypes.c_void_p()
			if shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(iid), ctypes.byref(store)) != 0 or not store:
				return False
			vtbl = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
			ok = True
			for pid, text in values:
				pv = PROPVARIANT(vt=31, pwsz=text)
				ok = SetValue(vtbl[6])(store, ctypes.byref(PROPERTYKEY(fmt, pid)), ctypes.byref(pv)) == 0 and ok
			Commit(vtbl[7])(store)
			Release(vtbl[2])(store)
			return ok

		done = set()
		# the browser makes its window after a moment, and maybe more later (a second window): look for a while
		i = 0
		while True:
			i += 1
			if proc.poll() is not None:
				return
			found = []

			def each(hwnd, _):
				pid = wintypes.DWORD()
				user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
				if pid.value == proc.pid and user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):	# GW_OWNER
					found.append(hwnd)
				return True
			user32.EnumWindows(EnumProc(each), 0)
			for hwnd in found:
				if hwnd not in done and tag(hwnd):
					done.add(hwnd)
					log("taskbar identity set")
			time.sleep(0.5 if i < 60 else 5)
	except Exception as e:
		log("could not set the taskbar identity:", e)


# ---------------------------------------------------------------------------------------------------------------------

def main():
	ap = argparse.ArgumentParser(description="RF-FLEX CPS")
	ap.add_argument("--no-browser", action="store_true", help="start only the server")
	ap.add_argument("--update", action="store_true", help="get the newest release and stop")
	ap.add_argument("--version", action="version", version="RF-FLEX CPS " + VERSION)
	a = ap.parse_args()
	os.makedirs(SITES, exist_ok=True)
	bundled()
	if a.update:
		update()
		print(json.dumps(status(), indent=1, ensure_ascii=False))
		return 1 if STATE["error"] else 0
	url = "http://%s:%d/index.html" % (HOST, PORT)
	if ours_running():	# a second start: one more window on the running app
		open_window(url)
		return 0
	try:
		srv = Server((HOST, PORT), Handler)
	except OSError:
		message("Port %d is in use by another program. Close that program and start RF-FLEX CPS again." % PORT)
		return 1
	threading.Thread(target=srv.serve_forever, daemon=True).start()
	log("RF-FLEX CPS %s at %s" % (VERSION, url))
	if not checked_recently():	# the newest firmware, in the background
		threading.Thread(target=update, daemon=True).start()
	if a.no_browser:
		print("Open %s in Chrome, Chromium or Edge. Stop with Ctrl+C." % url)
		try:
			while True:
				time.sleep(3600)
		except KeyboardInterrupt:
			return 0
	proc = open_window(url)
	LAST_PING[0] = time.time() + 30	# time for the window to open
	try:
		while True:
			time.sleep(2)
			alive = proc is not None and proc.poll() is None
			# our browser window is closed (or it handed over to a running one): stop once no page pings
			if not alive and time.time() - LAST_PING[0] > IDLE_STOP_S:
				break
	except KeyboardInterrupt:
		pass
	srv.shutdown()
	log("stopped")
	return 0


if __name__ == "__main__":
	sys.exit(main())
