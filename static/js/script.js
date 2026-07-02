/**
 * NewsPulse — Frontend Script
 * Editorial news feed with sentiment, bias, and entity display.
 */

// DOM
const categoryTabs = document.getElementById("category-tabs");
const countrySelect = document.getElementById("country-select");
const summaryLength = document.getElementById("summary-length-select");
const getNewsBtn = document.getElementById("get-news-btn");
const btnLabel = document.getElementById("btn-label");
const spinner = document.getElementById("spinner");
const statusLine = document.getElementById("status-line");
const statusCategory = document.getElementById("status-category");
const statusCountry = document.getElementById("status-country");
const errorBox = document.getElementById("error-box");
const errorText = document.getElementById("error-text");
const errorClose = document.getElementById("error-close");
const newsCards = document.getElementById("news-cards");
const themeToggle = document.getElementById("theme-toggle");

let activeCategory = "general";

// ── Theme ──
(function initTheme() {
    if (localStorage.getItem("theme") === "dark") document.body.classList.add("dark");
})();

themeToggle.addEventListener("click", () => {
    document.body.classList.toggle("dark");
    localStorage.setItem("theme", document.body.classList.contains("dark") ? "dark" : "light");
});

// ── Tabs ──
categoryTabs.addEventListener("click", (e) => {
    const tab = e.target.closest(".tab-item");
    if (!tab) return;
    categoryTabs.querySelectorAll(".tab-item").forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    activeCategory = tab.dataset.category;
});

// ── Error ──
function showError(msg) {
    errorText.textContent = msg;
    errorBox.classList.remove("hidden");
    clearTimeout(showError._t);
    showError._t = setTimeout(() => errorBox.classList.add("hidden"), 8000);
}
errorClose.addEventListener("click", () => errorBox.classList.add("hidden"));

// ── Loading ──
function setLoading(on) {
    getNewsBtn.disabled = on;
    spinner.classList.toggle("hidden", !on);
    btnLabel.textContent = on ? "Loading…" : "Fetch Stories";

    if (on) {
        newsCards.innerHTML = Array(4).fill(`
            <div class="skel">
                <div class="skel-line w30"></div>
                <div class="skel-line w60"></div>
                <div class="skel-line w90"></div>
                <div class="skel-line w80"></div>
                <div class="skel-line w40"></div>
            </div>
        `).join("");
    }
}

// ── Fetch ──
getNewsBtn.addEventListener("click", fetchNews);

async function fetchNews() {
    setLoading(true);
    errorBox.classList.add("hidden");

    try {
        const params = new URLSearchParams({
            category: activeCategory,
            country: countrySelect.value,
            summary_length: summaryLength.value,
        });

        const res = await fetch(`/api/news?${params}`);
        const data = await res.json();

        if (!res.ok) {
            showError(data.error || "Something went wrong.");
            newsCards.innerHTML = "";
            return;
        }

        statusCategory.textContent = cap(data.category);
        statusCountry.textContent = data.country;
        statusLine.classList.remove("hidden");
        renderFeed(data.articles);

    } catch {
        showError("Network error — is the server running?");
        newsCards.innerHTML = "";
    } finally {
        setLoading(false);
    }
}

// ── Render ──
function renderFeed(articles) {
    if (!articles?.length) {
        newsCards.innerHTML = `<div class="empty-state"><p>No stories found. Try another category or region.</p></div>`;
        return;
    }

    newsCards.innerHTML = articles.map((a, i) => {
        // Sentiment tag
        const sClass = a.sentiment.label === "Positive" ? "tag-positive"
            : a.sentiment.label === "Negative" ? "tag-negative" : "tag-neutral";
        const sIcon = a.sentiment.label === "Positive" ? "↑"
            : a.sentiment.label === "Negative" ? "↓" : "—";

        // Bias tag
        const bKey = a.bias.includes("Left") ? "left" : a.bias.includes("Right") ? "right" : "center";
        const bClass = `tag-${bKey}`;

        // Entities as chips
        const ents = a.entities;
        const allEnts = [
            ...(ents.persons || []),
            ...(ents.locations || []),
            ...(ents.organizations || []),
        ].slice(0, 8);

        const entityChips = allEnts.length
            ? `<div class="entities">${allEnts.map(e => `<span class="entity-chip">${esc(e)}</span>`).join("")}</div>`
            : "";

        // Date
        const date = a.publishedAt
            ? new Date(a.publishedAt).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })
            : "";

        return `
            <article class="article" style="animation-delay:${i * .04}s">
                <div class="article-meta">
                    ${a.source ? `<span class="article-source">${esc(a.source)}</span>` : ""}
                    ${date ? `<span class="article-date">${date}</span>` : ""}
                </div>
                <h2 class="article-title">${esc(a.title)}</h2>
                <p class="article-summary"><span style="font-weight:600;color:var(--c-text-3);font-size:0.78rem;text-transform:uppercase;letter-spacing:.04em">Related&nbsp;&nbsp;</span>${esc(a.description)}</p>
                <div class="tags-row">
                    <span class="tag ${sClass}"><span class="tag-label">Sentiment</span> ${sIcon} ${a.sentiment.label}</span>
                    <span class="tag ${bClass}"><span class="tag-label">Bias</span> ${a.bias}</span>
                </div>
                ${entityChips}
                <a href="${esc(a.url)}" target="_blank" rel="noopener" class="read-link">
                    Read full story
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 17l9.2-9.2M17 17V7.8H7.8"/></svg>
                </a>
            </article>
        `;
    }).join("");
}

// ── Helpers ──
function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
function esc(s) { if (!s) return ""; const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
