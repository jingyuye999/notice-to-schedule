const SAMPLE_NOTICE = `【高数】2026年12月25日 14:00 期中考试，地点 A203，请提前10分钟到场。
【实验】2026年12月28日 23:59 前提交实验报告，交给学习委员。
【讲座】2027年1月6日 19:00 在图书馆报告厅有一场人工智能讲座，自愿参加。`;

const $ = (id) => document.getElementById(id);

function showMessage(text, kind = "info") {
  const box = $("message");
  if (!text) {
    box.hidden = true;
    box.textContent = "";
    return;
  }
  box.hidden = false;
  box.className = `message ${kind}`;
  box.textContent = text;
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }
  if (!response.ok) {
    const message = data && data.error ? data.error : `请求失败（${response.status}）`;
    throw new Error(message);
  }
  return data;
}

function setAiStatus(configured) {
  const box = $("aiStatus");
  box.dataset.configured = configured ? "true" : "false";
  box.className = `status ${configured ? "ok" : "warn"}`;
  box.textContent = configured
    ? "AI 已配置：解析时会调用模型。"
    : "AI 未配置：仍可手工录入；AI 解析会提示未配置。";
}

async function loadConfig() {
  try {
    const data = await fetchJson("/api/config");
    setAiStatus(Boolean(data && data.ai_configured));
  } catch (error) {
    // 页面仍可用；保留模板里的初始状态。
  }
}

function inputCell(value, className, maxLength = null, type = "text") {
  const cell = document.createElement("td");
  const input = document.createElement("input");
  input.type = type;
  input.className = className;
  if (maxLength) input.maxLength = maxLength;
  input.value = value || "";
  cell.appendChild(input);
  return cell;
}

function renderPreview(data) {
  const accepted = Array.isArray(data.accepted) ? data.accepted : [];
  const rejected = Array.isArray(data.rejected) ? data.rejected : [];
  const body = $("acceptedBody");
  body.replaceChildren();

  for (const item of accepted) {
    const row = document.createElement("tr");
    row.dataset.evidence = item.evidence || "";

    const keepCell = document.createElement("td");
    const keep = document.createElement("input");
    keep.type = "checkbox";
    keep.className = "keep";
    keep.checked = true;
    keep.setAttribute("aria-label", `保留 ${item.title || "日程"}`);
    keepCell.appendChild(keep);
    row.appendChild(keepCell);

    row.appendChild(inputCell(item.title, "f-title", 50));
    row.appendChild(inputCell(item.date, "f-date", null, "date"));
    row.appendChild(inputCell(item.start, "f-start", null, "time"));
    row.appendChild(inputCell(item.end, "f-end", null, "time"));
    row.appendChild(inputCell(item.location, "f-location", 50));

    const evidenceCell = document.createElement("td");
    const evidence = document.createElement("div");
    evidence.className = "evidence";
    evidence.textContent = item.evidence || "（无）";
    evidenceCell.appendChild(evidence);
    row.appendChild(evidenceCell);

    body.appendChild(row);
  }

  const rejectedList = $("rejectedList");
  rejectedList.replaceChildren();
  for (const item of rejected) {
    const li = document.createElement("li");
    const label = typeof item.index === "number" ? `第 ${item.index + 1} 条：` : "";
    const detail = item.reason || "不合法";
    const extra = item.item ? `（${item.item}）` : "";
    li.textContent = `${label}${detail}${extra}`;
    rejectedList.appendChild(li);
  }

  $("acceptedTable").hidden = accepted.length === 0;
  $("rejectedWrap").hidden = rejected.length === 0;
  $("confirmBtn").disabled = accepted.length === 0;
  $("preview").hidden = false;

  if (accepted.length > 0) {
    showMessage(
      `识别到 ${accepted.length} 条可入库日程${rejected.length ? `，${rejected.length} 条被拒绝` : ""}。请核对后再确认。`,
      "success"
    );
  } else {
    showMessage(
      `没有可入库的条目${rejected.length ? `；${rejected.length} 条被拒绝` : ""}。`,
      "error"
    );
  }
}

function collectSelectedEvents() {
  const events = [];
  for (const row of $("acceptedBody").querySelectorAll("tr")) {
    const keep = row.querySelector(".keep");
    if (!keep || !keep.checked) continue;
    const title = row.querySelector(".f-title").value.trim();
    if (!title) {
      throw new Error("有日程的标题为空，请填写或取消勾选。");
    }
    events.push({
      title,
      date: row.querySelector(".f-date").value,
      start: row.querySelector(".f-start").value || null,
      end: row.querySelector(".f-end").value || null,
      location: row.querySelector(".f-location").value || null,
      evidence: row.dataset.evidence || null,
      source: "ai",
    });
  }
  return events;
}

async function parseNotice() {
  const text = $("noticeText").value.trim();
  if (!text) {
    showMessage("请先粘贴通知。", "error");
    return;
  }
  const button = $("parseBtn");
  const oldText = button.textContent;
  button.disabled = true;
  button.textContent = "解析中...";
  showMessage("");
  // 新一次解析开始前先清空旧预览，避免失败时误确认上一轮结果。
  $("preview").hidden = true;
  $("acceptedBody").replaceChildren();
  $("rejectedList").replaceChildren();
  try {
    const data = await fetchJson("/api/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    renderPreview(data);
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    button.disabled = false;
    button.textContent = oldText;
  }
}

async function confirmEvents() {
  let events;
  try {
    events = collectSelectedEvents();
  } catch (error) {
    showMessage(error.message, "error");
    return;
  }
  if (events.length === 0) {
    showMessage("请至少保留一条日程。", "error");
    return;
  }

  const button = $("confirmBtn");
  button.disabled = true;
  try {
    const data = await fetchJson("/api/events/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ events }),
    });
    $("preview").hidden = true;
    $("acceptedBody").replaceChildren();
    $("rejectedList").replaceChildren();
    $("noticeText").value = "";
    const duplicateText = data.duplicates ? `，跳过重复 ${data.duplicates} 条` : "";
    showMessage(`已保存 ${data.added.length} 条${duplicateText}。`, "success");
    await loadEvents();
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    button.disabled = false;
  }
}

function discardPreview() {
  $("preview").hidden = true;
  $("acceptedBody").replaceChildren();
  $("rejectedList").replaceChildren();
  showMessage("已放弃本次解析结果。");
}

function timeText(item) {
  if (item.start && item.end) return `${item.start}–${item.end}`;
  return item.start || item.end || "—";
}

function renderEvents(events) {
  const body = $("eventsBody");
  body.replaceChildren();

  const empty = events.length === 0;
  $("eventsTable").hidden = empty;
  $("eventsEmpty").hidden = !empty;
  if (empty) return;

  for (const item of events) {
    const row = document.createElement("tr");

    const titleCell = document.createElement("td");
    const title = document.createElement("div");
    title.textContent = item.title;
    titleCell.appendChild(title);
    if (item.note) {
      const note = document.createElement("span");
      note.className = "note";
      note.textContent = item.note;
      titleCell.appendChild(note);
    }
    row.appendChild(titleCell);

    const dateCell = document.createElement("td");
    dateCell.textContent = item.date;
    row.appendChild(dateCell);

    const timeCell = document.createElement("td");
    timeCell.textContent = timeText(item);
    row.appendChild(timeCell);

    const locationCell = document.createElement("td");
    locationCell.textContent = item.location || "—";
    row.appendChild(locationCell);

    const sourceCell = document.createElement("td");
    sourceCell.className = item.source === "ai" ? "source-ai" : "source-manual";
    sourceCell.textContent = item.source === "ai" ? "AI" : "手工";
    row.appendChild(sourceCell);

    const actionCell = document.createElement("td");
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "danger";
    deleteButton.textContent = "删除";
    deleteButton.addEventListener("click", () => {
      if (deleteButton.dataset.armed === "1") {
        deleteButton.dataset.armed = "0";
        deleteEvent(item.id);
        return;
      }
      deleteButton.dataset.armed = "1";
      deleteButton.textContent = "再点一次确认";
      window.setTimeout(() => {
        if (deleteButton.dataset.armed === "1") {
          deleteButton.dataset.armed = "0";
          deleteButton.textContent = "删除";
        }
      }, 3000);
    });
    actionCell.appendChild(deleteButton);
    row.appendChild(actionCell);

    body.appendChild(row);
  }
}

async function loadEvents() {
  const q = $("searchInput").value.trim();
  const url = q ? `/api/events?q=${encodeURIComponent(q)}` : "/api/events";
  try {
    const data = await fetchJson(url);
    renderEvents(Array.isArray(data.events) ? data.events : []);
  } catch (error) {
    showMessage(error.message, "error");
  }
}

async function deleteEvent(id) {
  try {
    await fetchJson(`/api/events/${encodeURIComponent(id)}`, { method: "DELETE" });
    showMessage("已删除。", "success");
    await loadEvents();
  } catch (error) {
    showMessage(error.message, "error");
  }
}

async function addManual(event) {
  event.preventDefault();
  const payload = {
    title: $("manualTitle").value.trim(),
    date: $("manualDate").value,
    start: $("manualStart").value || null,
    end: $("manualEnd").value || null,
    location: $("manualLocation").value.trim() || null,
    note: $("manualNote").value.trim() || null,
  };
  try {
    await fetchJson("/api/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    $("manualForm").reset();
    showMessage("已保存手工日程。", "success");
    await loadEvents();
  } catch (error) {
    showMessage(error.message, "error");
  }
}

let searchTimer = null;

$("sampleBtn").addEventListener("click", () => {
  $("noticeText").value = SAMPLE_NOTICE;
  $("noticeText").focus();
});
$("parseBtn").addEventListener("click", parseNotice);
$("confirmBtn").addEventListener("click", confirmEvents);
$("discardBtn").addEventListener("click", discardPreview);
$("manualForm").addEventListener("submit", addManual);
$("searchInput").addEventListener("input", () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(loadEvents, 200);
});

setAiStatus($("aiStatus").dataset.configured === "true");
loadConfig();
loadEvents();
