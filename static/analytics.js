/* Server-calculated metrics. SVG geometry stays in CSS pixels at every viewport. */
const LockInAnalytics = (() => {
  const byId = id => document.getElementById(id);
  const element = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  };
  const svg = (tag, attrs = {}, text) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (text != null) node.textContent = text;
    return node;
  };
  const num = value => value == null ? "—" : value.toLocaleString(undefined, {maximumFractionDigits: 2});
  const rate = value => value == null ? "—" : num(value) + "%";
  const signed = value => (value > 0 ? "+" : "") + num(value);
  const dateLabel = stamp => new Date(stamp).toLocaleString(undefined, {
    month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit"
  });
  function time(seconds) {
    if (seconds == null) return "—";
    const rounded = Math.round(seconds);
    if (rounded < 60) return rounded + "s";
    const minutes = Math.floor(rounded / 60);
    return minutes < 60 ? minutes + "m " + rounded % 60 + "s"
      : Math.floor(minutes / 60) + "h " + minutes % 60 + "m";
  }
  const exercise = byId("progress-exercise");
  const unit = byId("progress-unit");
  const plot = byId("progress-plot");
  const picker = byId("session-picker");
  const filter = byId("badge-filter");
  const map = byId("muscle-map");
  const activityPlot = byId("activity-plot");
  const metric = byId("activity-metric");
  const plotWidths = new WeakMap();
  let data, currentSeries, selectedGroup, activity;

  function showActivity() {
    if (!data) return;
    const key = metric.value;
    const {monthly, points} = data.timeline;
    const label = {minutes:"min", workouts:"workouts", reps:"reps", rate:"%"}[key];
    const series = points.map(p => ({date:p.date+"T00:00:00", value:p[key]}));
    const measured = series.filter(p => p.value != null);
    byId("activity-unit").textContent = metric.selectedOptions[0].text + " (" + label + ") · " +
      (monthly ? "Monthly" : "Daily") + (measured.length < points.length ? " · Gaps indicate missing data" : "");
    byId("activity-tip").textContent = "";
    activity = null;
    const available = {minutes: data.seconds != null, workouts: data.total_sessions,
      reps: data.total_sets || data.total_sessions, rate: data.total_sessions || data.unfinished_sessions};
    if (!measured.length || !available[key]) {
      const message = key === "minutes" && data.total_sessions
        ? "No recorded exercise time for this period. Try Completed workouts."
        : "Record exercise or choose a different period to see activity.";
      activityPlot.replaceChildren(element("p",message,"activity-empty"));
      return;
    }
    activity = {name:metric.selectedOptions[0].text, unit:label, points:series, monthly};
    drawPlot(activityPlot, activity);
  }
  metric.onchange = showActivity;

  // Limit the tangent at each knot to the smaller neighbouring slope. At
  // reversals and plateaus it is zero, keeping both controls inside the range.
  function curve(coords) {
    const slopes = coords.slice(1).map(([x,y],i) => {
      const [x0,y0] = coords[i];
      return x === x0 ? 0 : (y-y0)/(x-x0);
    });
    const tangent = coords.map((_,i) => {
      const a = slopes[i-1] ?? slopes[i], b = slopes[i] ?? a;
      return a*b > 0 ? Math.sign(a)*Math.min(Math.abs(a),Math.abs(b)) : 0;
    });
    let path = "M" + coords[0];
    for (let i = 1; i < coords.length; i++) {
      const [x, y] = coords[i], [prevX, prevY] = coords[i-1];
      const dx = (x-prevX)/3;
      path += " C" + [prevX+dx, prevY+dx*tangent[i-1], x-dx, y-dx*tangent[i], x, y];
    }
    return path;
  }

  function overview() {
    byId("stat-minutes").textContent = time(data.seconds);
    byId("stat-rate").textContent = rate(data.completion);
    byId("stat-rate-detail").textContent = num(data.total_sessions) + " of " +
      num(data.total_sessions + data.unfinished_sessions) + " sessions finished";
    byId("stat-streak").textContent = num(data.current) + (data.current === 1 ? " day" : " days");
    byId("stat-longest").textContent = "Best · " + data.longest + " days";
    byId("stat-reps").textContent = num(data.total_reps);
    byId("stat-average").textContent = time(data.average);
    byId("stat-favorite").textContent = data.favorite || "—";
    byId("time-coverage").textContent = !data.total_sessions && data.seconds
      ? "Active time includes saved unfinished workouts."
      : "Time recorded for " + data.timed_sessions + " of " + data.total_sessions +
      " finished sessions. Planner estimate including breaks · " + num(data.total_duration) + " min.";
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      for (const value of document.querySelectorAll("#analytics .stat-card strong")) {
        value.animate([{opacity:.45, transform:"translateY(3px)"},{opacity:1, transform:"none"}], {duration:300});
      }
    }
    for (const key of ["total_sessions", "seconds", "completion"]) {
      const change = data.changes[key];
      byId("trend-" + key).textContent = change == null ? "" :
        signed(change) + (key === "completion" ? " pp" : "%") + " vs previous";
    }
    const spark = byId("workout-spark");
    spark.replaceChildren();
    const counts = data.activity.map(d => d.sessions);
    const peak = Math.max(...counts);
    if (peak && counts.length > 1) {
      spark.append(svg("path", {d: curve(counts.map((n,i) => [2 + 108*i/(counts.length-1), 29 - n*25/peak]))}));
    }
  }

  function drawPlot(plot, series) {
    if (!series || !plot.clientWidth) return;
    const main = plot === activityPlot;
    const {points, best, unit: label} = series;
    const width = plot.clientWidth;
    plotWidths.set(plot,width);
    const left = 50, right = width - 24, bottom = main ? Math.min(316, 215 + width * .11) : 198, top = 26;
    const chart = svg("svg", {viewBox: "0 0 " + width + " " + (bottom+36), role:"group",
      "aria-label": series.name + " · " + label + " by date"});
    chart.classList.toggle("dense-plot", (right-left)/points.length < 18);
    const defs = svg("defs");
    for (const [id, color, end] of [["line-ink", "var(--aqua)", "var(--violet)"], ["line-wash", "var(--blue)", "var(--violet)"]]) {
      const fill = id === "line-wash";
      const gradient = svg("linearGradient", {id:plot.id+id, gradientUnits:"userSpaceOnUse",
        x2:fill ? 0 : width, y2:fill ? bottom : 0});
      gradient.append(svg("stop", {"stop-color":color, "stop-opacity":fill ? .4 : 1}),
        svg("stop", {offset:1, "stop-color":end, "stop-opacity":fill ? .02 : 1}));
      defs.append(gradient);
    }
    chart.append(defs);
    const maximum = points.reduce((peak,p)=>Math.max(peak,p.value ?? 0),0);
    const ceiling = label === "%" ? 100 : Math.max(4, Math.ceil(maximum / 4) * 4);
    for (let i=0; i<=4; i++) {
      const y = bottom - i * (bottom-top) / 4;
      chart.append(svg("path", {class:"plot-grid", d:"M"+left+" "+y+"H"+right}),
        svg("text", {x:left-10, y:y+4, "text-anchor":"end"}, num(i*ceiling/4)));
    }
    const times = points.map(p => +new Date(p.date));
    const span = times.at(-1) - times[0];
    const coords = points.map((point,i) => [
      left + (right-left) * (span ? (times[i]-times[0])/span : .5),
      bottom - (bottom-top) * point.value / ceiling
    ]);
    const sameDay = new Date(times[0]).toDateString() === new Date(times.at(-1)).toDateString();
    const day = new Intl.DateTimeFormat(undefined, series.monthly ? {month:"short",year:"2-digit"} :
      sameDay && span ? {hour:"numeric",minute:"2-digit"} :
      {month:"short", day:"numeric",
       ...(new Date(times[0]).getFullYear() !== new Date(times.at(-1)).getFullYear() ? {year:"2-digit"} : {})});
    let lastX = -Infinity;
    const space = width < 450 ? 88 : 108;
    coords.forEach(([x],i) => {
      if (i < coords.length-1 && (x-lastX < space || right-x < space)) return;
      chart.append(svg("text", {x, y:bottom+26, "text-anchor":x === right ? "end" : "middle"}, day.format(times[i])));
      lastX = x;
    });
    // Never interpolate across an unknown duration or an undefined completion rate.
    let segment = [];
    for (let i=0; i<=points.length; i++) {
      if (points[i]?.value != null) {
        segment.push(coords[i]);
        continue;
      }
      if (segment.length > 1 && span) {
        const path = curve(segment);
        chart.append(svg("path", {d:path+" L"+segment.at(-1)[0]+","+bottom+" H"+segment[0][0]+"Z",
          fill:"url(#"+plot.id+"line-wash)"}),
          svg("path", {d:path, class:"performance-line", stroke:"url(#"+plot.id+"line-ink)"}));
      }
      segment = [];
    }
    const tip = byId(main ? "activity-tip" : "progress-tip");
    const popup = element("span",null,"plot-tooltip");
    popup.hidden = true;
    const guide = svg("line", {y1:top, y2:bottom, class:"plot-guide"});
    chart.append(guide);
    const bestIndex = points.findIndex(p => p.value === best);
    const dots = [];
    const latest = points.findLastIndex(p=>p.value != null);
    coords.forEach(([x,y],i) => {
      const point = points[i];
      if (point.value == null) return;
      const index = dots.length;
      const date = main ? new Date(times[i]).toLocaleDateString(undefined,
        {month:"short",year:"numeric",day:series.monthly ? undefined : "numeric"}) : dateLabel(point.date);
      const message = date + " · " + num(point.value) + " " + label + (point.value === best ? " · Period best" : "");
      const group = svg("g", {tabindex:0, role:"button", "aria-label":message, class:"plot-dot"});
      if (main) {
        const start = i ? (coords[i-1][0]+x)/2 : left-8;
        const end = i+1 < coords.length ? (coords[i+1][0]+x)/2 : right+8;
        group.append(svg("rect", {x:start,y:top-8,width:end-start,height:bottom-top+16,fill:"transparent"}));
      }
      if (!main) group.append(svg("circle", {cx:x,cy:y,r:13,fill:"transparent"}));
      group.append(svg("circle", {cx:x,cy:y,r:i===bestIndex ? 6 : 4, class:"plot-core"}));
      if (i === bestIndex) group.append(svg("circle", {cx:x,cy:y,r:10,class:"best-ring"}));
      function show(event) {
        guide.setAttribute("x1", x);
        guide.setAttribute("x2", x);
        tip.textContent = message;
        chart.querySelector(".selected")?.classList.remove("selected");
        group.classList.add("selected");
        if (event) {
          popup.textContent = message;
          popup.hidden = false;
          popup.style.left = Math.max(0,Math.min(width-popup.offsetWidth, x-popup.offsetWidth/2))+"px";
          popup.style.top = (y < 90 ? y+16 : y-popup.offsetHeight-16)+"px";
        }
      }
      for (const event of ["pointerenter","click","focus"]) group.addEventListener(event, show);
      group.onpointerleave = group.onblur = () => { popup.hidden = true; };
      group.onkeydown = e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); show(e); }
        if (e.key === "Escape") popup.hidden = true;
        if (e.key === "ArrowRight") dots[index+1]?.focus();
        if (e.key === "ArrowLeft") dots[index-1]?.focus();
      };
      chart.append(group);
      if (i === latest) show();
      dots.push(group);
    });
    plot.replaceChildren(chart, popup);
  }
  const observer = new ResizeObserver(entries => {
    // Changing the SVG aspect ratio can itself change the observed height.
    for (const {target} of entries) {
      if (target.clientWidth && target.clientWidth !== plotWidths.get(target))
        requestAnimationFrame(()=>drawPlot(target, target === plot ? currentSeries : activity));
    }
  });
  observer.observe(plot);
  observer.observe(activityPlot);

  function showSeries() {
    currentSeries = data.series.find(s => s.name === exercise.value && s.unit === unit.value);
    const summary = byId("progress-summary");
    const log = byId("progress-log");
    log.hidden = !currentSeries;
    summary.replaceChildren();
    plot.replaceChildren();
    byId("progress-tip").textContent = "";
    if (!currentSeries) {
      summary.textContent = "Finish a set to start tracking exercise progress.";
      return;
    }
    const {points, best, average, change, unit: label} = currentSeries;
    for (const [title, value] of [["Period best",num(best)+" "+label], ["Average",num(average)],
        ["First → latest",num(points[0].value)+" → "+num(points.at(-1).value)]]) {
      const item = element("div");
      item.append(element("span", title), element("strong", value));
      summary.append(item);
    }
    const caption = points.length < 2 ? "Complete another workout to see change."
      : change == null ? "No percentage change from a zero baseline." : signed(change)+"% since first entry";
    summary.append(element("span", caption, "metric-caption"));
    log.querySelector("ol").replaceChildren(...points.map(p =>
      element("li", dateLabel(p.date)+" · "+num(p.value)+" "+label)));
    drawPlot(plot, currentSeries);
  }
  function setUnits() {
    const previous = unit.value;
    const choices = data.series.filter(s => s.name === exercise.value);
    unit.replaceChildren(...choices.map(s => new Option(s.unit, s.unit)));
    if (choices.some(s => s.unit === previous)) unit.value = previous;
    showSeries();
  }
  exercise.onchange = setUnits;
  unit.onchange = showSeries;

  // A stable palette keeps a muscle's colour independent of the period or rank.
  const hues = {Chest:194, Back:251, Shoulders:218, Arms:280, Core:233, Quadriceps:201,
    Hamstrings:264, Glutes:290, Calves:183, "Full body":244, Hips:274, Legs:212, Neck:226};
  const bars = byId("muscle-bars");
  const ring = byId("muscle-ring");
  function highlight(name) {
    const group = data?.muscles.find(g => g.name === name);
    if (!group) return;
    selectedGroup = name;
    map.classList.toggle("whole-body", name === "Full body");
    for (const node of document.querySelectorAll("#analytics [data-region]")) {
      const selected = node.dataset.region === name;
      node.classList.toggle("selected", selected);
      if (node.hasAttribute("aria-pressed")) node.setAttribute("aria-pressed", selected);
    }
    byId("muscle-tip").replaceChildren(element("strong", name+" · "+rate(group.percent)),
      element("span", num(group.sets)+(group.sets === 1 ? " set" : " sets")+" involving this group"));
  }
  function linkRegion(node, group) {
    node.dataset.region = group.name;
    node.style.setProperty("--hue", hues[group.name]);
    node.style.setProperty("--strength", Math.min(100, 68 + group.percent * 1.6) + "%");
    node.classList.toggle("trained", group.sets > 0);
    if (node.parentNode !== ring) {
      node.setAttribute("aria-label", group.name+", "+rate(group.percent)+", "+group.sets+" sets");
      node.setAttribute("aria-pressed","false");
      node.onfocus = () => highlight(group.name);
    }
    node.onpointerenter = node.onclick = () => highlight(group.name);
  }
  for (const region of map.querySelectorAll("[data-region]")) {
    region.setAttribute("role","button");
    region.setAttribute("tabindex",0);
    region.onkeydown = event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        highlight(region.dataset.region);
      }
    };
  }
  function renderMuscles() {
    const groups = data.muscles;
    const leader = groups[0], last = groups.at(-1);
    const inactive = groups.filter(group => !group.sets);
    byId("muscle-note").textContent = !leader.sets ? "No tagged sets this period"
      : leader.percent === last.percent ? "Evenly distributed"
      : "Most · "+leader.name+"   /   "+(inactive.length ? inactive.length+" groups with no sets" : "Least · "+last.name);
    byId("muscle-method").textContent =
      "Each completed set is shared equally across its tagged areas. This shows training distribution, not measured muscle activation." +
      (data.unclassified ? " Excludes "+data.unclassified+" untagged sets." : "");
    bars.replaceChildren();
    ring.replaceChildren(svg("circle", {cx:50,cy:50,r:40,class:"ring-base"}));
    let offset = 0;
    for (const group of groups) {
      const region = map.querySelector('[data-region="'+group.name+'"]');
      linkRegion(region, group);
      const button = element("button");
      button.type = "button";
      const rail = element("span",null,"metric-rail");
      const fill = element("span");
      fill.style.width = group.percent+"%";
      rail.append(fill);
      button.append(element("span",group.name),rail,element("b",rate(group.percent)));
      button.title = group.name+" · "+rate(group.percent)+" · "+group.sets+" sets";
      linkRegion(button, group);
      bars.append(button);
      if (group.percent) {
        const slice = svg("circle", {cx:50,cy:50,r:40,pathLength:100,
          "stroke-dasharray":group.percent+" 100","stroke-dashoffset":-offset,transform:"rotate(-90 50 50)"});
        ring.append(slice);
        linkRegion(slice, group);
        offset += group.percent;
      }
    }
    highlight(selectedGroup || leader.name);
  }


  function sessionLabel(row) {
    return dateLabel(row.date)+" · "+row.name+(row.finished ? " · Finished" : " · Unfinished");
  }
  function showSession() {
    const row = data.execution[Number(picker.value)];
    const container = byId("execution-items");
    const summary = byId("execution-summary");
    summary.replaceChildren();
    container.replaceChildren();
    if (!row) {
      summary.textContent = "Start a workout to compare targets and results.";
      return;
    }
    const overall = row.overall;
    const gauge = element("div",rate(overall.percent),"metric-gauge");
    gauge.style.setProperty("--amount", Math.min(100,overall.percent || 0)+"%");
    const label = element("div");
    label.append(element("strong","Planned sets completed · "+overall.status),element("p",overall.target ?
      num(overall.actual)+" of "+num(overall.target)+" planned sets completed" : "No set target saved"));
    summary.append(gauge,label);
    const history = element("div",null,"target-history");
    const pairs = data.execution.filter(r => r.overall.target);
    if (pairs.length) {
      const max = pairs.reduce((n,r)=>Math.max(n,r.overall.actual,r.overall.target),1);
      for (const session of [...pairs].reverse()) {
        const button = element("button");
        const {target,actual} = session.overall;
        button.type = "button";
        button.setAttribute("aria-label",sessionLabel(session)+", "+actual+" of "+target+" sets");
        button.setAttribute("aria-pressed",session===row);
        const group = element("span",null,"bar-pair");
        for (const value of [target,actual]) {
          const bar = element("span");
          bar.style.height = value/max*100+"%";
          group.append(bar);
        }
        button.append(element("b",target+" / "+actual),group,
          element("span",new Date(session.date).toLocaleDateString(undefined,{month:"short",day:"numeric"})));
        button.onclick = () => {
          picker.value = String(data.execution.indexOf(session));
          showSession();
          summary.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
        };
        history.append(button);
      }
      const comparison = element("div");
      comparison.append(element("span","Target / completed sets","metric-caption"),history);
      summary.append(comparison);
      const active = history.querySelector('[aria-pressed="true"]');
      history.scrollLeft = active ? active.offsetLeft-history.clientWidth/2 : history.scrollWidth;
    }
    for (const move of row.exercises) {
      const detail = element("details");
      const head = element("summary",move.name);
      const sets = move.metrics[0];
      head.append(element("span",num(sets.actual)+" / "+num(sets.target)+" sets"));
      detail.append(head);
      for (const metric of move.metrics) {
        const line = element("div",null,"target-line");
        const text = num(metric.actual)+(metric.target ? " / "+num(metric.target) : "")+" "+metric.unit;
        line.append(element("span",text),element("strong",metric.status+
          (metric.percent == null ? "" : " · "+rate(metric.percent))));
        if (metric.percent != null) {
          const track = element("div",null,"metric-rail");
          const fill = element("span");
          fill.style.width = Math.min(100,metric.percent)+"%";
          track.append(fill);
          line.dataset.status = metric.status;
          line.append(track);
        }
        detail.append(line);
      }
      container.append(detail);
    }
    if (container.firstChild) container.firstChild.open = true;
    else container.textContent = "Exercise details unavailable for this session.";
  }
  picker.onchange = showSession;

  const emblems = {
    first:"M7 11V8a5 5 0 0 1 10 0v3M5 11h14v10H5ZM12 15v2",
    week:"M4 6h16v15H4ZM8 3v5M16 3v5M8 14l3 3 5-6",
    month:"M13 2 5 14h6l-1 8 9-13h-7Z",
    hundred:"M3 8v8M6 6v12M6 12h12M18 6v12M21 8v8",
    thousand:"M3 19V9l5 4 4-9 4 9 5-4v10ZM3 16h18",
    record:"M4 19l6-8 4 3 6-10M14 4h6v6",
    perfect:"M12 2l9 4v6q-1 6-9 10-8-4-9-10V6ZM8 12l3 3 5-6",
    return:"M4 12a8 8 0 1 1 2 6M4 5v7h7",
    fifty:"M7 3h10v6a5 5 0 0 1-10 0ZM7 5H3q0 7 5 7M17 5h4q0 7-5 7M12 14v6M8 20h8",
    hours:"M12 3a9 9 0 1 0 .01 0M12 7v5l4 2",
    days:"M4 20V9M9 20V5M14 20V12M19 20V3",
    beyond:"M4 15l8-8 8 8M4 21l8-8 8 8M4 3h16"
  };
  // Retire only the presentation. Historical awards remain in the API.
  const metals = {first:"#15947c",week:"#3277db",thousand:"#c68b25",record:"#d65c79",
    return:"#1599ad",fifty:"#8457cc",hours:"#c36a36",days:"#4678a0"};
  const retired = new Set(["Century Club","Perfectionist","Beyond Limits","Unstoppable"]);
  const fresh = new Set();
  function announce(names) {
    const active = names.filter(name => !retired.has(name));
    active.forEach(name => fresh.add(name));
    return active;
  }
  function showBadges() {
    const list = byId("badge-list");
    list.replaceChildren();
    const ordered = [...data.badges].sort((a,b)=>(b.unlocked || "").localeCompare(a.unlocked || ""));
    for (const badge of ordered) {
      const state = badge.unlocked ? "unlocked" : "locked";
      if (filter.value !== "all" && filter.value !== state) continue;
      const item = element("article",null,state);
      item.style.setProperty("--metal",metals[badge.id] || "#4886bf");
      if (badge.unlocked && fresh.has(badge.title)) {
        item.classList.add("new-award");
        item.addEventListener("animationend", () => {
          item.classList.remove("new-award");
          fresh.delete(badge.title);
        }, {once:true});
      }
      const icon = svg("svg",{viewBox:"0 0 24 24","aria-hidden":true});
      icon.append(svg("path",{d:emblems[badge.id]}));
      item.append(icon,element("strong",badge.title),element("span",badge.description));
      if (badge.unlocked) {
        item.append(element("small","Unlocked · "+new Date(badge.unlocked).toLocaleDateString()));
      } else {
        const progress = element("progress");
        progress.max = 100;
        progress.value = badge.progress;
        progress.setAttribute("aria-label",badge.title);
        item.append(element("small","Locked · "+rate(badge.progress)),progress);
      }
      list.append(item);
    }
    if (!list.children.length) list.textContent = "No badges in this filter.";
  }
  filter.onchange = showBadges;

  function render(stats) {
    const badges = stats.badges.filter(b => !retired.has(b.title));
    data = {...stats,badges,unlocked:badges.filter(b=>b.unlocked).length};
    overview();
    const previous = exercise.value;
    const names = [...new Set(data.series.map(s=>s.name))];
    exercise.replaceChildren(...names.map(name=>new Option(name,name)));
    if (names.includes(previous)) exercise.value = previous;
    exercise.parentElement.hidden = !names.length;
    byId("performance-panels").hidden = false;
    byId("muscle-panel").hidden = byId("summary-panel").hidden = false;
    showActivity();
    setUnits();
    renderMuscles();
    picker.replaceChildren(...data.execution.map((row,i)=>new Option(sessionLabel(row),i)));
    picker.hidden = !data.execution.length;
    showSession();
    byId("badge-panel").hidden = false;
    byId("badge-summary").textContent = data.unlocked+" of "+data.badges.length+" unlocked · All time";
    showBadges();
  }
  function clear() {
    fresh.clear();
    data = currentSeries = selectedGroup = activity = null;
    byId("muscle-panel").hidden = byId("summary-panel").hidden = true;
    activityPlot.replaceChildren();
    metric.value = "minutes";
    byId("activity-tip").textContent = "";
    byId("performance-panels").hidden = byId("badge-panel").hidden = true;
    filter.value = "all";
    for (const node of document.querySelectorAll(
      "#analytics .stat-card strong,#analytics .stat-card small,.metric-strip dd,#time-coverage,#workout-spark,"+
      "#progress-summary,#progress-plot,#progress-tip,#progress-log ol,#muscle-note,#muscle-tip,#muscle-method,"+
      "#execution-summary,#execution-items,#badge-summary,#badge-list,#stats-period-label,#stats-message"
    )) node.replaceChildren();
    for (const node of [exercise,unit,picker,bars,ring]) node.replaceChildren();
    for (const region of map.querySelectorAll("[data-region]")) {
      region.removeAttribute("aria-label");
      region.classList.remove("trained","selected");
      region.setAttribute("aria-pressed","false");
    }
  }
  return {render,clear,curve,announce};
})();

