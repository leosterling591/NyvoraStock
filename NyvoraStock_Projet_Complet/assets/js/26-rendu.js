/* NyvoraStock — rendu
   Aiguillage du rendu (render) et branchement des evenements.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

let __routeAffichee = null;

function render(){
  // Garde-fou central : un Operateur ne doit jamais atteindre une page reservee
  // aux Administrateurs, meme si "route" a ete force par un autre biais que le
  // menu (bouton d'en-tete, lien de notification, console, etc.).
  if(estRouteReservee(route) || (route==="email" && !CENTRE_EMAIL_VISIBLE)){ route = "dashboard"; }
  renderMenu();
  const content = document.getElementById("content");
  // Un re-rendu asynchrone (reponse serveur, synchro) recree la barre de recherche : on y reporte la frappe en cours.
  const actif = document.activeElement;
  const rechercheEnCours = (route===__routeAffichee && actif?.id && actif.classList.contains("search-input") && content.contains(actif))
    ? {id: actif.id, valeur: actif.value, debut: actif.selectionStart, fin: actif.selectionEnd} : null;
  const btnMail = document.getElementById("btn-mail");
  if(btnMail) btnMail.style.display = (CENTRE_EMAIL_VISIBLE && currentUser.role==="Administrateur") ? "" : "none";
  let html = "";
  switch(route){
    case "dashboard": html = view_dashboard(); break;
    case "produits": html = view_produits(); break;
    case "categories": html = view_categories(); break;
    case "fournisseurs": html = view_fournisseurs(); break;
    case "entree": html = mouvementView("ENTREE"); break;
    case "sortie": html = mouvementView("SORTIE"); break;
    case "recherche": html = view_recherche(); break;
    case "alertes": html = view_alertes(); break;
    case "previsions": html = view_previsions(); break;
    case "assistant-ia": html = view_assistant_ia(); break;
    case "statistiques": html = view_statistiques(); break;
    case "rapports": html = view_rapports(); break;
    case "export": html = view_export(); break;
    case "journal": html = view_journal(); break;
    case "sauvegardes": html = view_sauvegardes(); break;
    case "parametres": html = view_parametres(); break;
    case "parametres-general": html = view_parametres_general(); break;
    case "parametres-entreprise": html = view_parametres_entreprise(); break;
    case "parametres-apparence": html = view_parametres_apparence(); break;
    case "parametres-email": html = view_parametres_email_page(); break;
    case "parametres-ia": html = currentUser.role==="Administrateur" ? view_parametres_ia_page() : view_parametres(); break;
    case "parametres-mise-en-page": html = currentUser.role==="Administrateur" ? view_mise_en_page() : view_parametres(); break;
    case "parametres-licence": html = currentUser.role==="Administrateur" ? view_parametres_licence() : view_parametres(); break;
    case "documents": html = view_documents(); break;
    case "documents-editeur": html = view_document_editor(); break;
    case "comptes": html = view_comptes(); break;
    case "clients": case "clients-add": case "clients-hist": html = view_clients(route); break;
    case "email": html = view_email(); break;
    default: html = view_dashboard();
  }
  content.innerHTML = html;
  wirePasswordToggles(content);
  bindContentEvents();
  if(route==="documents-editeur"){ bindDocumentEditorEvents(); }
  if(route==="parametres-mise-en-page"){ bindMiseEnPageEvents(); }
  __routeAffichee = route;
  const champRecherche = rechercheEnCours && document.getElementById(rechercheEnCours.id);
  if(champRecherche){
    champRecherche.value = rechercheEnCours.valeur;
    champRecherche.focus();
    champRecherche.setSelectionRange(rechercheEnCours.debut, rechercheEnCours.fin);
  }
  if(route==="email"){
    if(window.__emailSettings===null){ emailChargerParametresEtAfficher(); }
    else if(window.__emailTab==="inbox" && window.__emailSettings && window.__emailSettings.imapHost){ emailChargerBoiteReception(); }
  }
  if(route==="parametres-email" && window.__emailSettings===null){ emailChargerParametresEtAfficher(); }
  if(route==="sauvegardes" && window.__backups===null){ sauvegardesChargerEtAfficher(); }
  if(route==="parametres-ia" && currentUser.role==="Administrateur" && window.__iaSettings===null){ iaChargerParametresEtAfficher(); }
  if(route==="parametres-mise-en-page" && currentUser.role==="Administrateur" && window.__mepData===null){ mepChargerEtAfficher(); }
  if(route==="parametres-licence" && currentUser.role==="Administrateur" && (state.licence===null || state.licenceHistorique===null)){ licenceChargerEtAfficher(); }
  if(route==="parametres") filterParamTiles();
  // Pages qui ne sont plus rechargees a chaque synchro : donnees fraiches a chaque arrivee sur la page.
  if(route==="journal" && currentUser.role==="Administrateur" && !window.__journalAffiche){
    window.__journalAffiche = true;
    window.__journalChargement = true;
    apiGet("/journal").then(j=>{ state.journal = j; }).catch(e=>toast(e.message, true))
      .finally(()=>{ window.__journalChargement = false; if(route==="journal") render(); });
  }
  if(route!=="journal") window.__journalAffiche = false;
  if(route==="parametres-entreprise" && !window.__cfgEntrepriseAffiche){
    window.__cfgEntrepriseAffiche = true;
    // state.config est mis a jour meme sans re-rendu : "Enregistrer" renvoie le logo/l'en-tete depuis state.config
    apiGet("/config/entreprise").then(cfg=>{ Object.assign(state.config, cfg); __configImagesJeton = authToken; if(route==="parametres-entreprise" && !document.querySelector("#content :focus")) render(); }).catch(()=>{});
  }
  if(route!=="parametres-entreprise") window.__cfgEntrepriseAffiche = false;
  if(route==="previsions" && window.__iaAnalyse===undefined){ iaChargerDerniereAnalyseEtAfficher(); }
  if(route==="assistant-ia"){
    iaScrollChatEnBas();
    if(window.__iaConversations===null){ iaChargerListeConversations(); }
  }
}

function bindContentEvents(){
  const c = document.getElementById("content");

  // Selection multiple generique (cases a cocher + suppression groupee)
  const API_PATHS = {
    produits: id=>`/produits/${id}`,
    categories: id=>`/categories/${id}?force=true`,
    fournisseurs: id=>`/fournisseurs/${id}`,
    clients: id=>`/clients/${id}`,
  };
  c.querySelectorAll("[data-sel-entity]").forEach(cb=>cb.addEventListener("change", e=>{
    toggleSelectOne(e.target.dataset.selEntity, parseInt(e.target.dataset.selId), e.target.checked);
  }));
  c.querySelector("#pf-select-all")?.addEventListener("change", e=>{
    const ids = Array.from(c.querySelectorAll('[data-sel-entity="produits"]')).map(el=>parseInt(el.dataset.selId));
    toggleSelectAll("produits", ids, e.target.checked);
  });
  c.querySelector("#cat-select-all")?.addEventListener("change", e=>{
    const ids = Array.from(c.querySelectorAll('[data-sel-entity="categories"]')).map(el=>parseInt(el.dataset.selId));
    toggleSelectAll("categories", ids, e.target.checked);
  });
  c.querySelector("#four-select-all")?.addEventListener("change", e=>{
    const ids = Array.from(c.querySelectorAll('[data-sel-entity="fournisseurs"]')).map(el=>parseInt(el.dataset.selId));
    toggleSelectAll("fournisseurs", ids, e.target.checked);
  });
  c.querySelector("#cl-select-all")?.addEventListener("change", e=>{
    const ids = Array.from(c.querySelectorAll('[data-sel-entity="clients"]')).map(el=>parseInt(el.dataset.selId));
    toggleSelectAll("clients", ids, e.target.checked);
  });
  c.querySelectorAll("[data-bulk-clear]").forEach(b=>b.addEventListener("click", ()=>{
    selection[b.dataset.bulkClear].clear(); render();
  }));
  c.querySelectorAll("[data-bulk-delete]").forEach(b=>b.addEventListener("click", ()=>{
    const entity = b.dataset.bulkDelete;
    return bulkDelete(entity, API_PATHS[entity]);
  }));

  // Page Paramètres -> Licence : activer/renouveler une clé sans passer par l'écran de blocage.
  const paramLicenceInput = c.querySelector("#param-licence-input");
  if(paramLicenceInput){
    paramLicenceInput.addEventListener("input", e=>{
      const {texte, curseur} = formatterSaisieLicence(e.target.value, e.target.selectionStart ?? e.target.value.length);
      e.target.value = texte;
      try{ e.target.setSelectionRange(curseur, curseur); }catch(err){}
    });
    paramLicenceInput.addEventListener("keydown", e=>{ if(e.key==="Enter") doActiverLicenceParametres(); });
  }
  c.querySelector("#param-licence-activer")?.addEventListener("click", doActiverLicenceParametres);
  if(c.querySelector("#param-licence-empreinte-valeur")) initialiserBlocEmpreinte("param-licence-empreinte");

  // Produits
  c.querySelector("#btn-new-produit")?.addEventListener("click", ()=>openProduitForm(null));
  c.querySelectorAll("[data-edit]").forEach(b=>b.addEventListener("click",()=>openProduitForm(parseInt(b.dataset.edit))));
  c.querySelectorAll("[data-del]").forEach(b=>b.addEventListener("click",()=>deleteProduit(parseInt(b.dataset.del))));
  // Recherche texte produits : debounce ~280ms pour eviter un re-rendu a chaque
  // frappe (exigence #4). Le champ reste non controle pendant la saisie, on ne
  // relance le filtrage + le rendu qu'apres une pause de frappe, puis on restaure
  // le focus et la position du curseur en fin de champ.
  (function(){
    const el = c.querySelector("#pf-q");
    if(!el) return;
    let t;
    el.addEventListener("input", e=>{
      const v = e.target.value;
      clearTimeout(t);
      t = setTimeout(()=>{
        window.__prodFilter.q = v;
        render();
        const i = document.getElementById("pf-q");
        if(i){ i.focus(); i.selectionStart = i.selectionEnd = i.value.length; }
      }, 280);
    });
  })();
  // Filtre categorie : combine en ET logique avec la recherche texte (exigence #5),
  // deja gere par view_produits() via okQ && okC. Pas de debounce necessaire ici
  // car un <select> ne genere pas d'evenements en rafale comme un champ texte.
  c.querySelector("#pf-cat")?.addEventListener("change", e=>{window.__prodFilter.cat=e.target.value; render();});

  // Helper generique pour les barres de recherche (garde le focus + curseur)
  function wireSearch(id, onInput){
    const el = c.querySelector("#"+id);
    if(!el) return;
    el.addEventListener("input", e=>{
      onInput(e.target.value);
      render();
      const i = document.getElementById(id);
      if(i){ i.focus(); i.selectionStart = i.selectionEnd = i.value.length; }
    });
  }
  // Comme wireSearch, mais attend une pause de frappe avant de re-rendre :
  // utilise pour les champs qui declenchent desormais une requete serveur
  // (recherche paginee dans l'historique des mouvements) plutot qu'un simple
  // filtrage en memoire, pour eviter une requete a chaque touche.
  function wireSearchDebounce(id, onInput, delaiMs){
    const el = c.querySelector("#"+id);
    if(!el) return;
    let t;
    el.addEventListener("input", e=>{
      const v = e.target.value;
      clearTimeout(t);
      t = setTimeout(()=>{
        onInput(v);
        render();
      }, delaiMs||150);
    });
  }

  // Categories
  c.querySelector("#btn-new-cat")?.addEventListener("click", ()=>openCatForm(null));
  wireSearch("cat-q", v=>window.__catFilter=v);
  c.querySelectorAll("[data-cat-edit]").forEach(b=>b.addEventListener("click",()=>openCatForm(parseInt(b.dataset.catEdit))));
  c.querySelectorAll("[data-cat-del]").forEach(b=>b.addEventListener("click", async ()=>{
    const id=parseInt(b.dataset.catDel); const cat=state.categories.find(x=>x.id===id);
    if(!(await customConfirm("Cette action est irréversible.", {title:`Supprimer la catégorie "${cat.nom}" ?`}))) return;
    try{
      await apiDelete(`/categories/${id}`);
      toast("Catégorie supprimée.");
      await refresh();
    }catch(e){
      // La categorie contient encore des produits : on propose la suppression en cascade
      if(/produit/i.test(e.message)){
        if(await customConfirm(e.message, {title:`Supprimer "${cat.nom}" et tous ses produits ?`, confirmLabel:"Tout supprimer"})){
          try{
            const res = await apiDelete(`/categories/${id}?force=true`);
            toast(res && res.produitsSupprimes
              ? (LANG==="en" ? `Category and ${res.produitsSupprimes} product(s) deleted.` : `Catégorie et ${res.produitsSupprimes} produit(s) supprimés.`)
              : (LANG==="en" ? "Category deleted." : "Catégorie supprimée."));
            await refresh();
          }catch(e2){ toast(e2.message, true); }
        }
      }else{
        toast(e.message, true);
      }
    }
  }));

  // Fournisseurs
  c.querySelector("#btn-new-four")?.addEventListener("click", ()=>openFourForm(null));
  wireSearch("four-q", v=>window.__fourFilter=v);
  c.querySelectorAll("[data-four-detail]").forEach(b=>b.addEventListener("click",()=>fournisseurDetailModal(parseInt(b.dataset.fourDetail))));
  c.querySelectorAll("[data-four-edit]").forEach(b=>b.addEventListener("click",()=>openFourForm(parseInt(b.dataset.fourEdit))));
  c.querySelectorAll("[data-four-del]").forEach(b=>b.addEventListener("click", async ()=>{
    const id=parseInt(b.dataset.fourDel); const f=state.fournisseurs.find(x=>x.id===id);
    if(!(await customConfirm("Cette action est irréversible.", {title:`Supprimer le fournisseur "${f.nom}" ?`}))) return;
    try{ await apiDelete(`/fournisseurs/${id}`); toast("Fournisseur supprimé."); await refresh(); }
    catch(e){ toast(e.message, true); }
  }));

  // Mouvements
  c.querySelector("#mv-submit")?.addEventListener("click", ()=>submitMouvement(route==="entree"?"ENTREE":"SORTIE"));
  wireSearch("mv-search", v=>{ window.__mvFilter[route==="entree"?"ENTREE":"SORTIE"].prod = v; });
  c.querySelector("#mv-cat")?.addEventListener("change", e=>{
    window.__mvFilter[route==="entree"?"ENTREE":"SORTIE"].catProd = e.target.value;
    render();
  });
  wireSearchDebounce("mv-hist-q", v=>{ window.__mvFilter[route==="entree"?"ENTREE":"SORTIE"].hist = v; });
  c.querySelector("#mv-hist-cat")?.addEventListener("change", e=>{
    window.__mvFilter[route==="entree"?"ENTREE":"SORTIE"].catHist = e.target.value;
    render();
  });
  c.querySelector("#mv-hist-date")?.addEventListener("change", e=>{
    window.__mvFilter[route==="entree"?"ENTREE":"SORTIE"].histDate = e.target.value;
    render();
  });
  c.querySelector("#mv-hist-reset")?.addEventListener("click", ()=>{
    Object.assign(window.__mvFilter[route==="entree"?"ENTREE":"SORTIE"], {hist:"", catHist:"", histDate:""});
    render();
  });
  ["ENTREE","SORTIE"].forEach(t=>{
    c.querySelector(`#mvh-reessayer-${t}`)?.addEventListener("click", ()=>{ window.__mvCache[t] = null; render(); });
  });
  if(route==="entree" || route==="sortie") mvhMonter(route==="entree"?"ENTREE":"SORTIE");
  const saisieMv = ()=>window.__mvFilter[route==="entree"?"ENTREE":"SORTIE"].saisie;
  c.querySelector("#mv-prod")?.addEventListener("change", e=>{ saisieMv().produitId = parseInt(e.target.value); updateCapaciteEntree(); if(route==="entree") updateTiersFournisseur(); });
  c.querySelector("#mv-qte")?.addEventListener("input", e=>{ saisieMv().qte = e.target.value; updateCapaciteEntree(); });
  c.querySelector("#mv-cout")?.addEventListener("input", e=>{ saisieMv().cout = e.target.value; });
  c.querySelector("#mv-motif")?.addEventListener("change", e=>{ saisieMv().motifIndex = e.target.selectedIndex; });
  c.querySelector("#mv-tiers")?.addEventListener("input", e=>{ e.target.dataset.userEdited = "1"; Object.assign(saisieMv(), {tiers: e.target.value, tiersEdite: true}); });
  updateCapaciteEntree();

  // Recherche rapide (resultats cliquables + renvoi vers le module complet)
  // Debounce leger : la recherche filtre desormais 5 collections (produits,
  // fournisseurs, clients, mouvements, alertes), on evite de re-rendre a
  // chaque frappe. La saisie elle-meme reste instantanee (champ non controle).
  (function(){
    const el = c.querySelector("#rq-input");
    if(!el) return;
    let t;
    el.addEventListener("input", e=>{
      const v = e.target.value;
      clearTimeout(t);
      t = setTimeout(()=>{
        window.__searchQ = v;
        render();
      }, 150);
    });
  })();
  c.querySelectorAll("[data-rq-produit]").forEach(el=>el.addEventListener("click", ()=>openProduitForm(parseInt(el.dataset.rqProduit))));
  c.querySelectorAll("[data-rq-fournisseur]").forEach(el=>el.addEventListener("click", ()=>fournisseurDetailModal(parseInt(el.dataset.rqFournisseur))));
  c.querySelectorAll("[data-rq-client]").forEach(el=>el.addEventListener("click", ()=>clientDetailModal(parseInt(el.dataset.rqClient))));
  c.querySelectorAll("[data-rq-mouvement]").forEach(el=>el.addEventListener("click", ()=>{
    const pid = parseInt(el.dataset.rqMouvement);
    if(pid) openProduitForm(pid); else toast("Ce produit n'existe plus dans le catalogue.", true);
  }));
  c.querySelectorAll("[data-rq-alerte]").forEach(el=>el.addEventListener("click", ()=>{
    window.__alertFilter = el.dataset.rqAlerte;
    route = "alertes"; render();
  }));
  c.querySelector('[data-rq-more="produits"]')?.addEventListener("click", ()=>{
    window.__prodFilter = {q: window.__searchQ, cat: ""}; route = "produits"; render();
  });
  c.querySelector('[data-rq-more="fournisseurs"]')?.addEventListener("click", ()=>{
    window.__fourFilter = window.__searchQ; route = "fournisseurs"; render();
  });
  c.querySelector('[data-rq-more="clients"]')?.addEventListener("click", ()=>{
    window.__clientFilter = window.__searchQ; route = "clients"; render();
  });

  // Alertes
  wireSearch("alert-q", v=>window.__alertFilter=v);
  c.querySelectorAll("[data-resolve]").forEach(b=>b.addEventListener("click", async ()=>{
    try{ await apiPost(`/alertes/${b.dataset.resolve}/resolve`, {}); toast("Alerte marquée comme résolue."); await refresh(); }
    catch(e){ toast(e.message, true); }
  }));

  // Prévisions — analyse IA du marché
  c.querySelector("#btn-ia-analyser")?.addEventListener("click", iaLancerAnalyse);

  // Rapports
  c.querySelector("#rep-stock")?.addEventListener("click", ()=>{
    const out = document.getElementById("rep-output");
    out.classList.remove("hidden");
    const valeurStock = state.produits.reduce((s,p)=>s+p.prixAchat*p.quantite,0);
    out.innerHTML = `<div class="panel-title"><span class="dot"></span>${translateString("Rapport de stock")} — ${nowStr()}</div>
    <table><thead><tr><th>${translateString("Produit")}</th><th>${translateString("Catégorie")}</th><th>${translateString("Qté")}</th><th>${translateString("Valeur")}</th></tr></thead><tbody>
    ${state.produits.map(p=>`<tr><td>${esc(p.nom)}</td><td>${esc(p.categorie)}</td><td>${p.quantite}</td><td>${fmtFCFA(p.prixAchat*p.quantite)}</td></tr>`).join("")}
    </tbody></table><div class="kv-row" style="margin-top:8px;"><span>${translateString("Valeur totale du stock")}</span><span class="v">${fmtFCFA(valeurStock)}</span></div>`;
  });
  // rep-hebdo/mensuel/annuel interrogent desormais le serveur (voir buildRapportPeriode) :
  // on affiche un etat de chargement le temps de la reponse.
  c.querySelector("#rep-hebdo")?.addEventListener("click", async ()=>{
    const out = document.getElementById("rep-output");
    out.classList.remove("hidden");
    out.innerHTML = loadingBlockHTML(LANG==="en"?"Generating report...":"Génération du rapport...");
    try{ out.innerHTML = await buildRapportPeriode("Rapport hebdomadaire", startOfWeek(new Date())); }
    catch(e){ out.innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
  });
  c.querySelector("#rep-mensuel")?.addEventListener("click", async ()=>{
    const out = document.getElementById("rep-output");
    out.classList.remove("hidden");
    out.innerHTML = loadingBlockHTML(LANG==="en"?"Generating report...":"Génération du rapport...");
    try{ out.innerHTML = await buildRapportPeriode("Rapport mensuel", startOfMonth(new Date())); }
    catch(e){ out.innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
  });
  c.querySelector("#rep-annuel")?.addEventListener("click", async ()=>{
    const out = document.getElementById("rep-output");
    out.classList.remove("hidden");
    out.innerHTML = loadingBlockHTML(LANG==="en"?"Generating report...":"Génération du rapport...");
    try{ out.innerHTML = await buildRapportPeriode("Rapport annuel", startOfYear(new Date())); }
    catch(e){ out.innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
  });
  c.querySelector("#rep-stock-xlsx")?.addEventListener("click", ()=>{ try{ exportRapportStock(); }catch(e){ toast(e.message, true); } });
  c.querySelector("#rep-hebdo-xlsx")?.addEventListener("click", async ()=>{ try{ await exportRapportPeriode("Rapport hebdomadaire", startOfWeek(new Date()), "rapport_hebdomadaire"); }catch(e){ toast(e.message, true); } });
  c.querySelector("#rep-mensuel-xlsx")?.addEventListener("click", async ()=>{ try{ await exportRapportPeriode("Rapport mensuel", startOfMonth(new Date()), "rapport_mensuel"); }catch(e){ toast(e.message, true); } });
  c.querySelector("#rep-annuel-xlsx")?.addEventListener("click", async ()=>{ try{ await exportRapportPeriode("Rapport annuel", startOfYear(new Date()), "rapport_annuel"); }catch(e){ toast(e.message, true); } });

  // Export
  c.querySelectorAll("[data-export]").forEach(b=>b.addEventListener("click", async ()=>{ try{ await doExport(b.dataset.export); }catch(e){ toast(e.message, true); } }));
  c.querySelectorAll("[data-export-xlsx]").forEach(b=>b.addEventListener("click", async ()=>{ try{ await doExportExcel(b.dataset.exportXlsx); }catch(e){ toast(e.message, true); } }));


  // Journal
  wireSearch("journal-q", v=>window.__journalFilter=v);

  // Sauvegardes
  wireSearch("backup-q", v=>window.__backupFilter=v);
  c.querySelector("#btn-backup")?.addEventListener("click", async (e)=>{
    const restaurer = boutonChargement(e.currentTarget, "Sauvegarde...");
    try{
      const res = await apiPost("/system/backup", {});
      toast(`Sauvegarde créée : ${res.fichier} (${res.tailleKo} Ko)${res.copieExterne? ' + copie externe':''}`);
      await sauvegardesChargerEtAfficher();
    }catch(err){ toast(err.message, true); }
    finally{ restaurer(); }
  });
  c.querySelector("#btn-backup-params-save")?.addEventListener("click", async (e)=>{
    const restaurer = boutonChargement(e.currentTarget, "Enregistrement...");
    try{
      const body = {
        auto: !!document.getElementById("backup-auto")?.checked,
        frequenceHeures: parseInt(document.getElementById("backup-freq")?.value) || 24,
        dossierExterne: document.getElementById("backup-dossier")?.value || "",
      };
      await apiPost("/system/backup-parametres", body);
      toast("Paramètres de sauvegarde enregistrés.");
      await sauvegardesChargerEtAfficher();
    }catch(err){ toast(err.message, true); }
    finally{ restaurer(); }
  });
  c.querySelectorAll("[data-restore]").forEach(b=>b.addEventListener("click", async (e)=>{
    const fichier = e.currentTarget.dataset.restore;
    if(!(await customConfirm(`Ceci remplacera TOUTES les données actuelles (produits, mouvements, clients, comptes...) par celles de cette sauvegarde. Cette action est irréversible.`, {title:`Restaurer "${fichier}" ?`, confirmLabel:"Restaurer"}))) return;
    const restaurer = boutonChargement(e.currentTarget, "Restauration...");
    try{
      await apiPost("/system/restore", {fichier});
      toast("Restauration effectuée. Rechargement...");
      setTimeout(()=>location.reload(), 1200);
    }catch(err){ toast(err.message, true); restaurer(); }
  }));

  // Comptes
  wireSearch("comptes-q", v=>window.__comptesFilter=v);
  c.querySelector("#btn-new-compte")?.addEventListener("click", ()=>openCompteForm(null));
  c.querySelectorAll("[data-compte-edit]").forEach(b=>b.addEventListener("click",()=>openCompteForm(parseInt(b.dataset.compteEdit))));
  c.querySelectorAll("[data-compte-del]").forEach(b=>b.addEventListener("click", async ()=>{
    const id = parseInt(b.dataset.compteDel);
    const u = state.comptes.find(x=>x.id===id);
    if(!(await customConfirm("Cette action est irréversible.", {title:`Supprimer le compte "${u.username}" ?`}))) return;
    try{ await apiDelete(`/comptes/${id}`); toast("Compte supprimé."); state.comptes=null; render(); }
    catch(e){ toast(e.message, true); }
  }));
  c.querySelectorAll("[data-demande-approuver]").forEach(b=>b.addEventListener("click", async ()=>{
    const id = parseInt(b.dataset.demandeApprouver);
    const d = (state.demandes||[]).find(x=>x.id===id);
    if(d && d.type==="INSCRIPTION" && d.role==="Administrateur"
      && !(await customConfirm("Ce compte aura accès à la gestion des comptes, aux paramètres, aux sauvegardes et au journal.", {title:"Approuver un compte Administrateur ?", tone:"warning", confirmLabel:"Approuver"}))) return;
    try{
      await apiPost(`/demandes/${id}/approuver`, {});
      toast("Demande approuvée.");
      state.comptes = null; state.demandes = null; render();
    }catch(e){ toast(e.message, true); }
  }));
  c.querySelectorAll("[data-demande-rejeter]").forEach(b=>b.addEventListener("click", async ()=>{
    const id = parseInt(b.dataset.demandeRejeter);
    if(!(await customConfirm("Cet utilisateur sera informé que sa demande n'a pas été acceptée.", {title:"Rejeter cette demande ?", tone:"warning", confirmLabel:"Rejeter"}))) return;
    try{
      await apiPost(`/demandes/${id}/rejeter`, {});
      toast("Demande rejetée.");
      state.demandes = null; render();
    }catch(e){ toast(e.message, true); }
  }));
  // Validation de reconnexion (synchronisation hors-ligne) — voir syncValidationCard()
  // et SYNCHRONISATION_HORS_LIGNE.md §5bis. Le poste client concerné detecte la decision
  // au prochain cycle de son thread de fond (quelques secondes), pas besoin de plus ici.
  c.querySelectorAll("[data-syncval-accepter]").forEach(b=>b.addEventListener("click", async ()=>{
    const id = parseInt(b.dataset.syncvalAccepter);
    const terminerChargement = boutonChargement(b, "Traitement...");
    try{
      await apiPost(`/horsligne/demandes-validation/${id}/accepter`, {});
      toast("Modifications acceptées — elles seront renvoyées au poste concerné.");
      state.syncValidations = null; render();
    }catch(e){ toast(e.message, true); terminerChargement(); }
  }));
  c.querySelectorAll("[data-syncval-rejeter]").forEach(b=>b.addEventListener("click", async ()=>{
    const id = parseInt(b.dataset.syncvalRejeter);
    if(!(await customConfirm("Ces modifications ne seront jamais appliquées ici : elles resteront consultables comme conflit sur le poste concerné.", {title:"Rejeter ces modifications hors-ligne ?", tone:"warning", confirmLabel:"Rejeter"}))) return;
    const terminerChargement = boutonChargement(b, "Traitement...");
    try{
      await apiPost(`/horsligne/demandes-validation/${id}/rejeter`, {});
      toast("Modifications rejetées.");
      state.syncValidations = null; render();
    }catch(e){ toast(e.message, true); terminerChargement(); }
  }));

  // Parametres (stockes localement dans cette demo : pas d'endpoint /config cote API)
  c.querySelector("#cfg-save")?.addEventListener("click", ()=>{
    state.config.nomMagasin = document.getElementById("cfg-nom").value;
    state.config.ville = document.getElementById("cfg-ville").value;
    state.config.telephone = document.getElementById("cfg-tel").value;
    state.config.seuilAlerteFaible = parseInt(document.getElementById("cfg-seuil").value)||20;
    toast("Paramètres enregistrés (localement)."); render();
  });
  // Adresse du serveur (anciennement réglable via un lien sur l'écran de
  // connexion) : vit maintenant ici, dans Paramètres → Général.
  c.querySelector("#cfg-server-save")?.addEventListener("click", ()=>{
    const saisie = document.getElementById("cfg-server-host").value;
    applyServerHostChange(saisie);
    render();
  });

  // En-tete des documents commerciaux (persiste cote serveur via /api/config/entreprise)
  c.querySelector("#cfg-logo-file")?.addEventListener("change", (e)=>{
    const file = e.target.files[0];
    if(!file) return;
    const reader = new FileReader();
    reader.onload = ()=>{
      window.__cfgLogoDataUrl = reader.result;
      const prev = document.getElementById("cfg-logo-preview");
      if(prev){ prev.outerHTML = `<img id="cfg-logo-preview" src="${reader.result}" style="width:48px;height:48px;object-fit:contain;border:1px solid var(--border);border-radius:6px;background:#fff;">`; }
    };
    reader.readAsDataURL(file);
  });
  c.querySelector("#cfg-logo-clear")?.addEventListener("click", ()=>{
    window.__cfgLogoDataUrl = "";
    const prev = document.getElementById("cfg-logo-preview");
    if(prev){ prev.outerHTML = `<div id="cfg-logo-preview" style="width:48px;height:48px;border:1px dashed var(--border);border-radius:6px;display:flex;align-items:center;justify-content:center;font-size:11px;color:var(--muted);">LOGO</div>`; }
  });
  // Bascule Formulaire / Fichier importé : purement locale tant que "Enregistrer" n'est pas cliqué
  c.querySelectorAll("[data-entete-mode]").forEach(el=>el.addEventListener("click", ()=>{
    state.config.enteteMode = el.getAttribute("data-entete-mode");
    render();
  }));

  const enteteFileInput = c.querySelector("#cfg-entete-file");
  enteteFileInput?.addEventListener("change", async (e)=>{
    const file = e.target.files[0];
    if(!file) return;
    const statut = document.createElement("div");
    statut.className = "ligne-chargement";
    statut.style.marginTop = "8px";
    statut.innerHTML = `${spinnerHTML(0.4)}<span>Lecture du PDF en cours...</span>`;
    e.target.after(statut);
    const reader = new FileReader();
    reader.onerror = ()=>statut.remove();
    reader.onload = async ()=>{
      try{
        const res = await apiPost("/config/entete-fichier/apercu", { fileDataUrl: reader.result, filename: file.name });
        window.__cfgEnteteApercu = { imageDataUrl: res.imageDataUrl, nomFichier: file.name };
        const zone = document.getElementById("cfg-entete-apercu-zone");
        const img = document.getElementById("cfg-entete-apercu-img");
        const slider = document.getElementById("cfg-entete-hauteur");
        const val = document.getElementById("cfg-entete-hauteur-val");
        const cropDiv = document.getElementById("cfg-entete-apercu-crop");
        const fullBtn = document.getElementById("cfg-entete-pleine-page");
        const infoP = document.getElementById("cfg-entete-hauteur-info");
        if(img) img.src = res.imageDataUrl;
        if(zone) zone.style.display = "block";
        const pageHauteurMM = res.pageHauteurMM || 297;
        const majCrop = ()=>{
          const h = parseFloat(slider.value)||35;
          if(val) val.textContent = h;
          if(cropDiv) cropDiv.style.height = Math.min(100, (h / pageHauteurMM) * 100) + "%";
          if(infoP){
            infoP.textContent = h > 60
              ? "Toute la zone sélectionnée (logo, filigrane, pied de page…) sera utilisée comme arrière-plan derrière la facture, qui commencera normalement en haut de page."
              : "Le contenu de la facture commencera juste sous ce bandeau.";
          }
        };
        if(slider){ slider.max = Math.ceil(pageHauteurMM); slider.value = 35; slider.oninput = majCrop; majCrop(); }
        if(fullBtn) fullBtn.onclick = ()=>{ slider.value = Math.ceil(pageHauteurMM); majCrop(); };
      }catch(err){ toast(err.message, true); }
      finally{ statut.remove(); }
    };
    reader.readAsDataURL(file);
  });

  c.querySelector("#cfg-entete-confirmer")?.addEventListener("click", async ()=>{
    const apercu = window.__cfgEnteteApercu;
    if(!apercu){ toast("Importez d'abord un fichier PDF.", true); return; }
    const slider = document.getElementById("cfg-entete-hauteur");
    const hauteurMM = parseFloat(slider?.value)||35;
    try{
      const saved = await apiPut("/config/entete-fichier", {
        imageDataUrl: apercu.imageDataUrl, hauteurMM, nomFichier: apercu.nomFichier,
      });
      Object.assign(state.config, saved);
      window.__cfgEnteteApercu = undefined;
      toast("En-tête importé enregistré.");
      render();
    }catch(e){ toast(e.message, true); }
  });

  // Couleurs du tableau : garder le selecteur <input type=color> et son champ
  // texte hexadecimal synchronises dans les deux sens.
  const syncCouleur = (colorId, hexId) => {
    const colorEl = c.querySelector("#"+colorId), hexEl = c.querySelector("#"+hexId);
    if(!colorEl || !hexEl) return;
    colorEl.addEventListener("input", ()=>{ hexEl.value = colorEl.value; });
    hexEl.addEventListener("input", ()=>{
      const v = hexEl.value.trim();
      if(/^#[0-9a-fA-F]{6}$/.test(v)) colorEl.value = v;
    });
  };
  syncCouleur("cfg-couleur-table-entete", "cfg-couleur-table-entete-hex");
  syncCouleur("cfg-couleur-table-texte", "cfg-couleur-table-texte-hex");

  c.querySelector("#cfg-entreprise-save")?.addEventListener("click", async ()=>{
    // Le logo et l'en-tete sont renvoyes tels quels : ils doivent etre charges, sinon l'enregistrement les effacerait.
    try{ await configEntrepriseComplete(); }catch(e){ toast(e.message, true); return; }
    const mode = state.config.enteteMode === "fichier" ? "fichier" : "formulaire";
    const val = (id, fallback)=>{ const el = document.getElementById(id); return el ? el.value.trim() : (fallback||""); };
    const valCouleur = (id, fallback)=>{ const v = val(id, fallback); return /^#[0-9a-fA-F]{6}$/.test(v) ? v : fallback; };
    const body = {
      nomEntreprise: (mode==='formulaire' ? val("cfg-nom-ent") : state.config.nomEntreprise) || "NyvoraStock",
      activite: mode==='formulaire' ? val("cfg-activite") : (state.config.activite||""),
      adresse: mode==='formulaire' ? val("cfg-adresse") : (state.config.adresse||""),
      ville: state.config.ville || "",
      telephone: state.config.telephone || "",
      email: mode==='formulaire' ? val("cfg-email") : (state.config.email||""),
      rccm: val("cfg-rccm"),
      niu: val("cfg-niu"),
      tauxTVA: parseFloat(document.getElementById("cfg-tva").value)||0,
      tauxIR: parseFloat(document.getElementById("cfg-ir").value)||0,
      logoDataUrl: mode==='formulaire'
        ? (window.__cfgLogoDataUrl !== undefined ? window.__cfgLogoDataUrl : (state.config.logoDataUrl||""))
        : (state.config.logoDataUrl||""),
      signataireNom: val("cfg-sign-nom"),
      signataireFonction: val("cfg-sign-fonction", "Directeur Général") || "Directeur Général",
      enteteMode: mode,
      enteteImageDataUrl: state.config.enteteImageDataUrl || "",
      enteteHauteurMM: state.config.enteteHauteurMM || 35,
      enteteNomFichier: state.config.enteteNomFichier || "",
      couleurTableEntete: valCouleur("cfg-couleur-table-entete-hex", "#8FC24E"),
      couleurTableTexte: valCouleur("cfg-couleur-table-texte-hex", "#111111"),
    };
    try{
      const saved = await apiPut("/config/entreprise", body);
      Object.assign(state.config, saved);
      window.__cfgLogoDataUrl = undefined;
      toast("En-tête des documents commerciaux enregistré.");
      render();
    }catch(e){ toast(e.message, true); }
  });

  c.querySelector("#cfg-colonnes-save")?.addEventListener("click", async ()=>{
    const payload = {};
    DOC_TYPES.forEach(dt=>{
      payload[dt.id] = COLONNES_CLES.map(ck=>{
        const labelEl = document.querySelector(`[data-col-label="${dt.id}:${ck.key}"]`);
        const visEl = document.querySelector(`[data-col-visible="${dt.id}:${ck.key}"]`);
        return { key: ck.key, label: (labelEl?.value||"").trim() || ck.nomChamp, visible: !!visEl?.checked };
      });
    });
    try{
      const saved = await apiPut("/config/colonnes-documents", payload);
      state.colonnesDocuments = saved;
      toast("Colonnes des documents enregistrées.");
      render();
    }catch(e){ toast(e.message, true); }
  });
  c.querySelectorAll("[data-col-reset]").forEach(btn=>btn.addEventListener("click", ()=>{
    const dtId = btn.getAttribute("data-col-reset");
    state.colonnesDocuments = state.colonnesDocuments || {};
    state.colonnesDocuments[dtId] = JSON.parse(JSON.stringify(COLONNES_DOC_DEFAUT_JS[dtId]));
    toast("Colonnes réinitialisées pour ce document (pense à cliquer sur Enregistrer).");
    render();
  }));

  c.querySelector("#ia-settings-save")?.addEventListener("click", iaSauvegarderParametres);
  c.querySelector("#ia-fournisseur")?.addEventListener("change", (e)=>{
    const estGemini = e.target.value !== "anthropic";
    const blocGemini = c.querySelector("#ia-bloc-gemini");
    const blocAnthropic = c.querySelector("#ia-bloc-anthropic");
    if(blocGemini) blocGemini.style.display = estGemini ? "" : "none";
    if(blocAnthropic) blocAnthropic.style.display = estGemini ? "none" : "";
  });

  // Assistant IA — chatbot
  c.querySelector("#ia-chat-envoyer")?.addEventListener("click", iaEnvoyerMessageChat);
  c.querySelector("#ia-chat-effacer")?.addEventListener("click", iaEffacerConversation);
  c.querySelector("#ia-nouvelle-conv")?.addEventListener("click", iaNouvelleConversation);
  const iaChatInput = c.querySelector("#ia-chat-input");
  if(iaChatInput){
    iaChatInput.addEventListener("keydown", e=>{ if(e.key==="Enter"){ e.preventDefault(); iaEnvoyerMessageChat(); } });
    iaChatInput.addEventListener("input", e=>{ window.__iaChatBrouillon = e.target.value; });
  }
  c.querySelectorAll(".ia-conv-item").forEach(el=>{
    el.addEventListener("click", e=>{
      if(e.target.closest(".ia-conv-suppr")) return;
      const id = parseInt(el.dataset.convId, 10);
      if(id !== window.__iaConversationActive) iaOuvrirConversation(id);
    });
  });
  c.querySelectorAll(".ia-conv-suppr").forEach(el=>{
    el.addEventListener("click", async e=>{
      e.stopPropagation();
      const id = parseInt(el.dataset.convId, 10);
      if(await customConfirm("Cette action est irréversible.", {title:"Supprimer cette conversation ?"})) await iaSupprimerConversation(id);
    });
  });

  // Paramètres : tuiles de la grille (redirigent directement vers la sous-page), lien de retour, choix du thème
  c.querySelectorAll("[data-param-section]").forEach(t=>t.addEventListener("click", ()=>{
    navigateSettings(t.getAttribute("data-param-section"));
  }));
  c.querySelectorAll("[data-param-back]").forEach(t=>t.addEventListener("click", ()=>{
    navigateSettings("parametres");
  }));
  c.querySelectorAll("[data-theme-choice]").forEach(t=>t.addEventListener("click", ()=>{
    setTheme(t.getAttribute("data-theme-choice"));
  }));
  c.querySelector("#param-search")?.addEventListener("input", (e)=>{
    window.__paramSearch = e.target.value;
    filterParamTiles();
  });

  // Documents
  c.querySelectorAll("[data-doc]").forEach(b=>b.addEventListener("click",()=>{
    ouvrirEditeurDocument(b.dataset.doc);
  }));

  // Clients
  c.querySelector("#btn-new-client")?.addEventListener("click", ()=>{ route="clients-add"; render(); });
  c.querySelectorAll("[data-cl-detail]").forEach(b=>b.addEventListener("click", ()=>clientDetailModal(parseInt(b.dataset.clDetail))));
  c.querySelector("#cf-q")?.addEventListener("input", e=>{
    window.__clientFilter = e.target.value; render();
    const i=document.getElementById("cf-q"); if(i){ i.focus(); i.selectionStart=i.value.length; }
  });
  c.querySelector("#hist-q")?.addEventListener("input", e=>{
    window.__histQ = e.target.value; render();
    const i=document.getElementById("hist-q"); if(i){ i.focus(); i.selectionStart=i.value.length; }
  });
  c.querySelector("#cl-nom")?.addEventListener("input", e=>{
    const q = e.target.value.trim().toLowerCase();
    const box = document.getElementById("cl-dup-warning");
    if(!q){ box.innerHTML=""; return; }
    const doublons = state.clients.filter(cl=>cl.nom.toLowerCase().includes(q));
    box.innerHTML = doublons.length? `<p style="color:var(--amber-600);font-size:12.5px;margin:10px 0 0;">${LANG==="en"
      ? `⚠ Similar client(s) already exist: ${doublons.map(d=>esc(d.nom)).join(", ")}`
      : `⚠ Client(s) similaire(s) déjà existant(s) : ${doublons.map(d=>esc(d.nom)).join(", ")}`}</p>` : "";
  });
  c.querySelector("#cl-save")?.addEventListener("click", async ()=>{
    const nom = document.getElementById("cl-nom").value.trim();
    if(!nom){ toast("Le nom du client est requis.", true); return; }
    const type = document.getElementById("cl-type").value;
    const extra = {};
    [["cl-siege","siege"],["cl-bp","boitePostale"],["cl-rccm","rccm"],["cl-niu","niu"],
     ["cl-contribuable","contribuable"],["cl-tel","telephone"],["cl-email","email"],["cl-web","web"]].forEach(([id,key])=>{
      extra[key] = document.getElementById(id)?.value.trim() || "";
    });
    try{
      await apiPost("/clients", {nom, type, ...extra});
      toast("Client ajouté."); route="clients"; await refresh();
    }catch(e){ toast(e.message, true); }
  });
  c.querySelectorAll("[data-cl-del]").forEach(b=>b.addEventListener("click", async ()=>{
    const id=parseInt(b.dataset.clDel); const cl=state.clients.find(x=>x.id===id);
    if(!(await customConfirm("Cette action est irréversible.", {title:`Supprimer le client "${cl.nom}" ?`}))) return;
    try{ await apiDelete(`/clients/${id}`); toast("Client supprimé."); await refresh(); }
    catch(e){ toast(e.message, true); }
  }));

  // ---- Centre Email ----
  c.querySelector("#btn-email-compose")?.addEventListener("click", ()=>emailComposerModal());
  c.querySelector("#btn-email-refresh")?.addEventListener("click", emailChargerBoiteReception);
  // Délégation d'évènement : le panneau "#email-inbox-panel" existe dès le rendu initial,
  // mais son contenu (les lignes de messages) n'arrive qu'après l'appel API asynchrone
  // emailChargerBoiteReception(). Attacher le clic directement sur les lignes (comme avant,
  // via querySelectorAll) ne fonctionnait donc jamais : on écoute plutôt les clics sur le
  // panneau lui-même et on retrouve la ligne cliquée avec closest().
  c.querySelector("#email-inbox-panel")?.addEventListener("click", async (e)=>{
    const row = e.target.closest("[data-email-open]");
    if(!row || row.classList.contains("email-row-loading")) return;
    // Un seul mail peut etre ouvert a la fois : si une ouverture est deja en cours
    // (une autre ligne charge son contenu via IMAP), on ignore le clic tant qu'elle
    // n'est pas terminee, plutot que de laisser partir deux requetes en parallele.
    const panel = c.querySelector("#email-inbox-panel");
    if(panel && panel.classList.contains("email-inbox-locked")) return;
    if(panel) panel.classList.add("email-inbox-locked");
    const uid = row.dataset.emailOpen;
    // Retour visuel immediat : la lecture reelle passe par IMAP (connexion + authentification
    // a chaque ouverture), donc quelques centaines de ms a quelques secondes peuvent s'ecouler.
    // Sans indicateur, l'interface semblait figee pendant ce temps.
    row.classList.add("email-row-loading");
    const avatarEl = row.querySelector(".email-avatar");
    const avatarOriginal = avatarEl ? avatarEl.innerHTML : "";
    if(avatarEl) avatarEl.innerHTML = spinnerHTML(0.5, "#fff");
    try{
      const msg = await apiGet(`/email/inbox/${uid}`);
      openModal(`
        <h3>${esc(msg.sujet)||'(sans sujet)'}</h3>
        <p class="modal-sub">De ${esc(msg.de)} · ${esc(msg.date)}</p>
        <div style="max-height:320px;overflow-y:auto;white-space:pre-wrap;font-size:13px;line-height:1.6;border:1px solid var(--border);border-radius:8px;padding:14px;margin-bottom:14px;">${esc(msg.corps)||'(message vide)'}</div>
        <div style="display:flex;gap:10px;">
          <button class="btn btn-primary" id="btn-email-reply">${ic('mail')}Répondre</button>
          <button class="btn btn-outline" id="btn-email-delete-msg">${ic('trash')}Supprimer</button>
          <button class="btn btn-outline" id="modal-cancel">Fermer</button>
        </div>`);
      document.getElementById("modal-cancel").onclick = closeModal;
      document.getElementById("btn-email-reply").onclick = ()=>{
        closeModal();
        const sujet = msg.sujet || "";
        emailComposerModal({to: msg.de, subject: sujet.startsWith("Re:")? sujet : `Re: ${sujet}`, body: `\n\n--- Message original de ${msg.de||""} ---\n${msg.corps||""}`, replyUid: uid});
      };
      document.getElementById("btn-email-delete-msg").onclick = async ()=>{
        if(!(await customConfirm("Ce message sera définitivement supprimé.", {title:"Supprimer ce message ?"}))) return;
        const btnDel = document.getElementById("btn-email-delete-msg");
        const restaurerDel = boutonChargement(btnDel, "Suppression...");
        try{ await apiDelete(`/email/inbox/${uid}`); toast("Message supprimé."); closeModal(); emailChargerBoiteReception(); }
        catch(e){ toast(e.message, true); restaurerDel(); }
      };
      // Le message vient d'être marqué comme lu côté serveur (IMAP \Seen) : mettre à jour
      // aussitôt l'apparence de la ligne, sans attendre un rafraîchissement manuel.
      row.classList.remove("unread");
      const dot = row.querySelector(".email-unread-dot");
      if(dot) dot.outerHTML = '<span style="width:8px;flex:none;"></span>';
      const cached = (window.__emailInbox||[]).find(m=>m.uid===uid);
      if(cached) cached.lu = true;
    }catch(e){ toast(e.message, true); }
    finally{
      row.classList.remove("email-row-loading");
      if(avatarEl) avatarEl.innerHTML = avatarOriginal;
      if(panel) panel.classList.remove("email-inbox-locked");
    }
  });
  c.querySelector("#btn-email-save")?.addEventListener("click", async ()=>{
    const body = {
      actif: document.getElementById("em-actif").value === "1",
      emailEntreprise: document.getElementById("em-email").value.trim(),
      nomExpediteur: document.getElementById("em-nom").value.trim(),
      replyTo: document.getElementById("em-replyto").value.trim(),
      signature: document.getElementById("em-signature").value,
      notifierStockFaible: document.getElementById("em-notif-stock").checked,
      notifierNouveauClient: document.getElementById("em-notif-client").checked,
      notifierNouveauFournisseur: document.getElementById("em-notif-fournisseur").checked,
      notifierAchat: document.getElementById("em-notif-achat").checked,
      notifierMotDePasse: document.getElementById("em-notif-mdp").checked,
      notifierNouveauProduit: document.getElementById("em-prod-actif").value === "1",
      notifProduitsDestinataires: document.getElementById("em-prod-dest").value.trim(),
      rapportsAutoActif: document.getElementById("em-rap-actif").value === "1",
      rapportsFrequence: document.getElementById("em-rap-freq").value,
      rapportsHeure: document.getElementById("em-rap-heure").value || "07:00",
      rapportsDestinataires: document.getElementById("em-rap-dest").value.trim(),
      rapportsInclureProduits: document.getElementById("em-rap-produits").checked,
      rapportsInclureClients: document.getElementById("em-rap-clients").checked,
      rapportsInclureMouvements: document.getElementById("em-rap-mouvements").checked,
    };
    const btn = c.querySelector("#btn-email-save");
    const restaurer = boutonChargement(btn, "Enregistrement...");
    try{
      window.__emailSettings = await apiPut("/email/settings", body);
      toast("Paramètres email enregistrés.");
    }catch(e){ toast(e.message, true); }
    finally{ restaurer(); }
  });
  c.querySelector("#btn-email-test")?.addEventListener("click", async ()=>{
    const zone = document.getElementById("email-test-result");
    const btn = c.querySelector("#btn-email-test");
    const restaurer = boutonChargement(btn, "Test...");
    zone.innerHTML = `<div style="display:flex;align-items:center;gap:10px;font-size:12.5px;color:var(--muted);">${spinnerHTML(0.9)}Test en cours...</div>`;
    try{
      const r = await apiPost("/email/test-connection", {});
      let html = "";
      if(r.smtp) html += `<div style="padding:10px 12px;border-radius:8px;margin-bottom:8px;background:${r.smtp.ok?'#EAF7EE':'#FBE7E5'};color:${r.smtp.ok?'var(--green-600)':'var(--red-600)'};font-size:12.5px;">${r.smtp.ok?'✅':'❌'} ${esc(r.smtp.message)}</div>`;
      if(r.imap) html += `<div style="padding:10px 12px;border-radius:8px;background:${r.imap.ok?'#EAF7EE':'#FBE7E5'};color:${r.imap.ok?'var(--green-600)':'var(--red-600)'};font-size:12.5px;">${r.imap.ok?'✅':'❌'} ${esc(r.imap.message)}</div>`;
      zone.innerHTML = html;
    }catch(e){ zone.innerHTML = `<div style="padding:10px 12px;border-radius:8px;background:#FBE7E5;color:var(--red-600);font-size:12.5px;">❌ ${esc(e.message)}</div>`; }
    finally{ restaurer(); }
  });
  c.querySelector("#btn-email-rap-test")?.addEventListener("click", async ()=>{
    const zone = document.getElementById("email-rap-test-result");
    const btn = c.querySelector("#btn-email-rap-test");
    const restaurer = boutonChargement(btn, "Envoi...");
    zone.innerHTML = `<div style="display:flex;align-items:center;gap:10px;font-size:12.5px;color:var(--muted);">${spinnerHTML(0.9)}Génération et envoi du rapport...</div>`;
    try{
      const r = await apiPost("/email/rapports-programmes/test", {});
      zone.innerHTML = `<div style="padding:10px 12px;border-radius:8px;background:#EAF7EE;color:var(--green-600);font-size:12.5px;">✅ Rapport envoyé à ${esc(r.destinataire)} (${esc(r.fichier)}).</div>`;
      toast("Rapport envoyé.");
    }catch(e){
      zone.innerHTML = `<div style="padding:10px 12px;border-radius:8px;background:#FBE7E5;color:var(--red-600);font-size:12.5px;">❌ ${esc(e.message)}</div>`;
    }
    finally{ restaurer(); }
  });
  c.querySelector("#btn-email-prod-test")?.addEventListener("click", async ()=>{
    const zone = document.getElementById("email-prod-test-result");
    const btn = c.querySelector("#btn-email-prod-test");
    const restaurer = boutonChargement(btn, "Envoi...");
    zone.innerHTML = `<div style="display:flex;align-items:center;gap:10px;font-size:12.5px;color:var(--muted);">${spinnerHTML(0.9)}Envoi de l'exemple...</div>`;
    try{
      const r = await apiPost("/email/notification-produit/test", {});
      zone.innerHTML = `<div style="padding:10px 12px;border-radius:8px;background:#EAF7EE;color:var(--green-600);font-size:12.5px;">✅ Exemple envoyé à ${esc(r.destinataire)}.</div>`;
    }catch(e){
      zone.innerHTML = `<div style="padding:10px 12px;border-radius:8px;background:#FBE7E5;color:var(--red-600);font-size:12.5px;">❌ ${esc(e.message)}</div>`;
    }
    finally{ restaurer(); }
  });
}

// icones topbar (inserees apres coup pour eviter souci d'echappement de template)
document.getElementById("btn-actualiser").innerHTML = ic('sync');
document.getElementById("btn-quick-search").innerHTML = ic('search');
document.getElementById("btn-mail").innerHTML = ic('mail');
document.getElementById("btn-notif").insertAdjacentHTML("afterbegin", ic('bell'));
document.getElementById("btn-mail").addEventListener("click", ()=>{ route = "email"; render(); });

// Recherche rapide accessible depuis n'importe quel ecran : icone topbar + raccourci Ctrl+K / Cmd+K
