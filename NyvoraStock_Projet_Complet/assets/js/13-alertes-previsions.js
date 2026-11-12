/* NyvoraStock — alertes-previsions
   Alertes de stock et previsions.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_alertes(){
  window.__alertFilter = window.__alertFilter || "";
  const q = window.__alertFilter.toLowerCase();
  const matchQ = a => !q || a.produitNom.toLowerCase().includes(q) || a.message.toLowerCase().includes(q);
  const actives = state.alertes.filter(a=>a.statut==="ACTIVE" && matchQ(a));
  const resolues = state.alertes.filter(a=>a.statut==="RESOLUE" && matchQ(a));
  const pillClass = n => (n==="RUPTURE"||n==="STOCK_CRITIQUE") ? "rouge" : n==="STOCK_FAIBLE" ? "ambre" : n==="SURSTOCKAGE" ? "bleu" : "gris";
  return `
  <div class="page-title">Alertes</div>
  <div class="page-sub">${LANG==="en"
    ? `${state.alertes.filter(a=>a.statut==="ACTIVE").length} active alert(s) out of ${state.alertes.length} total`
    : `${state.alertes.filter(a=>a.statut==="ACTIVE").length} alerte(s) active(s) sur ${state.alertes.length} au total`}</div>
  <div class="toolbar">${searchBox("alert-q","Rechercher un produit ou un message...", window.__alertFilter)}</div>
  <div class="panel">
    <div class="panel-title"><span class="dot" style="background:var(--red-600)"></span>Alertes actives</div>
    ${actives.length? `<table><thead><tr><th>Niveau</th><th>Produit</th><th>Message</th><th>Date</th><th></th></tr></thead><tbody>
      ${actives.map(a=>`<tr><td><span class="pill ${pillClass(a.niveau)}">${NIVEAU_LABEL[a.niveau]||a.niveau}</span></td><td style="font-weight:600;">${esc(a.produitNom)}</td><td>${esc(a.message)}</td><td style="color:var(--muted);font-size:11.5px;">${a.dateHeure}</td>
      <td><button class="btn btn-outline btn-sm" data-resolve="${a.id}">Marquer résolue</button></td></tr>`).join("")}
    </tbody></table>` : `<div class="empty">${ic('check')}<div>${LANG==="en"?`No active alerts${q?' for this search':''}.`:`Aucune alerte active${q? ' pour cette recherche':''}.`}</div></div>`}
  </div>
  <div class="panel">
    <div class="panel-title"><span class="dot" style="background:var(--muted)"></span>Historique résolu</div>
    ${resolues.length? `<table><thead><tr><th>Niveau</th><th>Produit</th><th>Message</th><th>Date</th></tr></thead><tbody>
      ${resolues.slice(0,10).map(a=>`<tr><td><span class="pill gris">${NIVEAU_LABEL[a.niveau]||a.niveau}</span></td><td>${esc(a.produitNom)}</td><td>${esc(a.message)}</td><td style="color:var(--muted);font-size:11.5px;">${a.dateHeure}</td></tr>`).join("")}
    </tbody></table>`: `<div class="empty">${LANG==="en"?`No resolved alerts${q?' for this search':''}.`:`Aucune alerte résolue${q? ' pour cette recherche':''}.`}</div>`}
  </div>`;
}

function view_previsions(){
  const list = state.produits.filter(p=>p.quantite<=p.quantiteMin).map(p=>({...p, reco: Math.max(p.quantiteMax-p.quantite, p.quantiteMin*2)}));
  return `
  <div class="page-title">Prévisions de réapprovisionnement</div>
  <div class="page-sub">Basées sur les seuils min/max définis pour chaque produit.</div>
  <div class="panel" style="padding:0;">
  ${list.length? `<table><thead><tr><th>Produit</th><th>Stock actuel</th><th>Seuil min</th><th>Stock max</th><th>Qté recommandée</th><th>Fournisseur</th></tr></thead><tbody>
    ${list.map(p=>`<tr><td style="font-weight:600;">${esc(p.nom)}</td><td class="num">${p.quantite}</td><td>${p.quantiteMin}</td><td>${p.quantiteMax}</td><td style="color:var(--green-600);font-weight:700;">+${p.reco}</td><td>${esc(p.fournisseur)}</td></tr>`).join("")}
  </tbody></table>` : `<div class="empty">${ic('check')}<div>Aucun réapprovisionnement nécessaire actuellement.</div></div>`}
  </div>

  ${view_previsions_ia()}`;
}

/* =========================================================
   ANALYSE IA DU MARCHE (produits, categories, clients)
   -> suggestions et actions correctives pour l'entreprise
========================================================= */
window.__iaAnalyseEnCours = window.__iaAnalyseEnCours || false;
window.__iaAnalyseErreur = window.__iaAnalyseErreur || null;

function iaPrioritePill(p){
  const cls = p==="HAUTE" ? "rouge" : p==="MOYENNE" ? "ambre" : "gris";
  const label = p==="HAUTE" ? "Priorité haute" : p==="MOYENNE" ? "Priorité moyenne" : "Priorité basse";
  return `<span class="pill ${cls}">${label}</span>`;
}

function view_previsions_ia(){
  const a = window.__iaAnalyse;
  const enCours = window.__iaAnalyseEnCours;
  const err = window.__iaAnalyseErreur;

  const entete = `
  <div class="panel" style="margin-top:16px;">
    <div class="panel-title" style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
      <span><span class="dot" style="background:var(--blue-600,#2563eb)"></span>Analyse IA du marché</span>
      <button class="btn btn-primary btn-sm ${enCours?'btn-loading':''}" id="btn-ia-analyser" ${enCours?'disabled':''}>
        ${enCours? `${spinnerHTML(0.45)} Analyse en cours...` : (a? "Actualiser l'analyse" : "Lancer l'analyse IA")}
      </button>
    </div>
    <p style="font-size:13px;color:var(--muted);margin:-4px 0 4px;">
      L'IA étudie les produits, catégories et clients (ventes, rotations, ruptures, surstocks, impayés) pour proposer des recommandations de réapprovisionnement et des actions correctives.
    </p>
    ${a? `<p style="font-size:11.5px;color:var(--muted);margin:0 0 10px;">${translateString("Dernière analyse")} : ${esc(a.genereLe||"")}${a.generePar? " "+(LANG==="en"?"by":"par")+" "+esc(a.generePar):""}</p>` : ""}
    ${err? `<div class="empty" style="color:var(--red-600);">${esc(err)}</div>` : ""}
  </div>`;

  if(enCours && !a){
    return entete + `<div class="panel">${loadingBlockHTML("Génération de l'analyse en cours, merci de patienter...")}</div>`;
  }
  if(a === undefined){
    return entete + `<div class="panel">${loadingBlockHTML("Chargement de la dernière analyse...")}</div>`;
  }
  if(!a){
    return entete;
  }

  const tendances = a.tendances||[];
  const recos = a.recommandationsReappro||[];
  const actions = a.actionsCorrectives||[];
  const risques = a.risques||[];

  return entete + `
  <div class="panel">
    <div class="panel-title"><span class="dot"></span>Résumé</div>
    <p style="font-size:13.5px;line-height:1.6;">${esc(a.resume||"")}</p>
  </div>

  ${tendances.length? `<div class="panel">
    <div class="panel-title"><span class="dot"></span>Tendances observées</div>
    <ul style="margin:0;padding-left:20px;font-size:13.5px;line-height:1.8;">
      ${tendances.map(t=>`<li>${esc(t)}</li>`).join("")}
    </ul>
  </div>` : ""}

  ${recos.length? `<div class="panel" style="padding:0;">
    <div class="panel-title" style="padding:16px 16px 0;"><span class="dot"></span>Recommandations de réapprovisionnement</div>
    <table><thead><tr><th>Produit</th><th>Action suggérée</th><th>Priorité</th></tr></thead><tbody>
      ${recos.map(r=>`<tr><td style="font-weight:600;">${esc(r.produit||"")}</td><td>${esc(r.action||"")}</td><td>${iaPrioritePill(r.priorite)}</td></tr>`).join("")}
    </tbody></table>
  </div>` : ""}

  ${actions.length? `<div class="panel">
    <div class="panel-title"><span class="dot" style="background:var(--green-600)"></span>Actions correctives pour l'entreprise</div>
    <ul style="margin:0;padding-left:20px;font-size:13.5px;line-height:1.8;">
      ${actions.map(t=>`<li>${esc(t)}</li>`).join("")}
    </ul>
  </div>` : ""}

  ${risques.length? `<div class="panel">
    <div class="panel-title"><span class="dot" style="background:var(--red-600)"></span>Risques identifiés</div>
    <ul style="margin:0;padding-left:20px;font-size:13.5px;line-height:1.8;">
      ${risques.map(t=>`<li>${esc(t)}</li>`).join("")}
    </ul>
  </div>` : ""}`;
}

// Meme correctif que sauvegardesChargerEtAfficher plus haut (verrou anti-doublon).
async function iaChargerDerniereAnalyseEtAfficher(){
  if(window.__iaDerniereAnalyseChargement) return;
  window.__iaDerniereAnalyseChargement = true;
  try{
    const res = await apiGet("/ia/derniere-analyse");
    window.__iaAnalyse = res.analyse || null;
  }catch(e){
    window.__iaAnalyse = null;
  }
  window.__iaDerniereAnalyseChargement = false;
  if(route==="previsions") render();
}

async function iaLancerAnalyse(){
  window.__iaAnalyseEnCours = true;
  window.__iaAnalyseErreur = null;
  render();
  try{
    window.__iaAnalyse = await apiPost("/ia/analyse-marche", {langue: LANG});
  }catch(e){
    window.__iaAnalyseErreur = e.message;
  }finally{
    window.__iaAnalyseEnCours = false;
    render();
  }
}

/* =========================================================
   ASSISTANT IA — chatbot synchronisé en direct avec le système
========================================================= */
window.__iaChatHistorique = window.__iaChatHistorique || [];
window.__iaChatEnCours = window.__iaChatEnCours || false;
window.__iaChatBrouillon = window.__iaChatBrouillon || "";
window.__iaConversations = window.__iaConversations || null;   // liste chargée depuis le serveur
window.__iaConversationActive = window.__iaConversationActive || null; // id de la conversation ouverte
window.__iaConvChargement = window.__iaConvChargement || false;
