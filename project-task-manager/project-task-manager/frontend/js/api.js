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