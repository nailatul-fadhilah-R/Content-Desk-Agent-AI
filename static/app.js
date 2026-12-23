const $ = s => document.querySelector(s);
let data = null, tab = "pack";

// textContent only: model and web text is never parsed as HTML
function el(tag, text = "", cls = "") {
  const node = document.createElement(tag);
  node.textContent = text; node.className = cls;
  return node;
}
function cited(text) {
  const box = el("div", "", "text");
  text.split(/(\[S\d+\])/).forEach(p => box.append(/^\[S\d+\]$/.test(p) ? el("mark", p) : p));
  return box;
}
function render() {
  const view = $("#view"), items = [];
  if (!data) return view.replaceChildren(el("p", "Enter a topic and create your first pack."));
  if (tab === "pack") Object.entries(data.pack).forEach(([k, v]) => {
    const a = el("article"); a.append(el("h2", k.replace("_", " ").toUpperCase()), cited(v)); items.push(a);
  });
  if (tab === "catches") data.catches.forEach(c => {
    const d = el("div", "", "catch");
    d.append(el("strong", `${c.piece}, round ${c.round}: ${c.reason} (${c.action})`), cited(c.sentence)); items.push(d);
  });
  if (tab === "logs") data.logs.forEach(l => {
    const d = el("details");
    d.append(el("summary", `#${l.n} ${l.time} ${l.agent} called ${l.tool}: ${l.status}, ${l.seconds}s`),
             el("pre", JSON.stringify({args: l.args, result: l.result}, null, 2))); items.push(d);
  });
  if (tab === "sources") data.sources.forEach((s, i) => {
    const a = el("article"), link = el(s.url.startsWith("https://") ? "a" : "small", s.url);
    if (link.tagName === "A") { link.href = s.url; link.target = "_blank"; link.rel = "noopener"; }
    a.append(el("h2", `[S${i + 1}] ${s.title}`), el("p", s.text), link); items.push(a);
  });
  view.replaceChildren(...(items.length ? items : [el("p", data.status === "running" ? "The agents are working. Watch the Tool calls tab." : "Nothing to show here.")]));
}
function stages() {
  const order = ["planner", "researcher", "writer", "reviewer", "done"], now = order.indexOf(data.stage);
  document.querySelectorAll("#stages li").forEach((li, i) => li.className = i < now ? "done" : i === now ? "active" : "");
}
async function poll(id) {
  try {
    data = await (await fetch("/api/run/" + id)).json();
  } catch { $("#message").textContent = "Lost connection to the server."; $("#go").disabled = false; return; }
  stages();
  if (tab !== "logs" || !$("#view details[open]")) render();
  if (data.status === "running") return setTimeout(() => poll(id), 1500);
  $("#go").disabled = false;
  $("#download").disabled = data.status !== "done";
  $("#message").textContent = data.error;
}
$("#go").onclick = async () => {
  $("#message").textContent = ""; $("#go").disabled = true; $("#download").disabled = true;
  const res = await fetch("/api/run", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({topic: $("#topic").value, audit: $("#audit").checked})});
  const out = await res.json();
  if (!res.ok) { $("#message").textContent = out.error; $("#go").disabled = false; return; }
  poll(out.id);
};
document.querySelectorAll("nav [data-t]").forEach(b => b.onclick = () => {
  tab = b.dataset.t;
  document.querySelectorAll("nav [data-t]").forEach(x => x.classList.toggle("on", x === b));
  render();
});
$("#download").onclick = () => {
  const a = el("a"); a.href = URL.createObjectURL(new Blob([data.markdown], {type: "text/markdown"}));
  a.download = "content_pack.md"; a.click();
};
fetch("/api/health").then(r => r.json()).then(h => $("#health").textContent = h.ready ? `Ollama ready: ${h.model}` : `Not ready. Start Ollama and run: ollama pull ${h.model}`);
render();
