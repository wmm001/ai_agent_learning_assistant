const questionInput = document.querySelector("#question");
const askBtn = document.querySelector("#askBtn");
const answer = document.querySelector("#answer");
const answerState = document.querySelector("#answerState");
const trace = document.querySelector("#trace");
const docForm = document.querySelector("#docForm");
const documents = document.querySelector("#documents");
const docCount = document.querySelector("#docCount");
const historyBox = document.querySelector("#history");

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "请求失败");
  return data;
}

function renderTrace(items) {
  trace.innerHTML = "";
  items.forEach((item, index) => {
    const li = document.createElement("li");
    li.className = "trace-item";
    const data = item.data ? `<div class="trace-data">${escapeHtml(JSON.stringify(item.data, null, 2))}</div>` : "";
    li.innerHTML = `
      <div class="trace-head">
        <span>${index + 1}. ${escapeHtml(item.step)}</span>
        <span class="trace-tool">${escapeHtml(item.tool)}</span>
      </div>
      <div class="trace-detail">${escapeHtml(item.detail)}</div>
      ${data}
    `;
    trace.appendChild(li);
  });
}

async function ask(question) {
  const value = (question || questionInput.value).trim();
  if (!value) return;
  questionInput.value = value;
  askBtn.disabled = true;
  answerState.textContent = "运行中";
  answer.textContent = "Agent 正在规划任务、检索资料并组织上下文...";
  renderTrace([]);
  try {
    const data = await api("/api/ask", {
      method: "POST",
      body: JSON.stringify({ question: value }),
    });
    answer.textContent = data.answer;
    renderTrace(data.trace);
    answerState.textContent = "已完成";
    await loadHistory();
  } catch (error) {
    answer.textContent = error.message;
    answerState.textContent = "失败";
  } finally {
    askBtn.disabled = false;
  }
}

async function loadDocuments() {
  const data = await api("/api/documents");
  docCount.textContent = `${data.documents.length} 条`;
  documents.innerHTML = "";
  data.documents.forEach((doc) => {
    const card = document.createElement("article");
    card.className = "doc-card";
    card.innerHTML = `
      <div class="doc-meta">${escapeHtml(doc.course)}</div>
      <div class="doc-title">${escapeHtml(doc.title)}</div>
      <div class="doc-content">${escapeHtml(doc.content)}</div>
    `;
    documents.appendChild(card);
  });
}

async function loadHistory() {
  const data = await api("/api/history");
  historyBox.innerHTML = "";
  if (!data.history.length) {
    historyBox.innerHTML = `<div class="history-item">还没有提问记录。</div>`;
    return;
  }
  data.history.forEach((item) => {
    const div = document.createElement("div");
    div.className = "history-item";
    div.textContent = `${item.created_at} · ${item.question}`;
    historyBox.appendChild(div);
  });
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

askBtn.addEventListener("click", () => ask());
questionInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) ask();
});

document.querySelectorAll("[data-question]").forEach((button) => {
  button.addEventListener("click", () => ask(button.dataset.question));
});

docForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    course: document.querySelector("#course").value,
    title: document.querySelector("#title").value,
    content: document.querySelector("#content").value,
  };
  await api("/api/documents", { method: "POST", body: JSON.stringify(payload) });
  docForm.reset();
  await loadDocuments();
});

loadDocuments();
loadHistory();
