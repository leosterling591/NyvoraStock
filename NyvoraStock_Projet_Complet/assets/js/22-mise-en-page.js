/* NyvoraStock — mise-en-page
   Editeur visuel de mise en page des documents.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const MEP_SCALE = 3; // pixels par millimetre, pour l'apercu dans l'editeur
function mepFontPx(taille){ return Math.max(7, Math.round((taille||9)*0.3527*MEP_SCALE*10)/10); }

const MEP_PLACEHOLDERS_PAR_TYPE = {
  proforma: "FACTURE PROFORMA N° 0001/08/2026",
  "facture-achat": "FACTURE D'ACHAT N° 0001/08/2026",
  bordereau: "BORDEREAU DE LIVRAISON N° 0001/08/2026",
  garantie: "CERTIFICAT DE GARANTIE N° 0001/08/2026",
};
function mepPlaceholders(){
  const type = window.__mepType || "proforma";
  const infos = DOC_LABELS[type] || DOC_LABELS.proforma;
  return {
    nomEntreprise: "Nom de l'entreprise",
    activite: "Activité / slogan",
    contact: "Tel : +237 6 00 00 00 00\nEmail : contact@entreprise.cm",
    dateLigne: "Yaoundé le 23/08/2026",
    titreDocument: MEP_PLACEHOLDERS_PAR_TYPE[type] || MEP_PLACEHOLDERS_PAR_TYPE.proforma,
    clientBloc: `${infos.clientBlockLabel||"DOIT"} : Nom du client\nADRESSE : Ville, Pays`,
    montantLettres: infos.afficherTotaux ? "Arrêtée la présente facture à la somme de :\nCENT MILLE FRANCS CFA" : "",
    note: type==="bordereau" ? "À faire signer par le destinataire à la réception de la marchandise." : (type==="garantie" ? "DURÉE DE GARANTIE : 12 mois." : "Merci de votre confiance."),
    signature: "Directeur Général",
  };
}

// Meme correctif que sauvegardesChargerEtAfficher plus haut (verrou anti-doublon).
async function mepChargerEtAfficher(){
  if(window.__mepChargement) return;
  window.__mepChargement = true;
  try{
    const data = await apiGet("/documents/mise-en-page?type=" + encodeURIComponent(window.__mepType));
    window.__mep = data;
    window.__mepData = JSON.parse(JSON.stringify(data));
  }catch(e){
    toast(e.message, true);
  }
  window.__mepChargement = false;
  if(route==="parametres-mise-en-page") render();
}

async function mepChangerType(type){
  if(type===window.__mepType) return;
  const dirty = window.__mepData && JSON.stringify(window.__mepData) !== JSON.stringify(window.__mep);
  if(dirty && !(await customConfirm("Vous avez des modifications non enregistrées pour ce type de document. Les abandonner et changer de type ?", {tone:"warning", title:"Modifications non enregistrées", confirmLabel:"Changer de type"}))) return;
  window.__mepType = type;
  window.__mepSelection = null;
  window.__mepData = null; // affiche "Chargement…", le hook de chargement paresseux du routeur appellera mepChargerEtAfficher()
  render();
}

function mepCapaciteMM(zone, hauteurMM){
  const base = zone==="entete" ? 110 : 75;
  return Math.max(base, (hauteurMM||0) + 45);
}

function view_mise_en_page(){
  const typeSelectorHtml = `
    <div class="mep-type-tabs">
      ${DOC_ORDER.map(t=>`<button class="mep-type-tab ${t===window.__mepType?'active':''}" data-mep-type="${t}" type="button">${esc((DOC_LABELS[t]||{}).tab||t)}</button>`).join("")}
    </div>`;
  const d = window.__mepData;
  if(!d){
    return `<div class="page-title">Éditeur de mise en page</div><div class="page-sub">Chaque type de document a sa propre mise en page, à personnaliser séparément.</div>${settingsBackLink()}<div class="panel">${typeSelectorHtml}${loadingBlockHTML("Chargement de la mise en page...")}</div>`;
  }
  const placeholders = mepPlaceholders();
  const zone = window.__mepZone==="pied" ? "pied" : "entete";
  const zoneData = d[zone] || {hauteurMM:90, blocs:{}, libres:[]};
  const hauteurZoneMM = zoneData.hauteurMM || 90;
  const capaciteMM = mepCapaciteMM(zone, hauteurZoneMM);
  const largeurZonePx = Math.round(178*MEP_SCALE);
  const capacitePx = Math.round(capaciteMM*MEP_SCALE);
  const limiteYPx = Math.round(hauteurZoneMM*MEP_SCALE);
  const sel = window.__mepSelection;
  const labels = d.labels || {};

  const blocsCaches = (zone==="entete" && d.enteteMode==="fichier") ? ["logo","nomEntreprise","activite","contact"] : [];
  const blocsStandards = Object.keys(zoneData.blocs||{}).filter(id=>!blocsCaches.includes(id)).map(id=>({id, kind:"bloc", cfg: zoneData.blocs[id]}));
  const blocsLibres = (zoneData.libres||[]).map(l=>({id:l.id, kind:"libre", cfg:l}));
  const tousBlocs = blocsStandards.concat(blocsLibres);

  const bandeauHtml = (zone==="entete" && d.bandeau && d.bandeau.actif && d.enteteMode!=="fichier")
    ? `<div style="position:absolute;left:0;top:0;width:100%;height:${Math.round(d.bandeau.hauteurMM*MEP_SCALE)}px;background:${esc(d.bandeau.couleur)};opacity:${d.bandeau.opacite};"></div>`
    : "";

  const enteteMasqueNote = (zone==="entete" && d.enteteMode==="fichier")
    ? `<div class="mep-info-bandeau">Un en-tête importé (PDF) est actif dans Entreprise &amp; documents : le logo, le nom et les coordonnées de l'entreprise ne s'affichent pas ici (l'image importée les remplace), mais le titre, le numéro/date et le bloc client restent modifiables ci-dessous.</div>`
    : "";
  const pasDeTotaux = !((DOC_LABELS[window.__mepType]||{}).afficherTotaux);
  const piedTotauxNote = (zone==="pied" && pasDeTotaux)
    ? `<div class="mep-info-bandeau">« ${esc((DOC_LABELS[window.__mepType]||{}).tab||"")} » n'affiche pas de totaux : le bloc « Montant en toutes lettres » ne sera pas imprimé pour ce type de document.</div>`
    : "";

  const blocsHtml = tousBlocs.map(b=>{
    const c = b.cfg || {};
    if(b.kind==="bloc" && c.visible===false) return "";
    if(b.kind==="bloc" && b.id==="montantLettres" && pasDeTotaux) return ""; // ce type de document n'affiche pas de totaux
    const estSelectionne = sel && sel.kind===b.kind && sel.id===b.id;
    if(b.kind==="bloc" && b.id==="logo"){
      const w = Math.round((c.largeur||26)*MEP_SCALE);
      return `<div class="mep-block mep-block-logo ${estSelectionne?'is-selected':''}" data-kind="${b.kind}" data-id="${b.id}"
        style="left:${Math.round((c.x||0)*MEP_SCALE)}px; top:${Math.round((c.y||0)*MEP_SCALE)}px; width:${w}px; height:${w}px;">LOGO</div>`;
    }
    const texte = b.kind==="libre" ? (c.texte||"Texte libre") : (placeholders[b.id]||labels[b.id]||b.id);
    const style = `left:${Math.round((c.x||0)*MEP_SCALE)}px; top:${Math.round((c.y||0)*MEP_SCALE)}px; width:${Math.round((c.largeur||80)*MEP_SCALE)}px;`
      + `font-size:${mepFontPx(c.taille||9)}px; font-weight:${c.gras?700:400}; text-decoration:${c.souligne?'underline':'none'};`
      + `color:${esc(c.couleur||'#000')}; text-align:${c.align||'left'};`;
    return `<div class="mep-block ${estSelectionne?'is-selected':''}" data-kind="${b.kind}" data-id="${esc(b.id)}" style="${style}">${esc(texte).replace(/\n/g,'<br>')}</div>`;
  }).join("");

  // Ligne-repere qu'on peut glisser vers le haut ou vers le bas pour faire
  // monter/descendre le tableau des articles (zone entete) ou pour
  // agrandir/reduire la place reservee au pied de page (zone pied). C'est ce
  // qui pilote directement `hauteurMM`, envoye au moteur PDF.
  const guideLabel = zone==="entete" ? "↕ Début du tableau des articles — glisser pour monter/descendre" : "↕ Fin de la zone de pied de page — glisser pour agrandir/réduire";
  const guideHtml = `
    <div class="mep-zone-reserve" style="top:${limiteYPx}px;height:${capacitePx-limiteYPx}px;">
      <span>${zone==="entete" ? "Tableau des articles (généré automatiquement, longueur variable)" : "Reste de la page"}</span>
    </div>
    <div class="mep-guide" data-guide="1" style="top:${limiteYPx}px;"><span class="mep-guide-label">${guideLabel}</span></div>`;

  let panelProps = `<div class="mep-empty-hint">Cliquez sur un bloc dans l'aperçu pour le sélectionner et modifier son texte, sa police ou sa couleur — ou glissez-le directement pour le déplacer. Glissez la ligne bleue en pointillés pour ${zone==='entete'?'monter ou descendre le tableau des articles':'agrandir ou réduire le pied de page'}.</div>`;
  if(sel){
    const c = sel.kind==="bloc" ? (zoneData.blocs||{})[sel.id] : (zoneData.libres||[]).find(l=>l.id===sel.id);
    if(c){
      const label = sel.kind==="bloc" ? (labels[sel.id]||sel.id) : "Texte libre";
      const estLogo = sel.kind==="bloc" && sel.id==="logo";
      panelProps = `
        <div class="mep-prop-title">${esc(label)}</div>
        ${sel.kind==="libre" ? `<div class="field"><label>Texte</label><textarea id="mep-p-texte" rows="2">${esc(c.texte||"")}</textarea></div>` : ""}
        <div class="grid2">
          <div class="field"><label>Position X (mm)</label><input id="mep-p-x" type="number" step="0.5" value="${c.x||0}"></div>
          <div class="field"><label>Position Y (mm)</label><input id="mep-p-y" type="number" step="0.5" value="${c.y||0}"></div>
        </div>
        <div class="grid2">
          <div class="field"><label>Largeur (mm)</label><input id="mep-p-largeur" type="number" step="1" value="${c.largeur||80}"></div>
          ${!estLogo ? `<div class="field"><label>Taille de police (pt)</label><input id="mep-p-taille" type="number" step="0.5" value="${c.taille||9}"></div>` : ""}
        </div>
        ${!estLogo ? `
        <div class="grid2">
          <div class="field"><label>Couleur</label><input id="mep-p-couleur" type="color" value="${c.couleur||'#000000'}"></div>
          <div class="field"><label>Alignement</label>
            <select id="mep-p-align">
              <option value="left" ${c.align==="left"?"selected":""}>Gauche</option>
              <option value="center" ${c.align==="center"?"selected":""}>Centré</option>
              <option value="right" ${c.align==="right"?"selected":""}>Droite</option>
            </select>
          </div>
        </div>
        <div class="mep-prop-toggles">
          <label class="check-row"><input type="checkbox" id="mep-p-gras" ${c.gras?"checked":""}> Gras</label>
          <label class="check-row"><input type="checkbox" id="mep-p-souligne" ${c.souligne?"checked":""}> Souligné</label>
          ${sel.kind==="bloc" ? `<label class="check-row"><input type="checkbox" id="mep-p-visible" ${c.visible!==false?"checked":""}> Visible</label>` : ""}
        </div>` : ""}
        ${sel.kind==="libre" ? `<button class="btn btn-outline btn-sm" id="mep-p-delete" style="margin-top:10px;">${ic('trash')}Supprimer ce texte</button>` : ""}
      `;
    }
  }

  return `
  <div class="page-title">Éditeur de mise en page</div>
  <div class="page-sub">Chaque type de document a sa propre mise en page. Déplacez les blocs de texte comme dans un mini éditeur visuel ; glissez la ligne en pointillés pour monter/descendre le tableau des articles (qui reste généré automatiquement : police adaptative, pagination).</div>
  ${settingsBackLink()}
  <div class="panel">
    ${typeSelectorHtml}
    <div class="mep-toolbar">
      <div class="mep-zone-tabs">
        <button class="mep-zone-tab ${zone==='entete'?'active':''}" data-mep-zone="entete" type="button">En-tête</button>
        <button class="mep-zone-tab ${zone==='pied'?'active':''}" data-mep-zone="pied" type="button">Pied de page</button>
      </div>
      <div class="mep-toolbar-actions">
        <button class="btn btn-outline btn-sm" id="mep-add-libre" type="button">${ic('plus')}Texte libre</button>
        <button class="btn btn-outline btn-sm" id="mep-reset" type="button">${ic('trash')}Réinitialiser</button>
        <button class="btn btn-outline btn-sm" id="mep-preview" type="button">${ic('eye')}Aperçu PDF réel</button>
        <button class="btn btn-primary btn-sm" id="mep-save" type="button">${ic('check')}Enregistrer</button>
      </div>
    </div>
    ${enteteMasqueNote}
    ${piedTotauxNote}
    <div class="mep-layout">
      <div class="mep-canvas-wrap">
        <div class="mep-canvas" id="mep-canvas" data-capacite-mm="${capaciteMM}" style="width:${largeurZonePx}px;height:${capacitePx}px;">
          ${bandeauHtml}
          ${blocsHtml}
          ${guideHtml}
        </div>
        <div class="mep-canvas-note">${zone==='entete' ? "Aperçu approximatif (échelle réduite). Utilisez « Aperçu PDF réel » pour voir le rendu exact." : "Cette zone commence juste après le tableau des articles et les totaux."}</div>
      </div>
      <div class="mep-sidebar">
        <div class="field"><label>${zone==='entete' ? "Position du tableau depuis le haut (mm)" : "Hauteur de la zone de pied de page (mm)"}</label><input id="mep-p-hauteur" type="number" step="1" min="20" value="${zoneData.hauteurMM||90}"></div>
        ${zone==='entete' ? `
        <div class="mep-bandeau-block">
          <label class="check-row"><input type="checkbox" id="mep-bandeau-actif" ${d.bandeau.actif?"checked":""}> Bandeau coloré derrière le logo/nom</label>
          <div class="grid2" style="margin-top:8px;">
            <div class="field"><label>Couleur du bandeau</label><input id="mep-bandeau-couleur" type="color" value="${d.bandeau.couleur}"></div>
            <div class="field"><label>Hauteur du bandeau (mm)</label><input id="mep-bandeau-hauteur" type="number" step="1" min="10" value="${d.bandeau.hauteurMM}"></div>
          </div>
        </div>` : ""}
        <div class="mep-prop-panel">${panelProps}</div>
      </div>
    </div>
  </div>`;
}

function bindMiseEnPageEvents(){
  const c = document.getElementById("content");
  const d = window.__mepData;
  if(!c || !d) return;
  const zone = window.__mepZone==="pied" ? "pied" : "entete";
  const zoneData = d[zone] = d[zone] || {hauteurMM:90, blocs:{}, libres:[]};
  const sel = window.__mepSelection;

  function getSelCfg(){
    if(!sel) return null;
    return sel.kind==="bloc" ? (zoneData.blocs||{})[sel.id] : (zoneData.libres||[]).find(l=>l.id===sel.id);
  }

  c.querySelectorAll("[data-mep-zone]").forEach(btn=>btn.addEventListener("click", ()=>{
    window.__mepZone = btn.getAttribute("data-mep-zone");
    window.__mepSelection = null;
    render();
  }));

  c.querySelectorAll("[data-mep-type]").forEach(btn=>btn.addEventListener("click", ()=>{
    mepChangerType(btn.getAttribute("data-mep-type"));
  }));

  c.querySelector("#mep-add-libre")?.addEventListener("click", ()=>{
    const id = "libre_" + Date.now();
    zoneData.libres = zoneData.libres || [];
    zoneData.libres.push({id, texte:"Nouveau texte", x:10, y:10, largeur:80, taille:9, gras:false, souligne:false, couleur:"#333333", align:"left"});
    window.__mepSelection = {kind:"libre", id};
    render();
  });

  c.querySelector("#mep-reset")?.addEventListener("click", async ()=>{
    if(!confirm("Réinitialiser cette zone à sa mise en page par défaut ? Les textes libres ajoutés dans cette zone seront supprimés.")) return;
    try{
      const defaut = await apiGet("/documents/mise-en-page?defaut=1&type=" + encodeURIComponent(window.__mepType));
      d[zone] = defaut[zone];
      if(zone==="entete") d.bandeau = defaut.bandeau;
      window.__mepSelection = null;
      render();
    }catch(e){ toast(e.message, true); }
  });

  c.querySelector("#mep-save")?.addEventListener("click", async (ev)=>{
    const restaurer = boutonChargement(ev.currentTarget, "Enregistrement...");
    try{
      const payload = {entete: d.entete, pied: d.pied, bandeau: d.bandeau};
      await apiPut("/documents/mise-en-page?type=" + encodeURIComponent(window.__mepType), payload);
      window.__mep = JSON.parse(JSON.stringify(d));
      toast("Mise en page enregistrée pour « " + ((DOC_LABELS[window.__mepType]||{}).tab||window.__mepType) + " ».");
    }catch(e){ toast(e.message, true); }
    finally{ restaurer(); }
  });

  c.querySelector("#mep-preview")?.addEventListener("click", async (ev)=>{
    const restaurer = boutonChargement(ev.currentTarget, "Génération...");
    try{
      const payload = {entete: d.entete, pied: d.pied, bandeau: d.bandeau};
      await apiOpenPost("/documents/mise-en-page/apercu?type=" + encodeURIComponent(window.__mepType), payload);
    }catch(e){ toast(e.message, true); }
    finally{ restaurer(); }
  });

  c.querySelector("#mep-p-hauteur")?.addEventListener("change", (e)=>{
    zoneData.hauteurMM = parseFloat(e.target.value)||90;
    render();
  });

  if(zone==="entete"){
    c.querySelector("#mep-bandeau-actif")?.addEventListener("change", e=>{ d.bandeau.actif = e.target.checked; render(); });
    c.querySelector("#mep-bandeau-couleur")?.addEventListener("change", e=>{ d.bandeau.couleur = e.target.value; render(); });
    c.querySelector("#mep-bandeau-hauteur")?.addEventListener("change", e=>{ d.bandeau.hauteurMM = parseFloat(e.target.value)||40; render(); });
  }

  c.querySelector("#mep-p-texte")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.texte=e.target.value; render(); }});
  c.querySelector("#mep-p-x")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.x=parseFloat(e.target.value)||0; render(); }});
  c.querySelector("#mep-p-y")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.y=parseFloat(e.target.value)||0; render(); }});
  c.querySelector("#mep-p-largeur")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.largeur=parseFloat(e.target.value)||80; render(); }});
  c.querySelector("#mep-p-taille")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.taille=parseFloat(e.target.value)||9; render(); }});
  c.querySelector("#mep-p-couleur")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.couleur=e.target.value; render(); }});
  c.querySelector("#mep-p-align")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.align=e.target.value; render(); }});
  c.querySelector("#mep-p-gras")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.gras=e.target.checked; render(); }});
  c.querySelector("#mep-p-souligne")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.souligne=e.target.checked; render(); }});
  c.querySelector("#mep-p-visible")?.addEventListener("change", e=>{ const cc=getSelCfg(); if(cc){ cc.visible=e.target.checked; render(); }});
  c.querySelector("#mep-p-delete")?.addEventListener("click", ()=>{
    if(sel && sel.kind==="libre"){
      zoneData.libres = (zoneData.libres||[]).filter(l=>l.id!==sel.id);
      window.__mepSelection = null;
      render();
    }
  });

  // Glisser-deposer (souris + tactile) et selection au clic (sans glisser)
  const canvas = c.querySelector("#mep-canvas");
  if(!canvas) return;
  canvas.querySelectorAll(".mep-block").forEach(el=>{
    let dragging = false, moved = false, startX = 0, startY = 0, origLeft = 0, origTop = 0;
    const kind = el.getAttribute("data-kind"), id = el.getAttribute("data-id");

    function getCfg(){
      return kind==="bloc" ? (zoneData.blocs||{})[id] : (zoneData.libres||[]).find(l=>l.id===id);
    }
    function onMove(clientX, clientY){
      const dx = clientX - startX, dy = clientY - startY;
      if(Math.abs(dx) > 2 || Math.abs(dy) > 2) moved = true;
      let nl = origLeft + dx, nt = origTop + dy;
      nl = Math.max(0, Math.min(nl, canvas.clientWidth - el.offsetWidth));
      nt = Math.max(0, Math.min(nt, canvas.clientHeight - 6));
      el.style.left = nl + "px";
      el.style.top = nt + "px";
    }
    function onUp(){
      if(!dragging) return;
      dragging = false;
      document.removeEventListener("mousemove", mouseMoveH);
      document.removeEventListener("mouseup", mouseUpH);
      document.removeEventListener("touchmove", touchMoveH);
      document.removeEventListener("touchend", mouseUpH);
      const cfg = getCfg();
      if(cfg && moved){
        cfg.x = Math.round((parseFloat(el.style.left)||0) / MEP_SCALE * 10) / 10;
        cfg.y = Math.round((parseFloat(el.style.top)||0) / MEP_SCALE * 10) / 10;
      }
      if(!moved){
        window.__mepSelection = {kind, id};
      }
      render();
    }
    function mouseMoveH(e){ onMove(e.clientX, e.clientY); }
    function mouseUpH(){ onUp(); }
    function touchMoveH(e){ if(e.touches[0]){ onMove(e.touches[0].clientX, e.touches[0].clientY); e.preventDefault(); } }

    el.addEventListener("mousedown", (e)=>{
      e.preventDefault();
      dragging = true; moved = false;
      startX = e.clientX; startY = e.clientY;
      origLeft = parseFloat(el.style.left) || 0; origTop = parseFloat(el.style.top) || 0;
      document.addEventListener("mousemove", mouseMoveH);
      document.addEventListener("mouseup", mouseUpH);
    });
    el.addEventListener("touchstart", (e)=>{
      if(!e.touches[0]) return;
      dragging = true; moved = false;
      startX = e.touches[0].clientX; startY = e.touches[0].clientY;
      origLeft = parseFloat(el.style.left) || 0; origTop = parseFloat(el.style.top) || 0;
      document.addEventListener("touchmove", touchMoveH, {passive:false});
      document.addEventListener("touchend", mouseUpH);
    }, {passive:true});
  });

  // Ligne-repere (debut du tableau / fin de la zone pied) : glisser
  // verticalement pour monter ou descendre le tableau des articles, ou pour
  // agrandir/reduire la place reservee au pied de page.
  const guide = canvas.querySelector(".mep-guide");
  if(guide){
    let dragging = false, startY = 0, origTop = 0;
    const capaciteMM = parseFloat(canvas.getAttribute("data-capacite-mm")) || 150;
    function onMove(clientY){
      const dy = clientY - startY;
      let nt = origTop + dy;
      nt = Math.max(15*MEP_SCALE, Math.min(nt, (capaciteMM-10)*MEP_SCALE));
      guide.style.top = nt + "px";
    }
    function onUp(){
      if(!dragging) return;
      dragging = false;
      document.removeEventListener("mousemove", mouseMoveH);
      document.removeEventListener("mouseup", mouseUpH);
      document.removeEventListener("touchmove", touchMoveH);
      document.removeEventListener("touchend", mouseUpH);
      zoneData.hauteurMM = Math.round((parseFloat(guide.style.top)||0) / MEP_SCALE * 10) / 10;
      render();
    }
    function mouseMoveH(e){ onMove(e.clientY); }
    function mouseUpH(){ onUp(); }
    function touchMoveH(e){ if(e.touches[0]){ onMove(e.touches[0].clientY); e.preventDefault(); } }
    guide.addEventListener("mousedown", (e)=>{
      e.preventDefault();
      dragging = true;
      startY = e.clientY;
      origTop = parseFloat(guide.style.top) || 0;
      document.addEventListener("mousemove", mouseMoveH);
      document.addEventListener("mouseup", mouseUpH);
    });
    guide.addEventListener("touchstart", (e)=>{
      if(!e.touches[0]) return;
      dragging = true;
      startY = e.touches[0].clientY;
      origTop = parseFloat(guide.style.top) || 0;
      document.addEventListener("touchmove", touchMoveH, {passive:false});
      document.addEventListener("touchend", mouseUpH);
    }, {passive:true});
  }
}
