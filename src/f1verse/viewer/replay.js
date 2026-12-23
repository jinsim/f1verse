// SPDX-License-Identifier: Apache-2.0
(() => {
  "use strict";
  const element = id => document.getElementById("fv-" + id);
  const data = JSON.parse(element("data").textContent);
  const narrow = matchMedia("(max-width: 500px)");
  const chart = element("chart"), range = element("range"), roster = element("order");
  const play = element("play"), events = element("events");
  const orders = Object.values(data.order);
  const drivers = [...new Set(orders.flat().filter(Boolean))];
  const palette = ["#ffbb62", "#85acff", "#ff829d", "#bd9dff", "#5aedd0", "#f3ec86",
    "#7cd6ff", "#d7f6ac", "#ffc3ab", "#eda8fe", "#afbfd8", "#ff91ca", "#87ced6",
    "#5edbab", "#f8dfa9", "#9ff89f", "#e6ab80", "#9ad2ff", "#cab8ff", "#ff7981",
    "#fbfbfb", "#bcbce5", "#90fee5", "#c0ce83"];
  const color = driver => palette[drivers.indexOf(driver) % palette.length];
  const depth = Math.max(2, ...orders.map(row => row.length));
  const byLap = new Map();
  for (const event of data.events) {
    if (event.lap < 1 || event.lap > data.laps) continue;
    if (!byLap.has(event.lap)) byLap.set(event.lap, []);
    byLap.get(event.lap).push(event.title);
  }
  const jumps = [...byLap.keys()].sort((a, b) => a - b);
  let lap = data.initial, focus = data.focus || data.order[lap].find(Boolean), timer;
  // Only the public synthetic tutorial has a share button.
  const share = document.getElementById("share-demo");
  if (share && data.demo && location.protocol.startsWith("http")) {
    const url = new URL(location.href);
    const requestedLap = Number(url.searchParams.get("lap"));
    const driver = url.searchParams.get("driver");
    if (Number.isInteger(requestedLap) && requestedLap >= 1 && requestedLap <= data.laps) lap = requestedLap;
    if (drivers.includes(driver)) focus = driver;
    share.hidden = false;
    let reset;
    share.onclick = async () => {
      const link = new URL(location.pathname, location.origin);
      link.searchParams.set("lap", lap);
      link.searchParams.set("driver", focus);
      link.hash = "replay";
      try {
        await navigator.clipboard.writeText(link.href);
        share.textContent = "Link copied";
        clearTimeout(reset);
        reset = setTimeout(() => { share.textContent = "Copy this lap"; }, 2000);
      } catch {
        window.prompt("Copy the link to this lap", link.href);
      }
    };
  }
  element("name").textContent = data.name;
  element("status").textContent = data.state;
  if (data.warnings.length || data.publishable === false) {
    element("warnings").hidden = false;
    element("warnings").textContent = ["Check data quality before publishing.", ...data.warnings].join(" ");
  }
  element("flags").textContent = [data.cautions.length ? "▥ SC / VSC" : "",
    data.reds.length ? "⚑ Red flag" : ""].filter(Boolean).join("   ");
  element("origin").textContent = data.demo ? "Fictional race and drivers. No real timing data." :
    "Source · " + data.sources.join(", ") + " · Snapshot " + data.generated;
  if (data.results.length) {
    element("summary").textContent = "Classification and chart notes";
    for (const result of data.results) {
      const row = document.createElement("div");
      row.textContent = [result.position ? "P" + result.position : "—", result.abbr, result.gap].join("  ");
      element("results").append(row);
    }
  }
  chart.classList.toggle("fv-dense", depth > 12);
  roster.classList.toggle("fv-many", drivers.length > 6);
  range.max = data.laps;
  events.add(new Option("Jump to an event", ""));
  for (const n of jumps) events.add(new Option("Lap " + n + " · " + byLap.get(n).join(" · "), n));
  events.parentElement.hidden = !jumps.length;

  const left = 32, right = 12;
  function draw() {
    const width = chart.clientWidth, height = chart.clientHeight;
    const x = n => left + (width - left - right) * (n - 1) / Math.max(1, data.laps - 1);
    const y = pos => 14 + pos * (height - 50) / (depth - 1);
    const layer = document.createDocumentFragment();
    function add(tag, attrs, label) {
      const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
      if (label != null) node.textContent = label;
      layer.append(node);
    }
    const band = (a, b, fill) => add("rect", {
      x: x(Math.max(1, a - .5)), y: 3, width: Math.max(2, x(Math.min(data.laps, b + .5)) -
        x(Math.max(1, a - .5))), height: height - 29, fill, opacity: .18
    });
    for (const [a, b] of data.cautions) band(a, b, "#ffc455");
    for (const n of data.reds) band(n, n, "#ff5165");
    for (let i = 0; i < depth; i++) {
      add("line", {x1: left, x2: x(data.laps), y1: y(i), y2: y(i), stroke: "#344b6c"});
      if (depth <= 24 || i % 2 === 0) add("text", {x: 0, y: y(i) + 4}, "P" + (i + 1));
    }
    const step = Math.max(1, Math.ceil((data.laps - 1) / Math.max(1, Math.floor(width / 54))));
    const tick = n => add("text", {x: x(n), y: height - 5, "text-anchor": "middle"}, n);
    tick(1);
    for (let n = step; n < data.laps; n += step) {
      if (x(n) - left > 28 && x(data.laps) - x(n) > 28) tick(n);
    }
    if (data.laps > 1) tick(data.laps);
    add("line", {x1: x(lap), x2: x(lap), y1: 0, y2: height - 24, stroke: "#f1f8ff", "stroke-dasharray": "3 3"});
    const order = data.order[lap] || [];
    for (const driver of [...drivers.filter(d => d !== focus), focus]) {
      const selected = driver === focus;
      let path = "", connected = false;
      for (let n = 1; n <= data.laps; n++) {
        const pos = (data.order[n] || []).indexOf(driver);
        if (pos >= 0) path += (connected ? "L" : "M") + x(n) + " " + y(pos) + "h0";
        connected = pos >= 0;
      }
      add("path", {d: path, fill: "none", stroke: color(driver), "stroke-width": selected ? 4 : 2,
        "stroke-linecap": "round", "stroke-linejoin": "round", opacity: selected ? 1 : depth > 10 ? .32 : .67});
      const pos = order.indexOf(driver);
      if (pos !== -1) add("circle", {cx: x(lap), cy: y(pos), r: selected ? 6 : 4,
        fill: color(driver), stroke: "#0c1d39", "stroke-width": 2});
    }
    chart.replaceChildren(layer);
  }

  const buttons = new Map();
  const stintAt = driver => (data.stints[driver] || []).find(
    s => s.from != null && s.from <= lap && lap <= s.to
  );
  for (const driver of drivers) {
    const button = document.createElement("button");
    button.type = "button";
    button.style.setProperty("--driver", color(driver));
    button.append(document.createElement("span"), document.createElement("strong"), document.createElement("small"));
    button.children[1].textContent = driver;
    button.onclick = () => { focus = driver; render(); };
    buttons.set(driver, button);
    roster.append(button);
  }
  function render() {
    const order = data.order[lap] || [];
    const sorted = order.filter(Boolean).concat(drivers.filter(d => !order.includes(d)));
    for (const [idx, driver] of sorted.entries()) {
      const button = buttons.get(driver);
      const position = order.indexOf(driver);
      button.children[0].textContent = position < 0 ? "—" : "P" + (position + 1);
      const stint = stintAt(driver);
      button.children[2].textContent = stint?.compound?.toLowerCase() || "—";
      button.setAttribute("aria-pressed", driver === focus);
      if (roster.children[idx] !== button) roster.insertBefore(button, roster.children[idx]);
    }
    range.value = lap;
    const rank = order.indexOf(focus);
    const current = stintAt(focus);
    const detail = [focus, rank === -1 ? "No distinct start" : "P" + (rank + 1)];
    if (current?.compound) detail.push(current.compound.toLowerCase() + " since lap " + current.from);
    element("detail").textContent = detail.join("  ·  ");
    element("detail").style.color = color(focus);
    range.setAttribute("aria-valuetext", "Lap " + lap + ", " + focus +
      (rank < 0 ? " unranked" : " P" + (rank + 1)));
    element("lap").textContent = "Lap " + lap + " / " + data.laps;
    element("event-text").textContent = byLap.has(lap) ? byLap.get(lap).join(" · ") : "";
    events.value = byLap.has(lap) && !narrow.matches ? String(lap) : "";
    element("prev").disabled = !jumps.some(n => n < lap);
    element("next").disabled = !jumps.some(n => n > lap);
    draw();
  }
  function pause() {
    clearInterval(timer);
    timer = null;
    play.textContent = "▶ Play";
  }
  function seek(n) {
    pause();
    lap = n;
    render();
  }
  play.onclick = () => {
    if (timer) return pause();
    if (lap === data.laps) seek(1);
    play.textContent = "Ⅱ Pause";
    timer = setInterval(() => {
      if (lap < data.laps) lap++;
      if (lap === data.laps) pause();
      render();
    }, 750);
  };
  document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
  range.oninput = () => seek(+range.value);
  events.onchange = () => seek(+events.value || lap);
  element("prev").onclick = () => seek([...jumps].reverse().find(n => n < lap));
  element("next").onclick = () => seek(jumps.find(n => n > lap));
  function scrub(event) {
    const rect = chart.getBoundingClientRect();
    const portion = (event.clientX - rect.left - left) / (rect.width - left - right);
    seek(1 + Math.round(Math.min(1, Math.max(0, portion)) * (data.laps - 1)));
  }
  chart.onpointerdown = event => { chart.setPointerCapture(event.pointerId); scrub(event); };
  chart.onpointermove = event => { if (chart.hasPointerCapture(event.pointerId)) scrub(event); };
  narrow.addEventListener("change", render);
  new ResizeObserver(draw).observe(chart);
  render();
})();
