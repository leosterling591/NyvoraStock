/* NyvoraStock — authentification
   Ecran de connexion, inscription, mot de passe oublie.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const LOGIN_BRAND = `<div class="login-brand"><div class="mark"><svg viewBox="0 0 120 100" xmlns="http://www.w3.org/2000/svg"><path d="M60 6 L112 50 L90 50 L60 24 L30 50 L8 50 Z" fill="#5B93DB"/><path d="M60 32 L112 76 L90 76 L60 50 L30 76 L8 76 Z" fill="#173A63"/><path d="M60 58 L92 86 L78 86 L60 70 L42 86 L28 86 Z" fill="#17B6A7"/></svg></div><div class="name">Nyvora<b>Stock</b></div></div>`;

function initLoginParticles(){
  const box = document.getElementById("loginParticles");
  if(!box || box.dataset.done) return;
  box.dataset.done = "1";
  const n = 26;
  let html = "";
  for(let i=0;i<n;i++){
    const left = (Math.random()*100).toFixed(1);
    const dur = (14 + Math.random()*16).toFixed(1);
    const delay = (Math.random()*20).toFixed(1);
    const size = (2 + Math.random()*2.5).toFixed(1);
    html += `<span style="left:${left}%;bottom:-10px;width:${size}px;height:${size}px;animation-duration:${dur}s;animation-delay:-${delay}s;"></span>`;
  }
  box.innerHTML = html;
}

/* Creation de compte et mot de passe oublie envoient un code par email : sans Internet
   (verifie par le serveur, qui envoie l'email), ces operations sont bloquees par un
   message dedie. Le formulaire se rouvre tout seul, saisie conservee, au retour du reseau. */
const MOTIFS_SANS_INTERNET = {
  poste:    {etat:"Cet ordinateur n'est connecté à aucun réseau", conseil:"Vérifiez que le Wi-Fi ou le câble réseau de cet ordinateur est bien connecté."},
  internet: {etat:"Aucun accès à Internet détecté", conseil:"Vérifiez que votre réseau (box, Wi-Fi, partage de connexion) a bien accès à Internet."},
  serveur:  {etat:"Poste Serveur NyvoraStock injoignable", conseil:"Vérifiez que le Poste Serveur est allumé et connecté au même réseau que cet ordinateur."},
};
const BANNIERE_INTERNET_RETABLI = `<div class="net-retabli" role="status">${ic('check')}<span>Connexion Internet rétablie. Vous pouvez poursuivre.</span></div>`;
let minuteurInternet = null;
let operationSansInternet = "register";
let brouillonAuth = {};
let reverificationInternetEnCours = false;
let minuteurCoupure = null;

/* Dessine l'une des 4 vues de l'écran de connexion :
   - "login"    : identifiant / mot de passe habituel + liens "mot de passe oublié" / "créer un compte"
   - "forgot"   : demande de réinitialisation de mot de passe (nécessite l'accord d'un administrateur)
   - "register" : demande de création de compte (nécessite l'accord d'un administrateur)
   - "pending"  : accusé de réception après l'envoi d'une demande */
let currentLoginView = "login";
let pendingAuthUsername = ""; // identifiant en attente de vérification par code email (register-code / forgot-code)
function renderLoginCard(view, opts){
  opts = opts || {};
  clearInterval(minuteurInternet);
  currentLoginView = view;
  const card = document.getElementById("loginCard");
  if(view === "login"){
    brouillonAuth = {};
    card.innerHTML = `${LOGIN_BRAND}
      <h3>Connexion</h3>
      <p class="modal-sub">Connecte-toi avec ton identifiant NyvoraStock.</p>
      <div class="field full"><label>Identifiant</label><input id="login-username" type="text" autocomplete="username"></div>
      <div class="field full" style="margin-top:12px;"><label>Mot de passe</label><input id="login-password" type="password" autocomplete="current-password"></div>
      <div id="login-error">${esc(opts.message||"")}</div>
      <button class="btn btn-primary" id="login-submit" style="width:100%;justify-content:center;margin-top:16px;">Se connecter</button>
      <div class="login-links">
        <a id="login-go-forgot">Mot de passe oublié ?</a>
        <a id="login-go-register">Créer un compte</a>
      </div>`;
    document.getElementById("login-submit").addEventListener("click", doLogin);
    document.getElementById("login-password").addEventListener("keydown", e=>{ if(e.key==="Enter") doLogin(); });
    document.getElementById("login-username").addEventListener("keydown", e=>{ if(e.key==="Enter") doLogin(); });
    document.getElementById("login-go-forgot").addEventListener("click", ()=>ouvrirOperationEmail("forgot"));
    document.getElementById("login-go-register").addEventListener("click", ()=>ouvrirOperationEmail("register"));
    setTimeout(()=>document.getElementById("login-username")?.focus(), 50);
  } else if(view === "forgot"){
    card.innerHTML = `${LOGIN_BRAND}
      <div class="login-back" id="login-back">${ic('chev')} Retour à la connexion</div>
      <h3>Mot de passe oublié</h3>
      <p class="modal-sub">Indique ton identifiant et l'adresse email associée à ton compte. Un code de vérification te sera envoyé par email.</p>
      ${opts.retabli ? BANNIERE_INTERNET_RETABLI : ""}
      <div class="field full"><label>Identifiant</label><input id="fp-username" type="text" autocomplete="username"></div>
      <div class="field full" style="margin-top:12px;"><label>Adresse email</label><input id="fp-email" type="email" autocomplete="email"></div>
      <div id="login-error"></div>
      <button class="btn btn-primary" id="fp-submit" style="width:100%;justify-content:center;margin-top:16px;">Recevoir le code par email</button>`;
    document.getElementById("login-back").addEventListener("click", ()=>renderLoginCard("login"));
    document.getElementById("fp-submit").addEventListener("click", doForgotEnvoyerCode);
    document.getElementById("fp-email").addEventListener("keydown", e=>{ if(e.key==="Enter") doForgotEnvoyerCode(); });
    restaurerBrouillonAuth(view);
    setTimeout(()=>document.getElementById("fp-username")?.focus(), 50);
  } else if(view === "forgot-code"){
    card.innerHTML = `${LOGIN_BRAND}
      <div class="login-back" id="login-back">${ic('chev')} Retour à la connexion</div>
      <h3>Vérifie ton email</h3>
      <p class="modal-sub">Si ton identifiant et ton email correspondent à un compte, un code à 6 chiffres vient d'être envoyé par email. Saisis-le et choisis ton nouveau mot de passe (valable 10 minutes).</p>
      <div class="field full"><label>Code de vérification</label><input id="fp-code" type="text" inputmode="numeric" maxlength="6" autocomplete="one-time-code"></div>
      <div class="field full" style="margin-top:12px;"><label>Nouveau mot de passe</label><input id="fp-new" type="password" autocomplete="new-password"></div>
      <div class="field full" style="margin-top:12px;"><label>Confirmer le nouveau mot de passe</label><input id="fp-new2" type="password" autocomplete="new-password"></div>
      <div id="login-error"></div>
      <button class="btn btn-primary" id="fp-code-submit" style="width:100%;justify-content:center;margin-top:16px;">Valider</button>`;
    document.getElementById("login-back").addEventListener("click", ()=>renderLoginCard("login"));
    document.getElementById("fp-code-submit").addEventListener("click", doForgotConfirmer);
    document.getElementById("fp-new2").addEventListener("keydown", e=>{ if(e.key==="Enter") doForgotConfirmer(); });
    setTimeout(()=>document.getElementById("fp-code")?.focus(), 50);
  } else if(view === "register"){
    card.innerHTML = `${LOGIN_BRAND}
      <div class="login-back" id="login-back">${ic('chev')} Retour à la connexion</div>
      <h3>Créer un compte</h3>
      <p class="modal-sub">Un code de vérification te sera envoyé par email. Ton compte sera créé après validation par un administrateur.</p>
      ${opts.retabli ? BANNIERE_INTERNET_RETABLI : ""}
      <div class="field full"><label>Identifiant</label><input id="rg-username" type="text" autocomplete="username"></div>
      <div class="field full" style="margin-top:12px;"><label>Adresse email</label><input id="rg-email" type="email" autocomplete="email"></div>
      <div class="field full" style="margin-top:12px;"><label>Type de compte</label><select id="rg-role">
        <option value="Opérateur">Opérateur</option>
        <option value="Administrateur">Administrateur</option>
      </select></div>
      <div class="field full" style="margin-top:12px;"><label>Mot de passe</label><input id="rg-password" type="password" autocomplete="new-password"></div>
      <div class="field full" style="margin-top:12px;"><label>Confirmer le mot de passe</label><input id="rg-password2" type="password" autocomplete="new-password"></div>
      <div id="login-error"></div>
      <button class="btn btn-primary" id="rg-submit" style="width:100%;justify-content:center;margin-top:16px;">Recevoir le code par email</button>`;
    document.getElementById("login-back").addEventListener("click", ()=>renderLoginCard("login"));
    document.getElementById("rg-submit").addEventListener("click", doRegisterEnvoyerCode);
    document.getElementById("rg-password2").addEventListener("keydown", e=>{ if(e.key==="Enter") doRegisterEnvoyerCode(); });
    restaurerBrouillonAuth(view);
    setTimeout(()=>document.getElementById("rg-username")?.focus(), 50);
  } else if(view === "register-code"){
    card.innerHTML = `${LOGIN_BRAND}
      <div class="login-back" id="login-back">${ic('chev')} Retour à la connexion</div>
      <h3>Vérifie ton email</h3>
      <p class="modal-sub">Un code à 6 chiffres a été envoyé à ${esc(opts.email||"ton adresse email")}. Saisis-le ci-dessous (valable 10 minutes).</p>
      <div class="field full"><label>Code de vérification</label><input id="rg-code" type="text" inputmode="numeric" maxlength="6" autocomplete="one-time-code"></div>
      <div id="login-error"></div>
      <button class="btn btn-primary" id="rg-code-submit" style="width:100%;justify-content:center;margin-top:16px;">Valider le code</button>`;
    document.getElementById("login-back").addEventListener("click", ()=>renderLoginCard("login"));
    document.getElementById("rg-code-submit").addEventListener("click", doRegisterConfirmer);
    document.getElementById("rg-code").addEventListener("keydown", e=>{ if(e.key==="Enter") doRegisterConfirmer(); });
    setTimeout(()=>document.getElementById("rg-code")?.focus(), 50);
  } else if(view === "pending"){
    card.innerHTML = `${LOGIN_BRAND}
      <h3>Demande envoyée</h3>
      <div class="login-info">${esc(opts.message||"")}</div>
      <button class="btn btn-outline" id="login-back2" style="width:100%;justify-content:center;margin-top:16px;">Retour à la connexion</button>`;
    document.getElementById("login-back2").addEventListener("click", ()=>renderLoginCard("login"));
  } else if(view === "verif-internet"){
    card.innerHTML = `${LOGIN_BRAND}
      <div class="login-back" id="login-back">${ic('chev')} Retour à la connexion</div>
      <h3>${opts.operation === "forgot" ? "Mot de passe oublié" : "Créer un compte"}</h3>
      <div class="net-verif" role="status">${spinnerHTML(1.1)}<span>Vérification de la connexion Internet...</span></div>`;
    document.getElementById("login-back").addEventListener("click", ()=>renderLoginCard("login"));
  } else if(view === "internet"){
    operationSansInternet = opts.operation;
    const motif = MOTIFS_SANS_INTERNET[opts.motif] || MOTIFS_SANS_INTERNET.internet;
    card.innerHTML = `${LOGIN_BRAND}
      <div class="login-back" id="login-back">${ic('chev')} Retour à la connexion</div>
      <div class="net-requis" role="alert">
        <div class="net-requis-ico">${ic('wifiOff')}</div>
        <h3>Connexion Internet requise</h3>
        <p class="modal-sub">${opts.operation === "forgot"
          ? "La réinitialisation du mot de passe nécessite une connexion Internet : un code de vérification doit vous être envoyé par email."
          : "La création d'un compte nécessite une connexion Internet : un code de vérification doit vous être envoyé par email."}</p>
        <div class="net-requis-etat" id="net-etat"><i></i><span>${motif.etat}</span></div>
        <ul class="net-requis-conseils">
          <li id="net-conseil">${motif.conseil}</li>
          <li>Réessayez dès que la connexion est rétablie : le formulaire se rouvrira automatiquement.</li>
        </ul>
        <button class="btn btn-primary" id="net-reessayer" style="width:100%;justify-content:center;margin-top:16px;">${ic('refresh')}Réessayer</button>
        <div class="net-requis-auto"><span>Dernière vérification :</span> <span id="net-heure">${new Date().toLocaleTimeString(localeCode())}</span></div>
      </div>`;
    document.getElementById("login-back").addEventListener("click", ()=>renderLoginCard("login"));
    document.getElementById("net-reessayer").addEventListener("click", e=>reverifierInternet(e.currentTarget));
    minuteurInternet = setInterval(()=>reverifierInternet(), 8000);
  }
  wirePasswordToggles(card);
}

async function verifierInternet(){
  // navigator.onLine sert seulement a preciser un echec reel : Windows le dit parfois "hors
  // ligne" a tort (changement de Wi-Fi...), il ne doit jamais bloquer a lui seul.
  try{
    const res = await fetch(API_BASE+"/auth/connexion-internet", {cache:"no-store"});
    if(!res.ok) return {internet:true}; // serveur d'une version precedente : l'envoi du code tranchera
    const etat = await res.json();
    if(!etat.internet && navigator.onLine === false) etat.motif = "poste";
    return etat;
  }catch(e){
    return {internet:false, motif: navigator.onLine === false ? "poste" : "serveur"};
  }
}
function motifEchecEnvoi(data){
  return navigator.onLine === false ? "poste" : (data.horsLigne ? "serveur" : "internet");
}
async function ouvrirOperationEmail(operation){
  renderLoginCard("verif-internet", {operation});
  const etat = await verifierInternet();
  if(currentLoginView !== "verif-internet") return; // retour a la connexion pendant la verification
  if(etat.internet) renderLoginCard(operation);
  else renderLoginCard("internet", {operation, motif: etat.motif});
}
function basculerSansInternet(operation, motif){
  const valeurs = {};
  document.querySelectorAll("#loginCard input[id], #loginCard select[id]").forEach(el=>{ valeurs[el.id] = el.value; });
  brouillonAuth = {operation, valeurs};
  renderLoginCard("internet", {operation, motif});
}
function restaurerBrouillonAuth(operation){
  if(brouillonAuth.operation !== operation) return;
  Object.entries(brouillonAuth.valeurs).forEach(([id, valeur])=>{ const el = document.getElementById(id); if(el) el.value = valeur; });
}
async function reverifierInternet(bouton){
  if(reverificationInternetEnCours) return;
  reverificationInternetEnCours = true;
  const restaurer = bouton ? boutonChargement(bouton, "Vérification...") : null;
  try{
    const etat = await verifierInternet();
    if(currentLoginView !== "internet") return;
    if(etat.internet){ renderLoginCard(operationSansInternet, {retabli:true}); return; }
    const motif = MOTIFS_SANS_INTERNET[etat.motif] || MOTIFS_SANS_INTERNET.internet;
    const pastille = document.getElementById("net-etat");
    pastille.querySelector("span").textContent = motif.etat;
    document.getElementById("net-conseil").textContent = motif.conseil;
    document.getElementById("net-heure").textContent = new Date().toLocaleTimeString(localeCode());
    if(bouton){ pastille.classList.remove("secousse"); void pastille.offsetWidth; pastille.classList.add("secousse"); }
  }finally{
    reverificationInternetEnCours = false;
    if(restaurer) restaurer();
  }
}
window.addEventListener("offline", ()=>{
  // Windows signale parfois une coupure d'une fraction de seconde (changement de Wi-Fi,
  // renouvellement d'adresse) : le formulaire n'est remplace que si elle se confirme.
  clearTimeout(minuteurCoupure);
  minuteurCoupure = setTimeout(async ()=>{
    if(navigator.onLine !== false) return;
    if(currentLoginView === "internet"){ reverifierInternet(); return; }
    if(currentLoginView !== "register" && currentLoginView !== "forgot") return;
    const vue = currentLoginView;
    const etat = await verifierInternet();
    const envoiEnCours = document.querySelector("#rg-submit:disabled, #fp-submit:disabled");
    if(!etat.internet && currentLoginView === vue && !envoiEnCours) basculerSansInternet(vue, etat.motif);
  }, 3000);
});
window.addEventListener("online", ()=>{ if(currentLoginView === "internet") reverifierInternet(); });

async function doLogin(){
  const username = document.getElementById("login-username").value.trim();
  const password = document.getElementById("login-password").value;
  const errBox = document.getElementById("login-error");
  const btn = document.getElementById("login-submit");
  if(btn.disabled) return;
  errBox.textContent = "";
  if(!username || !password){ errBox.textContent = "Identifiant et mot de passe requis."; return; }
  const restaurer = boutonChargement(btn, "Connexion...");
  try{
    const res = await fetch(API_BASE+"/auth/login", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({username, password})});
    if(res.status===402){
      const refus = await res.json().catch(()=>({}));
      showLicenceScreen(refus.licence, refus);
      return;
    }
    if(!res.ok){
      let msg = "Identifiant ou mot de passe incorrect.";
      try{ msg = (await res.json()).detail || msg; }catch(e){}
      errBox.textContent = msg;
      return;
    }
    const data = await res.json();
    authToken = data.token;
    currentUser = {username:data.username, role:data.role};
    state.comptes = null; state.demandes = null; state.postesReseau = null;
    hideLogin();
    updateUserChip();
    renderMenu();
    document.getElementById("content").innerHTML = loadingBlockHTML("Ouverture de NyvoraStock...");
    try{ await refresh(); }
    catch(e){ render(); toast(e.message, true); }
    try{ dernierVersionSync = (await apiGet("/sync/etat")).version; }catch(e){}
    try{ verifierBanniereLicenceExpirationProche(await apiGet("/licence/etat")); }catch(e){}
  }catch(e){
    errBox.textContent = "Impossible de joindre le serveur NyvoraStock.";
  }finally{
    restaurer();
  }
}

async function doForgotEnvoyerCode(){
  const username = document.getElementById("fp-username").value.trim();
  const email = document.getElementById("fp-email").value.trim();
  const errBox = document.getElementById("login-error");
  const btn = document.getElementById("fp-submit");
  if(btn.disabled) return;
  errBox.textContent = "";
  if(!username || !email){ errBox.textContent = "Identifiant et adresse email requis."; return; }
  const restaurer = boutonChargement(btn, "Envoi du code...");
  try{
    const res = await fetch(API_BASE+"/auth/forgot-password/envoyer-code", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({username, email})});
    const data = await res.json().catch(()=>({}));
    if(res.status === 503){ basculerSansInternet("forgot", motifEchecEnvoi(data)); return; }
    if(!res.ok){ errBox.textContent = data.detail || "Impossible d'envoyer le code."; return; }
    brouillonAuth = {};
    pendingAuthUsername = username;
    renderLoginCard("forgot-code", {message: data.message});
  }catch(e){
    errBox.textContent = "Impossible de joindre le serveur NyvoraStock.";
  }finally{
    restaurer();
  }
}

async function doForgotConfirmer(){
  const code = document.getElementById("fp-code").value.trim();
  const newPassword = document.getElementById("fp-new").value;
  const newPassword2 = document.getElementById("fp-new2").value;
  const errBox = document.getElementById("login-error");
  const btn = document.getElementById("fp-code-submit");
  if(btn.disabled) return;
  errBox.textContent = "";
  if(!code || !newPassword){ errBox.textContent = "Code et nouveau mot de passe requis."; return; }
  if(newPassword.length < 8){ errBox.textContent = "Le nouveau mot de passe doit faire au moins 8 caractères."; return; }
  if(newPassword !== newPassword2){ errBox.textContent = "Les deux mots de passe ne correspondent pas."; return; }
  const restaurer = boutonChargement(btn, "Vérification...");
  try{
    const res = await fetch(API_BASE+"/auth/forgot-password/confirmer", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({username: pendingAuthUsername, code, newPassword})});
    const data = await res.json().catch(()=>({}));
    if(!res.ok){ errBox.textContent = data.detail || "Impossible de valider la demande."; return; }
    renderLoginCard("pending", {message: data.message || "Ta demande a été envoyée à un administrateur."});
  }catch(e){
    errBox.textContent = "Impossible de joindre le serveur NyvoraStock.";
  }finally{
    restaurer();
  }
}

async function doRegisterEnvoyerCode(){
  const username = document.getElementById("rg-username").value.trim();
  const email = document.getElementById("rg-email").value.trim();
  const role = document.getElementById("rg-role").value;
  const password = document.getElementById("rg-password").value;
  const password2 = document.getElementById("rg-password2").value;
  const errBox = document.getElementById("login-error");
  const btn = document.getElementById("rg-submit");
  if(btn.disabled) return;
  errBox.textContent = "";
  if(!username || !email || !password){ errBox.textContent = "Identifiant, email et mot de passe requis."; return; }
  if(password.length < 8){ errBox.textContent = "Le mot de passe doit faire au moins 8 caractères."; return; }
  if(password !== password2){ errBox.textContent = "Les deux mots de passe ne correspondent pas."; return; }
  const restaurer = boutonChargement(btn, "Envoi du code...");
  try{
    const res = await fetch(API_BASE+"/auth/register/envoyer-code", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({username, email, password, role})});
    const data = await res.json().catch(()=>({}));
    if(res.status === 503){ basculerSansInternet("register", motifEchecEnvoi(data)); return; }
    if(!res.ok){ errBox.textContent = data.detail || "Impossible d'envoyer le code."; return; }
    brouillonAuth = {};
    pendingAuthUsername = username;
    renderLoginCard("register-code", {email});
  }catch(e){
    errBox.textContent = "Impossible de joindre le serveur NyvoraStock.";
  }finally{
    restaurer();
  }
}

async function doRegisterConfirmer(){
  const code = document.getElementById("rg-code").value.trim();
  const errBox = document.getElementById("login-error");
  const btn = document.getElementById("rg-code-submit");
  if(btn.disabled) return;
  errBox.textContent = "";
  if(!code){ errBox.textContent = "Code requis."; return; }
  const restaurer = boutonChargement(btn, "Vérification...");
  try{
    const res = await fetch(API_BASE+"/auth/register/confirmer", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({username: pendingAuthUsername, code})});
    const data = await res.json().catch(()=>({}));
    if(!res.ok){ errBox.textContent = data.detail || "Code invalide."; return; }
    renderLoginCard("pending", {message: data.message || "Ta demande d'inscription a été envoyée à un administrateur."});
  }catch(e){
    errBox.textContent = "Impossible de joindre le serveur NyvoraStock.";
  }finally{
    restaurer();
  }
}

function updateUserChip(){
  const initials = (currentUser.username||"?").slice(0,2).toUpperCase();
  document.getElementById("user-chip-av").textContent = initials;
  document.getElementById("user-chip-label").textContent = (currentUser.username||"") + " ▾";
}

function toggleUserMenu(){
  const existing = document.getElementById("userMenuPopup");
  if(existing){ existing.remove(); return; }
  const menu = document.createElement("div");
  menu.className = "user-menu";
  menu.id = "userMenuPopup";
  menu.innerHTML = `
    <div class="um-head"><div class="n">${esc(currentUser.username)}</div><div class="r">${esc(currentUser.role)}</div></div>
    <div class="um-item" id="um-change-pw">${ic('settings')}Changer mon mot de passe</div>
    <div class="um-item" id="um-logout">${ic('logout')}Déconnexion</div>
  `;
  document.body.appendChild(menu);
  menu.addEventListener("click", e=>e.stopPropagation());
  document.getElementById("um-change-pw").addEventListener("click", ()=>{ closeUserMenu(); openChangePasswordModal(); });
  document.getElementById("um-logout").addEventListener("click", ()=>{ closeUserMenu(); doLogout(); });
}
function closeUserMenu(){ document.getElementById("userMenuPopup")?.remove(); }

async function doLogout(){
  try{ await apiPost("/auth/logout", {}); }catch(e){}
  authToken = null;
  currentUser = {username:"", role:""};
  showLogin("Vous avez été déconnecté.");
}

function openChangePasswordModal(){
  openModal(`
    <h3>Changer mon mot de passe</h3>
    <p class="modal-sub">Connecté en tant que ${esc(currentUser.username)}. Le nouveau mot de passe ne sera actif qu'après validation par un administrateur.</p>
    <div class="field full"><label>Mot de passe actuel</label><input id="cp-old" type="password"></div>
    <div class="field full" style="margin-top:12px;"><label>Nouveau mot de passe</label><input id="cp-new" type="password"></div>
    <div class="field full" style="margin-top:12px;"><label>Confirmer le nouveau mot de passe</label><input id="cp-new2" type="password"></div>
    <div class="form-actions"><button class="btn btn-outline" id="modal-cancel">Annuler</button><button class="btn btn-primary" id="modal-save">${ic('check')}Envoyer la demande</button></div>
  `);
  document.getElementById("modal-cancel").onclick = closeModal;
  document.getElementById("modal-save").addEventListener("click", async ()=>{
    const oldPassword = document.getElementById("cp-old").value;
    const newPassword = document.getElementById("cp-new").value;
    const newPassword2 = document.getElementById("cp-new2").value;
    if(newPassword !== newPassword2){ toast("Les deux mots de passe ne correspondent pas.", true); return; }
    try{
      const data = await apiPost("/auth/change-password", {oldPassword, newPassword});
      toast(data.message || "Demande envoyée. En attente de validation par un administrateur.");
      closeModal();
    }catch(e){ toast(e.message, true); }
  });
}

document.getElementById("user-chip-btn").addEventListener("click", e=>{ e.stopPropagation(); toggleUserMenu(); });
document.addEventListener("click", closeUserMenu);
