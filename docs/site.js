// Legion Control website: the 4-zone keyboard preview, copy buttons and the navigation rail's current section.

// ---------------------------------------------------------------- keyboard preview
// The app's own presets (legion_control/themes.py PRESETS).
const PRESETS = [
    ["Miku", "#39c5bb"], ["Teto", "#d03a58"], ["Neru", "#e4d935"], ["Gumi", "#7dbf3b"],
    ["Phrolova", "#c2183a"], ["Shorekeeper", "#6a8cff"], ["Encore", "#ff8fb8"], ["MaoMao", "#3f8f70"],
];
// Rough shape of a Legion 4-zone keyboard: zone 1 is the left block, zone 4 the arrows and numpad side.
const ZONES = [
    {cols: 6, rows: [[1, 1, 1, 1, 1, 1], [2, 1, 1, 1, 1], [2, 1, 1, 1, 1], [2, 2, 1, 1]]},
    {cols: 6, rows: [[1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1], [4, 1, 1]]},
    {cols: 6, rows: [[1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 2], [2, 1, 1, 1, 1]]},
    {cols: 5, rows: [[1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [1, 1, 1, 2]]},
];
const zoneColours = ["#39c5bb", "#6a8cff", "#ff8fb8", "#d03a58"];   // a Z1 to Z4 gradient, like the app's
let selected = -1;
let waveTimer = null;

const keys = document.getElementById("keys");
const zoneEls = ZONES.map((zone, i) => {
    const el = document.createElement("button");
    el.className = "zone";
    el.type = "button";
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
    el.addEventListener("click", () => selectZone(selected === i ? -1 : i));
    keys.append(el);
    return el;
});

function paint() {
    zoneEls.forEach((el, i) => el.style.setProperty("--zone", zoneColours[i]));
}

function selectZone(i) {
    selected = i;
    zoneEls.forEach((el, n) => {
        el.setAttribute("aria-pressed", String(n === i));
        el.style.outline = n === i ? "2px solid var(--primary)" : "";
        el.style.outlineOffset = n === i ? "2px" : "";
    });
}

const presets = document.getElementById("presets");
const wave = document.getElementById("wave");
for (const [name, hex] of PRESETS) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = name;
    b.style.setProperty("--swatch", hex);
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", () => {
        stopWave();
        if (selected === -1) zoneColours.fill(hex);
        else zoneColours[selected] = hex;
        presets.querySelectorAll("button:not(.wave)").forEach(o => o.setAttribute("aria-pressed", String(o === b)));
        paint();
    });
    presets.insertBefore(b, wave);
}

// Wave: the keyboard's own effect, a rainbow running across the four zones
function stopWave() {
    if (!waveTimer) return;
    clearInterval(waveTimer);
    waveTimer = null;
    wave.setAttribute("aria-pressed", "false");
}
wave.addEventListener("click", () => {
    if (waveTimer) return stopWave();
    wave.setAttribute("aria-pressed", "true");
    let t = 0;
    waveTimer = setInterval(() => {
        t += 6;
        for (let i = 0; i < 4; i++) zoneColours[i] = `hsl(${(t + i * 45) % 360} 85% 60%)`;
        paint();
    }, 120);
});
paint();

// Clicking outside the keys clears the zone choice, so the next preset colours all four (as in the app)
document.querySelector(".keyboard").addEventListener("click", e => {
    if (!e.target.closest(".zone") && !e.target.closest("button")) selectZone(-1);
});

// ---------------------------------------------------------------- copy buttons
function attachCopy(button, getText) {
    button.addEventListener("click", async () => {
        try {
            await navigator.clipboard.writeText(getText());
        } catch {
            return;
        }
        const label = button.lastChild;
        const before = label.textContent;
        label.textContent = "Copied";
        button.querySelector(".icon")?.replaceChildren("\u{F012C}");
        setTimeout(() => {
            label.textContent = before;
            button.querySelector(".icon")?.replaceChildren("\u{F018F}");
        }, 1600);
    });
}
document.querySelectorAll("button.copy[data-copy]").forEach(b =>
    attachCopy(b, () => document.querySelector(b.dataset.copy).textContent.trim()));
document.querySelectorAll("pre").forEach(pre => {
    const b = document.createElement("button");
    b.className = "copy";
    b.type = "button";
    b.innerHTML = '<i class="icon" aria-hidden="true">\u{F018F}</i>Copy';
    // Comments after "#" are explanations, not part of the command
    attachCopy(b, () => pre.querySelector("code").textContent.split("\n")
        .map(line => line.replace(/\s+#\s.*$/, "")).join("\n").trim());
    pre.append(b);
});

// ---------------------------------------------------------------- navigation rail: mark the section in view
const links = [...document.querySelectorAll(".rail a:not(.brand)")];
const sections = links.map(a => document.querySelector(a.getAttribute("href")));
function markCurrent() {
    const y = window.scrollY + window.innerHeight * 0.3;
    let current = 0;
    sections.forEach((s, i) => { if (s && s.offsetTop <= y) current = i; });
    if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4) current = sections.length - 1;
    links.forEach((a, i) => a.setAttribute("aria-current", String(i === current)));
}
window.addEventListener("scroll", markCurrent, {passive: true});
markCurrent();
