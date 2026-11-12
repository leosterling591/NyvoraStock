/* NyvoraStock — clients
   Clients et fiche client detaillee.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_clients(mode){
  if(mode==="clients-add"){
    return `
    <div class="page-title">Ajouter un client</div>
    <div class="page-sub">Enregistrez un nouveau client ou une entreprise dans votre fichier clients.txt.</div>
    <div class="panel" style="max-width:560px;">
      <div class="form-grid">
        <div class="field full"><label>Nom</label><input id="cl-nom" type="text" autocomplete="off"></div>
        <div class="field full"><label>Type</label><select id="cl-type"><option value="Client">Client</option><option value="Entreprise">Entreprise</option></select></div>
      </div>
      <details style="margin-top:6px;">
        <summary style="cursor:pointer;font-size:12.5px;color:var(--blue-600);font-weight:600;">Informations d'identification (facultatif)</summary>
        <div class="form-grid" style="margin-top:10px;">
          <div class="field"><label>Siège social</label><input id="cl-siege" type="text"></div>
          <div class="field"><label>Boîte postale</label><input id="cl-bp" type="text"></div>
          <div class="field"><label>RCCM</label><input id="cl-rccm" type="text"></div>
          <div class="field"><label>NIU</label><input id="cl-niu" type="text"></div>
          <div class="field"><label>Numéro contribuable</label><input id="cl-contribuable" type="text"></div>
          <div class="field"><label>Téléphone</label><input id="cl-tel" type="text"></div>
          <div class="field"><label>Email</label><input id="cl-email" type="text"></div>
          <div class="field"><label>Site web</label><input id="cl-web" type="text"></div>
        </div>
      </details>
      <div id="cl-dup-warning"></div>
      <div class="form-actions" style="justify-content:flex-start;margin-top:18px;"><button class="btn btn-primary" id="cl-save">${ic('check')}Ajouter le client</button></div>
    </div>`;
  }
  if(mode==="clients-hist"){
    window.__histQ = window.__histQ || "";
    const q = window.__histQ.toLowerCase();
    let lignes = [];
    state.clients.forEach(c=>{
      (c.produits||[]).forEach((p,idx)=>{
        lignes.push({client:c.nom, clientId:c.id, ...p});
      });
    });
    if(q) lignes = lignes.filter(l=>l.client.toLowerCase().includes(q) || l.nom.toLowerCase().includes(q));
    lignes.sort((a,b)=> (b.dateHeure||"").localeCompare(a.dateHeure||""));
    return `
    <div class="page-title">Historique des achats</div>
    <div class="page-sub">${LANG==="en"?`${lignes.length} product(s) taken, across all clients.`:`${lignes.length} produit(s) pris, tous clients confondus.`}</div>
    <div class="toolbar">${searchBox("hist-q","Rechercher un client ou un produit...", window.__histQ)}</div>
    <div class="panel" style="padding:0;">
    ${lignes.length? `<table><thead><tr><th>Date</th><th>Client</th><th>Produit</th><th>Qté</th><th>Montant</th><th>Payé</th><th>Statut</th></tr></thead><tbody>
      ${lignes.map(l=>`<tr><td style="color:var(--muted);font-size:11.5px;">${l.dateHeure||'—'}</td><td>${esc(l.client)}</td><td>${esc(l.nom)}</td><td>${l.quantite||1}</td><td>${fmtFCFA(l.montant)}</td><td>${fmtFCFA(l.montantPaye)}</td><td>${l.montantPaye>=l.montant? `<span class="pill vert">Soldé</span>`:`<span class="pill ambre">Reste ${fmtFCFA(l.montant-l.montantPaye)}</span>`}</td></tr>`).join("")}
    </tbody></table>`:`<div class="empty">Aucun achat enregistré pour le moment.</div>`}
    </div>`;
  }
  window.__clientFilter = window.__clientFilter || "";
  const q = window.__clientFilter.toLowerCase();
  const clientsFiltres = state.clients.filter(c=>!q || c.nom.toLowerCase().includes(q));
  return `
  <div class="page-title">Liste des clients</div>
  <div class="page-sub">${state.clients.length} ${translateString("client(s)/entreprise(s) enregistré(s)")}</div>
  ${bulkBar("clients","client(s)")}
  <div class="toolbar">
    ${searchBox("cf-q","Rechercher un client (nom)...", window.__clientFilter)}
    <div class="spacer"></div>
    <button class="btn btn-primary" id="btn-new-client">${ic('plus')}Nouveau client</button>
  </div>
  <div class="panel" style="padding:0;">
    <table><thead><tr><th style="width:30px;"><input type="checkbox" id="cl-select-all" ${clientsFiltres.length && clientsFiltres.every(c=>selection.clients.has(c.id))?'checked':''}></th><th>ID</th><th>Nom</th><th>Type</th><th>Total dû</th><th>Payé</th><th>Statut</th><th></th></tr></thead>
    <tbody>${clientsFiltres.length? clientsFiltres.map(c=>{
      const total = (c.produits||[]).reduce((s,p)=>s+p.montant,0);
      const paye = (c.produits||[]).reduce((s,p)=>s+p.montantPaye,0);
      const solde = total-paye;
      return `<tr><td><input type="checkbox" class="row-check" data-sel-entity="clients" data-sel-id="${c.id}" ${selection.clients.has(c.id)?'checked':''}></td><td style="color:var(--muted)">#${c.id}</td><td style="font-weight:600;">${esc(c.nom)}</td><td><span class="pill gris">${esc(c.type)}</span></td>
      <td>${fmtFCFA(total)}</td><td>${fmtFCFA(paye)}</td>
      <td>${solde>0? `<span class="pill ambre">Reste ${fmtFCFA(solde)}</span>`: `<span class="pill vert">Soldé</span>`}</td>
      <td style="white-space:nowrap;"><button class="btn btn-outline btn-sm" data-cl-detail="${c.id}">Détails</button> <button class="icon-action" data-cl-del="${c.id}">${ic('trash')}</button></td></tr>`;
    }).join("") : `<tr><td colspan="8"><div class="empty">${ic('search')}<div>Aucun client ne correspond à la recherche.</div></div></td></tr>`}
    </tbody></table>
  </div>`;
}

let __cldEditIndex = null;

function clientDetailModal(clientId){
  const c = state.clients.find(x=>x.id===clientId);
  if(!c) return;
  const produits = c.produits||[];
  const total = produits.reduce((s,p)=>s+p.montant,0);
  const paye = produits.reduce((s,p)=>s+p.montantPaye,0);
  // On garde l'index d'origine (dans "produits", pas dans la sous-liste filtree) pour
  // pouvoir identifier une ligne precise meme quand plusieurs lignes portent le meme nom.
  const enCours = produits.map((p,i)=>({...p, __idx:i})).filter(p=>p.montantPaye < p.montant);

  const rows = produits.map((p,i)=>{
    if(__cldEditIndex===i){
      return `<tr style="background:var(--tint-blue);">
        <td><input id="cld-edit-nom" type="text" list="cld-produits-datalist" value="${esc(p.nom)}" style="width:120px;padding:4px 6px;font-size:12px;"></td>
        <td><input id="cld-edit-qte" type="number" min="1" value="${p.quantite||1}" style="width:55px;padding:4px 6px;font-size:12px;"></td>
        <td><input id="cld-edit-montant" type="number" min="0" value="${p.montant}" style="width:80px;padding:4px 6px;font-size:12px;"></td>
        <td><input id="cld-edit-paye" type="number" min="0" value="${p.montantPaye}" style="width:80px;padding:4px 6px;font-size:12px;"></td>
        <td style="font-size:11px;color:var(--muted);">${p.dateHeure||'—'}</td>
        <td style="white-space:nowrap;">
          <button class="icon-action" data-cld-save="${i}" title="Enregistrer">${ic('check')}</button>
          <button class="icon-action" data-cld-cancel title="Annuler">${ic('trash')}</button>
        </td>
      </tr>`;
    }
    return `<tr>
      <td>${esc(p.nom)}</td><td>${p.quantite||1}</td><td>${fmtFCFA(p.montant)}</td><td>${fmtFCFA(p.montantPaye)}</td>
      <td style="font-size:11px;color:var(--muted);">${p.dateHeure||'—'}</td>
      <td style="white-space:nowrap;">
        ${p.montantPaye>=p.montant? `<span class="pill vert">Soldé</span>` : `<span class="pill ambre">${fmtFCFA(p.montant-p.montantPaye)}</span>`}
        <button class="icon-action" data-cld-edit="${i}" title="Modifier">${ic('edit')}</button>
        <button class="icon-action" data-cld-delete="${i}" title="Supprimer">${ic('trash')}</button>
      </td>
    </tr>`;
  }).join("");

  openModal(`
    <h3>${esc(c.nom)}</h3>
    <p class="modal-sub">${esc(c.type)} · Total dû ${fmtFCFA(total)} · Payé ${fmtFCFA(paye)} · Reste ${fmtFCFA(total-paye)}</p>
    <div style="max-height:240px;overflow-y:auto;margin-bottom:16px;">
    ${produits.length? `<table><thead><tr><th>Produit</th><th>Qté</th><th>Montant</th><th>Payé</th><th>Date</th><th></th></tr></thead><tbody>
      ${rows}
    </tbody></table>` : `<div class="empty">Aucun produit enregistré pour ce client.</div>`}
    </div>

    <div class="panel" style="margin:0 0 14px;background:var(--tint-panel);">
      <div class="panel-title" style="font-size:13px;"><span class="dot"></span>Ajouter un produit pris</div>
      <div class="form-grid">
        <div class="field"><label>Produit</label><input id="cld-prod" type="text" list="cld-produits-datalist" placeholder="Tapez ou choisissez un produit..."></div>
        <datalist id="cld-produits-datalist">${state.produits.map(p=>`<option value="${esc(p.nom)}">`).join("")}</datalist>
        <div class="field"><label>Quantité</label><input id="cld-qte" type="number" min="1" value="1"></div>
        <div class="field full"><label>Montant dû (FCFA)</label><input id="cld-montant" type="number" min="0" value="0"></div>
      </div>
      <div class="form-actions" style="justify-content:flex-start;margin-top:12px;"><button class="btn btn-primary btn-sm" id="cld-add-produit">${ic('plus')}Ajouter</button></div>
    </div>

    <div class="panel" style="margin:0;background:var(--tint-panel);">
      <div class="panel-title" style="font-size:13px;"><span class="dot" style="background:var(--green-500)"></span>Enregistrer un paiement</div>
      ${enCours.length? `
      <div class="form-grid">
        <div class="field"><label>Ligne à régler</label><select id="cld-ligne">${enCours.map(p=>`<option value="${p.__idx}">${esc(p.nom)} — reste ${fmtFCFA(p.montant-p.montantPaye)} (${p.dateHeure||'—'})</option>`).join("")}</select></div>
        <div class="field"><label>Montant payé (FCFA)</label><input id="cld-paiement" type="number" min="0" value="0"></div>
      </div>
      <div class="form-actions" style="justify-content:flex-start;margin-top:12px;"><button class="btn btn-green btn-sm" id="cld-add-paiement">${ic('check')}Enregistrer le paiement</button></div>
      ` : `<div class="empty" style="padding:14px;">Toutes les lignes sont soldées.</div>`}
    </div>

    <div class="panel" style="margin:0 0 14px;background:var(--tint-panel);">
      <div class="panel-title" style="font-size:13px;"><span class="dot" style="background:var(--blue-600)"></span>Historique des emails</div>
      <div id="cld-email-hist">
        ${c.email ? loadingBlockHTML("Chargement de l'historique...")
                  : `<div class="empty" style="padding:14px;">Aucune adresse email enregistrée pour ce client.</div>`}
      </div>
    </div>

    <div class="form-actions" style="margin-top:18px;"><button class="btn btn-outline" id="modal-cancel">Fermer</button></div>
  `);
  document.getElementById("modal-cancel").onclick = ()=>{ __cldEditIndex=null; closeModal(); };

  // Chargement asynchrone de l'historique des emails : ne bloque pas l'ouverture de la
  // fiche client (le panneau affiche d'abord "Chargement...", comme pour la boîte de
  // réception, le temps que la requête IMAP/JSON réponde).
  if(c.email){
    (async ()=>{
      const zone = document.getElementById("cld-email-hist");
      if(!zone) return;
      try{
        const hist = await apiGet(`/email/historique?email=${encodeURIComponent(c.email)}`);
        zone.innerHTML = hist.length ? hist.map(h=>`
          <div style="padding:9px 0;border-bottom:1px solid var(--border-soft);">
            <div style="display:flex;justify-content:space-between;gap:10px;align-items:baseline;">
              <span style="font-weight:600;font-size:12.5px;">${esc(h.sujet)||'(sans sujet)'}</span>
              <span style="font-size:11px;color:var(--muted);flex:none;">${esc(h.date)}</span>
            </div>
            <div style="margin-top:4px;"><span class="pill ${h.estReponse?'ambre':'vert'}" style="font-size:10.5px;">${h.estReponse?'Réponse':'Envoyé'}</span></div>
            <div style="margin-top:6px;font-size:12px;color:var(--muted);white-space:pre-wrap;max-height:80px;overflow-y:auto;">${esc(h.corps)}</div>
          </div>`).join("") : `<div class="empty" style="padding:14px;">Aucun email envoyé à ce client pour le moment.</div>`;
      }catch(e){ zone.innerHTML = `<div class="empty" style="padding:14px;">${esc(e.message)}</div>`; }
    })();
  }

  document.getElementById("cld-add-produit")?.addEventListener("click", async ()=>{
    const nom = document.getElementById("cld-prod").value.trim();
    const quantite = parseInt(document.getElementById("cld-qte").value)||1;
    const montant = parseFloat(document.getElementById("cld-montant").value)||0;
    if(!nom){ toast("Indique le nom du produit.", true); return; }
    if(montant<=0){ toast("Indique un montant supérieur à 0.", true); return; }
    try{
      await apiPost(`/clients/${clientId}/produits`, {nom, quantite, montant, montantPaye:0});
      await loadAll();
      toast("Produit ajouté au compte du client.");
      clientDetailModal(clientId);
      render();
    }catch(e){ toast(e.message, true); }
  });
  document.getElementById("cld-add-paiement")?.addEventListener("click", async ()=>{
    const index = parseInt(document.getElementById("cld-ligne").value);
    const produitNom = produits[index]?.nom || "";
    const montant = parseFloat(document.getElementById("cld-paiement").value)||0;
    if(montant<=0){ toast("Indique un montant supérieur à 0.", true); return; }
    try{
      await apiPost(`/clients/${clientId}/paiement`, {produitNom, montant, index});
      await loadAll();
      toast("Paiement enregistré.");
      clientDetailModal(clientId);
      render();
    }catch(e){ toast(e.message, true); }
  });
  document.querySelectorAll("[data-cld-edit]").forEach(b=>b.addEventListener("click", ()=>{
    __cldEditIndex = parseInt(b.dataset.cldEdit);
    clientDetailModal(clientId);
  }));
  document.querySelector("[data-cld-cancel]")?.addEventListener("click", ()=>{
    __cldEditIndex = null;
    clientDetailModal(clientId);
  });
  document.querySelectorAll("[data-cld-save]").forEach(b=>b.addEventListener("click", async ()=>{
    const idx = parseInt(b.dataset.cldSave);
    const nom = document.getElementById("cld-edit-nom").value.trim();
    const quantite = parseInt(document.getElementById("cld-edit-qte").value)||1;
    const montant = parseFloat(document.getElementById("cld-edit-montant").value)||0;
    const montantPaye = parseFloat(document.getElementById("cld-edit-paye").value)||0;
    if(!nom || montant<=0){ toast("Nom et montant valides requis.", true); return; }
    try{
      await apiPut(`/clients/${clientId}/produits/${idx}`, {nom, quantite, montant, montantPaye});
      await loadAll();
      toast("Ligne modifiée.");
      __cldEditIndex = null;
      clientDetailModal(clientId);
      render();
    }catch(e){ toast(e.message, true); }
  }));
  document.querySelectorAll("[data-cld-delete]").forEach(b=>b.addEventListener("click", async ()=>{
    if(!(await customConfirm("Cette ligne sera retirée du compte de ce client.", {title:"Supprimer cette ligne ?"}))) return;
    try{
      await apiDelete(`/clients/${clientId}/produits/${b.dataset.cldDelete}`);
      await loadAll();
      toast("Ligne supprimée.");
      clientDetailModal(clientId);
      render();
    }catch(e){ toast(e.message, true); }
  }));
}

/* =========================================================
   RENDER PRINCIPAL + BINDINGS
========================================================= */
