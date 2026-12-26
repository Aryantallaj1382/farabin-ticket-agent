/* صفحه چت تستی دستیار FleetVision */
const chat = document.getElementById("chat");
const input = document.getElementById("input");
const composer = document.getElementById("composer");
const resetBtn = document.getElementById("resetBtn");
const chips = document.getElementById("chips");
const sessLabel = document.getElementById("sess");

let session = localStorage.getItem("fv_session");
if (!session) {
  session = crypto.randomUUID();
  localStorage.setItem("fv_session", session);
}
sessLabel.textContent = session.slice(0, 8) + "…";

const FLOW_LABELS = {
  "": "عمومی",
  faq: "پاسخ از مستندات",
  bug: "عیب‌یابی",
  custom: "ثبت درخواست توسعه",
  call: "تماس / تیکت",
  clarify: "درخواست شفاف‌سازی",
};

const WELCOME =
  "سلام! 👋 من دستیار پشتیبانی FleetVision هستم.\n" +
  "می‌توانم:\n" +
  "• درباره ماژول‌ها و امکانات سامانه راهنمایی بدهم\n" +
  "• مشکل‌تان را عیب‌یابی کنم\n" +
  "• درخواست توسعه را به تیکت تبدیل کنم\n" +
  "• در صورت نیاز شما را به کارشناس انسانی برسانم.\n" +
  "بفرمایید!";

function renderText(text) {
  const frag = document.createElement("div");
  const esc = String(text)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  frag.innerHTML = esc.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  return frag;
}

function bubble(role, text) {
  const div = document.createElement("div");
  div.className = "msg " + (role === "user" ? "user" : "bot");
  div.appendChild(renderText(text));
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
  return div;
}

function addMeta(container, data) {
  const meta = document.createElement("div");
  meta.className = "meta";
  const parts = [];
  if (data.flow && FLOW_LABELS[data.flow]) parts.push(FLOW_LABELS[data.flow]);
  if (data.ticket_code) parts.push("تیکت " + data.ticket_code);
  if (data.meta && data.meta.sources && data.meta.sources.length)
    parts.push("منبع: " + data.meta.sources[0]);
  for (const p of parts) {
    const t = document.createElement("span");
    t.className = "tag";
    t.textContent = p;
    meta.appendChild(t);
  }
  if (parts.length) container.appendChild(meta);
}

function typing() {
  const div = document.createElement("div");
  div.className = "msg bot";
  div.innerHTML = '<span class="typing"><i></i><i></i><i></i></span>';
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
  return div;
}

let busy = false;
async function send(text) {
  text = (text || "").trim();
  if (!text || busy) return;
  busy = true;
  bubble("user", text);
  chips.style.display = "none";
  const t = typing();
  try {
    const res = await fetch("/api/chat/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session, message: text }),
    });
    const data = await res.json();
    t.remove();
    const b = bubble("bot", data.reply || "خطایی رخ داد.");
    addMeta(b.parentElement ? b : b, data);
  } catch (e) {
    t.remove();
    bubble("bot", "ارتباط با سرور برقرار نشد؛ آیا Django در حال اجراست؟");
  }
  busy = false;
  input.focus();
}

composer.addEventListener("submit", (e) => {
  e.preventDefault();
  send(input.value);
  input.value = "";
});

chips.addEventListener("click", (e) => {
  if (e.target.dataset.q) send(e.target.dataset.q);
});

resetBtn.addEventListener("click", async () => {
  await fetch("/api/reset/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session }),
  });
  chat.innerHTML = "";
  chips.style.display = "";
  bubble("bot", WELCOME);
});

bubble("bot", WELCOME);
