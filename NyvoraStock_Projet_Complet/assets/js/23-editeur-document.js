/* NyvoraStock — editeur-document
   Editeur de document et apercu en direct.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_document_editor(){
  const ed = window.__docEditor;
  const meta = DOC_LABELS[ed.kind];
  const cfg = state.config;

  const totalLigne = l => (parseFloat(l.quantite)||0) * (parseFloat(l.prixUnitaire)||0);
  const sousTotal = ed.lignes.reduce((s,l)=>s+totalLigne(l), 0);
  const tauxTVA = parseFloat(cfg.tauxTVA)||0, tauxIR = parseFloat(cfg.tauxIR)||0;
  const tva = sousTotal * tauxTVA/100;
  const ttc = sousTotal + tva;
  const ir = tauxIR>0 ? sousTotal*tauxIR/100 : 0;
  const nap = ttc - ir;

  const tabs = DOC_ORDER.map(k=>`<button class="btn ${k===ed.kind?'btn-primary':'btn-outline'} btn-sm" data-doc-tab="${k}" type="button">${DOC_LABELS[k].tab}</button>`).join("");

  const lignesRows = ed.lignes.map((l,i)=>`
    <tr>
      <td><input type="text" class="dl-designation" data-i="${i}" list="doc-produits-datalist" placeholder="Article (catalogue ou libre)..." value="${esc(l.designation)}" style="width:100%;"></td>
      <td><input type="text" inputmode="numeric" class="dl-qte" data-i="${i}" value="${l.quantite}" style="width:70px;"></td>
      <td><input type="text" inputmode="decimal" class="dl-pu" data-i="${i}" value="${l.prixUnitaire}" style="width:100px;"></td>
      <td class="num" style="font-weight:600;">${fmtFCFA(totalLigne(l))}</td>
      <td><button class="icon-btn-sm dl-del" data-i="${i}" title="Supprimer la ligne" type="button">${ic('trash')}</button></td>
    </tr>`).join("");

  const logoHtml = cfg.logoDataUrl
    ? `<img src="${cfg.logoDataUrl}" style="width:44px;height:44px;object-fit:contain;background:#fff;border-radius:4px;">`
    : `<div style="width:44px;height:44px;background:rgba(255,255,255,.15);border-radius:4px;display:flex;align-items:center;justify-content:center;font-size:10px;color:#fff;">LOGO</div>`;

  // Couleurs du tableau d'articles (entete + ligne de total), personnalisables
  // depuis Parametres -> Entreprise & documents. Le PDF final utilise les
  // memes couleurs (voir build_document_pdf côté serveur).
  const tableHeadBg = cfg.couleurTableEntete || "#8FC24E";
  const tableHeadTxt = cfg.couleurTableTexte || "#111111";
  const tblBorder = "border:1px solid #DDDDDD;";

  const detailActif = !meta.toggleDetail || ed.detailTvaIr;
  const totauxHtml = meta.afficherTotaux ? (detailActif ? `
    <div style="margin-left:auto;width:220px;">
      <div class="kv-row"><span>Sous-total HT</span><span class="v">${fmtFCFA(sousTotal)}</span></div>
      <div class="kv-row"><span>TVA (${tauxTVA}%)</span><span class="v">${fmtFCFA(tva)}</span></div>
      ${tauxIR>0 ? `<div class="kv-row"><span>IR (${tauxIR}%)</span><span class="v">${fmtFCFA(ir)}</span></div>
      <div class="kv-row"><span>NAP</span><span class="v">${fmtFCFA(nap)}</span></div>` : ``}
      <div class="kv-row" style="background:${tableHeadBg};color:${tableHeadTxt};font-weight:700;border-radius:6px;padding:6px 8px;margin-top:4px;"><span>TOTAL TTC</span><span class="v">${fmtFCFA(ttc)}</span></div>
    </div>` : `
    <div style="margin-left:auto;width:220px;">
      <div class="kv-row" style="background:${tableHeadBg};color:${tableHeadTxt};font-weight:700;border-radius:6px;padding:6px 8px;"><span>MONTANT TOTAL</span><span class="v">${fmtFCFA(sousTotal)}</span></div>
    </div>`) : `
    <div style="margin-left:auto;color:var(--muted);font-size:12px;font-style:italic;">Ce type de document n'affiche pas de montants (livraison / garantie).</div>`;

  const previewLignes = ed.lignes.filter(l=>l.designation && l.designation.trim());
  const previewRows = previewLignes.map((l,i)=>`
    <tr>
      <td style="text-align:center;padding:6px;font-weight:700;background:${tableHeadBg};color:${tableHeadTxt};${tblBorder}">${i+1}</td>
      <td style="padding:6px;${tblBorder}">${esc(l.designation)}</td>
      <td style="text-align:right;padding:6px;${tblBorder}">${l.quantite}</td>
      ${meta.afficherTotaux ? `<td style="text-align:right;padding:6px;${tblBorder}">${fmtFCFA(l.prixUnitaire)}</td><td style="text-align:right;padding:6px;${tblBorder}">${fmtFCFA(totalLigne(l))}</td>` : ``}
    </tr>`).join("") || `<tr><td colspan="5" style="text-align:center;color:#6B7684;padding:14px;${tblBorder}">Ajoutez au moins une ligne pour voir l'aperçu.</td></tr>`;

  // Ligne(s) de total COLLEE(S) directement sous le tableau des articles, dans
  // le meme tableau (meme grille, meme couleur d'entete) -- comme sur le modele
  // de facture importe, au lieu d'un encadre separe plus bas.
  const colCount = 3 + (meta.afficherTotaux ? 2 : 0);
  const totalRowStyle = `background:${tableHeadBg};color:${tableHeadTxt};font-weight:700;`;
  const totalRowsHtml = (meta.afficherTotaux && previewLignes.length) ? (!detailActif ? `
    <tr style="${totalRowStyle}">
      <td colspan="${colCount-1}" style="padding:8px 6px;text-align:center;${tblBorder}">MONTANT TOTAL</td>
      <td style="padding:8px 6px;text-align:right;${tblBorder}">${fmtFCFA(sousTotal)}</td>
    </tr>` : `
    <tr>
      <td colspan="${colCount-1}" style="padding:6px;text-align:center;font-weight:600;${tblBorder}">TOTAL HT</td>
      <td style="padding:6px;text-align:right;font-weight:600;${tblBorder}">${fmtFCFA(sousTotal)}</td>
    </tr>
    <tr>
      <td colspan="${colCount-1}" style="padding:6px;text-align:center;font-weight:600;${tblBorder}">TVA ${tauxTVA}%</td>
      <td style="padding:6px;text-align:right;font-weight:600;${tblBorder}">${fmtFCFA(tva)}</td>
    </tr>
    ${tauxIR>0 ? `
    <tr>
      <td colspan="${colCount-1}" style="padding:6px;text-align:center;font-weight:600;${tblBorder}">IR ${tauxIR}%</td>
      <td style="padding:6px;text-align:right;font-weight:600;${tblBorder}">${fmtFCFA(ir)}</td>
    </tr>
    <tr>
      <td colspan="${colCount-1}" style="padding:6px;text-align:center;font-weight:600;${tblBorder}">NET A PERCEVOIR</td>
      <td style="padding:6px;text-align:right;font-weight:600;${tblBorder}">${fmtFCFA(nap)}</td>
    </tr>` : ``}
    <tr style="${totalRowStyle}">
      <td colspan="${colCount-1}" style="padding:8px 6px;text-align:center;${tblBorder}">TOTAL TTC</td>
      <td style="padding:8px 6px;text-align:right;${tblBorder}">${fmtFCFA(ttc)}</td>
    </tr>`) : "";

  const dateAffichee = ed.date ? new Date(ed.date+"T00:00:00").toLocaleDateString("fr-FR") : "";

  return `
  <div class="page-title">Documents commerciaux</div>
  <div class="page-sub">
    <a href="#" id="doc-retour" style="color:var(--blue-600);">&larr; Retour à la liste</a>
  </div>

  <div style="display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;">
    <!-- Interface 1 : saisie -->
    <div class="panel" style="flex:1 1 420px;min-width:360px;">
      <div class="panel-title"><span class="dot"></span>Créer un document</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;">${tabs}</div>

      <div class="form-grid">
        <div class="field full">
          <label>${meta.clientLabel || "Client"}</label>
          <input id="doc-client" type="text" list="doc-clients-datalist" placeholder="Nom du client ou de l'entreprise..." value="${esc(ed.client)}">
          <datalist id="doc-clients-datalist">${state.clients.map(c=>`<option value="${esc(c.nom)}">`).join("")}</datalist>
        </div>
        <div class="field"><label>Adresse client</label><input id="doc-client-adresse" type="text" value="${esc(ed.clientAdresse)}"></div>
        <div class="field"><label>Date d'émission</label><input id="doc-date" type="date" value="${esc(ed.date)}"></div>
        ${ed.kind === "garantie" ? `<div class="field"><label>Durée de garantie</label><input id="doc-duree-garantie" type="text" placeholder="12 mois" value="${esc(ed.dureeGarantie||'')}"></div>` : ``}
        ${meta.toggleDetail ? `<div class="field full" style="display:flex;align-items:center;gap:8px;"><input id="doc-detail-tva" type="checkbox" ${ed.detailTvaIr?'checked':''} style="width:auto;"><label style="margin:0;">Afficher le détail TVA/IR (sinon montant unique)</label></div>` : ``}
      </div>

      <details id="doc-infos-details" ${ed.infosOpen ? "open" : ""} style="margin-top:6px;">
        <summary style="cursor:pointer;font-size:12.5px;color:var(--blue-600);font-weight:600;">Informations complémentaires du ${meta.clientLabel? meta.clientLabel.toLowerCase() : "client"} (facultatif)</summary>
        <div class="form-grid" style="margin-top:10px;">
          <div class="field"><label>Siège social</label><input id="doc-client-siege" type="text" value="${esc(ed.clientSiege||'')}"></div>
          <div class="field"><label>Boîte postale</label><input id="doc-client-bp" type="text" value="${esc(ed.clientBoitePostale||'')}"></div>
          <div class="field"><label>RCCM</label><input id="doc-client-rccm" type="text" value="${esc(ed.clientRccm||'')}"></div>
          <div class="field"><label>NIU</label><input id="doc-client-niu" type="text" value="${esc(ed.clientNiu||'')}"></div>
          <div class="field"><label>Numéro contribuable</label><input id="doc-client-contribuable" type="text" value="${esc(ed.clientContribuable||'')}"></div>
          <div class="field"><label>Téléphone</label><input id="doc-client-tel" type="text" value="${esc(ed.clientTelephone||'')}"></div>
          <div class="field"><label>Email</label><input id="doc-client-email" type="text" value="${esc(ed.clientEmail||'')}"></div>
          <div class="field"><label>Site web</label><input id="doc-client-web" type="text" value="${esc(ed.clientWeb||'')}"></div>
        </div>
      </details>

      <datalist id="doc-produits-datalist">${state.produits.map(p=>`<option value="${esc(p.nom)}">`).join("")}</datalist>

      <div style="margin-top:16px;">
        <table style="width:100%;">
          <thead><tr><th>Article</th><th style="width:70px;">Qté</th><th style="width:100px;">P.U.</th><th style="width:100px;">Total</th><th style="width:36px;"></th></tr></thead>
          <tbody id="doc-lignes-body">${lignesRows}</tbody>
        </table>
        <button class="btn btn-outline btn-sm" id="doc-add-ligne" type="button" style="margin-top:10px;">${ic('plus')}Ajouter une ligne</button>
      </div>

      <div style="display:flex;margin-top:18px;">${totauxHtml}</div>

      <div class="form-actions" style="margin-top:18px;">
        <button class="btn btn-primary" id="doc-generer" type="button">${ic('download')}Générer PDF</button>
      </div>
    </div>

    <!-- Interface 2 : apercu genere -->
    <div class="panel" id="doc-preview-panel" style="flex:1 1 420px;min-width:380px;background:#fff;padding:0;overflow:hidden;">
      <div style="background:#122A45;color:#fff;padding:16px 18px;display:flex;align-items:center;gap:12px;">
        ${logoHtml}
        <div style="flex:1;">
          <div style="font-weight:700;font-size:16px;">${esc(cfg.nomEntreprise||"NyvoraStock")}</div>
          ${cfg.activite ? `<div style="font-size:10.5px;color:#CFE0F5;">${esc(cfg.activite)}</div>` : ``}
        </div>
        <div style="text-align:right;font-size:10.5px;">
          ${cfg.telephone?`<div>Tel: ${esc(cfg.telephone)}</div>`:``}
          ${cfg.email?`<div>${esc(cfg.email)}</div>`:``}
        </div>
      </div>
      <div style="padding:20px 22px;color:#1B2733;">
        <div style="text-align:right;color:#000;text-decoration:underline;font-size:12px;">${esc(cfg.ville||"")} le ${dateAffichee}</div>
        <div style="text-align:center;font-weight:700;font-size:17px;color:#122A45;margin:8px 0 16px;">${meta.title.toUpperCase()} <span style="font-weight:400;font-size:13px;color:#6B7684;">N° (attribué à la génération)</span></div>
        ${ed.client ? `<div style="font-weight:700;color:#000;font-size:13px;">${esc(meta.clientBlockLabel||'DOIT')} : ${esc(ed.client)}</div>` : ``}
        ${ed.clientAdresse ? `<div style="font-weight:700;color:#000;font-size:13px;">ADRESSE : ${esc(ed.clientAdresse)}</div>` : ``}
        ${[["Siège",ed.clientSiege],["Boîte postale",ed.clientBoitePostale],["RCCM",ed.clientRccm],["NIU",ed.clientNiu],
           ["Numéro contribuable",ed.clientContribuable],["Tel",ed.clientTelephone],["Email",ed.clientEmail],["Web",ed.clientWeb]]
           .filter(([,v])=>v && v.trim()).map(([l,v])=>`<div style="color:#6B7684;font-size:10.5px;">${esc(l)} : ${esc(v)}</div>`).join("")}
        <table style="width:100%;margin-top:14px;font-size:12.5px;border-collapse:collapse;">
          <thead><tr style="background:${tableHeadBg};color:${tableHeadTxt};">
            <th style="padding:6px;color:${tableHeadTxt};${tblBorder}">N</th><th style="padding:6px;text-align:left;color:${tableHeadTxt};${tblBorder}">DÉSIGNATION</th><th style="padding:6px;color:${tableHeadTxt};${tblBorder}">QTE</th>
            ${meta.afficherTotaux? `<th style="padding:6px;color:${tableHeadTxt};${tblBorder}">PU</th><th style="padding:6px;color:${tableHeadTxt};${tblBorder}">PT</th>`:``}
          </tr></thead>
          <tbody>${previewRows}${totalRowsHtml}</tbody>
        </table>
        ${meta.afficherTotaux && previewLignes.length ? `
        <div style="margin-top:16px;font-size:11.5px;font-style:italic;color:#000;">Arrêtée la présente ${meta.title.toLowerCase()} à la somme de :</div>
        <div style="font-weight:700;color:#000;font-size:12.5px;">${montantLettresFcfa(!detailActif ? sousTotal : ttc).toUpperCase()}</div>
        ` : ``}
        ${ed.kind === "garantie" ? `
        <div style="margin-top:16px;font-size:11.5px;color:#122A45;">
          <div style="font-weight:700;">DURÉE DE GARANTIE : Durée : ${esc(ed.dureeGarantie||"12 mois")}</div>
          <div style="font-weight:700;margin-top:8px;">CONDITIONS D'APPLICATIONS :</div>
          <ul style="margin:4px 0 0;padding-left:16px;color:#6B7684;font-size:11px;line-height:1.5;">
            <li>Le délai de garantie commence à courir à compter de la date de facture et de livraison.</li>
            <li>La garantie couvre les vices de fabrication internes et cachés rendant l'article impropre à l'usage.</li>
            <li>La garantie ne couvre pas les pannes et dommages résultants d'une utilisation anormale et du non-respect des mesures de sécurités (Choc, chute, immersion, Pics et surtensions de l'énergie électrique).</li>
            <li>Pendant la durée de garantie, toute anomalie doit immédiatement être portée à notre attention dans les plus brefs délais. Ainsi l'article sera entièrement réparé à nos frais.</li>
            <li>L'échange n'intervenant avec un matériel identique ou équivalent qu'en cas de défaut irréparable par nos soins.</li>
          </ul>
        </div>` : ``}
        <div style="margin-top:26px;display:flex;justify-content:flex-end;">
          <div style="padding:10px 16px;font-size:12px;text-align:center;color:#000;font-weight:700;">
            ${cfg.signataireNom
              ? `<span style="text-decoration:underline;">${esc(cfg.signataireNom)}</span>${cfg.signataireFonction?`<br>${esc(cfg.signataireFonction)}`:``}`
              : `<span style="text-decoration:underline;">${esc(cfg.signataireFonction || "LA DIRECTION")}</span>`}
          </div>
        </div>
      </div>
    </div>
  </div>`;
}

function bindDocumentEditorEvents(){
  const c = document.getElementById("content");
  const ed = window.__docEditor;
  if(!ed) return;

  c.querySelector("#doc-retour")?.addEventListener("click", (e)=>{ e.preventDefault(); route="documents"; render(); });
  c.querySelectorAll("[data-doc-tab]").forEach(b=>b.addEventListener("click", ()=>{
    ed.kind = b.dataset.docTab; render();
  }));
  c.querySelector("#doc-client")?.addEventListener("input", e=>{
    ed.client = e.target.value;
    const match = state.clients.find(cl=>cl.nom.toLowerCase()===e.target.value.trim().toLowerCase());
    if(match){
      ["siege","boitePostale","rccm","niu","contribuable","telephone","email","web"].forEach(cle=>{
        const edKey = "client"+cle[0].toUpperCase()+cle.slice(1);
        if(!ed[edKey] && match[cle]) ed[edKey] = match[cle];
      });
      reRenderDocEditorPreservingFocus();
    } else {
      renderDocPreviewOnly();
    }
  });
  c.querySelector("#doc-infos-details")?.addEventListener("toggle", e=>{ ed.infosOpen = e.target.open; });
  c.querySelector("#doc-client-adresse")?.addEventListener("input", e=>{ ed.clientAdresse = e.target.value; renderDocPreviewOnly(); });
  c.querySelector("#doc-date")?.addEventListener("input", e=>{ ed.date = e.target.value; renderDocPreviewOnly(); });
  c.querySelector("#doc-duree-garantie")?.addEventListener("input", e=>{ ed.dureeGarantie = e.target.value; renderDocPreviewOnly(); });
  c.querySelector("#doc-detail-tva")?.addEventListener("change", e=>{ ed.detailTvaIr = e.target.checked; reRenderDocEditorPreservingFocus(); });
  [["doc-client-siege","clientSiege"],["doc-client-bp","clientBoitePostale"],["doc-client-rccm","clientRccm"],
   ["doc-client-niu","clientNiu"],["doc-client-contribuable","clientContribuable"],["doc-client-tel","clientTelephone"],
   ["doc-client-email","clientEmail"],["doc-client-web","clientWeb"]].forEach(([id,key])=>{
    c.querySelector("#"+id)?.addEventListener("input", e=>{ ed[key] = e.target.value; renderDocPreviewOnly(); });
  });

  c.querySelectorAll(".dl-designation").forEach(inp=>inp.addEventListener("input", e=>{
    const i = parseInt(e.target.dataset.i);
    ed.lignes[i].designation = e.target.value;
    const produit = state.produits.find(p=>p.nom.toLowerCase()===e.target.value.trim().toLowerCase());
    if(produit && (!ed.lignes[i].prixUnitaire || ed.lignes[i].prixUnitaire===0)){
      const meta = DOC_LABELS[ed.kind];
      ed.lignes[i].prixUnitaire = produit[meta.prixChamp] || 0;
    }
    reRenderDocEditorPreservingFocus();
  }));
  c.querySelectorAll(".dl-qte").forEach(inp=>inp.addEventListener("input", e=>{
    ed.lignes[parseInt(e.target.dataset.i)].quantite = parseFloat(e.target.value)||0; reRenderDocEditorPreservingFocus();
  }));
  c.querySelectorAll(".dl-pu").forEach(inp=>inp.addEventListener("input", e=>{
    ed.lignes[parseInt(e.target.dataset.i)].prixUnitaire = parseFloat(e.target.value)||0; reRenderDocEditorPreservingFocus();
  }));
  c.querySelectorAll(".dl-del").forEach(btn=>btn.addEventListener("click", e=>{
    const i = parseInt(e.currentTarget.dataset.i);
    ed.lignes.splice(i,1);
    if(ed.lignes.length===0) ed.lignes.push({designation:"", quantite:1, prixUnitaire:0});
    render();
  }));
  c.querySelector("#doc-add-ligne")?.addEventListener("click", ()=>{
    ed.lignes.push({designation:"", quantite:1, prixUnitaire:0}); render();
  });

  c.querySelector("#doc-generer")?.addEventListener("click", async ()=>{
    const lignesValides = ed.lignes.filter(l=>l.designation && l.designation.trim());
    if(lignesValides.length===0){ toast("Ajoutez au moins une ligne d'article avant de générer le PDF.", true); return; }
    const meta = DOC_LABELS[ed.kind];
    if(meta.needsClient && !ed.client.trim()){ toast("Indique le nom du client (ou du fournisseur).", true); return; }
    const body = {
      lignes: lignesValides.map(l=>({designation:l.designation.trim(), quantite:parseFloat(l.quantite)||1, prixUnitaire:parseFloat(l.prixUnitaire)||0})),
      clientNom: ed.client.trim() || "Client comptoir",
      clientAdresse: ed.clientAdresse.trim(),
      dateEmission: ed.date ? new Date(ed.date+"T00:00:00").toLocaleDateString("fr-FR") : "",
      dureeGarantie: ed.dureeGarantie || "",
      clientSiege: ed.clientSiege||"", clientBoitePostale: ed.clientBoitePostale||"",
      clientRccm: ed.clientRccm||"", clientNiu: ed.clientNiu||"", clientContribuable: ed.clientContribuable||"",
      clientTelephone: ed.clientTelephone||"", clientEmail: ed.clientEmail||"", clientWeb: ed.clientWeb||"",
      detailTvaIr: !!ed.detailTvaIr,
    };
    try{
      await apiDownloadPost(`/documents/${ed.kind}`, body, meta.filename);
      toast("Document PDF généré et téléchargé.");
    }catch(e){ toast(e.message, true); }
  });
}

function renderDocPreviewOnly(){
  // Optimisation legere : eviter de re-attacher tous les listeners du formulaire
  // quand seul un champ texte change (client/adresse/date) -- on ne re-rend que
  // le panneau d'apercu pour un retour instantane sans perte de focus clavier.
  const panel = document.getElementById("doc-preview-panel");
  if(!panel) return;
  const scrollPos = panel.scrollTop;
  reRenderDocEditorPreservingFocus();
  const newPanel = document.getElementById("doc-preview-panel");
  if(newPanel) newPanel.scrollTop = scrollPos;
}

// Reconstruit tout le contenu (formulaire + apercu) comme render(), mais sans faire
// perdre le focus ni la position du curseur du champ actif -- indispensable ici car
// chaque frappe recalcule les totaux et regenere le HTML des deux panneaux.
function reRenderDocEditorPreservingFocus(){
  const actif = document.activeElement;
  const id = actif && actif.id;
  const cls = actif && actif.classList && actif.classList.length ? actif.classList[0] : null;
  const dataI = actif && actif.dataset ? actif.dataset.i : undefined;
  const selStart = (actif && typeof actif.selectionStart === "number") ? actif.selectionStart : null;
  const selEnd = (actif && typeof actif.selectionEnd === "number") ? actif.selectionEnd : null;

  render();

  let cible = null;
  if(id) cible = document.getElementById(id);
  else if(cls && dataI !== undefined) cible = document.querySelector(`.${cls}[data-i="${dataI}"]`);
  if(cible){
    cible.focus();
    if(selStart !== null && cible.setSelectionRange){
      try{ cible.setSelectionRange(selStart, selEnd !== null ? selEnd : selStart); }catch(e){}
    }
  }
}
