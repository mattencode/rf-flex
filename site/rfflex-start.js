// SPDX-License-Identifier: MIT
// Copyright (c) 2026 André (RF-FLEX)
// The start page of RF-FLEX CPS: the firmware on this computer and the newest release, from the local app
// (rfflex_cps.py: GET /api/cps/status, POST /api/cps/update).
const $ = (id) => document.getElementById(id);
const pct = (x) => (x == null ? "?" : `${x} %`);

function show(s) {
	const l = s.local;
	$("fw-local").textContent = l ? `RF-FLEX ${l.date} (${l.upstream_short})` : "No firmware yet";
	$("fw-upstream").textContent = l ? `${l.upstream_short}, ${l.upstream_date}` : "–";
	$("fw-mem").textContent = l ? `flash ${pct(l.flash_percent)}, RAM ${pct(l.ram_percent)}` : "–";
	const st = $("fw-state");
	st.className = "rfflex-state";
	if (s.busy) {
		st.textContent = "Downloading…";
	} else if (s.error) {
		st.className += " notice bad";
		st.textContent = s.error;
	} else if (s.latest && l && s.latest.tag === l.tag) {
		st.className += " notice ok";
		st.textContent = "This is the newest firmware.";
	} else if (s.latest && (!l || s.latest.tag !== l.tag)) {
		st.className += " notice info";
		st.textContent = `New firmware: ${s.latest.title}.`;
	} else {
		st.textContent = "";
	}
	$("fw-check").disabled = !!s.busy;
}

async function status() {
	try {
		const s = await (await fetch("/api/cps/status", { cache: "no-store" })).json();
		show(s);
		if (s.busy) setTimeout(status, 1000);
	} catch {
		show({ error: "The RF-FLEX CPS app is not running. Start the app again." });
		$("fw-check").disabled = true;
	}
}

$("fw-check").addEventListener("click", async () => {
	$("fw-check").disabled = true;
	try {
		await fetch("/api/cps/update", { method: "POST" });
	} catch { /* status() says what went wrong */ }
	status();
});

status();
