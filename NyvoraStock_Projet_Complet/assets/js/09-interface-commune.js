/* NyvoraStock — interface-commune
   Toasts, modales, confirmations, spinners, champs mot de passe.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function toast(msg, isErr, duree){
  const root = document.getElementById("toastRoot");
  root.innerHTML = `<div class="toast ${isErr?'err':''}">${ic('check')}${msg}</div>`;
  clearTimeout(window.__toastT);
  window.__toastT = setTimeout(()=>root.innerHTML="", duree || 2600);
}
function openModal(html){
  document.getElementById("modalRoot").innerHTML = `<div class="modal-bg" id="modalBg"><div class="modal">${html}</div></div>`;
  document.getElementById("modalBg").addEventListener("click", e=>{ if(e.target.id==="modalBg") closeModal(); });
  wirePasswordToggles(document.getElementById("modalRoot"));
}
function closeModal(){ document.getElementById("modalRoot").innerHTML=""; }

/* ---------- Boite de confirmation personnalisee -------------------------
   Remplace le confirm() natif du navigateur (qui affiche l'adresse/le port
   du serveur, ex. "127.0.0.1:8000 dit"). Retourne une Promise<boolean>,
   a utiliser avec await : if(!(await customConfirm("Message ?"))) return;
   opts: { title, confirmLabel, cancelLabel, tone: "danger"|"warning"|"neutral" } */
function customConfirm(message, opts={}){
  const tone = opts.tone || "danger";
  const icone = tone==="danger" ? ic('trash') : tone==="warning" ? ic('bell') : ic('check');
  const titre = opts.title || (tone==="danger" ? "Confirmer la suppression" : "Confirmation requise");
  const labelOk = opts.confirmLabel || (tone==="danger" ? "Supprimer" : "Confirmer");
  const labelAnnuler = opts.cancelLabel || "Annuler";
  const btnClass = tone==="danger" ? "btn-red" : "btn-primary";
  return new Promise(resolve=>{
    const root = document.getElementById("confirmRoot");
    root.innerHTML = `
      <div class="confirm-overlay" id="confirmOverlay">
        <div class="confirm-box" role="alertdialog" aria-modal="true" aria-labelledby="confirmTitle">
          <div class="confirm-icon ${tone}">${icone}</div>
          <h3 class="confirm-title" id="confirmTitle">${esc(titre)}</h3>
          <p class="confirm-msg">${esc(message)}</p>
          <div class="confirm-actions">
            <button class="btn btn-outline" id="confirmBtnCancel">${esc(labelAnnuler)}</button>
            <button class="btn ${btnClass}" id="confirmBtnOk">${esc(labelOk)}</button>
          </div>
        </div>
      </div>`;
    const finir = (val)=>{
      root.innerHTML = "";
      document.removeEventListener("keydown", surTouche);
      resolve(val);
    };
    const surTouche = (e)=>{
      if(e.key==="Escape") finir(false);
      if(e.key==="Enter") finir(true);
    };
    document.addEventListener("keydown", surTouche);
    document.getElementById("confirmOverlay").addEventListener("click", e=>{
      if(e.target.id==="confirmOverlay") finir(false);
    });
    document.getElementById("confirmBtnCancel").onclick = ()=>finir(false);
    const btnOk = document.getElementById("confirmBtnOk");
    btnOk.onclick = ()=>finir(true);
    btnOk.focus();
  });
}

/* ---------- Overlay de changement de langue ------------------------------
   Petit ecran (dans le style du splash de demarrage) affiche pendant le
   temps que l'interface se retraduit, pour un retour visuel clair. */
const LANG_SWITCH_LOGO_SVG = `<svg viewBox="0 0 120 100" xmlns="http://www.w3.org/2000/svg"><path d="M60 6 L112 50 L90 50 L60 24 L30 50 L8 50 Z" fill="#5B93DB"/><path d="M60 32 L112 76 L90 76 L60 50 L30 76 L8 76 Z" fill="#173A63"/><path d="M60 58 L92 86 L78 86 L60 70 L42 86 L28 86 Z" fill="#17B6A7"/></svg>`;
const LANG_SWITCH_MESSAGES = { fr: "Passage en français...", en: "Switching to English..." };

function showLangSwitchOverlay(langCode){
  const overlay = document.getElementById("langSwitchOverlay");
  if(!overlay) return;
  const message = LANG_SWITCH_MESSAGES[langCode] || "Changement de langue...";
  overlay.innerHTML = `
    <div class="lang-switch-box">
      <div class="lang-switch-logo">${LANG_SWITCH_LOGO_SVG}</div>
      <div class="lang-switch-text">${spinnerHTML(0.95,'#fff')}<span>${esc(message)}</span></div>
    </div>`;
  requestAnimationFrame(()=>overlay.classList.add("lso-show"));
}
function hideLangSwitchOverlay(){
  const overlay = document.getElementById("langSwitchOverlay");
  if(!overlay) return;
  overlay.classList.remove("lso-show");
  setTimeout(()=>{ overlay.innerHTML = ""; }, 400);
}

/* ---------- Spinner de chargement reutilisable -----------------------------
   Utilise partout ou l'application attend une reponse du serveur : lecture/
   envoi d'emails, chargement de listes, generation IA, tests de connexion...
   Anneau bleu en degrade (voir .spinner dans nyvorastock.css). sizeEm controle la
   taille (1 = taille de reference) ; color (ex. "#fff") : version blanche, pour un fond colore. */
function spinnerHTML(sizeEm, color){
  return `<span class="spinner${color ? " spinner-clair" : ""}" style="font-size:${sizeEm || 1}rem;" aria-hidden="true"></span>`;
}

// Bloc de chargement centre, pour remplacer le contenu d'un panneau le temps
// d'une synchronisation (boite de reception, comptes, historique, analyse IA...).
function loadingBlockHTML(texte){
  return `<div class="loading-block">${spinnerHTML(1.3)}<div>${esc(texte||"Chargement...")}</div></div>`;
}

// Met un bouton en etat "chargement" (spinner + libelle, desactive le double-clic)
// et renvoie une fonction a appeler pour le restaurer a son etat d'origine, y
// compris en cas d'erreur (a utiliser dans un bloc try/finally).
function boutonChargement(btn, texte){
  if(!btn) return function(){};
  const original = btn.innerHTML;
  const largeurMinOriginale = btn.style.minWidth;
  btn.style.minWidth = btn.offsetWidth + "px";
  btn.disabled = true;
  btn.classList.add("btn-loading");
  btn.innerHTML = `${spinnerHTML(0.45)}${texte? ' '+esc(texte) : ''}`;
  return function restaurer(){
    btn.disabled = false;
    btn.classList.remove("btn-loading");
    btn.style.minWidth = largeurMinOriginale;
    // Si le gestionnaire a lui-meme change le libelle entre-temps (ex. "Copié !"), on le garde.
    if(btn.querySelector(".spinner")) btn.innerHTML = original;
  };
}

// Spinner automatique : tant qu'un gestionnaire de clic asynchrone branche sur un bouton
// n'a pas fini (au-dela de 200 ms), ce bouton tourne. En pause pendant une confirmation.
function suivreChargementBouton(btn, promesse){
  let restaurer = null, fini = false;
  const verifier = ()=>{
    if(fini) return;
    if(document.getElementById("confirmOverlay")){
      if(restaurer){ restaurer(); restaurer = null; }
    } else if(!restaurer && btn.isConnected && !btn.disabled){
      restaurer = boutonChargement(btn);
    }
    setTimeout(verifier, 150);
  };
  setTimeout(verifier, 200);
  const terminer = ()=>{ fini = true; if(restaurer) restaurer(); };
  promesse.then(terminer, terminer);
}
(function(){
  const enveloppes = new WeakMap();
  const ajouter = EventTarget.prototype.addEventListener;
  const retirer = EventTarget.prototype.removeEventListener;
  const envelopper = fn=>{
    if(typeof fn !== "function") return fn;
    if(!enveloppes.has(fn)){
      enveloppes.set(fn, function(e){
        const cible = e && e.currentTarget;
        const resultat = fn.apply(this, arguments);
        if(resultat && typeof resultat.then === "function" && cible instanceof Element && cible.matches("button, .btn")){
          suivreChargementBouton(cible, resultat);
        }
        return resultat;
      });
    }
    return enveloppes.get(fn);
  };
  EventTarget.prototype.addEventListener = function(type, fn, options){
    return ajouter.call(this, type, type === "click" ? envelopper(fn) : fn, options);
  };
  EventTarget.prototype.removeEventListener = function(type, fn, options){
    return retirer.call(this, type, (type === "click" && enveloppes.get(fn)) || fn, options);
  };
})();

// Ajoute un bouton "oeil" a cote de chaque champ mot de passe pour en afficher/masquer la saisie.
function wirePasswordToggles(root){
  root = root || document;
  root.querySelectorAll('input[type="password"]').forEach(inp=>{
    if(inp.dataset.pwWired) return;
    inp.dataset.pwWired = "1";
    const wrap = document.createElement("div");
    wrap.className = "pw-wrap";
    inp.parentNode.insertBefore(wrap, inp);
    wrap.appendChild(inp);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pw-toggle";
    btn.title = "Afficher le mot de passe";
    btn.innerHTML = ic('eye');
    btn.addEventListener("click", ()=>{
      const show = inp.type === "password";
      inp.type = show ? "text" : "password";
      btn.title = show ? "Masquer le mot de passe" : "Afficher le mot de passe";
      btn.innerHTML = show ? ic('eyeOff') : ic('eye');
    });
    wrap.appendChild(btn);
  });
}
function esc(s){ return (s??"").toString().replace(/[&<>"']/g, m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m])); }

/* =========================================================
   VUES
========================================================= */
