/* NyvoraStock — hors-ligne-widget
   Complement charge apres l'application principale.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

(function(){
  const ETAT_URL = () => API_BASE + "/horsligne/etat";
  const bandeau = document.getElementById("hl-bandeau");
  const texte = document.getElementById("hl-texte");
  const modalFond = document.getElementById("hl-modal-fond");
  const listeConflits = document.getElementById("hl-liste-conflits");
  document.getElementById("hl-fermer").onclick = () => { modalFond.style.display = "none"; };

  async function hlFetch(path, options){
    const headers = Object.assign({"Content-Type":"application/json"}, authToken ? {"Authorization":"Bearer "+authToken} : {});
    const res = await fetch(API_BASE + path, Object.assign({headers}, options || {}));
    if(!res.ok){
      let msg = "Erreur";
      try{ msg = (await res.json()).detail || msg; }catch(e){}
      throw new Error(msg);
    }
    return res.status === 204 ? null : res.json();
  }

  async function ouvrirConflits(){
    listeConflits.innerHTML = loadingBlockHTML(LANG==="en" ? "Loading conflicts..." : "Chargement des conflits...");
    modalFond.style.display = "flex";
    let conflits = [];
    try{ conflits = await hlFetch("/horsligne/conflits?statut=en_attente"); }
    catch(e){ listeConflits.innerHTML = `<p style='color:#b33'>${esc(e.message)}</p>`; return; }
    if(!conflits.length){
      listeConflits.innerHTML = LANG==="en"
        ? "<p style='color:#888'>No conflicts pending right now.</p>"
        : "<p style='color:#888'>Aucun conflit en attente pour le moment.</p>";
    }else{
      listeConflits.innerHTML = conflits.map(c => `
        <div style="border:1px solid #eee; border-radius:8px; padding:10px 12px; margin-bottom:10px;">
          <div style="font-size:12px; color:#888;">${c.dateHeure ? new Date(c.dateHeure).toLocaleString(localeCode()) : ""} — ${c.methode} ${c.chemin}</div>
          <div style="margin:6px 0; color:#b33;">${(c.erreur||"").replace(/</g,"&lt;")}</div>
          <div style="display:flex; gap:8px;">
            <button data-id="${c.pk}" class="hl-btn-ignorer" style="padding:6px 12px; border:1px solid #ccc; border-radius:6px; background:#f7f7f7; cursor:pointer;">${LANG==="en"?"Ignore (keep the Server's version)":"Ignorer (garder la version du Serveur)"}</button>
            <button data-id="${c.pk}" class="hl-btn-reessayer" style="padding:6px 12px; border:1px solid #2a7; border-radius:6px; background:#eafff3; cursor:pointer;">${LANG==="en"?"Retry":"Réessayer"}</button>
          </div>
        </div>
      `).join("");
      listeConflits.querySelectorAll(".hl-btn-ignorer").forEach(b => b.addEventListener("click", async () => {
        try{
          await hlFetch("/horsligne/conflits/"+b.dataset.id+"/ignorer", {method:"POST"});
          toast(LANG==="en" ? "Conflict ignored (Server's version kept)." : "Conflit ignoré (version du Serveur conservée).");
          ouvrirConflits(); rafraichirEtat();
        }catch(e){ toast(e.message, true); }
      }));
      listeConflits.querySelectorAll(".hl-btn-reessayer").forEach(b => b.addEventListener("click", async () => {
        try{
          await hlFetch("/horsligne/conflits/"+b.dataset.id+"/reessayer", {method:"POST"});
          toast(LANG==="en" ? "Retry successful." : "Nouvelle tentative réussie.");
          ouvrirConflits(); rafraichirEtat();
        }catch(e){ toast(e.message, true); }
      }));
    }
  }
  bandeau.onclick = ouvrirConflits;

  async function rafraichirEtat(){
    let etat;
    try{ etat = await hlFetch("/horsligne/etat"); }catch(e){ return; }
    if(!etat || !etat.actif){ bandeau.style.display = "none"; return; }
    if(etat.enLigne && !etat.enAttente && !etat.conflits){
      bandeau.style.display = "none";
      return;
    }
    bandeau.style.display = "block";
    if(!etat.enLigne){
      bandeau.style.backgroundColor = "#c0392b";
      texte.textContent = LANG==="en"
        ? "⚠ Connection to the Server Station lost — working locally for now"
          + (etat.enAttente ? ` (${etat.enAttente} action(s) waiting to be sent)` : "")
          + (etat.conflits ? ` · ${etat.conflits} conflict(s) to resolve (click here)` : "")
        : "⚠ Connexion au Poste Serveur perdue — travail en cours en local"
          + (etat.enAttente ? ` (${etat.enAttente} action(s) en attente d'envoi)` : "")
          + (etat.conflits ? ` · ${etat.conflits} conflit(s) à valider (cliquez ici)` : "");
    }else if(etat.enAttente && etat.validationEnAttente){
      // Depuis la VALIDATION DE RECONNEXION : la file d'attente n'est plus
      // rejouee toute seule, elle attend qu'un administrateur du Poste
      // Serveur Accepte ou Rejette la demande deposee automatiquement
      // (voir _demander_validation_synchronisation cote server.py).
      bandeau.style.backgroundColor = "#2a6fc4";
      texte.textContent = LANG==="en"
        ? `Reconnected — awaiting validation by the Server Station (${etat.enAttente} change(s))...`
        : `Reconnecté — en attente de validation par le Poste Serveur (${etat.enAttente} modification(s))...`;
    }else if(etat.enAttente){
      bandeau.style.backgroundColor = "#e67e22";
      texte.textContent = LANG==="en"
        ? `Reconnected — syncing in progress (${etat.enAttente} action(s) remaining)...`
        : `Reconnecté — synchronisation en cours (${etat.enAttente} action(s) restante(s))...`;
    }else if(etat.conflits){
      bandeau.style.backgroundColor = "#c0392b";
      texte.textContent = LANG==="en"
        ? `${etat.conflits} sync conflict(s) to resolve — click here`
        : `${etat.conflits} conflit(s) de synchronisation à valider — cliquez ici`;
    }
  }
  setInterval(rafraichirEtat, 8000);
  setTimeout(rafraichirEtat, 3000);
  document.addEventListener("nyvora:actualisation", rafraichirEtat);
})();
