const $ = (id) => document.getElementById(id);
const filters = $("filters");
const TONES = ["Positive", "Neutral", "Negative"];

/** Create an element. Text is always set as text, never parsed as HTML. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child !== null && child !== undefined && child !== ""));
  return node;
}

function showMessage(box, text) {
  box.textContent = text;
  box.hidden = !text;
}

async function requestJson(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Couldn't reach NewsPulse. Check that the app is still running.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Something went wrong (status ${response.status}).`);
  return data;
}

// Theme

const themeButton = $("theme-toggle");
function labelTheme() {
  const dark = document.documentElement.dataset.theme === "dark";
  themeButton.textContent = dark ? "Light" : "Dark";
  themeButton.setAttribute("aria-label", `Use ${dark ? "light" : "dark"} theme`);
}
themeButton.addEventListener("click", () => {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem("theme", theme); } catch { /* Storage can be blocked. */ }
  labelTheme();
});
labelTheme();

// Views

const viewButtons = document.querySelectorAll("[data-view]");
function showView(name) {
  for (const button of viewButtons) {
    const current = button.dataset.view === name;
    if (current) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
    $(`view-${button.dataset.view}`).hidden = !current;
  }
}
for (const button of viewButtons) {
  button.addEventListener("click", () => {
    showView(button.dataset.view);
    history.replaceState(null, "", button.dataset.view === "news" ? location.pathname + location.search : "#summarize");
  });
}

// Headlines

let articles = [];
let tone = null;
let pending = null;

const timeFormat = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
function timeAgo(iso) {
  if (!iso) return "";
  const minutes = Math.round((new Date(iso) - Date.now()) / 60000);
  if (minutes > -60) return timeFormat.format(Math.min(minutes, 0), "minute");
  if (minutes > -60 * 24) return timeFormat.format(Math.round(minutes / 60), "hour");
  return timeFormat.format(Math.round(minutes / 1440), "day");
}

function link(url, text) {
  return url ? el("a", { href: url, target: "_blank", rel: "noopener" }, text) : text;
}

function names(entities) {
  const all = [...entities.people, ...entities.places, ...entities.organizations].slice(0, 8);
  if (!all.length) return null;
  return el("p", { className: "names" }, ...all.map((name) => {
    const button = el("button", { type: "button", title: `Search for ${name}` }, name);
    button.addEventListener("click", () => {
      showView("news");
      filters.elements.q.value = name;
      loadNews();
      scrollTo({ top: 0 });
    });
    return button;
  }));
}

function storyCard(article, index) {
  const { label, because } = article.sentiment;
  const reason = because.length ? `: ${because.map((word) => `“${word}”`).join(", ")}` : "";
  const time = article.publishedAt
    ? el("time", { dateTime: article.publishedAt, title: new Date(article.publishedAt).toLocaleString() }, timeAgo(article.publishedAt))
    : null;
  const related = article.related.length
    ? el("ul", { className: "related", "aria-label": "Other coverage" }, ...article.related.map((item) =>
        el("li", {}, link(item.url, item.title), item.source ? el("span", {}, ` ${item.source}`) : null)))
    : null;
  return el("article", { id: `story-${index}`, className: "story", tabIndex: -1, "data-tone": label },
    el("div", { className: "lead" },
      el("p", { className: "byline" },
        article.source ? el("b", {}, article.source) : null,
        article.lean ? el("span", {}, `${article.lean} outlet`) : null,
        time),
      el("h2", {}, link(article.url, article.title)),
      el("p", { className: "tone" }, el("b", {}, label), reason),
      names(article.entities)),
    related);
}

/** One bar per headline: up for positive, down for negative, in feed order. */
function drawPulse() {
  $("pulse").replaceChildren(...articles.map((article, index) => {
    const { label, score } = article.sentiment;
    const bar = el("button", { type: "button", "data-tone": label, title: article.title, "aria-label": `${label}: ${article.title}` }, el("i"));
    bar.firstChild.style.height = label === "Neutral" ? "3px" : `${14 + Math.abs(score) * 36}%`;
    bar.addEventListener("click", () => {
      if (tone && tone !== label) setTone(null);
      const story = $(`story-${index}`);
      story.scrollIntoView({ block: "center" });
      story.focus({ preventScroll: true });
    });
    return bar;
  }));
}

function setTone(next) {
  tone = next;
  for (const button of $("tones").children) button.setAttribute("aria-pressed", String((button.dataset.tone || null) === tone));
  for (const item of document.querySelectorAll(".story, .pulse button")) {
    const other = Boolean(tone) && item.dataset.tone !== tone;
    if (item.matches(".story")) item.hidden = other;
    else item.classList.toggle("dimmed", other);
  }
}

function drawTones() {
  const button = (value, text, count) => {
    const node = el("button", { type: "button", disabled: !count, "data-tone": value }, `${text} ${count}`);
    node.addEventListener("click", () => setTone(value || null));
    return node;
  };
  $("tones").replaceChildren(
    button("", "All", articles.length),
    ...TONES.map((label) => button(label, label, articles.filter((a) => a.sentiment.label === label).length)),
  );
}

function heading(data) {
  const select = filters.elements.country;
  const place = select.selectedOptions[0].textContent;
  const about = select.selectedOptions[0].parentElement.label !== "English editions";
  const category = data.category === "general" ? "headlines" : `${data.category} headlines`;
  if (data.query) return `“${data.query}” in ${about ? `news about ${place}` : `the ${place} edition`}`;
  if (about) return `English ${category} about ${place}`;
  return `Top ${category}, ${place}`;
}

function drawNews(data) {
  articles = data.articles;
  showMessage($("news-message"), articles.length ? "" : "No headlines found. Try another category, region or search.");
  $("news-heading").textContent = heading(data);
  const notes = [];
  if (data.stale) notes.push("Google News can't be reached, so these headlines are from earlier.");
  if (!data.namesAvailable) notes.push("Names are hidden because the spaCy language model isn't installed.");
  $("news-note").textContent = notes.join(" ");
  drawPulse();
  drawTones();
  $("stories").replaceChildren(...articles.map(storyCard));
  setTone(null);
  $("overview").hidden = !articles.length;
  $("news-status").textContent = `${articles.length} headlines loaded.`;
}

function filterParams() {
  const params = new URLSearchParams(new FormData(filters));
  if (!params.get("q").trim()) params.delete("q");
  return params;
}

async function loadNews() {
  pending?.abort();
  const controller = (pending = new AbortController());
  const params = filterParams();
  history.replaceState(null, "", `?${params}`);
  showMessage($("news-message"), "");
  $("overview").hidden = true;
  $("news-status").textContent = "Loading headlines.";
  $("stories").replaceChildren(...Array.from({ length: 5 }, () => el("div", { className: "loading" }, el("i"), el("i"), el("i"))));
  try {
    const data = await requestJson(`/api/news?${params}`, { signal: controller.signal });
    if (pending === controller) drawNews(data);
  } catch (error) {
    if (pending !== controller) return; // A newer request replaced this one.
    $("stories").replaceChildren();
    $("news-status").textContent = "";
    showMessage($("news-message"), error.message);
  }
}

filters.addEventListener("submit", (event) => { event.preventDefault(); loadNews(); });
filters.addEventListener("change", (event) => {
  if (event.target.name === "category") filters.elements.q.value = "";
  if (event.target.name !== "q") loadNews();
});

// Summarizer

$("summarize-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.submitter ?? event.target.querySelector("[type=submit]");
  button.disabled = true;
  showMessage($("summary-message"), "");
  try {
    drawSummary(await requestJson("/api/summarize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: $("article").value, length: $("length").value }),
    }));
  } catch (error) {
    $("summary").hidden = true;
    showMessage($("summary-message"), error.message);
  } finally {
    button.disabled = false;
  }
});

function drawSummary(data) {
  const chosen = new Set(data.chosen);
  const copy = el("button", { type: "button" }, "Copy summary");
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(data.summary);
      copy.textContent = "Copied";
    } catch {
      copy.textContent = "Couldn't copy. Select the text instead.";
    }
  });
  $("summary").replaceChildren(
    el("div", {},
      el("h2", {}, "Summary"),
      el("p", { className: "digest" }, data.summary),
      el("p", { className: "note" }, `${data.wordsAfter} words, from ${data.wordsBefore}.`),
      names(data.entities),
      copy),
    el("div", {},
      el("h2", {}, "Where it came from"),
      el("p", { className: "original" }, ...data.sentences.flatMap((sentence, index) =>
        [chosen.has(index) ? el("mark", {}, sentence) : sentence, " "]))),
  );
  $("summary").hidden = false;
}

// Start with whatever the address asks for.

for (const [key, value] of new URLSearchParams(location.search)) {
  const control = filters.elements[key];
  if (!control) continue;
  const previous = control.value;
  control.value = value;
  if (!control.value) control.value = previous;
}
if (!filters.elements.category.value) filters.elements.category.value = "general";
if (location.hash === "#summarize") showView("summarize");
loadNews();
