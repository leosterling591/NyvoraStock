/* NyvoraStock — synchronisation-temps-reel
   Detection des changements cote serveur.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

// Une version n'est marquee "vue" qu'apres un refresh reellement applique : sinon l'affichage restait fige jusqu'au redemarrage.
let dernierVersionSync = null;
let verificationSyncDepuis = -Infinity; // une verification a la fois, sans jamais rester bloque plus de 30 s par une requete sans reponse
let __applicationSync = null;            // une seule mise a jour de l'affichage a la fois
let __debutDerniereMaj = -Infinity;
let __dureeDerniereMaj = 0;
let __attenteChangementsOk = -Infinity;  // derniere attente /sync/attendre partie ou revenue sans erreur
const pauseMs = ms=>new Promise(r=>setTimeout(r, ms));

/* Mise a jour declenchee par un autre poste : jamais pendant une saisie dans un champ, ni
   pendant un clic (le formulaire ou le bouton serait remplace sous les doigts de l'utilisateur).
   Les donnees, elles, sont deja a jour : seul le rendu attend. */
let __renduDiffere = false;
let __pointeurEnfonceDepuis = 0;
document.addEventListener("pointerdown", ()=>{ __pointeurEnfonceDepuis = performance.now(); }, true);
["pointerup", "pointercancel"].forEach(t=>document.addEventListener(t, ()=>{ __pointeurEnfonceDepuis = 0; }, true));
function saisieEnCours(){
  const el = document.activeElement;
  return !!el && document.getElementById("content").contains(el)
    && el.matches("textarea, select, input:not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit]):not(.search-input)");
}
function rendreEnArrierePlan(){
  const clicEnCours = __pointeurEnfonceDepuis && performance.now() - __pointeurEnfonceDepuis < 3000;
  if(clicEnCours || saisieEnCours()){ __renduDiffere = true; return; }
  __renduDiffere = false;
  render();
}
setInterval(()=>{ if(__renduDiffere && authToken) rendreEnArrierePlan(); }, 400);

function rechargerComptesEnArrierePlan(){
  if(window.__comptesChargement || state.comptes === null) return;
  window.__comptesChargement = true;
  Promise.all([apiGet("/comptes"), apiGet("/demandes"), apiGet("/horsligne/demandes-validation?statut=")])
    .then(([comptes, demandes, validations])=>{
      state.comptes = comptes; state.demandes = demandes; state.syncValidations = validations;
      if(route === "comptes") rendreEnArrierePlan();
    })
    .catch(()=>{})
    .finally(()=>{ window.__comptesChargement = false; });
}

// Notifications, bandeaux et licence : rafraichis apres coup, sans retarder la mise a jour suivante.
function actualiserApresChangement(){
  if(route === "comptes") rechargerComptesEnArrierePlan();
  document.dispatchEvent(new CustomEvent("nyvora:actualisation"));
  actualiserNotifDropdown().catch(()=>{});
  rafraichirCompteurNotifications().catch(()=>{});
  apiGet("/licence/etat").then(etatLicence=>{
    verifierBanniereLicenceExpirationProche(etatLicence); // licence renouvelee depuis un autre poste
    if(state.licence && state.licence.dateExpiration !== etatLicence.dateExpiration){
      state.licence = state.licenceHistorique = null; // la page Licence gardait l'ancien etat jusqu'au redemarrage
      if(route === "parametres-licence") render();
    }
  }, ()=>{});
}

// Recharge l'affichage pour une nouvelle version de la base (changement fait ici ou sur un autre poste).
function appliquerVersionSync(r){
  if(__applicationSync) return __applicationSync;
  __applicationSync = (async()=>{
    if(dernierVersionSync === null){ dernierVersionSync = r.version; return; }
    if(r.version === dernierVersionSync) return;
    const debut = __debutDerniereMaj = performance.now();
    if(!(await loadAll())) return;
    __dureeDerniereMaj = performance.now() - debut;
    dernierVersionSync = r.version;
    rendreEnArrierePlan();
    actualiserApresChangement();
  })().finally(()=>{ __applicationSync = null; });
  return __applicationSync;
}

/* Changements instantanes : une requete reste en attente aupres du serveur, qui y repond des
   qu'un ajout, une modification ou une suppression est enregistre sur n'importe quel poste.
   Une rafale d'ecritures (import, synchronisation d'un poste revenu en ligne...) est regroupee :
   au plus un rechargement toutes les 0,8 s, moins souvent si le reseau est lent. */
async function attendreChangements(){
  for(;;){
    if(!authToken){ await pauseMs(1000); continue; }
    const debut = __attenteChangementsOk = performance.now();
    let r;
    try{
      r = await apiGet(dernierVersionSync === null ? "/sync/attendre" : `/sync/attendre?version=${dernierVersionSync}`);
      __attenteChangementsOk = performance.now();
    }catch(e){
      __attenteChangementsOk = -Infinity;
      await pauseMs(e && e.message === "Not Found" ? 60000 : 2000); // serveur d'une version precedente : la verification periodique prend le relais
      continue;
    }
    if(!authToken || r.version === dernierVersionSync){
      if(performance.now() - debut < 500) await pauseMs(1000);
      continue;
    }
    if(dernierVersionSync !== null){
      const intervalle = Math.max(800, 1.5 * __dureeDerniereMaj);
      await pauseMs(Math.max(50, intervalle - (performance.now() - __debutDerniereMaj)));
    }
    try{ await appliquerVersionSync(r); }
    catch(e){ await pauseMs(2000); }
  }
}
attendreChangements();

// Filet de securite si l'attente des changements est indisponible (ancien Poste Serveur, reseau capricieux).
async function verifierSyncTempsReel(){
  if(!authToken || performance.now() - __attenteChangementsOk < 25000 || performance.now() - verificationSyncDepuis < 30000) return;
  const debut = verificationSyncDepuis = performance.now();
  try{ await appliquerVersionSync(await apiGet("/sync/etat")); }
  catch(e){ /* silencieux : la synchronisation reprendra au prochain intervalle */ }
  finally{ if(verificationSyncDepuis === debut) verificationSyncDepuis = -Infinity; }
}
setInterval(verifierSyncTempsReel, 4000);

/* Bouton Actualiser (barre du haut) : quand la synchronisation tarde, tout est relu sans attendre.
   Poste Client : le lien avec le Poste Serveur est d'abord reverifie (reconnexion immediate,
   relance de l'envoi des actions faites hors-ligne). Poste Serveur : relecture de la base. */
let __actualisationEnCours = false;
function messageActualisation(lien){
  const en = LANG === "en";
  if(lien.poste !== "client") return en ? "Data refreshed." : "Données actualisées.";
  if(!lien.enLigne){
    return en ? "Server Station unreachable: this PC's data is shown. Sync will resume automatically."
              : "Poste Serveur injoignable : les données de ce poste sont affichées. La synchronisation reprendra automatiquement.";
  }
  let message = en ? "Data refreshed from the Server Station." : "Données actualisées depuis le Poste Serveur.";
  const n = lien.enAttente || 0;
  if(n && lien.validationEnAttente){
    message += en ? ` ${n} offline change(s) awaiting an administrator's approval.`
                  : ` ${n} modification(s) hors-ligne en attente de validation par un administrateur.`;
  }else if(n){
    message += en ? ` Sending ${n} offline action(s)...` : ` Envoi de ${n} action(s) faite(s) hors-ligne en cours...`;
  }
  if(lien.conflits) message += en ? ` ${lien.conflits} conflict(s) to resolve.` : ` ${lien.conflits} conflit(s) à valider.`;
  return message;
}
async function actualiserManuellement(){
  if(__actualisationEnCours || !authToken) return;
  __actualisationEnCours = true;
  const bouton = document.getElementById("btn-actualiser");
  bouton.classList.add("en-cours");
  bouton.setAttribute("aria-busy", "true");
  const debut = performance.now();
  try{
    let lien = {poste: "serveur", enLigne: true};
    try{ lien = await apiPost("/horsligne/actualiser", {}); }
    catch(e){ if(!authToken) return; }
    // Listes propres a certaines pages, relues elles aussi (les formulaires de Parametres ne sont pas touches).
    state.comptes = state.demandes = state.syncValidations = null;
    state.licence = state.licenceHistorique = null;
    window.__backups = null;
    window.__journalAffiche = false;
    window.__mvCache = {ENTREE: null, SORTIE: null};
    __donneesLocalesAffichees = false;
    const version = await apiGet("/sync/etat").then(r=>r.version, ()=>null);
    await loadAll();
    if(version !== null) dernierVersionSync = version;
    render();
    if(route === "comptes") rafraichirPostesReseau();
    document.dispatchEvent(new CustomEvent("nyvora:actualisation"));
    await Promise.all([rafraichirCompteurNotifications(), actualiserNotifDropdown()]);
    apiGet("/licence/etat").then(verifierBanniereLicenceExpirationProche, ()=>{});
    toast(esc(messageActualisation(lien)), lien.poste === "client" && !lien.enLigne, lien.poste === "client" ? 5000 : 2600);
  }catch(e){
    if(authToken) toast(esc(e.message), true);
  }finally{
    // la rotation reste visible au moins un instant, meme quand tout repond tres vite
    setTimeout(()=>{
      bouton.classList.remove("en-cours");
      bouton.removeAttribute("aria-busy");
      __actualisationEnCours = false;
    }, Math.max(0, 600 - (performance.now() - debut)));
  }
}
document.getElementById("btn-actualiser").addEventListener("click", actualiserManuellement);
document.getElementById("btn-actualiser").addEventListener("keydown", e=>{
  if(e.key === "Enter" || e.key === " "){ e.preventDefault(); actualiserManuellement(); }
});

// Delegation globale (attachee une seule fois sur des conteneurs stables qui survivent aux re-rendus) :
// Entree ou clic sur le bouton loupe -> saute directement à la premiere donnee correspondante.
["content","modalRoot"].forEach(containerId=>{
  const el = document.getElementById(containerId);
  el.addEventListener("keydown", e=>{
    if(e.key==="Enter" && e.target.classList.contains("search-input")){
      e.preventDefault();
      jumpToFirstMatch(e.target.id);
    }
  });
  el.addEventListener("click", e=>{
    const btn = e.target.closest(".search-btn");
    if(btn) jumpToFirstMatch(btn.dataset.searchTarget);
  });
});
