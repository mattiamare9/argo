// Sostituisce la tendina della lingua di keycloak.v2 con una pill IT | EN (link normali:
// senza JavaScript resta la tendina originale).
document.addEventListener("DOMContentLoaded", () => {
  const select = document.getElementById("login-select-toggle");
  if (!select) return;
  const nav = document.createElement("nav");
  nav.className = "argo-lang";
  nav.setAttribute("aria-label", select.getAttribute("aria-label") || "Lingua");
  const links = [...select.options].map((o) => {
    const a = document.createElement("a");
    a.href = o.value;
    a.lang =
      new URL(o.value, location.href).searchParams.get("kc_locale") || "";
    a.textContent = (a.lang || o.text.trim()).toUpperCase();
    a.title = o.text.trim();
    if (o.selected) a.setAttribute("aria-current", "true");
    return a;
  });
  links.sort((x, y) => (y.lang === "it") - (x.lang === "it")); // italiano per primo
  nav.append(...links);
  select.closest(".pf-v5-c-form-control").replaceWith(nav);
});

// Prima pagina: la passkey (senza scrivere l'email) è la via principale, l'email l'alternativa.
document.addEventListener("DOMContentLoaded", () => {
  const passkey = document.querySelector("a#authenticateWebAuthnButton");
  const form = document.getElementById("kc-form-login");
  const next = document.getElementById("kc-login");
  if (!passkey || !form || !next) return;
  const it = (document.documentElement.lang || "it").startsWith("it");
  const oldBox = passkey.parentElement;
  const box = document.createElement("div");
  box.className = "argo-passkey";
  const or = document.createElement("p");
  or.className = "argo-or";
  or.textContent = it ? "oppure con l'email" : "or with your email";
  box.append(passkey, or);
  form.before(box);
  if (!oldBox.textContent.trim()) oldBox.remove();
  passkey.classList.replace("pf-m-secondary", "pf-m-primary");
  next.classList.replace("pf-m-primary", "pf-m-secondary");
  next.textContent = it ? "Continua" : "Continue";
  document.getElementById("username")?.removeAttribute("autofocus");
});

// Dopo l'email la richiesta della passkey parte da sola; dopo un errore (annullata) resta il
// bottone, per non riaprirla in loop.
window.addEventListener("load", () => {
  const button = document.querySelector("button#authenticateWebAuthnButton");
  if (button && !document.querySelector(".pf-v5-c-alert.pf-m-danger")) button.click();
});

// "Cookie non trovato" (pagina di login rimasta aperta dopo la chiusura del browser): si torna
// all'app, che riavvia il login. Una sola volta per minuto: con i cookie bloccati non va in loop.
document.addEventListener("DOMContentLoaded", () => {
  const back = document.querySelector("a#backToApplication[data-argo-auto]");
  if (!back) return;
  try {
    const last = Number(sessionStorage.getItem("argoCookieRetry") || 0);
    if (Date.now() - last < 60000) return;
    sessionStorage.setItem("argoCookieRetry", String(Date.now()));
  } catch {
    return; // storage bloccato = cookie bloccati: resta il messaggio
  }
  location.replace(back.href);
});
