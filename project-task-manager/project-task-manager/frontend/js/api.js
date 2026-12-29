// api.js – i vetmi vend ku bëhen thirrjet fetch() drejt backend-it,
// plus disa funksione ndihmëse të përbashkëta për të gjitha faqet.

const isLocal = ["localhost", "127.0.0.1"].includes(window.location.hostname);
// Lokalisht përdorim të njëjtin host si faqja (localhost ose 127.0.0.1), që cookie-ja e sesionit të dërgohet
const API_URL = isLocal
  ? `http://${window.location.hostname}:8000/api`
  : "https://taskmanager-l5ms.onrender.com/api";
  

const STATUS_LABELS = {
  TODO: "Për t’u bërë",
  IN_PROGRESS: "Në progres",
  DONE: "Përfunduar",
};

const PRIORITY_LABELS = {
  LOW: "E ulët",
  MEDIUM: "Mesatare",
  HIGH: "E lartë",
};

// ---------- Thirrja kryesore drejt API-së ----------
async function apiRequest(path, options = {}) {
  // Token-i ruhet në cookie HttpOnly që e vendos serveri; JavaScript nuk e shikon kurrë.
  // credentials: "include" e bën shfletuesin ta dërgojë cookie-n me çdo kërkesë.
  const headers = { "Content-Type": "application/json" };

  let response;
  try {
    response = await fetch(API_URL + path, { ...options, headers, credentials: "include" });
  } catch (error) {
    throw new Error("Nuk u lidh me serverin. Kontrollo që backend-i është i ndezur.");
  }

  // Token i skaduar ose i pavlefshëm: kthehu te login (jo për /auth/, që mesazhi të shfaqet te forma)
  if (response.status === 401 && !path.startsWith("/auth/")) {
    window.location.href = "login.html";
    return;
  }

  if (response.status === 204) return null;

  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.message || "Gabim i panjohur");
  return data;
}

// ---------- Sesioni ----------
// Pyet serverin nëse cookie-ja e sesionit është ende e vlefshme (true/false)
async function hasValidSession() {
  try {
    const response = await fetch(API_URL + "/auth/me", { credentials: "include" });
    return response.ok;
  } catch (error) {
    return false;
  }
}

// Faqja fshihet derisa serveri ta konfirmojë sesionin, që pa kyçje të mos shfaqet përmbajtja e saj
async function requireLogin() {
  document.documentElement.style.visibility = "hidden";
  if (await hasValidSession()) {
    document.documentElement.style.visibility = "";
    initNotifications();
  } else {
    window.location.replace("login.html");
  }
}

// Çkyçja: serveri revokon token-in dhe e fshin cookie-n, pastaj kthehemi te login
async function logout() {
  try {
    await fetch(API_URL + "/auth/logout", { method: "POST", credentials: "include" });
  } catch (error) {
    // edhe nëse serveri nuk përgjigjet, e çojmë përdoruesin te faqja e kyçjes
  }
  window.location.href = "login.html";
}

// ---------- Ndihmëse për UI ----------
// Krijon element me tekst të sigurt (textContent, jo innerHTML)
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// Gjendjet e listave: "loading", "empty", "error" ose "none" (e fshehur)
function setState(box, type, message, onRetry) {
  box.textContent = "";
  if (type === "none") {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.className = "state state-" + type;
  box.appendChild(el("p", null, message));
  if (type === "error" && onRetry) {
    const retry = el("button", "btn btn-light btn-small", "Provo përsëri");
    retry.type = "button";
    retry.addEventListener("click", onRetry);
    box.appendChild(retry);
  }
}

// Mesazh mbi forma: kind = "error" ose "success"
function showMessage(box, text, kind) {
  if (!text) {
    box.hidden = true;
    box.textContent = "";
    return;
  }
  box.textContent = text;
  box.className = "message message-" + kind;
  box.hidden = false;
}

function formatDate(value) {
  if (!value) return "";
  const [year, month, day] = String(value).slice(0, 10).split("-");
  return `${day}.${month}.${year}`;
}

// Datat vijnë si YYYY-MM-DD, prandaj krahasohen si tekst me datën e sotme lokale (formati "sv-SE" jep po këtë format)
function isPast(value) {
  return String(value).slice(0, 10) < new Date().toLocaleDateString("sv-SE");
}

// ---------- Njoftimet (zilja në shiritin e sipërm) ----------
function initNotifications() {
  const nav = document.querySelector(".topbar nav");
  if (!nav) return;

  const box = el("div", "notif");
  const bell = el("button", "btn btn-light btn-small notif-bell", "Njoftime");
  bell.type = "button";
  bell.id = "notif-bell";
  bell.setAttribute("aria-expanded", "false");
  const badge = el("span", "notif-badge");
  badge.hidden = true;
  bell.appendChild(badge);

  const panel = el("div", "notif-panel");
  panel.hidden = true;
  const head = el("div", "notif-head");
  head.appendChild(el("strong", null, "Njoftimet"));
  const readAll = el("button", "btn btn-light btn-small", "Shëno të gjitha si të lexuara");
  readAll.type = "button";
  head.appendChild(readAll);
  const list = el("ul", "notif-list");
  panel.append(head, list);
  box.append(bell, panel);
  nav.insertBefore(box, document.getElementById("logout-btn"));

  async function open(item) {
    try {
      if (!item.is_read) await apiRequest(`/notifications/${item.id}/read`, { method: "POST" });
    } catch (error) {
      // edhe nëse shënimi dështon, detyra duhet të hapet
    }
    window.location.href = `tasks.html?project=${item.project_id}&task=${item.task_id}`;
  }

  async function refresh() {
    try {
      const data = await apiRequest("/notifications");
      if (!data) return;
      badge.textContent = data.unread_count > 99 ? "99+" : data.unread_count;
      badge.hidden = data.unread_count === 0;
      readAll.hidden = data.unread_count === 0;
      list.textContent = "";
      if (data.items.length === 0) {
        list.appendChild(el("li", "notif-empty", "Nuk keni njoftime."));
        return;
      }
      data.items.forEach((item) => {
        const row = el("li");
        const button = el("button", item.is_read ? "notif-item" : "notif-item notif-unread");
        button.type = "button";
        button.appendChild(el("span", null, item.message));
        button.appendChild(el("small", null, formatDate(item.created_at)));
        button.addEventListener("click", () => open(item));
        row.appendChild(button);
        list.appendChild(row);
      });
    } catch (error) {
      list.textContent = "";
      list.appendChild(el("li", "notif-empty", "Njoftimet nuk u ngarkuan."));
    }
  }

  function setOpen(value) {
    panel.hidden = !value;
    bell.setAttribute("aria-expanded", String(value));
    if (value) refresh();
  }
  bell.addEventListener("click", () => setOpen(panel.hidden));
  document.addEventListener("click", (event) => {
    if (!box.contains(event.target)) setOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") setOpen(false);
  });
  readAll.addEventListener("click", async (event) => {
    event.stopPropagation();
    try {
      await apiRequest("/notifications/read-all", { method: "POST" });
    } finally {
      refresh();
    }
  });

  refresh();
  // Rifreskim çdo minutë, vetëm kur faqja është e dukshme
  setInterval(() => {
    if (!document.hidden) refresh();
  }, 60000);
}
