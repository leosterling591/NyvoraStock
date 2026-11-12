/* NyvoraStock — comptes
   Gestion des comptes utilisateurs et validations de synchronisation.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_comptes(){
  if(!currentUser || currentUser.role !== "Administrateur"){
    return `<div class="page-title">Gestion des comptes</div>
    <div class="page-sub">Utilisateurs ayant accès à l'application.</div>
    <div class="panel"><div class="empty">${ic('bell')}<div>Réservé aux administrateurs. Connecte-toi avec un compte administrateur pour gérer les utilisateurs.</div></div></div>`;
  }
  // BUG CORRIGE (meme famille que le bug de rafraichissement des produits) :
  // tant que state.comptes/state.demandes valent null, CHAQUE appel a
  // render() (une frappe dans la recherche, une autre interaction...)
  // relancait un nouveau Promise.all en parallele, sans jamais annuler les
  // precedents. Si un compte etait cree/supprime entre deux de ces requetes
  // redondantes, celle qui repondait en dernier pouvait ecraser le resultat
  // le plus a jour avec une liste plus ancienne. window.__comptesChargement
  // empeche desormais de relancer un chargement tant qu'un autre est deja
  // en cours.
  if(state.comptes === null || state.demandes === null || state.syncValidations === null){
    if(!window.__comptesChargement){
      window.__comptesChargement = true;
      // Charge, en meme temps que les comptes et les demandes d'inscription/mot de
      // passe, les demandes de VALIDATION DE RECONNEXION deposees par les postes
      // clients (voir _demander_validation_synchronisation cote server.py) --
      // "statut=" (vide) recupere toutes les demandes (en_attente + deja traitees),
      // le tri en attente/traitees se fait plus bas comme pour "demandes".
      Promise.all([apiGet("/comptes"), apiGet("/demandes"), apiGet("/horsligne/demandes-validation?statut=")])
        .then(([comptes, demandes, syncValidations])=>{ state.comptes = comptes; state.demandes = demandes; state.syncValidations = syncValidations; if(route==="comptes") render(); })
        .catch(e=>{ state.comptes = state.comptes||[]; state.demandes = state.demandes||[]; state.syncValidations = state.syncValidations||[]; toast(e.message,true); })
        .finally(()=>{ window.__comptesChargement = false; });
    }
    return `<div class="page-title">Gestion des comptes</div>${loadingBlockHTML("Chargement des comptes...")}`;
  }
  window.__comptesFilter = window.__comptesFilter || "";
  const q = window.__comptesFilter.toLowerCase();
  const list = state.comptes.filter(u=>!q || u.username.toLowerCase().includes(q) || u.role.toLowerCase().includes(q));
  const enAttente = state.demandes.filter(d=>d.statut==="EN_ATTENTE");
  const traitees = state.demandes.filter(d=>d.statut!=="EN_ATTENTE").slice(0,10);
  const typeLabel = t=> t==="INSCRIPTION" ? "Création de compte" : "Changement de mot de passe";
  // Demandes de VALIDATION DE RECONNEXION (postes clients revenus en ligne avec des
  // modifications faites hors-ligne) -- voir SYNCHRONISATION_HORS_LIGNE.md §5bis.
  // Elles vivent desormais ICI (Gestion des comptes), avec le detail complet de
  // chaque modification, au lieu du bandeau/popup autonome d'avant.
  const enAttenteSync = state.syncValidations.filter(d=>d.statut==="en_attente");
  const traiteesSync = state.syncValidations.filter(d=>d.statut!=="en_attente").slice(0,10);
  if(!__postesChargement && (!state.postesReseau || Date.now() - __postesRecuLe > 4000)) rafraichirPostesReseau();
  return `
  <div class="page-title">Gestion des comptes</div>
  <div class="page-sub">${LANG==="en"?`${state.comptes.length} user(s) with access to the application.`:`${state.comptes.length} utilisateur(s) ayant accès à l'application.`}</div>
  <div class="toolbar">
    ${searchBox("comptes-q","Rechercher un utilisateur...", window.__comptesFilter)}
    <div class="spacer"></div>
    <button class="btn btn-primary" id="btn-new-compte">${ic('plus')}Nouveau compte</button>
  </div>
  <div class="panel" style="padding:0;">
    <table><thead><tr><th>Utilisateur</th><th>Email</th><th>Rôle</th><th>Créé le</th><th></th></tr></thead>
    <tbody>${list.length? list.map(u=>`<tr><td style="font-weight:600;">${esc(u.username)}${u.username===currentUser.username?' <span class="pill bleu" style="font-size:10px;">vous</span>':''}</td><td>${esc(u.email||"—")}</td><td><span class="pill ${u.role==='Administrateur'?'bleu':'gris'}">${esc(u.role)}</span></td><td>${esc(u.dateCreation)}</td>
    <td style="white-space:nowrap;"><button class="icon-action" data-compte-edit="${u.id}">${ic('edit')}</button><button class="icon-action" data-compte-del="${u.id}">${ic('trash')}</button></td></tr>`).join("") : `<tr><td colspan="5"><div class="empty">${ic('search')}<div>Aucun utilisateur ne correspond à la recherche.</div></div></td></tr>`}</tbody></table>
  </div>

  <div class="page-title" style="margin-top:28px;">Postes connectés au serveur</div>
  <div class="page-sub">Ordinateurs qui utilisent NyvoraStock sur le réseau, avec leur adresse IP. Mise à jour automatique toutes les 5 secondes.</div>
  <div id="postes-reseau">${postesReseauHTML()}</div>

  <div class="page-title" style="margin-top:28px;">Demandes en attente ${enAttente.length? `<span class="pill ambre" style="font-size:11px;vertical-align:middle;">${enAttente.length}</span>` : ""}</div>
  <div class="page-sub">Inscriptions et changements de mot de passe qui attendent ton accord. Rien ne prend effet tant que tu n'as pas approuvé.</div>
  <div class="panel" style="padding:0;">
    <table><thead><tr><th>Type</th><th>Utilisateur</th><th>Email</th><th>Demandée le</th><th></th></tr></thead>
    <tbody>${enAttente.length? enAttente.map(d=>`<tr>
      <td><span class="pill ${d.type==='INSCRIPTION'?'bleu':'gris'}">${typeLabel(d.type)}</span></td>
      <td style="font-weight:600;">${esc(d.username)}${d.type==='INSCRIPTION'?` <span class="pill gris" style="font-size:10px;">${esc(d.role)}</span>`:''}</td>
      <td>${esc(d.email||"—")}</td>
      <td>${esc(d.dateCreation)}</td>
      <td style="white-space:nowrap;">
        <button class="btn btn-primary" style="padding:6px 10px;font-size:12px;" data-demande-approuver="${d.id}">${ic('check')}Approuver</button>
        <button class="btn btn-outline" style="padding:6px 10px;font-size:12px;" data-demande-rejeter="${d.id}">Rejeter</button>
      </td>
    </tr>`).join("") : `<tr><td colspan="5"><div class="empty">${ic('check')}<div>Aucune demande en attente.</div></div></td></tr>`}</tbody></table>
  </div>
  ${traitees.length? `
  <div class="page-title" style="margin-top:22px;font-size:14px;">Demandes traitées récemment</div>
  <div class="panel" style="padding:0;">
    <table><thead><tr><th>Type</th><th>Utilisateur</th><th>Email</th><th>Statut</th><th>Traitée le</th><th>Par</th></tr></thead>
    <tbody>${traitees.map(d=>`<tr>
      <td><span class="pill ${d.type==='INSCRIPTION'?'bleu':'gris'}">${typeLabel(d.type)}</span></td>
      <td>${esc(d.username)}</td>
      <td>${esc(d.email||"—")}</td>
      <td><span class="pill ${d.statut==='APPROUVEE'?'vert':'rouge'}">${d.statut==='APPROUVEE'?'Approuvée':'Rejetée'}</span></td>
      <td>${esc(d.dateTraitement)}</td>
      <td>${esc(d.traitePar)}</td>
    </tr>`).join("")}</tbody></table>
  </div>` : ""}

  <div class="page-title" style="margin-top:28px;">Synchronisations hors-ligne à valider ${enAttenteSync.length? `<span class="pill ambre" style="font-size:11px;vertical-align:middle;">${enAttenteSync.length}</span>` : ""}</div>
  <div class="page-sub">Modifications faites par des postes clients pendant qu'ils étaient hors-ligne, et qui viennent de se reconnecter. Rien n'est envoyé au reste de l'équipe tant que tu n'as pas Accepté ou Rejeté chaque demande, en détail.</div>
  <div class="panel" style="padding:14px;">
    ${enAttenteSync.length? enAttenteSync.map(d=>syncValidationCard(d,false)).join("") : `<div class="empty">${ic('check')}<div>Aucune synchronisation en attente de validation.</div></div>`}
  </div>
  ${traiteesSync.length? `
  <div class="page-title" style="margin-top:22px;font-size:14px;">Synchronisations traitées récemment</div>
  <div class="panel" style="padding:14px;">
    ${traiteesSync.map(d=>syncValidationCard(d,true)).join("")}
  </div>` : ""}`;
}

/* ---------- Postes connectes au serveur ----------
   Une carte par ordinateur (image + adresse IP), voir app/services/postes.py.
   Rafraichie toutes les 5 s SANS re-rendre la page : la recherche, les details
   ouverts et le defilement restent intacts, et seules les cartes modifiees
   sont retouchees (pas de clignotement de l'image ni du voyant). */
let __postesChargement = false;
let __postesRecuLe = 0;
const POSTE_TYPES = {
  serveur:    {fr:"Poste serveur",  en:"Server",      badgeFr:"Serveur", badgeEn:"Server"},
  client:     {fr:"Poste client",   en:"Client PC",   badgeFr:"Client",  badgeEn:"Client"},
  navigateur: {fr:"Navigateur web", en:"Web browser", badgeFr:"Web",     badgeEn:"Web"},
};
function trPoste(fr, en){ return LANG === "en" ? en : fr; }
function dureePoste(s){
  if(s < 60) return `${s} s`;
  const min = Math.floor(s/60);
  if(min < 60) return `${min} min`;
  const h = Math.floor(min/60);
  if(h < 24) return min % 60 ? `${h} h ${String(min % 60).padStart(2,"0")}` : `${h} h`;
  return trPoste(`${Math.floor(h/24)} j`, `${Math.floor(h/24)} d`);
}
function posteCarteClasses(p){
  return `poste-card type-${p.type} ${p.enLigne ? "en-ligne" : "hors-ligne"}${p.estVous ? " est-vous" : ""}`;
}
function posteStatutTexte(p){ return p.enLigne ? trPoste("En ligne","Online") : trPoste("Hors ligne","Offline"); }
function posteActiviteTexte(p){
  const s = p.inactifDepuisSecondes;
  if(p.type === "serveur") return trPoste(`En service depuis ${dureePoste(p.connecteDepuisSecondes)}`, `Running for ${dureePoste(p.connecteDepuisSecondes)}`);
  if(p.enLigne) return s < 5 ? trPoste("Actif à l'instant","Active just now") : trPoste(`Actif il y a ${dureePoste(s)}`, `Active ${dureePoste(s)} ago`);
  return trPoste(`Vu il y a ${dureePoste(s)}`, `Last seen ${dureePoste(s)} ago`);
}
function posteUtilisateursHTML(p){
  const actifs = p.utilisateurs || [];
  if(actifs.length === 1) return `<b>${esc(actifs[0].username)}</b> · <span>${esc(actifs[0].role)}</span>`;
  if(actifs.length > 1) return actifs.map(u=>`<b>${esc(u.username)}</b>`).join(", ");
  if(!p.enLigne && p.dernierUtilisateur) return `${trPoste("Dernier utilisateur :","Last user:")} <b>${esc(p.dernierUtilisateur.username)}</b>`;
  return trPoste("Aucune session ouverte","No one signed in");
}
function posteLicenceHTML(p){
  const l = p.licence;
  if(p.type === "navigateur") return `<span class="poste-lic refus">${trPoste("Navigateur non autorisé","Browser not allowed")}</span>`;
  if(!l || l.statut === "absente") return `<span class="poste-lic absente">${trPoste("Aucune licence","No licence")}</span>`;
  if(l.statut === "expiree") return `<span class="poste-lic refus">${trPoste("Licence expirée","Licence expired")}</span>`;
  if(l.illimitee) return `<span class="poste-lic active">${trPoste("Licence illimitée","Unlimited licence")}</span>`;
  return `<span class="poste-lic ${l.joursRestants <= 7 ? "bientot" : "active"}">${trPoste(`Licence : ${l.joursRestants} j restant${l.joursRestants > 1 ? "s" : ""}`, `Licence: ${l.joursRestants} day${l.joursRestants > 1 ? "s" : ""} left`)}</span>`;
}
function posteInfosHTML(p){
  const t = POSTE_TYPES[p.type] || POSTE_TYPES.client;
  const libelleType = trPoste(t.fr, t.en);
  const nom = p.nom || (p.type === "navigateur" && p.navigateur) || libelleType;
  const sousTitre = p.type === "navigateur" && p.nom ? p.navigateur : libelleType;
  const infobulle = trPoste(
    `Première activité : ${p.premiereActivite} — Dernière activité : ${p.derniereActivite} — ${p.requetes} requête(s)`,
    `First seen: ${p.premiereActivite} — Last activity: ${p.derniereActivite} — ${p.requetes} request(s)`);
  return `
    <div class="poste-nom-ligne"><span class="poste-nom" title="${esc(nom)}">${esc(nom)}</span>${p.estVous ? `<span class="poste-vous">${trPoste("Vous","You")}</span>` : ""}</div>
    ${sousTitre !== nom ? `<div class="poste-sous">${esc(sousTitre)}</div>` : ""}
    <div class="poste-ip">
      <span class="poste-ip-lbl">IP</span>
      <span class="poste-ip-val" title="${esc(p.ip)}">${esc(p.ip)}</span>
      <button type="button" class="icon-action poste-copier" data-copier-ip="${esc(p.ip)}" title="${trPoste("Copier l'adresse IP","Copy IP address")}">${ic('copy')}</button>
    </div>
    <div class="poste-details">
      <div class="poste-detail">${ic('users')}<span>${posteUtilisateursHTML(p)}</span></div>
      <div class="poste-detail" title="${esc(infobulle)}">${ic('clock')}<span>${esc(posteActiviteTexte(p))}</span></div>
      <div class="poste-detail">${ic('key')}<span>${posteLicenceHTML(p)}</span></div>
    </div>`;
}
function posteCarteHTML(p){
  const t = POSTE_TYPES[p.type] || POSTE_TYPES.client;
  return `<article class="${posteCarteClasses(p)}" data-poste-id="${esc(p.id)}">
    <div class="poste-scene">
      <span class="poste-statut"><i class="poste-led"></i><span class="poste-statut-txt">${posteStatutTexte(p)}</span></span>
      <span class="poste-type">${trPoste(t.badgeFr, t.badgeEn)}</span>
      <img class="poste-img" src="assets/img/poste-ordinateur.png" alt="" draggable="false">
    </div>
    <div class="poste-infos">${posteInfosHTML(p)}</div>
  </article>`;
}
function postesResumeHTML(d){
  const enLigne = d.postes.filter(p=>p.enLigne).length;
  const horsLigne = d.postes.length - enLigne;
  const adresse = d.serveur && d.serveur.adresse;
  return `<div class="postes-resume">
    <div class="postes-compteurs">
      <span class="postes-compteur en-ligne"><i></i><b>${enLigne}</b>${enLigne > 1 ? trPoste(" postes en ligne"," machines online") : trPoste(" poste en ligne"," machine online")}</span>
      ${horsLigne ? `<span class="postes-compteur"><i></i><b>${horsLigne}</b>${trPoste(" hors ligne"," offline")}</span>` : ""}
    </div>
    ${adresse ? `<div class="postes-adresse">${ic('wifi')}<span>${trPoste("Adresse du serveur à saisir sur les postes clients :","Server address to enter on client PCs:")}</span>
      <code>${esc(adresse)}</code>
      <button type="button" class="icon-action poste-copier" data-copier-ip="${esc(adresse)}" title="${trPoste("Copier l'adresse du serveur","Copy server address")}">${ic('copy')}</button></div>` : ""}
  </div>`;
}
function postesReseauHTML(){
  const d = state.postesReseau;
  if(!d) return `<div class="panel">${loadingBlockHTML(trPoste("Recherche des postes connectés...","Looking for connected machines..."))}</div>`;
  if(d.erreur) return `<div class="panel"><div class="empty">${ic('wifi')}<div>${trPoste("Liste des postes indisponible pour le moment.","Machine list unavailable for now.")}</div><div style="font-size:12px;margin-top:6px;">${esc(d.erreur)}</div></div></div>`;
  if(d.disponible === false || !Array.isArray(d.postes)) return `<div class="panel"><div class="empty">${ic('wifi')}<div>${trPoste("Liste disponible uniquement quand ce poste est connecté au Poste Serveur.","Only available while this PC is connected to the server.")}</div></div></div>`;
  return postesResumeHTML(d) + `<div class="postes-grid" data-ids="${esc(d.postes.map(p=>p.id).join("|"))}">${d.postes.map(posteCarteHTML).join("")}</div>`;
}
function majPostesReseau(){
  const zone = document.getElementById("postes-reseau");
  if(!zone || route !== "comptes") return;
  const d = state.postesReseau;
  const grille = zone.querySelector(".postes-grid");
  if(!(d && Array.isArray(d.postes) && grille && grille.dataset.ids === d.postes.map(p=>p.id).join("|"))){
    zone.innerHTML = postesReseauHTML();
    return;
  }
  const resume = postesResumeHTML(d);
  if(zone.__resume !== resume){ zone.querySelector(".postes-resume").outerHTML = resume; zone.__resume = resume; }
  d.postes.forEach((p, i)=>{
    const carte = grille.children[i];
    const classes = posteCarteClasses(p);
    if(carte.className !== classes) carte.className = classes;
    const statut = carte.querySelector(".poste-statut-txt");
    if(statut.textContent !== posteStatutTexte(p)) statut.textContent = posteStatutTexte(p);
    const infos = posteInfosHTML(p);
    if(carte.__infos !== infos){ carte.querySelector(".poste-infos").innerHTML = infos; carte.__infos = infos; }
  });
}
async function rafraichirPostesReseau(){
  if(__postesChargement) return;
  __postesChargement = true;
  try{
    state.postesReseau = await apiGet("/postes");
  }catch(e){
    // erreur passagere : on garde la derniere liste connue plutot que de tout effacer
    if(!state.postesReseau || state.postesReseau.erreur) state.postesReseau = {erreur: e.message || String(e)};
  }finally{
    __postesRecuLe = Date.now();
    __postesChargement = false;
  }
  majPostesReseau();
}
setInterval(()=>{
  if(route === "comptes" && authToken && currentUser && currentUser.role === "Administrateur" && !document.hidden) rafraichirPostesReseau();
}, 5000);
document.getElementById("content").addEventListener("click", async e=>{
  const bouton = e.target.closest("[data-copier-ip]");
  if(!bouton) return;
  const valeur = bouton.dataset.copierIp;
  if(await copierPressePapier(valeur)) toast(trPoste(`Copié : ${valeur}`, `Copied: ${valeur}`));
  else toast(trPoste("Copie impossible.","Could not copy."), true);
});

// Libelles d'entite affiches dans le detail des synchronisations (voir syncValidationCard) --
// miroir, cote frontend, de _LIBELLES_ENTITE_HORSLIGNE dans server.py.
const LIBELLES_ENTITE_SYNC = {
  produits:"Produit", categories:"Catégorie", fournisseurs:"Fournisseur",
  mouvements:"Stock", clients:"Client", alertes:"Alerte", documents:"Document", autre:"Action",
};

// Carte d'une demande de validation de reconnexion (voir SYNCHRONISATION_HORS_LIGNE.md §5bis) :
// utilisee en attente (avec Accepter/Rejeter) comme deja traitee (lecture seule, historique).
// details = liste des modifications individuelles jointe par _details_outbox() cote server.py ;
// si absente (demande deposee par un ancien poste client pas encore reconstruit), on retombe
// sur le resume agrege pour ne jamais laisser l'administrateur sans aucune information.
function syncValidationCard(d, lectureSeule){
  const details = Array.isArray(d.details) ? d.details : [];
  const actions = lectureSeule
    ? `<span class="pill ${d.statut==='acceptee'?'vert':'rouge'}" style="font-size:11px;white-space:nowrap;">${d.statut==='acceptee'?'Acceptée':'Rejetée'}${d.traitePar? ' — '+esc(d.traitePar):''}</span>`
    : `<div style="white-space:nowrap;flex:none;">
        <button class="btn btn-outline" style="padding:6px 10px;font-size:12px;" data-syncval-rejeter="${d.pk}">Rejeter</button>
        <button class="btn btn-primary" style="padding:6px 10px;font-size:12px;" data-syncval-accepter="${d.pk}">${ic('check')}Accepter</button>
      </div>`;
  const dateAffichee = d.dateHeure ? new Date(d.dateHeure).toLocaleString(localeCode()) : "";
  const corpsDetail = details.length
    ? `<table style="width:100%;font-size:12px;border-collapse:collapse;">
        <thead><tr><th style="text-align:left;padding:4px 6px;">Heure</th><th style="text-align:left;padding:4px 6px;">Élément</th><th style="text-align:left;padding:4px 6px;">Modification</th></tr></thead>
        <tbody>${details.map(o=>`<tr style="border-top:1px solid var(--border);">
          <td style="padding:4px 6px;white-space:nowrap;color:var(--muted);">${o.dateHeure? new Date(o.dateHeure).toLocaleTimeString(localeCode()) : "—"}</td>
          <td style="padding:4px 6px;white-space:nowrap;">${esc(LIBELLES_ENTITE_SYNC[o.entite]||o.entite||"—")}</td>
          <td style="padding:4px 6px;">${esc(o.description||"—")}</td>
        </tr>`).join("")}</tbody>
      </table>`
    : `<div style="font-size:12px;color:var(--muted);">${esc(d.resume||"Détail indisponible pour cette demande.")}</div>`;
  return `
  <div class="sync-val-card" style="border:1px solid var(--border);border-radius:8px;padding:12px 14px;margin-bottom:10px;">
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;">
      <div>
        <div style="font-weight:700;font-size:13px;">${esc(d.poste||"Poste inconnu")} <span class="pill gris" style="font-size:10px;">${d.nbOperations} modification(s)</span></div>
        <div style="font-size:11.5px;color:var(--muted);margin-top:2px;">${esc(dateAffichee)}${d.utilisateur? " — "+esc(d.utilisateur) : ""}</div>
      </div>
      ${actions}
    </div>
    <details style="margin-top:8px;">
      <summary style="cursor:pointer;font-size:12px;color:var(--blue-600);font-weight:600;">Voir le détail des modifications</summary>
      <div style="margin-top:8px;">${corpsDetail}</div>
    </details>
  </div>`;
}

function compteForm(u){
  return `<h3>${u? 'Modifier le compte' : 'Nouveau compte'}</h3>
  <p class="modal-sub">${u? `Réinitialiser le mot de passe, l'email et/ou changer le rôle de ${esc(u.username)}.` : "Crée un identifiant et un mot de passe pour un nouvel utilisateur."}</p>
  <div class="form-grid">
    ${u? '' : `<div class="field full"><label>Identifiant</label><input id="cpt-username" type="text" autocomplete="off"></div>`}
    <div class="field full"><label>Email <span style="font-weight:400;">(nécessaire pour que l'utilisateur puisse réinitialiser son mot de passe par email)</span></label><input id="cpt-email" type="email" autocomplete="off" value="${u?esc(u.email||''):''}"></div>
    <div class="field full"><label>${u? 'Nouveau mot de passe (laisser vide pour ne pas changer, 8 caractères min.)' : 'Mot de passe (8 caractères min.)'}</label><input id="cpt-password" type="password" autocomplete="new-password"></div>
    <div class="field full"><label>Rôle</label><select id="cpt-role">
      <option value="Opérateur" ${u&&u.role==='Opérateur'?'selected':''}>Opérateur</option>
      <option value="Administrateur" ${u&&u.role==='Administrateur'?'selected':''}>Administrateur</option>
    </select></div>
  </div>
  <div class="form-actions"><button class="btn btn-outline" id="modal-cancel">Annuler</button><button class="btn btn-primary" id="modal-save">${ic('check')}Enregistrer</button></div>`;
}
function openCompteForm(id){
  const u = id? state.comptes.find(x=>x.id===id) : null;
  openModal(compteForm(u));
  document.getElementById("modal-cancel").onclick = closeModal;
  document.getElementById("modal-save").addEventListener("click", async ()=>{
    const password = document.getElementById("cpt-password").value;
    const role = document.getElementById("cpt-role").value;
    const email = document.getElementById("cpt-email").value.trim();
    try{
      if(u){
        await apiPut(`/comptes/${u.id}`, {password: password||null, role, email});
        toast("Compte mis à jour.");
      } else {
        const username = document.getElementById("cpt-username").value.trim();
        if(!username){ toast("L'identifiant est requis.", true); return; }
        if(!password || password.length<8){ toast("Le mot de passe doit faire au moins 8 caractères.", true); return; }
        await apiPost("/comptes", {username, password, role, email});
        toast("Compte créé.");
      }
      state.comptes = null;
      closeModal(); render();
    }catch(e){ toast(e.message, true); }
  });
}
