import {exercises, reps} from "./stats-data.mjs";
import {trackingLabel, periodDates} from "./progress.mjs";

const root = document.getElementById("coach-stats");
const panel = root.querySelector("#coach-panel");
const status = root.querySelector("#coach-stats-status");
const range = root.querySelector("select");
const tabs = [...root.querySelectorAll('[role="tab"]')];
const ranges = {Learn:"all", Train:"all"};
let reports, byId;
let mode = "Learn", rows = [], version = 0, access;
const node = (tag, text = "", cls = "") => {
  const element = document.createElement(tag);
  element.className = cls;
  element.textContent = text;
  return element;
};
const duration = ms => {
  if (!Number.isFinite(ms) || ms < 0) return "Not recorded";
  if (ms < 60000) return (ms > 0 && ms < 100 ? "<0.1" : Math.floor(ms / 100) / 10) + " s";
  return Math.floor(ms/60000) + " min " + Math.floor(ms%60000/1000) + " s";
};
const label = (day, options) => day === "Undated" ? day :
  new Date((day.length === 7 ? day+"-01" : day)+"T00:00:00Z")
    .toLocaleDateString("en", {...options,timeZone:"UTC"});

function chart(data) {
  const learn = mode === "Learn";
  const area = node("div", "", "stats-activity");
  area.append(node("h3", learn ? "Sets by exercise" : "Sessions by " + (data.monthly ? "month" : "day")));
  if (!learn) {
    const legend = node("div", "", "coach-legend");
    legend.append(node("span","Completed"),node("span","Unfinished"));
    area.append(legend);
  }
  const plot = node("div", "", "stats-chart");
  plot.setAttribute("role","list");
  const peak = data.bars.reduce((max,b) => Math.max(max,learn ? b.sets : b.completed+b.unfinished),1);
  for (const b of data.bars) {
    const group = node("div","","stats-bar-item");
    group.setAttribute("role","listitem");
    const stack = node("div","","coach-stack");
    stack.setAttribute("aria-hidden","true");
    const total = learn ? b.sets : b.completed+b.unfinished;
    stack.style.height = total/peak*100 + "%";
    if (!learn) {
      const unfinished = node("span");
      unfinished.style.height = b.unfinished/total*100 + "%";
      stack.append(unfinished);
    }
    const name = learn ? b.name : label(b.name, data.monthly ?
      {month:"short", year:"numeric"} : {month:"short",day:"numeric",year:"numeric"});
    const detail = learn ? b.id === 17 ? (b.measured ? duration(b.hold)+" held" : "No hold recorded") :
      b.reps+" "+(b.reps === 1 ? "rep" : "reps") : "";
    group.setAttribute("aria-label", name + ": " + (learn ? total+" sets, "+detail :
      b.completed+" completed, "+b.unfinished+" unfinished"));
    const values = node("span", detail, "field-hint");
    if (!learn) {
      values.classList.add("coach-legend");
      values.replaceChildren(node("span",String(b.completed)),node("span",String(b.unfinished)));
    }
    group.append(node("span",String(total),"stats-bar-count"),stack,node("strong",name),values);
    plot.append(group);
  }
  area.append(plot);
  panel.append(area);
  if (plot.scrollWidth > plot.clientWidth) {
    plot.tabIndex = 0;
    plot.setAttribute("aria-label","Scroll for more dates");
    plot.scrollLeft = plot.scrollWidth;
    plot.setAttribute("data-lenis-prevent","");
  }
}

function action(text, fn) {
  const button = node("button",text);
  button.type = "button";
  button.onclick = fn;
  return button;
}
async function change(body, message) {
  if (!access || !confirm(message)) return;
  const {owner, request, headers} = access;
  const current = version;
  try {
    await request("/api/coach", {method:"POST", headers:{...headers, "Content-Type":"application/json"},body:JSON.stringify(body)});
    if (current === version) await load(owner, request);
  } catch (error) {
    if (current === version) status.textContent = error.message;
  }
}

function sessionDetail(row) {
  const detail = node("details");
  const summary = node("summary");
  const names = row.items.map(item => exercises[item.id]);
  const date = row.day ? label(row.day,{year:"numeric",month:"short",day:"numeric"}) : "Date unavailable";
  const timed = row.items.length && row.items.every(item => Number.isFinite(item.ms));
  const time = timed ? " · "+duration(row.items.reduce((sum,item)=>sum+item.ms,0))+" active" : "";
  summary.append(node("strong",names.join(" + ") || mode+" session"),node("span",date+time));
  if (mode === "Train") summary.append(node("b",row.completed ? "Completed" : "Unfinished"));
  detail.append(summary);
  for (const item of row.items) {
    const observed = item.id === 17 ? "Hold: "+duration(item.observed) :
      (item.count ?? "—")+" reps detected" + (item.adjust ? ", manual adjustment "+item.adjust+" · "+reps(item)+" reps" : "");
    detail.append(node("p",exercises[item.id]+" · "+(item.sets ?? "—")+" sets · "+observed));
    const info = [];
    if (item.ms != null) info.push(duration(item.ms)+" active");
    if (item.id !== 17 && item.observed != null) info.push(duration(item.observed)+" tracked");
    if (item.losses != null) info.push(item.losses+" tracking interruptions");
    if (info.length) detail.append(node("p",info.join(" · "),"field-hint"));
  }
  if (!row.data.startedAt && row.day) detail.append(node("p","Date based on last save.","field-hint"));
  if (row.data.notes) detail.append(node("p",row.data.notes));
  detail.append(node("p",trackingLabel(row.items),"field-hint"));
  if (row.kind === "draft") {
    const resume = node("a","Resume in Coach");
    resume.href = "/coach#drafts";
    detail.append(resume);
  } else {
    detail.append(action("Delete Session",()=>change({op:"delete",kind:"session",id:row.id,revision:row.revision},"Delete this saved Coach session?")));
  }
  return detail;
}

function historyList(all) {
  const history = node("div","","coach-history");
  const title = node("h3","Recent Sessions");
  const list = node("div");
  const filters = node("div","","coach-filters");
  function field(tag, name) {
    const control = node(tag);
    control.setAttribute("aria-label",name);
    control.onchange = () => { expanded = false; update(); };
    filters.append(control);
    return control;
  }
  const exercise = field("select","Filter sessions by exercise");
  exercise.add(new Option("All exercises",""));
  for (const [id,name] of Object.entries(exercises)) exercise.add(new Option(name,id));
  const period = field("select","Calendar period");
  for (const [name,value] of [["Any date",""],["Day","1"],["Week","7"],["Month","30"]])
    period.add(new Option(name,value));
  const date = field("input","Session date (UTC)");
  date.type = "date";
  date.value = new Date().toISOString().slice(0,10);
  let expanded = false;
  const view = action("View All",()=>{expanded = !expanded; update();});
  function update() {
    date.hidden = !period.value;
    const dates = period.value && periodDates(Number(period.value),date.value);
    const selected = all.filter(r => (!exercise.value || r.items.some(i=>i.id===Number(exercise.value))) &&
      (!dates || dates.includes(r.day)));
    title.textContent = expanded ? "All Sessions" : "Recent Sessions";
    list.replaceChildren(...(expanded ? selected : selected.slice(0,5)).map(sessionDetail));
    if (!selected.length) list.textContent = "No sessions match these filters.";
    view.hidden = selected.length <= 5;
    view.textContent = expanded ? "Show Less" : "View All";
    view.setAttribute("aria-expanded",String(expanded));
  }
  update();
  history.append(title,filters,list,view);
  if (rows.some(r=>r.kind==="session")) {
    const clear = action("Clear Coach History",()=>change({op:"clear"},"Delete all saved Learn and Train sessions across all dates? Drafts will stay available."));
    clear.className = "coach-clear";
    history.append(clear);
  }
  panel.append(history);
}

function render() {
  panel.replaceChildren();
  if (!access) return;
  const summary = reports[mode][ranges[mode]];
  const data = {...summary, rows:summary.ids.map(id => byId.get(id))};
  const learn = mode === "Learn";
  status.textContent = "Session dates in UTC" + (learn ? " · Reps include manual adjustments." : " · Drafts count as unfinished.");
  const grid = node("div","","stats-grid");
  const labels = learn ? ["Total Reps","Total Sets"] : ["Completed Sessions","Unfinished Sessions"];
  labels.forEach((name,i)=>{
    const card = node("article","","stat-card");
    card.append(node("span",name,"stat-label"),node("strong",String(data.totals[i])));
    grid.append(card);
  });
  panel.append(grid);
  if (!data.rows.length || (learn && !data.bars.some(b=>b.reps || b.sets || b.hold))) {
    panel.append(node("p", ranges[mode] !== "all" ? "No "+mode+" activity in this period." :
      learn ? "Completed Learn exercises will appear here." : "Your Train sessions will appear here."));
  } else chart(data);
  if (data.rows.length) historyList(data.rows);
}
function select(index) {
  mode = tabs[index].textContent;
  tabs.forEach((tab,i)=>{
    tab.tabIndex = i === index ? 0 : -1;
    tab.setAttribute("aria-selected", String(i === index));
  });
  panel.setAttribute("aria-labelledby",tabs[index].id);
  range.value = ranges[mode];
  render();
}
tabs.forEach((tab,i)=>{
  tab.onclick = () => select(i);
  tab.onkeydown = event => {
    if (!["ArrowRight","ArrowLeft","Home","End"].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === "Home" ? 0 : event.key === "End" ? 1 : 1-i;
    select(next);
    tabs[next].focus();
  };
});
range.onchange = () => {ranges[mode] = range.value; render();};

export function reset() {
  version++;
  access = null;
  rows = [];
  reports = byId = null;
  ranges.Learn = ranges.Train = range.value = "all";
  status.textContent = "";
  select(0);
}

export async function load(owner, request) {
  const current = ++version;
  rows = [];
  reports = byId = null;
  access = null;
  panel.replaceChildren();
  status.textContent = "Loading Coach stats…";
  const context = await request("/api/coach/context",{cache:"no-store"});
  if (current !== version) return;
  if (owner !== context.owner) throw Error("Account changed");
  const headers = {"X-LockIn-Coach": context.token};
  const result = await request("/api/coach?view=stats",{headers,cache:"no-store"});
  if (current !== version) return;
  rows = result.rows;
  reports = result.reports;
  byId = new Map(rows.map(row => [row.id, row]));
  access = {owner, request, headers};
  render();
}
