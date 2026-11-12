/* NyvoraStock — notifications
   Cloche de notifications et son menu deroulant.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const NOTIF_ICONES = {
  rupture:'⛔', critique:'🟠', faible:'⚠️', surstock:'📦',
  achat:'🛒', vente:'💰', 'grosse-vente':'💎',
  nouveau:'➕', modifie:'✏️', supprime:'🗑️',
  connexion:'🔐', 'connexion-echec':'🚫', 'mot-de-passe':'🔑', 'nouvel-utilisateur':'👤',
  'demande-mdp':'🔐', 'demande-inscription':'🆕',
  'sauvegarde-ok':'✅', 'sauvegarde-echec':'❌', email:'✉️',
  'sync-validation':'🔄',
};

function notifIcone(n){ return NOTIF_ICONES[n.type] || '🔔'; }

async function rafraichirCompteurNotifications(){
  if(!authToken) return;  // sinon, sur l'ecran de connexion (personne connecte), le 401
                          // renvoye par l'API declenche showLogin() qui vide le formulaire
                          // en cours de saisie -- voir verifierSyncTempsReel() pour le meme garde-fou.
  try{
    const r = await apiGet("/notifications/unread-count");
    const el = document.getElementById("notif-count");
    if(!el) return;
    if(r.count > 0){ el.textContent = r.count > 99 ? "99+" : r.count; el.classList.remove("hidden"); }
    else{ el.classList.add("hidden"); }
  }catch(e){ /* silencieux : le badge n'est pas critique */ }
}

function relatif(dateHeure){
  // dateHeure au format "dd/mm/yyyy HH:MM:SS" -> texte relatif simple
  const [datePart, heurePart] = (dateHeure||"").split(" ");
  if(!datePart) return dateHeure||"";
  const [j,m,a] = datePart.split("/").map(Number);
  const d = new Date(a, m-1, j, ...(heurePart? heurePart.split(":").map(Number): [0,0,0]));
  const diffMin = Math.round((Date.now()-d.getTime())/60000);
  if(LANG==="en"){
    if(diffMin < 1) return "just now";
    if(diffMin < 60) return `${diffMin} min ago`;
    if(diffMin < 1440) return `${Math.round(diffMin/60)} h ago`;
    return `${datePart} at ${heurePart? heurePart.slice(0,5): ''}`;
  }
  if(diffMin < 1) return "à l'instant";
  if(diffMin < 60) return `il y a ${diffMin} min`;
  if(diffMin < 1440) return `il y a ${Math.round(diffMin/60)} h`;
  return `${datePart} à ${heurePart? heurePart.slice(0,5): ''}`;
}

async function toggleNotifDropdown(){
  const dd = document.getElementById("notif-dropdown");
  if(!dd.classList.contains("hidden")){ dd.classList.add("hidden"); return; }
  dd.classList.remove("hidden");
  await actualiserNotifDropdown();
}

async function actualiserNotifDropdown(){
  const dd = document.getElementById("notif-dropdown");
  if(dd.classList.contains("hidden")) return;
  dd.innerHTML = `<div class="notif-dropdown-header"><b>Notifications</b></div>${loadingBlockHTML("Chargement...")}`;
  let list = [];
  try{ list = await apiGet("/notifications?limit=50"); }catch(e){ dd.innerHTML = `<div style="padding:24px;text-align:center;color:var(--muted);font-size:12.5px;">Impossible de charger les notifications.</div>`; return; }
  renderNotifDropdown(list);
}

function renderNotifDropdown(list){
  const dd = document.getElementById("notif-dropdown");
  const nonLues = list.filter(n=>!n.lu).length;
  dd.innerHTML = `
    <div class="notif-dropdown-header">
      <b>Notifications ${nonLues? `(${nonLues})`:''}</b>
      <div class="notif-dropdown-actions">
        <a data-notif-tout-lire>Tout marquer lu</a>
        <a data-notif-tout-effacer>Tout effacer</a>
      </div>
    </div>
    <div>
    ${list.length? list.map(n=>`
      <div class="notif-item ${n.lu?'':'non-lue'}" data-notif-id="${n.id}" style="display:flex;gap:10px;padding:11px 14px;border-bottom:1px solid var(--border);cursor:pointer;${n.lu?'':'background:var(--tint-blue);'}">
        <div style="font-size:18px;flex:none;">${notifIcone(n)}</div>
        <div style="flex:1;min-width:0;">
          <div style="font-size:12.5px;font-weight:700;color:var(--text);overflow-wrap:anywhere;">${esc(n.titre)}</div>
          <div style="font-size:11.5px;color:var(--muted);margin-top:2px;line-height:1.4;overflow-wrap:anywhere;">${esc(n.message)}</div>
          <div style="font-size:10.5px;color:var(--muted);margin-top:4px;">${relatif(n.dateHeure)}</div>
        </div>
        <div data-notif-suppr="${n.id}" title="Supprimer" style="flex:none;color:var(--muted);font-size:15px;line-height:1;padding:2px;">×</div>
      </div>
    `).join("") : `<div style="padding:30px 14px;text-align:center;color:var(--muted);font-size:12.5px;">Aucune notification pour le moment.</div>`}
    </div>`;
}

document.addEventListener("click", async (e)=>{
  const dd = document.getElementById("notif-dropdown");
  if(!dd || dd.classList.contains("hidden")) return;
  const supprEl = e.target.closest("[data-notif-suppr]");
  if(supprEl){
    e.stopPropagation();
    supprEl.innerHTML = spinnerHTML(0.3);
    try{ await apiDelete(`/notifications/${supprEl.getAttribute("data-notif-suppr")}`); }catch(err){ toast(err.message, true); }
    await rafraichirCompteurNotifications();
    await actualiserNotifDropdown();
    return;
  }
  const toutLire = e.target.closest("[data-notif-tout-lire]");
  if(toutLire){
    e.stopPropagation();
    // Le lien reste dans le menu (sinon le clic serait vu comme "en dehors" et le fermerait).
    toutLire.innerHTML = `${spinnerHTML(0.3)} ${esc(toutLire.textContent)}`;
    try{ await apiPost("/notifications/tout-lire", {}); }catch(err){ toast(err.message, true); }
    await rafraichirCompteurNotifications();
    await actualiserNotifDropdown();
    return;
  }
  if(e.target.closest("[data-notif-tout-effacer]")){
    e.stopPropagation();
    if(!(await customConfirm("Cette action supprimera toutes vos notifications. Cette action est irréversible.", {title:"Effacer toutes les notifications ?", confirmLabel:"Tout effacer"}))) return;
    await apiDelete("/notifications");
    await rafraichirCompteurNotifications();
    dd.classList.add("hidden");
    return;
  }
  const item = e.target.closest("[data-notif-id]");
  if(item){
    const id = item.getAttribute("data-notif-id");
    if(item.classList.contains("non-lue")){
      await apiPost(`/notifications/${id}/lire`, {});
      item.classList.remove("non-lue");
      item.style.background = "";
      rafraichirCompteurNotifications();
    }
  }
});

/* =========================================================
   SELECTION MULTIPLE (cases a cocher + suppression groupee)
========================================================= */
