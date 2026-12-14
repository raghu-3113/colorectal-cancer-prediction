import { bars, count, donut, percent, survivalPlot } from "./charts.js";

const byId = id => document.getElementById(id);
const set = (id, text) => { byId(id).textContent = text; };
const dimensions = { region: "Region", stage: "Stage", age: "Age group" };
const labels = {
  region: value => value,
  stage: value => `Stage ${value}`,
  age: value => `${value}–${value + 9}`,
};

function tableRow(bodyId, name, values) {
  const row = document.createElement("tr");
  const title = document.createElement("th");
  title.scope = "row";
  title.textContent = name;
  row.append(title);
  const headers = byId(bodyId).closest("table").tHead.rows[0].cells;
  values.forEach((value, i) => {
    const cell = row.insertCell();
    cell.textContent = value;
    cell.dataset.label = headers[i + 1].textContent;
  });
  return row;
}

function summarize(rows, dimension) {
  const groups = new Map();
  for (const row of rows) {
    const key = row[dimension];
    if (!groups.has(key)) {
      groups.set(key, { key, label: labels[dimension](key), survived: 0, deceased: 0, total: 0 });
    }
    const item = groups.get(key);
    item.survived += row.survived;
    item.deceased += row.deceased;
    item.total += row.survived + row.deceased;
  }
  return [...groups.values()].sort((a, b) => {
    if (dimension === "region") return b.total - a.total;
    return dimension === "age" ? a.key - b.key : a.key.localeCompare(b.key);
  });
}

function download(rows) {
  // Only validated labels and integer counts are included in the export.
  const csv = ["Region,Stage,Age group,Survived,Deceased,Total", ...rows.map(row => [
    row.region, row.stage, labels.age(row.age), row.survived, row.deceased,
    row.survived + row.deceased,
  ].join(","))].join("\r\n");
  const url = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.download = "crc-cohort.csv";
  link.href = url;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function overview(cohorts) {
  const dimensionsList = Object.keys(dimensions);
  const size = cohorts.reduce((sum, row) => sum + row.survived + row.deceased, 0);
  let selected = cohorts;
  let share = false;
  let series;

  function updateTable() {
    const dimension = byId("group").value;
    set("dimension", dimensions[dimension]);
    byId("groups").replaceChildren(...summarize(selected, dimension).map(row =>
      tableRow("groups", row.label, [
        count(row.total), count(row.survived), count(row.deceased), percent(row.survived / row.total),
      ])
    ));
  }

  function updateBars() {
    bars(byId("bars"), series, share);
    byId("counts").setAttribute("aria-pressed", String(!share));
    byId("shares").setAttribute("aria-pressed", String(share));
  }

  function filter() {
    selected = cohorts.filter(row => dimensionsList.every(key =>
      byId(key).value === "" || String(row[key]) === byId(key).value
    ));
    const total = selected.reduce((sum, row) => sum + row.survived + row.deceased, 0);
    const survived = selected.reduce((sum, row) => sum + row.survived, 0);
    const late = selected.filter(row => ["III", "IV"].includes(row.stage))
      .reduce((sum, row) => sum + row.survived + row.deceased, 0);
    byId("reset").disabled = total === size;
    byId("export").disabled = !total;
    set("total", count(total));
    set("share", `${percent(total / size)} of dataset`);
    for (const [id, value] of Object.entries({ survived, deceased: total - survived, late })) {
      set(id, total ? percent(value / total) : "—");
      set(id + "Count", `${count(value)} records`);
    }
    const dimension = byId("region").value && !byId("age").value ? "age" : "region";
    set("barTitle", `Survival status by ${dimensions[dimension].toLowerCase()}`);
    series = summarize(selected, dimension);
    if (total) {
      updateBars();
      donut(byId("ring"), summarize(selected, "stage"), total);
    } else {
      for (const id of ["bars", "ring"]) set(id, "No records match these filters.");
    }
    updateTable();
  }

  for (const key of dimensionsList) {
    for (const { label, key: value } of summarize(cohorts, key)) {
      byId(key).add(new Option(label, value));
    }
    byId(key).onchange = filter;
  }
  byId("reset").onclick = () => {
    for (const key of dimensionsList) byId(key).value = "";
    filter();
  };
  byId("export").onclick = () => download(selected);
  byId("group").onchange = updateTable;
  for (const id of ["shares", "counts"]) {
    byId(id).onclick = () => {
      share = id === "shares";
      if (series.length) updateBars();
    };
  }
  filter();
  new ResizeObserver(() => { if (series.length) updateBars(); }).observe(byId("bars"));
}

function modelLab({ models, test_size: size, test_survived: positives }) {
  const selector = byId("classifier");
  const slider = byId("threshold");
  const fixed = value => value.toFixed(3);
  set("testSize", `${count(size)} test records`);
  const baseline = models["Prior baseline"];
  const auc = Object.values(models).filter(model => model !== baseline).map(model => model.test_auc);
  set("finding", `Always predicting “Survived” gets ${(baseline.accuracy * 100).toFixed(2)}% accuracy. The trained models score ${fixed(Math.min(...auc))}–${fixed(Math.max(...auc))} ROC AUC, close to chance (0.500). These results do not support individual predictions.`);
  for (const [name, model] of Object.entries(models)) {
    selector.add(new Option(name));
    const bounds = model.test_auc_ci?.map(fixed).join("–");
    const aucLabel = bounds ? fixed(model.test_auc) + " (" + bounds + ")" : fixed(model.test_auc);
    byId("results").append(tableRow("results", name, [
      `${fixed(model.cv_auc)} ± ${fixed(model.cv_sd)}`, aucLabel,
      percent(model.accuracy), percent(model.balanced_accuracy), fixed(model.brier),
    ]));
  }
  selector.value = "Balanced logistic";

  function update() {
    const index = Number(slider.value);
    const { tp, fp } = models[selector.value].thresholds;
    const negatives = size - positives;
    const tn = negatives - fp[index];
    const threshold = (index / 100).toFixed(2);
    set("cutoff", threshold);
    slider.setAttribute("aria-valuetext", threshold);
    set("tp", count(tp[index]));
    set("fn", count(positives - tp[index]));
    set("tn", count(tn));
    set("fp", count(fp[index]));
    set("accuracy", percent((tp[index] + tn) / size));
    set("sensitivity", percent(tp[index] / positives));
    set("specificity", percent(tn / negatives));
  }
  selector.onchange = update;
  slider.oninput = update;
  update();
}

function methodology({ features, sha256, evaluation, versions }) {
  set("features", features.map(name => name.replaceAll("_", " ")).join(" · "));
  set("split", `A stratified split (seed ${evaluation.seed}) reserves ${count(evaluation.test_size)} records for testing. Each of ${evaluation.folds} folds on the ${count(evaluation.train_size)} training records learns its own scaling and category encoding. Each model is then refitted on all training records.`);
  set("versions", Object.entries(versions).map(([name, version]) => `${name} ${version}`).join(" · "));
  set("hash", sha256);
}

function navigate() {
  const links = document.querySelectorAll("nav a");
  const active = [...links].find(link => link.hash === location.hash) ?? links[0];
  for (const link of links) {
    byId(link.hash.slice(1)).hidden = link !== active;
    if (link === active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  document.title = `${active.textContent} · CRC Atlas`;
  window.scrollTo(0, 0);
}

function theme(dark) {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  const button = byId("theme");
  button.querySelector("use").setAttribute("href", `icons.svg#${dark ? "sun" : "moon"}`);
  button.setAttribute("aria-label", `Switch to ${dark ? "light" : "dark"} theme`);
  button.onclick = () => theme(!dark);
}

async function readReport(name) {
  const embedded = byId(name + "-data");
  if (embedded) return JSON.parse(embedded.textContent);
  const response = await fetch(name + ".json");
  if (!response.ok) throw new Error("Missing " + name);
  return response.json();
}

async function start() {
  document.querySelector(".skip").onclick = event => {
    event.preventDefault();
    byId("main").focus();
  };
  theme(matchMedia("(prefers-color-scheme: dark)").matches);
  try {
    const report = await readReport("report");
    if (report.schema !== 1 || !report.cohorts?.length || !report.cohorts.every(row =>
      /^[A-Za-z ]+$/.test(row.region) && ["I", "II", "III", "IV"].includes(row.stage) &&
      Number.isInteger(row.age) && [row.survived, row.deceased].every(n => Number.isSafeInteger(n) && n >= 10)
    )) throw new Error("Invalid report");
    modelLab(report.evaluation);
    methodology(report);
    overview(report.cohorts);
    loadTrial();
    byId("loading").hidden = true;
    window.addEventListener("hashchange", navigate);
    navigate();
  } catch {
    set("loading", "Analysis unavailable. Check that report.json was built and serve the web folder over HTTP, then refresh.");
  }
}

start();

async function loadTrial() {
  try {
    const report = await readReport("trial");
    const { curve, experiment } = report;
    if (report.schema !== 1 || curve.length !== 21 || experiment.day !== 1095 ||
        experiment.calibration.length !== 5 ||
        !curve.every((point, i) => point.quarter === i && point.lower >= 0 &&
          point.lower <= point.estimate && point.estimate <= point.upper && point.upper <= 1)) {
      throw new Error("Invalid trial");
    }
    let year = 3;
    const controls = document.querySelectorAll("[data-year]");
    function draw() {
      const point = curve[year * 4];
      set("landmark", year + "-year survival");
      set("estimate", percent(point.estimate));
      set("interval", "95% CI  " + percent(point.lower) + " – " + percent(point.upper));
      set("atRisk", count(point.at_risk));
      set("days", count(point.day));
      for (const button of controls) {
        button.setAttribute("aria-pressed", String(Number(button.dataset.year) === year));
      }
      survivalPlot(byId("curve"), curve, point);
    }
    for (const button of controls) {
      button.onclick = () => { year = Number(button.dataset.year); draw(); };
    }
    set("participants", count(report.participants));
    set("known", experiment.deaths + " deaths among " + experiment.eligible +
        " known outcomes by day " + count(experiment.day) + ". Early censoring excluded " +
        experiment.unknown + " participant from classification.");
    set("trialAuc", experiment.mean_auc.toFixed(3) + " ± " + experiment.sd_auc.toFixed(3));
    set("trialBrier", experiment.brier.toFixed(4));
    set("trialPrior", experiment.prior_brier.toFixed(4));
    byId("bandRows").replaceChildren(...experiment.calibration.map((band, i) =>
      tableRow("bandRows", String(i + 1), [count(band.n), percent(band.predicted), percent(band.observed)])
    ));
    draw();
    byId("trialData").hidden = false;
    byId("trialStatus").hidden = true;
    new ResizeObserver(draw).observe(byId("curve"));
  } catch {
    set("trialStatus", "Follow-up data unavailable. Restore trial.json or rebuild the trial analysis. The original cohort is still available.");
  }
}
