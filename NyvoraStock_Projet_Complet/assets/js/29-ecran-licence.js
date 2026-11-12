/* NyvoraStock — ecran-licence
   Ecran d'activation de licence et empreinte machine.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function showLogin(message){
  document.getElementById("appRoot").classList.add("hidden");
  document.getElementById("loginScreen").classList.remove("hidden");
  initLoginParticles();
  renderLoginCard("login", {message});
}

// L'adresse du serveur se règle désormais depuis Paramètres → Général
// (et non plus sur l'écran de connexion) : voir applyServerHostChange()
// et le champ #cfg-server-host dans view_parametres_general().
function applyServerHostChange(saisie){
  setServerHost(saisie);
  API_BASE = "http://" + getServerHost() + "/api";
  toast("Adresse du serveur mise à jour : " + getServerHost());
  // Retente immédiatement la connexion avec la nouvelle adresse.
  // init() est asynchrone : sans .catch(), un échec produisait un rejet de promesse
  // non géré (erreur silencieuse dans la console, aucun retour à l'utilisateur).
  if(typeof init === "function"){
    Promise.resolve(init()).catch(e=>toast(e.message || "Connexion au serveur impossible.", true));
  }
}
function hideLogin(){
  document.getElementById("loginScreen").classList.add("hidden");
  document.getElementById("appRoot").classList.remove("hidden");
}

/* =========================================================
   LICENCE — écran plein écran d'activation / expiration, sur le modèle
   des fenêtres d'activation Windows/Office ("Enter your product key") :
   fenêtre blanche/claire épurée, illustration, un seul champ, liens
   discrets en dessous plutôt que de gros boutons colorés.
   (bloque tout accès à l'application tant qu'aucune licence active
   n'est enregistrée côté serveur — voir aussi licence.py / server.py)
========================================================= */
let licenceEcranEtat = null;
let licenceEcranInfo = {}; // reponse 402 complete : code et motif (licence de CE poste, du serveur, navigateur...)

// Longueur du contenu utile d'une clé (sans le prefixe "NYVR-" ni les
// tirets de separation) : doit correspondre exactement a ce que licence.py
// produit (TAILLE_PAYLOAD + TAILLE_SIGNATURE encodes en base32). Si le
// format de cle change cote serveur, cette valeur doit changer ici aussi.
const LICENCE_LONGUEUR_CONTENU = 29;

// Formate la saisie au fur et à mesure : majuscules, groupes de 4 caractères
// séparés par des tirets, préfixe NYVR- ajouté automatiquement. Conserve la
// position du curseur au bon endroit (corrige le bug où le curseur sautait
// systématiquement à la fin du champ à chaque frappe, empêchant de corriger
// une faute au milieu de la clé).
function formatterSaisieLicence(valeur, positionCurseur){
  const avantCurseurBrut = valeur.slice(0, positionCurseur).toUpperCase().replace(/[^A-Z0-9]/g, "");
  let brutComplet = valeur.toUpperCase().replace(/[^A-Z0-9]/g, "");
  let nbCaracteresUtilesAvantCurseur = avantCurseurBrut.length;
  // On retire TOUTES les repetitions du prefixe "NYVR" en debut de saisie
  // (avec une boucle, pas juste une fois) : comme ce prefixe est deja
  // affiche automatiquement, un utilisateur qui le retape lui-meme
  // lettre par lettre (au lieu de coller la cle en un bloc) finit par
  // avoir "NYVR" en double dans la valeur du champ a chaque frappe ; ne
  // le retirer qu'une fois laissait alors un second "NYVR" en place, qui
  // se faisait perpetuellement reprefixer -> "NYVR-NYVR-..." qui ne
  // s'arretait jamais. En le retirant en boucle, la saisie se corrige
  // d'elle-meme des la frappe suivante.
  while(brutComplet.startsWith("NYVR")){
    brutComplet = brutComplet.slice(4);
    nbCaracteresUtilesAvantCurseur = Math.max(0, nbCaracteresUtilesAvantCurseur - 4);
  }
  brutComplet = brutComplet.slice(0, LICENCE_LONGUEUR_CONTENU);
  nbCaracteresUtilesAvantCurseur = Math.min(nbCaracteresUtilesAvantCurseur, brutComplet.length);
  if(!brutComplet) return {texte: "", curseur: 0};
  const groupes = [];
  for(let i=0; i<brutComplet.length; i+=4) groupes.push(brutComplet.slice(i, i+4));
  const texte = "NYVR-" + groupes.join("-");
  // Position finale = prefixe "NYVR-" + caracteres utiles + un tiret pour
  // chaque groupe de 4 deja complet avant le curseur.
  const nbTiretsAvantCurseur = Math.floor(Math.max(0, nbCaracteresUtilesAvantCurseur - 1) / 4);
  const curseur = 5 + nbCaracteresUtilesAvantCurseur + nbTiretsAvantCurseur;
  return {texte, curseur};
}

// Copie une valeur dans le presse-papier, avec repli si l'API clipboard
// n'est pas disponible (contexte non securise / vieux navigateur).
async function copierPressePapier(texte){
  try{
    await navigator.clipboard.writeText(texte);
    return true;
  }catch(e){
    try{
      const zone = document.createElement("textarea");
      zone.value = texte; zone.style.position = "fixed"; zone.style.opacity = "0";
      document.body.appendChild(zone); zone.focus(); zone.select();
      document.execCommand("copy");
      document.body.removeChild(zone);
      return true;
    }catch(e2){ return false; }
  }
}

// Recupere l'empreinte de cette machine (voir /api/licence/empreinte, route
// publique meme sans licence active) et l'injecte dans un conteneur donne,
// avec un bouton "Copier". `conteneurId` doit contenir un element
// #<conteneurId>-valeur et #<conteneurId>-copier une fois le HTML statique
// pose (voir gabaritEmpreinteHTML).
function gabaritEmpreinteHTML(idBase, texteIntro){
  return `<div class="licence-empreinte-box">
    <div class="lbl">${esc(texteIntro)}</div>
    <div class="licence-empreinte-row">
      <span class="licence-empreinte-valeur" id="${idBase}-valeur">…</span>
      <button type="button" class="link-style" id="${idBase}-copier">Copier</button>
    </div>
  </div>`;
}

async function initialiserBlocEmpreinte(idBase){
  const valeurEl = document.getElementById(idBase + "-valeur");
  const copierBtn = document.getElementById(idBase + "-copier");
  if(!valeurEl) return;
  let empreinte = "";
  try{
    const res = await fetch(API_BASE + "/licence/empreinte");
    const data = await res.json();
    empreinte = data.empreinte || "";
    valeurEl.textContent = empreinte || "Indisponible";
  }catch(e){
    valeurEl.textContent = "Indisponible";
  }
  copierBtn?.addEventListener("click", async ()=>{
    if(!empreinte) return;
    const ok = await copierPressePapier(empreinte);
    copierBtn.textContent = ok ? "Copié !" : "Échec";
    setTimeout(()=>{ copierBtn.textContent = "Copier"; }, 1600);
  });
}

function fermerApplication(){
  // Application de bureau (lancée via launcher.py / l'exécutable NyvoraStock) :
  // un vrai pont JS <-> Python est exposé par pywebview, on peut fermer la
  // fenêtre proprement depuis ici (voir launcher.py, classe LauncherAPI).
  if(window.pywebview && window.pywebview.api && window.pywebview.api.fermer){
    window.pywebview.api.fermer();
    return;
  }
  // Frontend ouvert dans un navigateur classique (double-clic sur frontend.html,
  // serveur lancé séparément avec `python server.py`) : un script ne peut fermer
  // un onglet que s'il l'a lui-même ouvert. On tente quand même, et on retombe
  // sur un message clair si le navigateur bloque la fermeture.
  window.close();
  setTimeout(()=>{
    document.querySelectorAll("[data-role='licence-fermer']").forEach(b=>{
      b.textContent = "Vous pouvez fermer cette fenêtre ou cet onglet";
    });
  }, 300);
}

function showLicenceScreen(etat, info){
  licenceEcranEtat = etat || {statut:"absente", illimitee:false, joursRestants:0, dateExpiration:null, cleMasquee:null};
  licenceEcranInfo = info || {};
  document.getElementById("bandeauLicenceProche")?.remove();
  document.getElementById("appRoot").classList.add("hidden");
  document.getElementById("loginScreen").classList.add("hidden");
  document.getElementById("licenceScreen").classList.remove("hidden");
  renderLicenceCard();
}

function hideLicenceScreen(){
  document.getElementById("licenceScreen").classList.add("hidden");
}

// Petite illustration originale (carte de clé + loupe), dans les couleurs
// de la marque NyvoraStock — pas une reprise de l'iconographie Microsoft.
function svgIllustrationLicence(){
  return `<svg viewBox="0 0 170 116" width="150" height="96" fill="none" xmlns="http://www.w3.org/2000/svg">
    <rect x="8" y="18" width="112" height="70" rx="9" fill="var(--tint-gray)" stroke="var(--border)" stroke-width="1.5"/>
    <rect x="24" y="38" width="54" height="6" rx="3" fill="var(--border)"/>
    <rect x="24" y="52" width="72" height="6" rx="3" fill="var(--border)"/>
    <rect x="24" y="66" width="42" height="6" rx="3" fill="var(--border)"/>
    <circle cx="118" cy="80" r="32" fill="var(--card)" stroke="#5B93DB" stroke-width="4.5"/>
    <path d="M108 78v-9a10 10 0 0 1 20 0v9" stroke="#173A63" stroke-width="4.5" fill="none" stroke-linecap="round"/>
    <rect x="102" y="78" width="32" height="24" rx="5" fill="#173A63"/>
    <circle cx="118" cy="88" r="3.6" fill="#5B93DB"/>
    <rect x="116.3" y="89.5" width="3.4" height="7" rx="1.7" fill="#5B93DB"/>
  </svg>`;
}

const MARQUE_LICENCE = `<div class="licence-brand-row">
        <svg viewBox="0 0 120 100" xmlns="http://www.w3.org/2000/svg"><path d="M60 6 L112 50 L90 50 L60 24 L30 50 L8 50 Z" fill="#5B93DB"/><path d="M60 32 L112 76 L90 76 L60 50 L30 76 L8 76 Z" fill="#173A63"/><path d="M60 58 L92 86 L78 86 L60 70 L42 86 L28 86 Z" fill="#17B6A7"/></svg>
        <span class="name">NyvoraStock</span>
      </div>`;

// Ecran sans saisie de cle : la licence en cause est celle du Poste Serveur, ou l'acces
// se fait depuis un navigateur web, qui ne peut pas porter sa propre cle de licence.
function renderLicenceBlocage(card, code){
  const serveur = code === "LICENCE_SERVEUR_INVALIDE";
  card.innerHTML = `
    <div class="licence-window-topbar">
      <button class="licence-window-close" data-role="licence-fermer" title="Fermer l'application">${ic('close')}</button>
    </div>
    <div class="licence-window-body">
      ${MARQUE_LICENCE}
      <h2>${serveur ? "Licence du Poste Serveur à renouveler" : "Accès réservé aux postes NyvoraStock"}</h2>
      <p class="licence-note avertissement">${serveur
        ? "La licence du Poste Serveur a expiré ou n'est pas activée : NyvoraStock est suspendu sur tous les ordinateurs du réseau. Le renouvellement se fait sur le Poste Serveur, dans Paramètres > Licence."
        : "Chaque ordinateur doit utiliser l'application NyvoraStock Client avec sa propre clé de licence : l'accès depuis un navigateur web n'est pas autorisé."}</p>
      <div class="licence-illustration">${svgIllustrationLicence()}</div>
      ${serveur ? `<div class="licence-primary-row"><button class="btn btn-primary" id="licence-reessayer-btn">${ic('refresh')}Réessayer</button></div>` : ""}
      <div class="licence-links">
        <button type="button" class="link-style" data-role="licence-fermer">Fermer l'application</button>
      </div>
    </div>`;
  document.getElementById("licence-reessayer-btn")?.addEventListener("click", ()=>{ hideLicenceScreen(); init(); });
  document.querySelectorAll("[data-role='licence-fermer']").forEach(b=>b.addEventListener("click", fermerApplication));
}

function renderLicenceCard(){
  const card = document.getElementById("licenceCard");
  const etat = licenceEcranEtat || {};
  const code = licenceEcranInfo.code || "";
  if(code === "LICENCE_SERVEUR_INVALIDE" || code === "LICENCE_POSTE_NAVIGATEUR"){
    renderLicenceBlocage(card, code);
    return;
  }
  // Une cle par ordinateur : sur un Poste Client, cet ecran active la cle de CE poste.
  const poste = etat.portee === "poste" || code.startsWith("LICENCE_POSTE");
  const expiree = etat.statut === "expiree";
  const motifServeur = ["LICENCE_POSTE_INVALIDE", "LICENCE_POSTE_DEJA_UTILISEE", "LICENCE_POSTE_EXPIREE"].includes(code) ? licenceEcranInfo.detail : "";
  const note = motifServeur || (poste
    ? (expiree
        ? `La licence de cet ordinateur a expiré${etat.dateExpiration ? " le " + fmtDateLongue(etat.dateExpiration) : ""}. Entrez une nouvelle clé pour ce poste.`
        : "Chaque ordinateur du réseau utilise sa propre clé de licence, avec sa propre durée. Entrez la clé de cet ordinateur pour continuer.")
    : (expiree
        ? `Votre licence a expiré${etat.dateExpiration ? " le " + fmtDateLongue(etat.dateExpiration) : ""}. Entrez une nouvelle clé pour continuer à utiliser NyvoraStock.`
        : "Cette copie de NyvoraStock doit être activée avant utilisation."));
  const avertissement = expiree || !!motifServeur;
  card.innerHTML = `
    <div class="licence-window-topbar">
      <button class="licence-window-close" id="licence-close-x" data-role="licence-fermer" title="Fermer l'application">${ic('close')}</button>
    </div>
    <div class="licence-window-body">
      ${MARQUE_LICENCE}
      <h2>${poste ? "Activez la licence de cet ordinateur" : "Entrez votre clé de licence"}</h2>
      <p class="licence-note${avertissement ? " avertissement" : ""}">${esc(note)}</p>
      <div class="licence-illustration">${svgIllustrationLicence()}</div>
      <div class="licence-field-row">
        <label for="licence-input">Clé de licence NyvoraStock :</label>
        <input id="licence-input" class="licence-input" type="text" placeholder="NYVR-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-X" autocomplete="off" maxlength="41" spellcheck="false">
        <div id="licence-error"></div>
        <div id="licence-success"></div>
      </div>
      <div class="licence-primary-row">
        <button class="btn btn-primary" id="licence-activer-btn">${ic('unlock')}Activer</button>
      </div>
      <div class="licence-links">
        <button type="button" class="link-style" id="licence-exemple-btn">Voir un exemple de clé</button>
        <div id="licence-exemple-texte" class="licence-exemple-texte hidden">Exemple : NYVR-8K2M-P9QT-3XZR-Q7WT-2MXP-9ZKQ-R5TN-A</div>
        <button type="button" class="link-style" data-role="licence-fermer">Fermer l'application</button>
      </div>
      ${gabaritEmpreinteHTML("licence-ecran-empreinte", poste
        ? "Pas encore de clé pour cet ordinateur ? Envoyez son empreinte à votre fournisseur :"
        : "Pas encore de clé ? Envoyez cette empreinte à votre fournisseur :")}
    </div>`;
  initialiserBlocEmpreinte("licence-ecran-empreinte");
  const input = document.getElementById("licence-input");
  input.addEventListener("input", e=>{
    const {texte, curseur} = formatterSaisieLicence(e.target.value, e.target.selectionStart ?? e.target.value.length);
    e.target.value = texte;
    try{ e.target.setSelectionRange(curseur, curseur); }catch(err){}
  });
  input.addEventListener("keydown", e=>{ if(e.key==="Enter") doActiverLicenceEcran(); });
  document.getElementById("licence-activer-btn").addEventListener("click", doActiverLicenceEcran);
  document.getElementById("licence-exemple-btn").addEventListener("click", ()=>{
    document.getElementById("licence-exemple-texte").classList.toggle("hidden");
  });
  document.querySelectorAll("[data-role='licence-fermer']").forEach(b=>b.addEventListener("click", fermerApplication));
  setTimeout(()=>input.focus(), 50);
}

async function doActiverLicenceEcran(){
  const input = document.getElementById("licence-input");
  const errBox = document.getElementById("licence-error");
  const okBox = document.getElementById("licence-success");
  const btn = document.getElementById("licence-activer-btn");
  if(btn.disabled) return;
  errBox.textContent = ""; okBox.textContent = "";
  const cle = (input.value || "").trim();
  if(!cle){ errBox.textContent = "Merci de saisir une clé de licence."; return; }
  const restaurer = boutonChargement(btn, "Activation...");
  try{
    const res = await fetch(API_BASE + "/licence/activer", {
      method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({cle}),
    });
    const data = await res.json().catch(()=>({}));
    if(!res.ok){
      errBox.textContent = data.detail || "Cette clé de licence est invalide.";
      restaurer();
      return;
    }
    okBox.textContent = LANG==="en"
      ? (data.illimitee ? "Unlimited license activated successfully." : `License activated successfully: ${data.joursRestants} day(s) left.`)
      : (data.illimitee ? "Licence illimitée activée avec succès." : `Licence activée avec succès : ${data.joursRestants} jour(s) restant(s).`);
    setTimeout(()=>{ hideLicenceScreen(); showLogin(); }, 900);
  }catch(e){
    errBox.textContent = "Impossible de joindre le serveur NyvoraStock.";
    restaurer();
  }
}


// Bandeau discret affiché DANS l'application (pas de blocage) quand la
// licence active arrive bientôt à échéance, pour éviter la coupure surprise
// — comme les rappels d'abonnement de Microsoft 365.
const LICENCE_SEUIL_ALERTE_JOURS = 7;
function verifierBanniereLicenceExpirationProche(etat){
  document.getElementById("bandeauLicenceProche")?.remove();
  if(!etat || etat.illimitee || etat.statut !== "active") return;
  if(typeof etat.joursRestants !== "number" || etat.joursRestants > LICENCE_SEUIL_ALERTE_JOURS) return;
  try{ if(sessionStorage.getItem("licence_banniere_masquee") === String(etat.joursRestants)) return; }catch(e){}
  const b = document.createElement("div");
  b.id = "bandeauLicenceProche";
  b.className = "licence-warning-banner";
  const mot = etat.joursRestants <= 1 ? "aujourd'hui ou demain" : `dans ${etat.joursRestants} jours`;
  b.innerHTML = `${ic('bell')}<span>Votre licence NyvoraStock expire <b>${mot}</b>. Pensez à la renouveler pour ne pas perdre l'accès.</span>
    <button id="bandeauLicenceFermer">Fermer</button>`;
  document.body.prepend(b);
  document.getElementById("bandeauLicenceFermer").addEventListener("click", ()=>{
    b.remove();
    try{ sessionStorage.setItem("licence_banniere_masquee", String(etat.joursRestants)); }catch(e){}
  });
}
