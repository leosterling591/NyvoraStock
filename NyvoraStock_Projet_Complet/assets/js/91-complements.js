/* NyvoraStock — complements
   Complement charge apres l'application principale.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

(function(){
  const bandeau = document.getElementById("vr-bandeau");
  const texte = document.getElementById("vr-texte");

  async function vrFetch(path, options){
    const headers = Object.assign({"Content-Type":"application/json"}, authToken ? {"Authorization":"Bearer "+authToken} : {});
    const res = await fetch(API_BASE + path, Object.assign({headers}, options || {}));
    if(!res.ok){
      let msg = "Erreur";
      try{ msg = (await res.json()).detail || msg; }catch(e){}
      throw new Error(msg);
    }
    return res.status === 204 ? null : res.json();
  }

  function estAdmin(){
    return typeof currentUser !== "undefined" && currentUser && currentUser.role === "Administrateur" && !!authToken;
  }

  // Un seul clic : direction Gestion des comptes (force un rechargement de la
  // liste pour être sûr de voir la demande qui vient de declencher le bandeau).
  bandeau.onclick = () => {
    if(!estAdmin()) return;
    state.syncValidations = null;
    route = "comptes";
    render();
  };

  async function rafraichirBandeauValidation(){
    if(!estAdmin()){ bandeau.style.display = "none"; return; }
    let demandes;
    try{ demandes = await vrFetch("/horsligne/demandes-validation?statut=en_attente"); }catch(e){ return; }
    if(!demandes || !demandes.length){ bandeau.style.display = "none"; return; }
    bandeau.style.display = "block";
    texte.textContent = LANG==="en"
      ? (demandes.length === 1
          ? `🔄 Station "${demandes[0].poste}" has offline changes to validate — click here (Account management)`
          : `🔄 ${demandes.length} stations have offline changes to validate — click here (Account management)`)
      : (demandes.length === 1
          ? `🔄 Le poste « ${demandes[0].poste} » a des modifications hors-ligne à valider — cliquez ici (Gestion des comptes)`
          : `🔄 ${demandes.length} postes ont des modifications hors-ligne à valider — cliquez ici (Gestion des comptes)`);
  }
  setInterval(rafraichirBandeauValidation, 8000);
  setTimeout(rafraichirBandeauValidation, 3000);
  document.addEventListener("nyvora:actualisation", rafraichirBandeauValidation);
})();
