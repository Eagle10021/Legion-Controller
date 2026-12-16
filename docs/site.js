// Legion Control website. Some old codes still work here. Up, up…
// Keyboard preview, laptop check, install builder, screen tour, changelog, help search,
// issue builder, copy buttons and the navigation rail.

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const REPO = "Eagle10021/Legion-Controller";
const RAW = `https://raw.githubusercontent.com/${REPO}/main/install-online.sh`;
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

function escapeHtml(text) {
    return String(text).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
}

// Makes a group of buttons act as one choice (aria-pressed); calls back with the chosen button
function singleChoice(group, onChange) {
    group.addEventListener("click", e => {
        const b = e.target.closest("button");
        if (!b || !group.contains(b)) return;
        $$("button", group).forEach(o => o.setAttribute("aria-pressed", String(o === b)));
        onChange(b);
    });
}

// ================================================================ keyboard preview
// The app's own presets (legion_control/themes.py)
const PRESETS = [
    ["Miku", "#39c5bb"], ["Teto", "#d03a58"], ["Neru", "#e4d935"], ["Gumi", "#7dbf3b"],
    ["Phrolova", "#c2183a"], ["Shorekeeper", "#6a8cff"], ["Encore", "#ff8fb8"], ["MaoMao", "#3f8f70"],
];
// Rough shape of a Legion 4-zone keyboard: zone 1 is the left block, zone 4 the arrows and number pad side
const ZONES = [
    {cols: 6, rows: [[1, 1, 1, 1, 1, 1], [2, 1, 1, 1, 1], [2, 1, 1, 1, 1], [2, 2, 1, 1]]},
    {cols: 6, rows: [[1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1], [4, 1, 1]]},
    {cols: 6, rows: [[1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 2], [2, 1, 1, 1, 1]]},
    {cols: 5, rows: [[1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [1, 1, 1, 2]]},
];
const kb = {colours: ["#39c5bb", "#6a8cff", "#ff8fb8", "#d03a58"], selected: -1, effect: "static", timer: null, t: 0};
const keysEl = $("#keys");
const note = $("#kb-note");

const zoneEls = ZONES.map((zone, i) => {
    const el = document.createElement("button");
    el.type = "button";
    el.className = "zone";
    el.style.setProperty("--cols", zone.cols);
    el.setAttribute("aria-label", `Zone ${i + 1}`);
    el.setAttribute("aria-pressed", "false");
    for (const row of zone.rows)
        for (const width of row) {
            const key = document.createElement("span");
            if (width === 2) key.className = "wide";
            if (width === 4) key.className = "space";
            el.append(key);
        }
    el.addEventListener("click", () => {
        kb.selected = kb.selected === i ? -1 : i;
        zoneEls.forEach((z, n) => z.setAttribute("aria-pressed", String(n === kb.selected)));
        note.textContent = kb.selected === -1
            ? "Pick a colour for all four zones, or click a zone first to colour only that one."
            : `Zone ${i + 1} selected: the next colour goes to this zone only. Click it again for all four.`;
    });
    keysEl.append(el);
    return el;
});

function paint(colours, level = 1) {
    zoneEls.forEach((el, i) => {
        el.style.setProperty("--zone", colours[i]);
        el.style.setProperty("--level", level);
    });
}

const presetsEl = $("#presets");
for (const [name, hex] of PRESETS) {
    const b = document.createElement("button");
    b.type = "button";
    b.title = name;
    b.setAttribute("aria-label", name);
    b.setAttribute("aria-pressed", "false");
    b.style.setProperty("--swatch", hex);
    b.addEventListener("click", () => {
        if (kb.selected === -1) kb.colours.fill(hex);
        else kb.colours[kb.selected] = hex;
        $$("button", presetsEl).forEach(o => o.setAttribute("aria-pressed", String(o === b)));
        if (kb.effect === "wave" || kb.effect === "hue") setEffect("static");
        else paint(kb.colours);
        note.textContent = `${name} (${hex})${kb.selected === -1 ? " on all four zones" : ` on zone ${kb.selected + 1}`}.`;
    });
    presetsEl.append(b);
}

// The keyboard's own effects: Static, Breath (pulses the chosen colours), Wave (rainbow across the zones), Hue (all zones cycle)
function setEffect(name) {
    kb.effect = name;
    $$("#effects button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.effect === name)));
    clearInterval(kb.timer);
    kb.timer = null;
    paint(kb.colours);
    if (name === "static") return;
    const step = reducedMotion ? 400 : 60;
    kb.timer = setInterval(() => {
        kb.t += step / 1000;
        if (name === "breath") paint(kb.colours, 0.15 + 0.85 * (0.5 + 0.5 * Math.sin(kb.t * 2.2)));
        else if (name === "wave") paint([0, 1, 2, 3].map(i => `hsl(${(kb.t * 90 + i * 50) % 360} 85% 60%)`));
        else paint(Array(4).fill(`hsl(${(kb.t * 40) % 360} 85% 60%)`));
    }, step);
}
singleChoice($("#effects"), b => setEffect(b.dataset.effect));
paint(kb.colours);

// ================================================================ latest release (live from GitHub; hidden if offline)
fetch(`https://api.github.com/repos/${REPO}/releases/latest`, {headers: {Accept: "application/vnd.github+json"}})
    .then(r => r.ok ? r.json() : Promise.reject())
    .then(rel => {
        const version = String(rel.tag_name || "").replace(/^v/, "");
        if (!/^\d+(\.\d+){0,3}$/.test(version)) return;
        const date = rel.published_at ? new Date(rel.published_at).toLocaleDateString(undefined, {dateStyle: "long"}) : "";
        const el = $("#release");
        el.innerHTML = `Latest release: <strong>${escapeHtml(version)}</strong>${date ? `, ${escapeHtml(date)}` : ""}. ` +
            `<a href="#updates">What's new</a>`;
        el.hidden = false;
    })
    .catch(() => {});

// ================================================================ laptop check
// Mirrors legion_control/model.py and devices.py: model from DMI, lighting chip 048d:c9xx (or an ITE Dynamic
// Lighting / LampArray keyboard), white backlight,
// the LenovoLegionLinux module, charging controls, power modes and the ideapad switches.
const EXAMPLE = `sys_vendor=LENOVO
product_version=Legion 5 15ACH6H
product_name=82JU
Bus 001 Device 004: ID 048d:c101 Integrated Technology Express, Inc. ITE Device(8910)
Bus 003 Device 002: ID 048d:c965 Integrated Technology Express, Inc. ITE Device(8295)
/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00/conservation_mode  /sys/class/leds/platform::kbd_backlight
/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00/fn_lock            /sys/class/power_supply/BAT0/charge_types
/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00/usb_charging       /sys/firmware/acpi/platform_profile
/sys/bus/platform/drivers/legion/legion`;

function generation(code) {
    const m = /^\d{2}[A-Z]{2,4}?(\d{1,2})[A-Z]?$/.exec(code || "");
    return m ? Number(m[1]) : null;
}

function checkLaptop(text) {
    const value = key => (new RegExp(`^${key}=(.*)$`, "m").exec(text) || [])[1]?.trim() || "";
    const vendor = value("sys_vendor"), version = value("product_version"), machine = value("product_name");
    const words = version.split(/\s+/).filter(Boolean);
    const code = words.length > 1 && /\d/.test(words.at(-1)) ? words.at(-1) : "";
    const name = code ? words.slice(0, -1).join(" ") : version;
    const gen = generation(code);
    const chips = [...text.matchAll(/ID 048d:(c9[0-9a-f]{2})/gi)].map(m => m[1].toLowerCase());
    const lampArrays = [...text.matchAll(/^LampArray HID_ID=\w+:0000([0-9A-F]{4}):0000([0-9A-F]{4})/gim)]
        .map(m => `${m[1]}:${m[2]}`.toLowerCase());
    // ITE devices besides the lighting chips and the 8910 keyboard controller (c101) may be a newer lighting chip
    const otherIte = [...text.matchAll(/ID 048d:([0-9a-f]{4})/gi)].map(m => m[1].toLowerCase())
        .filter(id => !id.startsWith("c9") && id !== "c101");
    const has = path => text.includes(path);
    const white = /\/sys\/class\/leds\/\S*kbd_backlight/.test(text);
    const module = has("/drivers/legion/legion");
    const chargeTypes = /\/charge_types\b/.test(text), conservation = has("/conservation_mode");
    const profile = has("/platform_profile");

    if (!vendor && !version && !chips.length) return null;

    const rows = [];
    const row = (kind, title, detail) => rows.push({kind, title, detail});
    const isLenovo = /lenovo/i.test(vendor);
    const isLegion = /legion|loq|ideapad/i.test(version);
    if (!isLenovo)
        row("warn", "This doesn't look like a Lenovo laptop",
            `The firmware says “${escapeHtml(vendor || "unknown")}”. The app is made for Lenovo Legion, LOQ and IdeaPad Gaming laptops.`);
    else if (!isLegion)
        row("warn", "Not a Legion, LOQ or IdeaPad Gaming name",
            "Some parts may still work, since the app only shows what the laptop offers.");

    if (chips.length)
        row("yes", "RGB keyboard lighting",
            `Lighting chip <code>048d:${chips[0]}</code> found. The app tells 4-zone and per-key apart when it starts. ` +
            `It needs the lighting rule from <a href="#install">the install steps</a>. ` +
            `Per-key keyboard? <a href="#report" data-report="perkey">Send a keyboard report</a>.`);
    else if (lampArrays.some(id => id.startsWith("048d:")))
        row("yes", "Zone RGB keyboard (Dynamic Lighting)",
            `<code>${lampArrays.find(id => id.startsWith("048d:"))}</code> is a LampArray keyboard, such as the 24-zone RGB of 2025 models. ` +
            `The app splits its lamps into four zones from left to right. It needs the lighting rule from <a href="#install">the install steps</a>. ` +
            `New and not yet tested on a real keyboard: <a href="#report" data-report="perkey">a keyboard report</a> helps.`);
    else if (lampArrays.length)
        row("warn", "RGB keyboard the app can't drive yet",
            `<code>${lampArrays[0]}</code> is a Dynamic Lighting (LampArray) device from another maker. ` +
            (white ? "Brightness works through UPower for now. " : "") +
            `<a href="#report" data-report="perkey">Send a keyboard report</a> so it can be added.`);
    else if (white)
        row("yes", "White keyboard backlight", "Off, Low and High, through UPower. " +
            (otherIte.length ? `There's also an ITE device <code>048d:${otherIte[0]}</code>, which may be a lighting chip the app doesn't know yet. ` : "") +
            `If your keyboard has colours (such as 24 zones), <a href="#report" data-report="perkey">send a keyboard report</a>.`);
    else
        row("no", "No keyboard lighting found", "Everything else still works.");

    if (chargeTypes)
        row("yes", "Charging modes: Normal, Conservation and Rapid Charge", "Your kernel offers all three (<code>charge_types</code>).");
    else if (conservation)
        row("yes", "Charging modes: Normal and Conservation",
            "Through the ideapad driver. Rapid Charge also needs the kernel's <code>rapid_charge</code> file or the <code>acpi_call</code> module.");
    else
        row("no", "No charging modes", "The kernel doesn't offer conservation mode on this laptop.");

    if (profile) row("yes", "Power modes (Fn+Q)", "Quiet, Balanced and Performance.");
    else row("no", "No power modes",
        'The kernel isn\'t offering a platform profile right now. <a href="#help-power-modes">Why that happens</a>.');

    const switches = [has("/usb_charging") && "Always-on USB", has("/fn_lock") && "Fn Lock"].filter(Boolean);
    if (switches.length) row("yes", switches.join(" and "), "From the kernel's ideapad driver.");

    if (module)
        row("yes", "LenovoLegionLinux module loaded", "Touchpad and Windows key switches, overdrive, Hybrid mode and fan readings, where your model has them.");
    else
        row("no", "LenovoLegionLinux module not loaded",
            'Optional. It adds the touchpad and Windows key switches, overdrive, Hybrid mode and fan readings. ' +
            '<a href="https://github.com/johnfanv2/LenovoLegionLinux#pushpin-supported-models">Is my model supported?</a> ' +
            '<a href="#install" data-option-on="module">Add it to my install steps</a>');

    const title = escapeHtml(isLenovo && name ? `${name}${gen ? ` Gen ${gen}` : ""}` : version || "Unknown laptop");
    const sub = [code, machine && `machine type ${machine}`].filter(Boolean).map(escapeHtml).join(", ");
    return `<div class="model"><i class="icon" aria-hidden="true">\u{F0322}</i><div><strong>${title}</strong>` +
        `<span>${sub || "Model code not found"}</span></div></div><ul class="rows">` +
        rows.map(r => `<li class="${r.kind}"><i class="icon" aria-hidden="true">` +
            `${{yes: "\u{F012C}", no: "\u{F0156}", warn: "\u{F05D6}"}[r.kind]}</i>` +
            `<div><strong>${r.title}</strong><span>${r.detail}</span></div></li>`).join("") + "</ul>";
}

function runCheck() {
    const out = $("#check-result");
    const html = checkLaptop($("#check-input").value);
    out.innerHTML = html || "<p>That doesn't look like the command's output. Copy the whole command above, run it in a terminal on the laptop and paste everything it prints.</p>";
}
$("#check-run").addEventListener("click", runCheck);
// The paste box grows with what is pasted (up to the CSS max-height) instead of scrolling a few lines at a time
function fitTextarea(el) {
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight + 2}px`;
}
$$(".field textarea").forEach(el => el.addEventListener("input", () => fitTextarea(el)));
$("#check-example").addEventListener("click", () => {
    $("#check-input").value = EXAMPLE;
    fitTextarea($("#check-input"));
    runCheck();
});

// ================================================================ install builder
const PREREQS = {
    arch: "sudo pacman -S --needed python tk",
    debian: "sudo apt install python3 python3-venv python3-tk",
    fedora: "sudo dnf install python3 python3-tkinter",
    suse: "sudo zypper install python3 python3-tk",
};
const install = {distro: "arch", expressive: true, autostart: true, power: true, module: false};
const HINTS = {
    expressive: "New design: the Material 3 window. Its packages are about 200 MB; without them you get the classic window.",
    autostart: "Start at login: the app starts in the tray, so automations and effects run without opening it.",
    power: "No password prompts: charging and power modes and the switches change without asking for your password.",
    module: "Legion kernel module: adds the touchpad and Windows key switches, overdrive, Hybrid mode and fan readings on supported models.",
};

function code(text) {
    return `<pre><code>${escapeHtml(text)}</code></pre>`;
}

function renderSteps() {
    const flags = [!install.expressive && "--classic-only", !install.autostart && "--no-autostart"].filter(Boolean);
    const command = `curl -fsSL ${RAW} | bash${flags.length ? " -s -- " + flags.join(" ") : ""}`;
    const steps = [];
    steps.push(`<h3>Install Python and Tk</h3><p>Python 3.10 or newer with Tk. You may have them already.</p>${code(PREREQS[install.distro])}`);
    steps.push(`<h3>Run the installer</h3>
        <div class="command"><code id="install-command">${escapeHtml(command)}</code>
        <button class="copy" type="button" data-copy="#install-command"><i class="icon" aria-hidden="true">\u{F018F}</i>Copy</button></div>
        <p>It downloads the latest release into <code>~/.local/share/legion-control</code> and adds Legion Control to your app
        menu${install.autostart ? ", starting it in the tray when you log in" : ""}. You can
        <a href="https://github.com/${REPO}/blob/main/install-online.sh">read the script</a> first.</p>`);
    steps.push(`<h3>Let it control the keyboard</h3><p>Linux only lets root talk to the lighting chip until this
        <a href="https://www.freedesktop.org/software/systemd/man/latest/udev.html">udev rule</a> is added. It covers
        every Legion lighting chip, 4-zone and per-key.</p>${code(`cd ~/.local/share/legion-control/current
sudo install -m 644 extras/99-legion-control-lighting.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger`)}`);
    if (install.module) {
        const get = {
            arch: code("yay -S lenovolegionlinux-dkms-git     # or any AUR helper"),
            debian: `<p>Debian has it as <a href="https://tracker.debian.org/pkg/lenovolegionlinux">lenovolegionlinux</a>;
                follow <a href="https://github.com/johnfanv2/LenovoLegionLinux#package-installation">its install guide</a>.</p>`,
            fedora: `<p>From the community <a href="https://copr.fedorainfracloud.org/coprs/francoism/lenovolegionlinux/">Fedora COPR</a>;
                see <a href="https://github.com/johnfanv2/LenovoLegionLinux#package-installation">its install guide</a>.</p>`,
            suse: `<p>Follow <a href="https://github.com/johnfanv2/LenovoLegionLinux#package-installation">its install guide</a>
                to build it with DKMS.</p>`,
        }[install.distro];
        steps.push(`<h3>Add the Legion kernel module</h3><p><a href="https://github.com/johnfanv2/LenovoLegionLinux">LenovoLegionLinux</a>
            only loads on <a href="https://github.com/johnfanv2/LenovoLegionLinux#pushpin-supported-models">the models it supports</a>.</p>
            ${get}<p>Then load it at boot (it also provides the power modes) and give the Fn keys back
            to the ideapad driver:</p>${code(`echo legion-laptop | sudo tee /etc/modules-load.d/legion-laptop.conf
cd ~/.local/share/legion-control/current
sudo install -m 644 extras/99-legion-control-fnkeys.rules /etc/udev/rules.d/`)}<p>Restart once to load it.</p>`);
    }
    if (install.power)
        steps.push(`<h3>Skip the password prompts</h3><p>Charging modes, power modes and the switches are files only root
            can change. This rule lets the <code>power</code> group change them${install.module ? ", including the module's switches" : ""}.
            Log out and back in after the first line.</p>${code(`sudo usermod -aG power "$USER"
cd ~/.local/share/legion-control/current
sudo install -m 644 extras/99-legion-control-power.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=platform --action=add
sudo udevadm trigger --subsystem-match=power_supply --action=change`)}`);
    steps.push(`<h3>Open it</h3><p>Find <strong>Legion Control</strong> in your app menu, or run <code>legion-control</code>.
        System&nbsp;› Information shows what it found. From now on it <a href="#updates">updates itself</a>.</p>`);
    $("#steps").innerHTML = steps.map(s => `<li>${s}</li>`).join("");
    addCopyButtons($("#steps"));
}

function setOption(name, on) {
    install[name] = on;
    $(`#options [data-option="${name}"]`).setAttribute("aria-pressed", String(on));
    $("#option-hint").textContent = HINTS[name];
    renderSteps();
}
singleChoice($("#distro"), b => { install.distro = b.dataset.value; renderSteps(); });
$("#options").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (b) setOption(b.dataset.option, b.getAttribute("aria-pressed") !== "true");
});
// "Add it to my install steps" in the laptop check
document.addEventListener("click", e => {
    const a = e.target.closest("a[data-option-on]");
    if (a) setOption(a.dataset.optionOn, true);
});

// ================================================================ tour tabs
const tabs = $$('[role="tab"]');
function selectTab(tab, focus) {
    tabs.forEach(t => {
        const on = t === tab;
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
        $("#" + t.getAttribute("aria-controls")).hidden = !on;
    });
    if (focus) tab.focus();
}
tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => selectTab(tab));
    tab.addEventListener("keydown", e => {
        const step = {ArrowRight: 1, ArrowLeft: -1}[e.key];
        if (step) selectTab(tabs[(i + step + tabs.length) % tabs.length], true);
    });
});

// ================================================================ changelog
const releases = JSON.parse($("#changelog-data")?.textContent || "[]");
const log = {index: 0, kind: "All", expanded: false};
const SHORT = 8;

function renderRelease() {
    const rel = releases[log.index];
    if (!rel) return;
    const kinds = ["All", ...rel.groups.map(g => g.name)];
    if (!kinds.includes(log.kind)) log.kind = "All";
    $("#kinds").innerHTML = kinds.map(k => `<button type="button" data-kind="${escapeHtml(k)}" aria-pressed="${k === log.kind}">` +
        `<i class="icon" aria-hidden="true">\u{F012C}</i>${escapeHtml(k)}</button>`).join("");
    const groups = rel.groups.filter(g => log.kind === "All" || g.name === log.kind);
    let shown = 0, html = "";
    for (const g of groups) {
        const items = log.expanded ? g.items : g.items.slice(0, Math.max(0, SHORT - shown));
        shown += items.length;
        if (items.length) html += `<h4>${escapeHtml(g.name)}</h4><ul>${items.map(i => `<li>${i}</li>`).join("")}</ul>`;
    }
    const total = groups.reduce((n, g) => n + g.items.length, 0);
    if (total > shown) html += `<button class="button text more-items" type="button" id="more-items">Show all ${total} changes</button>`;
    $("#release-notes").innerHTML = html;
}
$("#versions").innerHTML = releases.map((r, i) => `<button type="button" data-index="${i}" aria-pressed="${i === 0}">` +
    `${escapeHtml(r.version)}${r.date ? `<small>${escapeHtml(r.date)}</small>` : ""}</button>`).join("");
singleChoice($("#versions"), b => { log.index = Number(b.dataset.index); log.expanded = false; renderRelease(); });
$("#kinds").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (b) { log.kind = b.dataset.kind; log.expanded = false; renderRelease(); }
});
$("#release-notes").addEventListener("click", e => {
    if (e.target.closest("#more-items")) { log.expanded = true; renderRelease(); }
});
renderRelease();

// ================================================================ help: search, open from a link, link to an answer
const answers = $$("#answers details");
answers.forEach(d => {
    const link = document.createElement("p");
    link.className = "permalink";
    link.innerHTML = `<a href="#${d.id}">Link to this answer</a>`;
    $("div", d).append(link);
});
$("#help-search").addEventListener("input", e => {
    const words = e.target.value.toLowerCase().split(/\s+/).filter(Boolean);
    let any = false;
    answers.forEach(d => {
        const match = words.every(w => d.textContent.toLowerCase().includes(w));
        d.hidden = !match;
        any ||= match;
    });
    $("#help-empty").hidden = any;
});
function openFromHash() {
    const target = location.hash && document.getElementById(location.hash.slice(1));
    if (target && target.tagName === "DETAILS") target.open = true;
}
window.addEventListener("hashchange", openFromHash);
openFromHash();

// ================================================================ issue builder
const report = {kind: "problem"};
const BODY_LABEL = {problem: "What happened, and what did you expect?", idea: "What would you like it to do?"};
function setReportKind(kind) {
    report.kind = kind;
    $$("#report-kind button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.value === kind)));
    $("#report-form").hidden = kind === "perkey";
    $("#report-perkey").hidden = kind !== "perkey";
    if (BODY_LABEL[kind]) $("#r-body-label").textContent = BODY_LABEL[kind];
}
singleChoice($("#report-kind"), b => setReportKind(b.dataset.value));
document.addEventListener("click", e => {
    const a = e.target.closest("a[data-report]");
    if (a) setReportKind(a.dataset.report);
});
$("#report-form").addEventListener("submit", e => {
    e.preventDefault();
    const title = $("#r-title").value.trim();
    const lines = [$("#r-body").value.trim() || "(no details)", "", "---"];
    if ($("#r-model").value.trim()) lines.push(`**Laptop:** ${$("#r-model").value.trim()}`);
    if ($("#r-os").value.trim()) lines.push(`**System:** ${$("#r-os").value.trim()}`);
    lines.push("*Sent from the Legion Control website.*");
    const params = new URLSearchParams({
        title: (report.kind === "idea" ? "Idea: " : "") + title,
        body: lines.join("\n"),
    });
    window.open(`https://github.com/${REPO}/issues/new?${params}`, "_blank", "noopener");
});

// Search earlier reports on GitHub before writing a new one
$("#issue-search").addEventListener("submit", e => {
    e.preventDefault();
    const q = $("#issue-query").value.trim();
    const params = new URLSearchParams({q: `is:issue ${q}`.trim()});
    window.open(`https://github.com/${REPO}/issues?${params}`, "_blank", "noopener");
});

// ================================================================ copy buttons
function flash(button) {
    const label = button.lastChild, icon = $(".icon", button);
    const before = label.textContent;
    label.textContent = "Copied";
    if (icon) icon.textContent = "\u{F012C}";
    setTimeout(() => { label.textContent = before; if (icon) icon.textContent = "\u{F018F}"; }, 1600);
}
// Comments after " # " explain a line and are left out of what is copied
const commandText = text => text.split("\n").map(l => l.replace(/\s+#\s.*$/, "")).join("\n").trim();

function addCopyButtons(root) {
    $$("pre", root).forEach(pre => {
        if ($(".copy", pre)) return;
        const b = document.createElement("button");
        b.className = "copy";
        b.type = "button";
        b.innerHTML = '<i class="icon" aria-hidden="true">\u{F018F}</i>Copy';
        pre.append(b);
    });
}
document.addEventListener("click", async e => {
    const b = e.target.closest("button.copy");
    if (!b) return;
    const text = b.dataset.copy ? $(b.dataset.copy).textContent : commandText($("code", b.closest("pre")).textContent);
    try {
        await navigator.clipboard.writeText(text.trim());
        flash(b);
    } catch { /* clipboard blocked: the text stays selectable */ }
});
renderSteps();
addCopyButtons(document);

// ================================================================ theme: Auto (follows the browser), Light, Dark
const THEMES = {
    auto: {icon: "\u{F050E}", label: "Auto", next: "light"},
    light: {icon: "\u{F0599}", label: "Light", next: "dark"},
    dark: {icon: "\u{F0594}", label: "Dark", next: "auto"},
};
const themeButton = $("#theme");
const browserDark = matchMedia("(prefers-color-scheme: dark)");
function applyTheme(name) {
    const root = document.documentElement;
    if (name === "auto") delete root.dataset.theme;
    else root.dataset.theme = name;
    const t = THEMES[name];
    $(".icon", themeButton).textContent = t.icon;
    $("span", themeButton).textContent = t.label;
    const shown = name === "auto" ? (browserDark.matches ? "dark" : "light") : name;
    themeButton.setAttribute("aria-label", `Theme: ${t.label}${name === "auto" ? ` (following the browser, now ${shown})` : ""}. Switch to ${THEMES[t.next].label}.`);
    themeButton.title = name === "auto" ? `Following the browser (${shown})` : `${t.label} theme`;
    // Browser chrome colour follows the page, not only the system setting
    $$('meta[name="theme-color"]').forEach(m => {
        if (name === "auto") m.content = m.media.includes("dark") ? "#0e1514" : "#f5fbf9";
        else m.content = name === "dark" ? "#0e1514" : "#f5fbf9";
    });
}
function storedTheme() {
    try { return THEMES[localStorage.getItem("theme")] ? localStorage.getItem("theme") : "auto"; } catch { return "auto"; }
}
themeButton.addEventListener("click", () => {
    const next = THEMES[storedTheme()].next;
    try { next === "auto" ? localStorage.removeItem("theme") : localStorage.setItem("theme", next); } catch { /* private mode */ }
    applyTheme(next);
});
// In Auto the CSS already follows the browser live; this keeps the button's label in step
browserDark.addEventListener("change", () => applyTheme(storedTheme()));
applyTheme(storedTheme());

// ================================================================ old codes
// Same code as the app (legion_control/controller.py KONAMI): a rainbow runs across the demo keyboard.
const OLD_CODE = ["ArrowUp", "ArrowUp", "ArrowDown", "ArrowDown", "ArrowLeft", "ArrowRight", "ArrowLeft", "ArrowRight", "b", "a"];
let typed = [];
let snackTimer = null;
function snackbar(text) {
    const el = $("#snackbar");
    el.textContent = text;
    el.hidden = false;
    clearTimeout(snackTimer);
    snackTimer = setTimeout(() => { el.hidden = true; }, 6000);
}
document.addEventListener("keydown", e => {
    if (e.target instanceof Element && e.target.closest("input, textarea, select")) return;
    typed = [...typed, e.key.length === 1 ? e.key.toLowerCase() : e.key].slice(-OLD_CODE.length);
    if (typed.join() !== OLD_CODE.join()) return;
    typed = [];
    const before = kb.effect;
    setEffect("wave");
    $("#keys").scrollIntoView({behavior: reducedMotion ? "auto" : "smooth", block: "center"});
    snackbar("You know the old codes. In the app, the same code plays a light show on your real keyboard and opens a page of stats.");
    setTimeout(() => { if (kb.effect === "wave") setEffect(before === "wave" ? "static" : before); }, 6000);
});

// ================================================================ the load-bearing loaf
// Clicking it takes the loaf away for a moment: the footer sags, then the loaf is put back.
const loafButton = $("#loaf"), loafNote = $("#loaf-note");
let loafBusy = false;
loafButton.addEventListener("click", () => {
    if (loafBusy) return;
    loafBusy = true;
    loafButton.classList.add("removed");
    $("#footer").classList.add("sagging");
    loafNote.classList.add("alarm");
    loafNote.textContent = "Structural integrity compromised.";
    setTimeout(() => {
        loafButton.classList.remove("removed");
        $("#footer").classList.remove("sagging");
        loafNote.classList.remove("alarm");
        loafNote.textContent = "Senko_Loaf.png put back. Thank you.";
        setTimeout(() => { loafNote.textContent = "Structural support: Senko_Loaf.png"; loafBusy = false; }, 2200);
    }, 1600);
});

// ================================================================ navigation rail: mark the section in view
const railLinks = $$(".rail a:not(.brand)");
const sections = railLinks.map(a => document.querySelector(a.getAttribute("href")));
function markCurrent() {
    const y = window.scrollY + window.innerHeight * 0.3;
    let current = 0;
    sections.forEach((s, i) => { if (s && s.getBoundingClientRect().top + window.scrollY <= y) current = i; });
    if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4) current = sections.length - 1;
    railLinks.forEach((a, i) => a.setAttribute("aria-current", String(i === current)));
}
window.addEventListener("scroll", markCurrent, {passive: true});
markCurrent();
