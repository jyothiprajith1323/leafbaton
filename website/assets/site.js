document.querySelectorAll("pre[data-copy]").forEach(pre => {
  const box = document.createElement("div"), button = document.createElement("button");
  box.className = "copy"; button.className = "button"; button.type = "button"; button.textContent = "Copy";
  pre.replaceWith(box); box.append(pre, button);
  button.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(pre.textContent); button.textContent = "Copied"; }
    catch { button.textContent = "Select and copy"; }
    setTimeout(() => { button.textContent = "Copy"; }, 1500);
  });
});
const tabs = [...document.querySelectorAll("[role=tab]")];
function select(tab) {
  tabs.forEach(t => {
    const on = t === tab;
    t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
  });
}
tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => select(tab));
  tab.addEventListener("keydown", e => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (step) { const next = tabs[(i + step + tabs.length) % tabs.length]; select(next); next.focus(); }
  });
});
const query = document.getElementById("q");
if (query) {
  let index;
  query.addEventListener("input", async () => {
    index ??= await (await fetch("search.json")).json();
    const words = query.value.toLowerCase().split(/\s+/).filter(Boolean), list = document.getElementById("hits");
    list.replaceChildren(...(words.length ? index.filter(s => words.every(w => s.text.includes(w))).slice(0, 8) : [])
      .map(s => {
        const item = document.createElement("li"), link = document.createElement("a");
        link.href = s.url; link.textContent = s.title; item.append(link); return item;
      }));
  });
}
