const ns = "http://www.w3.org/2000/svg";
export const count = value => value.toLocaleString("en-US");
export const percent = value => `${(100 * value).toFixed(1)}%`;

function shape(tag, attributes = {}, text = "") {
  const element = document.createElementNS(ns, tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== "") element.textContent = text;
  return element;
}

function axisStep(maximum) {
  const rough = maximum / 4;
  const base = 10 ** Math.floor(Math.log10(rough));
  return [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(n => n * base >= rough) * base;
}

export function bars(host, rows, share) {
  const width = host.clientWidth;
  if (!width) return;
  const height = host.clientHeight;
  const left = width < 400 ? 31 : 44;
  const top = 12;
  const bottom = height - 43;
  const step = share ? 25 : axisStep(Math.max(...rows.map(row => row.total)));
  const unit = (width - left) / rows.length;
  const size = Math.min(70, unit * 0.53);
  const chart = shape("svg", {
    viewBox: `0 0 ${width} ${height}`, role: "group", "aria-labelledby": "barTitle",
  });
  const tip = document.createElement("div");
  tip.hidden = true;
  tip.setAttribute("aria-hidden", "true");

  for (let i = 0; i <= 4; i++) {
    const y = bottom - i * (bottom - top) / 4;
    const value = step * i;
    const label = share ? `${value}%` : value >= 1000 ? `${value / 1000}k` : value;
    chart.append(
      shape("line", { x1: left, x2: width, y1: y, y2: y }),
      shape("text", { x: left - 10, y: y + 4, "text-anchor": "end" }, label),
    );
  }

  rows.forEach(({ label, survived, deceased, total }, i) => {
    const center = left + unit * (i + 0.5);
    const x = center - size / 2;
    const h = (bottom - top) * (share ? 1 : total / (step * 4));
    const y = bottom - h;
    const mid = bottom - h * survived / total;
    const radius = Math.min(size / 6, (mid - y) / 2, 6);
    const description = [
      `${label} · ${count(total)} records`,
      `Survived   ${count(survived)} (${percent(survived / total)})`,
      `Deceased   ${count(deceased)} (${percent(deceased / total)})`,
    ].join("\n");
    const group = shape("g", { tabindex: 0, role: "img", "aria-label": description });
    group.append(
      shape("rect", {
        class: "hit", x: center - unit / 2 + 2, y: top, width: unit - 4,
        height: bottom - top, fill: "transparent",
      }),
      shape("rect", {
        class: "bar", x, y: mid, width: size, height: bottom - mid,
        fill: "var(--survived)",
      }),
      shape("path", {
        class: "bar", fill: "var(--deceased)",
        d: `M${x} ${mid}V${y + radius}q0 -${radius} ${radius} -${radius}h${size - radius * 2}q${radius} 0 ${radius} ${radius}V${mid}Z`,
      }),
    );
    const words = unit < 102 ? label.split(" ") : [label];
    words.forEach((word, line) => group.append(
      shape("text", { x: center, y: bottom + 22 + line * 14, "text-anchor": "middle" }, word),
    ));
    const show = () => {
      tip.className = center < width / 2 ? "tip right" : "tip left";
      tip.textContent = description;
      tip.hidden = false;
    };
    const hide = () => { tip.hidden = true; };
    group.addEventListener("mouseenter", show);
    group.addEventListener("mouseleave", hide);
    group.addEventListener("focus", show);
    group.addEventListener("blur", hide);
    group.addEventListener("keydown", event => { if (event.key === "Escape") hide(); });
    chart.append(group);
  });
  host.replaceChildren(chart, tip);
}

export function donut(host, rows, total) {
  const chart = shape("svg", { viewBox: "0 0 120 120", "aria-hidden": "true" });
  const value = shape("text", { x: 60, y: 60, "text-anchor": "middle" }, count(total));
  const caption = shape("text", { x: 60, y: 73, "text-anchor": "middle" }, "Records");
  chart.append(value, caption);
  const list = document.createElement("ul");
  let offset = 0;
  for (const row of rows) {
    const index = ["I", "II", "III", "IV"].indexOf(row.key) + 1;
    const slice = 100 * row.total / total;
    const length = rows.length > 1 ? slice - 0.65 : 100;
    const circle = shape("circle", {
      cx: 60, cy: 60, r: 51, pathLength: 100, transform: "rotate(-90 60 60)",
      stroke: `var(--stage${index})`, "stroke-dasharray": `${length} ${100 - length}`,
      "stroke-dashoffset": -offset,
    });
    chart.append(circle);
    offset += slice;
    const item = document.createElement("li");
    item.tabIndex = 0;
    const swatch = document.createElement("i");
    swatch.className = `stage${index}`;
    const ratio = document.createElement("strong");
    ratio.textContent = percent(row.total / total);
    item.append(swatch, row.label, ratio);
    item.setAttribute("aria-label", `${row.label}, ${ratio.textContent}, ${count(row.total)} records`);
    list.append(item);
    for (const element of [item, circle]) {
      const toggle = active => {
        value.textContent = count(active ? row.total : total);
        caption.textContent = active ? row.label : "Records";
        circle.classList.toggle("highlight", active);
      };
      for (const event of ["focus", "mouseenter"]) element.addEventListener(event, () => toggle(true));
      for (const event of ["blur", "mouseleave"]) element.addEventListener(event, () => toggle(false));
    }
  }
  host.replaceChildren(chart, list);
}

export function survivalPlot(host, points, selected) {
  const width = host.clientWidth;
  if (!width) return;
  const height = host.clientHeight;
  const left = 47;
  const bottom = height - 29;
  const x = point => left + (width - left - 17) * point.quarter / 20;
  const y = value => 15 + (1 - value) * (bottom - 15) / 0.6;
  const label = "Estimated survival at " + selected.day + " days is " + percent(selected.estimate);
  const chart = shape("svg", {
    viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": label,
  });
  for (let pct = 40; pct <= 100; pct += 10) {
    const level = y(pct / 100);
    chart.append(
      shape("line", { x1: left, x2: width - 17, y1: level, y2: level }),
      shape("text", { x: left - 10, y: level + 4, "text-anchor": "end" }, pct + "%"),
    );
  }
  for (const point of points.filter(point => point.quarter % 4 === 0)) {
    const year = point.quarter / 4;
    chart.append(shape("text", { x: x(point), y: bottom + 24, "text-anchor": "middle" },
      year === 0 ? "Start" : year + "y"));
  }
  const coords = (rows, field) => rows.map(p => x(p) + "," + y(p[field])).join(" ");
  chart.append(
    shape("polygon", {
      points: coords(points, "upper") + " " + coords([...points].reverse(), "lower"),
      fill: "var(--survived)", opacity: 0.2,
    }),
    shape("polyline", {
      points: coords(points, "estimate"), fill: "none", stroke: "var(--accent)", "stroke-width": 2.6,
    }),
    shape("line", { class: "marker", x1: x(selected), x2: x(selected), y1: y(selected.estimate), y2: bottom }),
    shape("circle", {
      cx: x(selected), cy: y(selected.estimate), r: 6, fill: "var(--accent)",
      stroke: "var(--surface)", "stroke-width": 2.5,
    }),
  );
  host.replaceChildren(chart);
}
