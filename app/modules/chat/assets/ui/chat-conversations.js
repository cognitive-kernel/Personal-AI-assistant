(() => {
 "use strict";
 const root = document.getElementById("chat-module-root");
 if (!root) return;
 const el = id => root.querySelector("#" + id);
 let currentId = null, refreshing = false, sequence = 0;

 async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  headers.set("X-Contract-Version", "1");
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const response = await fetch(path, {credentials: "same-origin", ...options, headers});
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || ("HTTP " + response.status));
  return data;
 }
 const status = message => { const node = el("chat-history-output"); if (node) node.textContent = message || ""; };

 function formatChatTimestamp(value) {
  if (!value) return "";
  const timestamp = String(value).trim();
  const normalized = /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(timestamp)
   ? timestamp.replace(" ", "T") + "Z"
   : timestamp;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return value;
  const pad = number => String(number).padStart(2, "0");
  return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" +
   pad(date.getDate()) + " " + pad(date.getHours()) + ":" +
   pad(date.getMinutes()) + ":" + pad(date.getSeconds());
 }

 function renderMessages(messages) {
  const container = el("chat-messages");
  container.replaceChildren();
  if (!messages.length) {
   const empty = document.createElement("p");
   empty.className = "chat-muted";
   empty.textContent = "هنوز پیامی در این گفتگو ثبت نشده است.";
   container.append(empty);
   return;
  }
  for (const message of messages) {
   const card = document.createElement("article");
   card.className = "chat-message chat-message-" + message.role;
   const heading = document.createElement("h3");
   heading.textContent = message.role === "user" ? "شما" : "دستیار";
   const body = document.createElement("p");
   body.dir = "auto";
   body.style.whiteSpace = "pre-wrap";
   body.textContent = message.content;
   const time = document.createElement("small");
   time.className = "chat-muted";
   time.textContent = formatChatTimestamp(message.created_at);
   card.append(heading, body, time);
   if (message.role === "assistant" && Number(message.id) > 0) {
    const feedback = document.createElement("div");
    feedback.className = "chat-feedback";
    feedback.setAttribute("aria-label", "بازخورد پاسخ");
    const buttons = [];
    for (const [rating, label] of [[1, "مفید بود"], [-1, "مفید نبود"]]) {
     const button = document.createElement("button");
     button.type = "button";
     button.textContent = label;
     button.setAttribute("aria-label", label);
     button.setAttribute("aria-pressed", String(Number(message.feedback_rating) === rating));
     button.dataset.rating = String(rating);
     button.addEventListener("click", async () => {
      buttons.forEach(item => item.disabled = true);
      try {
       await api("/api/chat/v1/conversations/" + message.conversation_id + "/messages/" + message.id + "/feedback",
        {method: "POST", body: JSON.stringify({rating})});
       message.feedback_rating = rating;
       buttons.forEach(item => item.setAttribute("aria-pressed", String(Number(item.dataset.rating) === rating)));
       status("بازخورد ثبت شد؛ این امتیاز به‌تنهایی صحت دانش را تأیید نمی‌کند.");
      } catch(error) { status("ثبت بازخورد ناموفق بود: " + error.message); }
      finally { buttons.forEach(item => item.disabled = false); }
     });
     buttons.push(button);
     feedback.append(button);
    }
    card.append(feedback);
   }
   container.append(card);
  }
 }

 async function loadMessages(id) {
  const request = ++sequence;
  if (!id) { currentId = null; renderMessages([]); return; }
  currentId = Number(id);
  const result = await api("/api/chat/v1/conversations/" + currentId + "/messages");
  if (request !== sequence || Number(el("chat-conversation-select").value) !== currentId) return;
  if (Number(result.conversation?.id) !== currentId) throw new Error("پاسخ سرویس با گفتگوی انتخاب‌شده مطابقت ندارد.");
  renderMessages(result.messages || []);
 }

 async function refresh(options = {}) {
  if (refreshing) return;
  refreshing = true;
  const select = el("chat-conversation-select");
  try {
   let conversations = (await api("/api/chat/v1/conversations?limit=200")).conversations || [];
   if (!conversations.length && options.createIfEmpty !== false) {
    conversations = [(await api("/api/chat/v1/conversations", {method: "POST"})).conversation];
   }
   // Read the selection after the asynchronous list request: the user may
   // have selected another conversation while refresh was in flight.
   const selected = select.value ? Number(select.value) : currentId;
   select.replaceChildren();
   if (!conversations.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "گفتگویی وجود ندارد";
    select.append(option);
    currentId = null;
    el("chat-delete-conversation").disabled = true;
    renderMessages([]);
    return;
   }
   for (const item of conversations) {
    const option = document.createElement("option");
    option.value = String(item.id);
    option.textContent = (item.title || "گفتگوی جدید") + " (" + item.message_count + ")";
    select.append(option);
   }
   const preferred = Object.prototype.hasOwnProperty.call(options, "selectId") ? options.selectId : selected;
   const target = conversations.some(item => Number(item.id) === Number(preferred)) ? Number(preferred) : Number(conversations[0].id);
   select.value = String(target);
   currentId = target;
   el("chat-delete-conversation").disabled = false;
   await loadMessages(target);
  } catch(error) { status("بارگذاری تاریخچهٔ گفتگو ناموفق بود: " + error.message); }
  finally { refreshing = false; }
 }

 async function mount() {
  try {
   const response = await fetch("/api/chat/v1/ui", {credentials: "same-origin", headers: {"Accept": "text/html", "X-Contract-Version": "1"}});
   if (!response.ok) throw new Error("HTTP " + response.status);
   const parsed = new DOMParser().parseFromString(await response.text(), "text/html");
   root.replaceChildren(...Array.from(parsed.body.childNodes));
   el("chat-conversation-select").addEventListener("change", async () => {
    const id = Number(el("chat-conversation-select").value);
    if (!Number.isInteger(id) || id < 1) return;
    status("");
    try { await loadMessages(id); } catch(error) { status("گفتگو بارگذاری نشد: " + error.message); }
   });
   el("chat-new-conversation").addEventListener("click", async () => {
    const button = el("chat-new-conversation");
    button.disabled = true;
    try {
     const created = await api("/api/chat/v1/conversations", {method: "POST"});
     status("");
     await refresh({selectId: Number(created.conversation.id), createIfEmpty: false});
     el("chat-conversation-select").focus();
    } catch(error) { status("ایجاد گفتگوی جدید ناموفق بود: " + error.message); }
    finally { button.disabled = false; }
   });
   el("chat-delete-conversation").addEventListener("click", async () => {
    if (!Number.isInteger(currentId) || currentId < 1) return;
    const title = el("chat-conversation-select").selectedOptions[0]?.textContent || "گفتگوی انتخاب‌شده";
    if (!window.confirm("گفتگوی «" + title + "» و تمام پیام‌های آن برای همیشه حذف شود؟ این کار قابل بازگشت نیست.")) return;
    const button = el("chat-delete-conversation");
    button.disabled = true;
    try {
     await api("/api/chat/v1/conversations/" + currentId, {method: "DELETE"});
     currentId = null;
     status("گفتگو حذف شد.");
     await refresh({selectId: null, createIfEmpty: true});
    } catch(error) { status("حذف گفتگو ناموفق بود: " + error.message); }
    finally { button.disabled = !currentId; }
   });
   el("chat-refresh-conversations").addEventListener("click", () => refresh());
   await refresh();
   setInterval(() => {
    if (document.visibilityState !== "visible") return;
    if (currentId) loadMessages(currentId).catch(error => status("گفتگو به‌روزرسانی نشد: " + error.message));
    else refresh({createIfEmpty: false});
   }, 2500);
  } catch(error) { root.textContent = "رابط تاریخچهٔ گفتگو بارگذاری نشد: " + error.message; }
 }
 mount();
})();
