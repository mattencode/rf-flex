#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 André (RF-FLEX)
"""Make the RF-FLEX CPS site from the RadioFoundry site.

    customize.py before RF_CHECKOUT        before site/build.py: English only, the RF-FLEX texts, no telemetry
    customize.py after OUT_DIR VERSION     after site/build.py: keep the installer and the editor, own header, footer
                                           and start page

The installer and the codeplug editor stay RadioFoundry's code. This script changes only:
- the catalog: English only (the other languages are not built), with the texts in en-overrides.json;
- the flasher's backend: the local app (/api/rf/), the flash log off, problem reports saved as a file only;
- the pages: only the start page, the installer and the editor, with the RF-FLEX header and footer. Links to
  RadioFoundry's other pages (docs, radios, support) go to radiofoundry.org.
"""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RF_SITE = "https://radiofoundry.org/"


def placeholders(s):
	return sorted(re.findall(r"\{(\w+)\}", s))


def before(rf):
	site = os.path.join(rf, "site")
	i18n = os.path.join(site, "i18n")
	langs = os.path.join(i18n, "languages.json")
	with open(langs, encoding="utf-8") as f:
		meta = json.load(f)
	meta["languages"] = [l for l in meta["languages"] if l["code"] == meta.get("default", "en")]
	with open(langs, "w", encoding="utf-8") as f:
		json.dump(meta, f, ensure_ascii=False, indent=1)
	enp = os.path.join(i18n, "en.json")
	with open(enp, encoding="utf-8") as f:
		en = json.load(f)
	with open(os.path.join(HERE, "en-overrides.json"), encoding="utf-8") as f:
		over = json.load(f)
	used = 0
	for k, v in over.items():
		if k.startswith("_"):
			continue
		if k in en and placeholders(v) == placeholders(en[k]):
			en[k] = v
			used += 1
		else:
			print("customize: text %s not used (RadioFoundry changed it)" % k)
	with open(enp, "w", encoding="utf-8") as f:
		json.dump(en, f, ensure_ascii=False, indent=1)
	print("customize: %d RF-FLEX texts" % used)
	# the flasher talks to the local app, never to RadioFoundry's backend, and sends no flash log
	app = os.path.join(site, "static", "js", "flasher", "app.js")
	with open(app, encoding="utf-8") as f:
		s = f.read()
	s = s.replace('const API = "https://api.radiofoundry.org/v1/";', 'const API = new URL("/api/rf/", location.origin).href;')
	s = s.replace('.get("reporting") !== "0";', '.get("reporting") === "1";')
	# a problem report is only saved as a zip file: no Send button
	s, n = re.subn(r', backend: \{ api: API, meta: reportMeta,[^\n]*?\} \}\);', ' });', s)
	if n != 1 or s.count("/api/rf/") != 1 or '.get("reporting") === "1"' not in s:
		sys.exit("customize: flasher/app.js has changed; check the API, FLASH_LOG and initReporting lines")
	with open(app, "w", encoding="utf-8") as f:
		f.write(s)


HEADER = """<header class="site-header">
	<div class="wrap header-row">
		<a class="brand" href="{root}index.html">
			<img src="{root}static/img/rf-flex.svg" alt="" width="28" height="28">
			<span>RF-<b>FLEX</b> CPS</span>
		</a>
		<button class="nav-toggle" aria-expanded="false" aria-controls="site-nav">Menu</button>
		<nav id="site-nav" class="site-nav" aria-label="Main menu">
			<a href="{root}index.html"{cur_start}>Home</a>
			<a href="{root}flash/index.html"{cur_flash}>Radio</a>
			<a href="{root}codeplug/index.html"{cur_codeplug}>Codeplug</a>
		</nav>
		<div class="header-tools">
			<button class="theme-toggle" type="button" aria-label="Light or dark" title="Light or dark">◐</button>
		</div>
	</div>
</header>"""

FOOTER = """<footer class="site-footer">
	<div class="wrap footer-row">
		<p>RF-FLEX CPS {version} · based on RadioFoundry (MIT) · <a href="{root}licenses.html">Licenses</a></p>
	</div>
</footer>"""

ICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#1f6f5c"/>
<path d="M8 22V10h6M8 16h5M18 10v12h6" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
"""

KEEP = {"static", "data", "firmware", "downloads", "flash", "codeplug"}


def page(path, root, which, version, main=None, title=None, script=None):
	with open(path, encoding="utf-8") as f:
		s = f.read()
	cur = {k: (' aria-current="page"' if k == which else "") for k in ("start", "flash", "codeplug")}
	s = re.sub(r'<header class="site-header">.*?</header>', lambda m: HEADER.format(
		root=root, cur_start=cur["start"], cur_flash=cur["flash"], cur_codeplug=cur["codeplug"]), s, count=1, flags=re.S)
	s = re.sub(r'<footer class="site-footer">.*?</footer>', lambda m: FOOTER.format(root=root, version=version), s, count=1, flags=re.S)
	s = re.sub(r"<title>(.*?) · RadioFoundry</title>", r"<title>\1 · RF-FLEX CPS</title>", s, count=1)
	s = re.sub(r'<link rel="(?:icon|apple-touch-icon)"[^>]*>\n?', "", s)
	s = s.replace("</head>", '<link rel="icon" href="%sstatic/img/rf-flex.svg" type="image/svg+xml">\n</head>' % root, 1)
	s = re.sub(r'<meta (?:property="og:|name="twitter:)[^>]*>\n?', "", s)
	# RadioFoundry's pages that the app doesn't have: on radiofoundry.org
	s = re.sub(r'href="(?:\.\./)*((?:docs|radios|features|support|tools|screenshots)/[^"]*)"', lambda m: 'href="%s%s"' % (RF_SITE, m.group(1)), s)
	if main is not None:
		s = re.sub(r'<main id="main">.*?</main>', lambda m: '<main id="main">\n%s\n</main>' % main, s, count=1, flags=re.S)
		# the page's own scripts go
		s = re.sub(r'<script type="module" src="[^"]*static/js/(?!site\.js)[^"]*"></script>\n?', "", s)
		s = re.sub(r'<script id="i18n" type="application/json">.*?</script>\n?', "", s, flags=re.S)
		if script:
			s = s.replace("</body>", '<script type="module" src="%sstatic/js/%s"></script>\n</body>' % (root, script), 1)
		s = s.replace(' aria-current="page"', "") if which is None else s
	if title:
		s = re.sub(r"<title>.*?</title>", "<title>%s · RF-FLEX CPS</title>" % title, s, count=1)
	with open(path, "w", encoding="utf-8") as f:
		f.write(s)


def root_copy(out, name):
	"""A copy of the installer page at the site root, its paths made relative to the root"""
	with open(os.path.join(out, "flash", "index.html"), encoding="utf-8") as f:
		s = f.read()
	s = s.replace('data-root="../"', 'data-root=""').replace('data-home="../"', 'data-home=""')
	s = s.replace('src="../', 'src="').replace('href="../', 'href="')
	with open(os.path.join(out, name), "w", encoding="utf-8") as f:
		f.write(s)
	return os.path.join(out, name)


def after(out, version):
	for name in os.listdir(out):
		if name not in KEEP:
			p = os.path.join(out, name)
			shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
	# images only RadioFoundry's other pages use
	for sub in ("img/screens", "img/shots", "img/social", "img/social.png"):
		p = os.path.join(out, "static", sub)
		if os.path.isdir(p):
			shutil.rmtree(p)
		elif os.path.isfile(p):
			os.remove(p)
	# only the builds that have a release image: the app has no build service
	data = os.path.join(out, "data")
	with open(os.path.join(data, "releases.json"), encoding="utf-8") as f:
		built = {r.get("variant") for r in json.load(f)["releases"]}
	with open(os.path.join(data, "variants.json"), encoding="utf-8") as f:
		variants = json.load(f)
	variants["variants"] = [v for v in variants["variants"] if v["id"] in built]
	if not variants["variants"]:
		sys.exit("customize.py: no variant has a release image")
	with open(os.path.join(data, "variants.json"), "w", encoding="utf-8") as f:
		json.dump(variants, f, indent=1)
	with open(os.path.join(out, "static", "img", "rf-flex.svg"), "w", encoding="utf-8") as f:
		f.write(ICON)
	shutil.copy(os.path.join(HERE, "rfflex-start.js"), os.path.join(out, "static", "js", "rfflex-start.js"))
	# the start page and the licenses page: the installer's page with their own main
	start = root_copy(out, "index.html")
	lic = root_copy(out, "licenses.html")
	page(os.path.join(out, "flash", "index.html"), "../", "flash", version)
	page(os.path.join(out, "codeplug", "index.html"), "../", "codeplug", version)
	with open(os.path.join(HERE, "start.html"), encoding="utf-8") as f:
		page(start, "", "start", version, main=f.read(), title="Home", script="rfflex-start.js")
	with open(start, encoding="utf-8") as f:
		s = f.read()
	with open(start, "w", encoding="utf-8") as f:
		f.write(re.sub(r'<body class="page-[^"]*"', '<body class="page-rfflex-start"', s, count=1))
	with open(os.path.join(HERE, "licenses.html"), encoding="utf-8") as f:
		page(lic, "", None, version, main=f.read(), title="Licenses")


if __name__ == "__main__":
	if len(sys.argv) == 3 and sys.argv[1] == "before":
		before(sys.argv[2])
	elif len(sys.argv) == 4 and sys.argv[1] == "after":
		after(sys.argv[2], sys.argv[3])
	else:
		sys.exit(__doc__)
