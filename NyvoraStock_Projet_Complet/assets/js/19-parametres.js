/* NyvoraStock — parametres
   Toutes les pages de parametres (general, entreprise, apparence, IA, licence).

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_parametres(){
  const sections = [
    {id:"parametres-general", icon:"box", title:"Général", desc:"Nom du magasin, ville, téléphone, seuil d'alerte de stock."},
    {id:"parametres-entreprise", icon:"doc", title:"Entreprise & documents", desc:"Logo, en-tête des factures, bordereaux et certificats."},
    {id:"parametres-email", icon:"mail", title:"Centre Email", desc:"Compte email, envoi (SMTP), réception (IMAP) et notifications automatiques."},
    {id:"parametres-apparence", icon:"sun", title:"Apparence", desc:"Choisir entre le mode clair et le mode sombre."},
  ];
  if(currentUser.role==="Administrateur"){
    sections.push({id:"parametres-mise-en-page", icon:"grid", title:"Éditeur de mise en page", desc:"Déplacez librement les blocs de texte des factures, bordereaux et certificats, comme dans un mini éditeur visuel."});
    sections.push({id:"parametres-ia", icon:"cpu", title:"Intelligence artificielle", desc:"Analyse de marché, prévisions de réappro. et chatbot assistés par IA."});
    sections.push({id:"parametres-licence", icon:"key", title:"Licence", desc:"État de l'activation, date d'expiration et renouvellement de la licence NyvoraStock."});
  }
  return `
  <div class="page-title">Paramètres</div>
  <div class="page-sub">Configuration générale du magasin.</div>
  <div class="settings-search-wrap">
    <div class="settings-search">
      ${ic('search')}
      <input type="text" id="param-search" placeholder="Rechercher un paramètre..." value="${esc(window.__paramSearch||'')}" autocomplete="off">
    </div>
  </div>
  <div class="settings-grid">
    ${sections.map(s=>`
    <div class="settings-tile" data-param-section="${s.id}">
      <div class="settings-tile-ico">${ic(s.icon)}</div>
      <div class="settings-tile-body">
        <div class="settings-tile-title">${s.title}</div>
        <div class="settings-tile-desc">${s.desc}</div>
      </div>
      <div class="settings-tile-chev">${ic('chev')}</div>
    </div>`).join("")}
  </div>
  <div class="empty" id="settings-empty" style="display:none;">Aucun paramètre ne correspond à la recherche.</div>`;
}

// Lien "Retour aux paramètres" affiché en haut de chaque sous-page.
function settingsBackLink(){
  return `<div class="settings-back" data-param-back="1">${ic('chev')}<span>Retour aux paramètres</span></div>`;
}

// Filtre en direct les tuiles de la page Paramètres selon la recherche, sans re-rendre la page
// (pour ne pas faire perdre le focus/curseur du champ de recherche pendant la frappe).
function filterParamTiles(){
  const q = (window.__paramSearch||"").trim().toLowerCase();
  const tiles = document.querySelectorAll(".settings-tile");
  if(!tiles.length) return;
  let anyVisible = false;
  tiles.forEach(t=>{
    const match = !q || t.textContent.toLowerCase().includes(q);
    t.style.display = match ? "" : "none";
    if(match) anyVisible = true;
  });
  const empty = document.getElementById("settings-empty");
  if(empty) empty.style.display = anyVisible ? "none" : "";
}

// =========================================================
// LICENCE — page Paramètres (consultation + renouvellement à froid,
// sans attendre l'expiration). Le blocage plein écran en cas de licence
// absente/expirée est géré séparément par showLicenceScreen() (voir plus
// bas, appelé depuis init() et depuis l'intercepteur d'erreurs api()).
// =========================================================
// Meme correctif que sauvegardesChargerEtAfficher ci-dessus (verrou anti-doublon).
async function licenceChargerEtAfficher(){
  if(window.__licenceChargement) return;
  window.__licenceChargement = true;
  try{
    const [etat, historique, licencesPostes] = await Promise.all([
      apiGet("/licence/etat"), apiGet("/licence/historique"), apiGet("/licence/postes").catch(()=>[])]);
    state.licence = etat;
    state.licenceHistorique = historique;
    state.licencesPostes = licencesPostes;
    verifierBanniereLicenceExpirationProche(etat);
  }catch(e){
    state.licence = state.licence || {statut:"absente", illimitee:false, joursRestants:0, dateExpiration:null, cleMasquee:null};
    state.licenceHistorique = state.licenceHistorique || [];
    toast(e.message, true);
  }
  window.__licenceChargement = false;
  if(route==="parametres-licence") render();
}

function fmtDateLongue(iso){
  if(!iso) return "";
  try{ return new Date(iso).toLocaleDateString("fr-FR", {day:"2-digit", month:"long", year:"numeric"}); }
  catch(e){ return iso; }
}

function view_parametres_licence(){
  if(state.licence === null || state.licenceHistorique === null){
    return `${settingsBackLink()}<div class="page-title">Licence</div>${loadingBlockHTML("Chargement de l'état de la licence...")}`;
  }
  const l = state.licence;
  const badge = l.illimitee ? `<span class="pill vert">${ic('check')}Licence illimitée</span>`
    : l.statut === "active" ? `<span class="pill ${l.joursRestants<=7?'ambre':'vert'}">${LANG==="en"?`Active — ${l.joursRestants} day(s) left`:`Active — ${l.joursRestants} jour(s) restant(s)`}</span>`
    : l.statut === "expiree" ? `<span class="pill rouge">Expirée</span>`
    : `<span class="pill gris">Aucune licence active</span>`;
  const sousTexte = l.illimitee ? "Cette licence n'expire jamais."
    : l.dateExpiration ? `${l.statut==='expiree'?'A expiré le':'Expire le'} ${fmtDateLongue(l.dateExpiration)}.`
    : "Aucune licence n'a encore été activée sur ce poste.";
  const historiqueRows = state.licenceHistorique.map(h=>`
    <tr>
      <td style="white-space:nowrap;">${fmtDateLongue(h.dateActivation)}</td>
      <td style="font-family:'Courier New',monospace;font-size:12px;">${esc(h.cleMasquee||"—")}</td>
      <td>${h.illimitee ? "Illimitée" : (h.dureeJours ? h.dureeJours+" jours" : "—")}</td>
      <td>${esc(h.activePar||"—")}</td>
    </tr>`).join("");
  const badgeLicence = x => x.illimitee ? `<span class="pill vert">Illimitée</span>`
    : x.statut === "active" ? `<span class="pill ${x.joursRestants<=7?'ambre':'vert'}">${LANG==="en"?`Active — ${x.joursRestants} day(s)`:`Active — ${x.joursRestants} j`}</span>`
    : `<span class="pill rouge">Expirée</span>`;
  const lignesPostes = (state.licencesPostes||[]).map(lp=>`
    <tr>
      <td style="font-weight:600;white-space:nowrap;"><span class="licence-poste-point${lp.enLigne?' en-ligne':''}"></span>${esc(lp.nomPoste||"—")}
        <div style="font-size:11.5px;color:var(--muted);font-weight:400;padding-left:15px;">${esc(lp.ip||"")}</div></td>
      <td style="font-family:'Courier New',monospace;font-size:12px;">${esc(lp.empreinte||"—")}</td>
      <td style="font-family:'Courier New',monospace;font-size:12px;">${esc(lp.cleMasquee||"—")}</td>
      <td style="white-space:nowrap;">${fmtDateLongue(lp.dateActivation)}</td>
      <td style="white-space:nowrap;">${lp.illimitee ? "Illimitée" : fmtDateLongue(lp.dateExpiration)}</td>
      <td>${badgeLicence(lp)}</td>
    </tr>`).join("");
  const poste = l.portee === "poste";
  return `
  ${settingsBackLink()}
  <div class="page-title">Licence</div>
  <div class="page-sub">${poste ? "Licence de cet ordinateur. Chaque poste du réseau a sa propre clé et sa propre durée." : "État de l'activation NyvoraStock et renouvellement de la clé."}</div>
  <div class="panel" style="max-width:640px;">
    <div style="margin-bottom:8px;">${badge}</div>
    <p style="font-size:13px;color:var(--muted);margin:6px 0 22px;">${sousTexte}</p>
    <div class="field full">
      <label>Nouvelle clé de licence</label>
      <input id="param-licence-input" type="text" style="font-family:'Courier New',monospace;letter-spacing:.9px;font-size:13px;text-transform:uppercase;" placeholder="NYVR-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-X" autocomplete="off" maxlength="41">
    </div>
    <div id="param-licence-error" style="color:var(--red-600);font-size:12.5px;margin-top:9px;min-height:1px;"></div>
    <div id="param-licence-success" style="color:var(--green-600);font-size:12.5px;margin-top:9px;min-height:1px;font-weight:600;"></div>
    <div class="form-actions" style="justify-content:flex-start;margin-top:16px;">
      <button class="btn btn-primary" id="param-licence-activer">${ic('key')}Activer cette clé</button>
    </div>
    ${gabaritEmpreinteHTML("param-licence-empreinte", "Empreinte de cette machine (à donner à votre fournisseur pour toute nouvelle clé) :")}
  </div>
  <div class="panel" style="max-width:640px;margin-top:20px;padding:0;">
    <div class="panel-title" style="padding:16px 18px 0;"><span class="dot"></span>Historique des activations</div>
    ${state.licenceHistorique.length ? `
    <table style="margin-top:8px;"><thead><tr><th>Activée le</th><th>Clé</th><th>Durée</th><th>Activée par</th></tr></thead>
    <tbody>${historiqueRows}</tbody></table>` : `<div class="empty" style="padding:20px 18px;">Aucune activation enregistrée pour l'instant.</div>`}
  </div>
  <div class="panel" style="max-width:900px;margin-top:20px;padding:0;">
    <div class="panel-title" style="padding:16px 18px 0;"><span class="dot"></span>Licences des postes clients</div>
    <p style="font-size:12.5px;color:var(--muted);margin:6px 18px 0;line-height:1.5;">Chaque ordinateur client active sa propre clé, avec sa propre durée. Le Poste Serveur vérifie ces clés à chaque connexion : une clé ne peut servir qu'à un seul ordinateur.</p>
    ${lignesPostes ? `
    <table style="margin-top:8px;"><thead><tr><th>Ordinateur</th><th>Empreinte</th><th>Clé</th><th>Activée le</th><th>Expiration</th><th>Statut</th></tr></thead>
    <tbody>${lignesPostes}</tbody></table>` : `<div class="empty" style="padding:20px 18px;">Aucun poste client n'a encore activé de licence.</div>`}
  </div>`;
}

async function doActiverLicenceParametres(){
  const input = document.getElementById("param-licence-input");
  const errBox = document.getElementById("param-licence-error");
  const okBox = document.getElementById("param-licence-success");
  const btn = document.getElementById("param-licence-activer");
  if(btn && btn.disabled) return;
  errBox.textContent = ""; okBox.textContent = "";
  const cle = (input.value || "").trim();
  if(!cle){ errBox.textContent = "Merci de saisir une clé de licence."; return; }
  const restaurer = boutonChargement(btn, "Activation...");
  try{
    const etat = await apiPost("/licence/activer", {cle});
    state.licence = etat;
    verifierBanniereLicenceExpirationProche(etat); // le bandeau n'etait calcule qu'a la connexion : il restait apres un renouvellement
    okBox.textContent = LANG==="en"
      ? (etat.illimitee ? "Unlimited license activated successfully." : `License activated: ${etat.joursRestants} day(s) left.`)
      : (etat.illimitee ? "Licence illimitée activée avec succès." : `Licence activée : ${etat.joursRestants} jour(s) restant(s).`);
    input.value = "";
    licenceChargerEtAfficher();
    toast("Licence activée avec succès.");
  }catch(e){
    errBox.textContent = e.message;
  }finally{
    restaurer();
  }
}

function view_parametres_general(){
  const c = state.config;
  return `
  ${settingsBackLink()}
  <div class="page-title">Général</div>
  <div class="page-sub">Nom du magasin, ville, téléphone, seuil d'alerte de stock.</div>
  <div class="panel" style="max-width:640px;">
    <div class="form-grid">
      <div class="field full"><label>Nom du magasin</label><input id="cfg-nom" type="text" value="${esc(c.nomMagasin)}"></div>
      <div class="field"><label>Ville</label><input id="cfg-ville" type="text" value="${esc(c.ville)}"></div>
      <div class="field"><label>Téléphone</label><input id="cfg-tel" type="text" value="${esc(c.telephone)}"></div>
      <div class="field"><label>Seuil d'alerte (%)</label><input id="cfg-seuil" type="number" value="${c.seuilAlerteFaible}"></div>
    </div>
    <div class="form-actions" style="justify-content:flex-start;margin-top:20px;">
      <button class="btn btn-primary" id="cfg-save">${ic('check')}Enregistrer les paramètres</button>
    </div>
  </div>
  <div class="panel" style="max-width:640px;margin-top:20px;">
    <div class="panel-title"><span class="dot"></span>Connexion au serveur</div>
    <p style="font-size:13px;color:var(--muted);margin:-4px 0 14px;">Adresse de l'ordinateur qui héberge la base de données NyvoraStock. Détectée automatiquement sur un Poste Client réseau (adresse depuis laquelle l'appli a été chargée) — à changer uniquement si ce poste doit se connecter au serveur d'un autre ordinateur du réseau local.</p>
    <div class="form-grid">
      <div class="field full">
        <label>Adresse du serveur</label>
        <input id="cfg-server-host" type="text" value="${esc(getServerHost())}" placeholder="localhost:8000">
        <p style="font-size:12px;color:var(--muted);margin:6px 0 0;">Laisser vide et enregistrer pour revenir à la détection automatique.</p>
      </div>
    </div>
    <div class="form-actions" style="justify-content:flex-start;margin-top:20px;">
      <button class="btn btn-primary" id="cfg-server-save">${ic('check')}Enregistrer et se reconnecter</button>
    </div>
  </div>`;
}

function view_parametres_entreprise(){
  const c = state.config;
  const mode = c.enteteMode === "fichier" ? "fichier" : "formulaire";
  return `
  ${settingsBackLink()}
  <div class="page-title">Entreprise &amp; documents</div>
  <div class="page-sub">En-tête des documents commerciaux.</div>
  <div class="panel" style="max-width:640px;">
    <div class="panel-title"><span class="dot"></span>En-tête des documents commerciaux</div>
    <p style="font-size:13px;color:var(--muted);margin:-4px 0 14px;">Utilisé sur les factures proforma, bordereaux, factures d'achat et certificats de garantie générés depuis « Documents commerciaux ».</p>

    <div class="field full" style="margin-bottom:16px;">
      <label>Comment construire l'en-tête ?</label>
      <div class="theme-options">
        <div class="theme-option ${mode==='formulaire'?'active':''}" data-entete-mode="formulaire">
          <div class="theme-option-label">Formulaire</div>
        </div>
        <div class="theme-option ${mode==='fichier'?'active':''}" data-entete-mode="fichier">
          <div class="theme-option-label">Fichier importé (PDF)</div>
        </div>
      </div>
      <p style="font-size:12px;color:var(--muted);margin:8px 0 0;">
        ${mode==='fichier'
          ? "Le bandeau du haut de vos documents utilise l'en-tête PDF que vous avez importé."
          : "Le bandeau du haut de vos documents est construit à partir des champs ci-dessous (logo, nom, coordonnées)."}
      </p>
    </div>

    ${mode==='fichier' ? `
    <div class="field full" style="margin-bottom:16px;">
      <label>En-tête importé</label>
      <div style="display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;">
        <div style="width:200px;flex-shrink:0;">
          ${c.enteteImageDataUrl
            ? `<img src="${c.enteteImageDataUrl}" style="width:100%;border:1px solid var(--border);border-radius:6px;background:#fff;display:block;">`
            : `<div style="width:100%;height:70px;border:1px dashed var(--border);border-radius:6px;display:flex;align-items:center;justify-content:center;font-size:11px;color:var(--muted);text-align:center;padding:6px;">Aucun en-tête importé pour l'instant</div>`}
          ${c.enteteNomFichier ? `<div style="font-size:11px;color:var(--muted);margin-top:4px;word-break:break-all;">${esc(c.enteteNomFichier)}</div>` : ``}
        </div>
        <div style="flex:1;min-width:260px;">
          <input id="cfg-entete-file" type="file" accept="application/pdf,.pdf">
          <p style="font-size:12px;color:var(--muted);margin:8px 0 0;">
            Importez le PDF de votre papier à en-tête officiel (celui envoyé à l'impression).
            Choisissez ensuite la hauteur à conserver : un simple bandeau du haut (logo,
            coordonnées) sera inséré normalement en haut du document, tandis que toute la page
            (ou une grande partie) sera utilisée comme arrière-plan derrière le contenu de la
            facture, sans jamais le repousser en bas de page.
            Fichier Word ? Dans Word : « Fichier → Exporter → Créer un PDF », puis importez ce PDF ici.
          </p>
          <div id="cfg-entete-apercu-zone" style="display:none;margin-top:14px;">
            <p style="font-size:12px;font-weight:600;margin:0 0 6px;">Ajustez la hauteur du bandeau à conserver :</p>
            <div style="position:relative;display:inline-block;max-width:100%;border:1px solid var(--border);">
              <img id="cfg-entete-apercu-img" style="max-width:100%;width:280px;display:block;">
              <div id="cfg-entete-apercu-crop" style="position:absolute;left:0;top:0;width:100%;height:35%;background:rgba(29,78,216,0.10);border-bottom:2px dashed #1d4ed8;box-sizing:border-box;"></div>
            </div>
            <div style="margin-top:8px;max-width:280px;">
              <label style="font-size:12px;color:var(--muted);">Hauteur du bandeau à conserver : <b id="cfg-entete-hauteur-val">35</b> mm</label>
              <input id="cfg-entete-hauteur" type="range" min="10" max="297" step="1" value="35" style="width:100%;">
              <button class="btn btn-outline btn-sm" id="cfg-entete-pleine-page" type="button" style="margin-top:6px;">Prendre toute la page</button>
              <p id="cfg-entete-hauteur-info" style="font-size:11px;color:var(--muted);margin:6px 0 0;">Le contenu de la facture commencera juste sous ce bandeau.</p>
            </div>
            <button class="btn btn-primary btn-sm" id="cfg-entete-confirmer" type="button" style="margin-top:10px;">${ic('check')}Utiliser cet en-tête</button>
          </div>
        </div>
      </div>
    </div>` : ``}

    <div class="form-grid">
      ${mode==='formulaire' ? `
      <div class="field full">
        <label>Logo de l'entreprise</label>
        <div style="display:flex;align-items:center;gap:12px;">
          ${c.logoDataUrl ? `<img id="cfg-logo-preview" src="${c.logoDataUrl}" style="width:48px;height:48px;object-fit:contain;border:1px solid var(--border);border-radius:6px;background:#fff;">` : `<div id="cfg-logo-preview" style="width:48px;height:48px;border:1px dashed var(--border);border-radius:6px;display:flex;align-items:center;justify-content:center;font-size:11px;color:var(--muted);">LOGO</div>`}
          <input id="cfg-logo-file" type="file" accept="image/png,image/jpeg,image/svg+xml">
          ${c.logoDataUrl ? `<button class="btn btn-outline btn-sm" id="cfg-logo-clear" type="button">Retirer</button>` : ``}
        </div>
      </div>
      <div class="field full"><label>Nom légal de l'entreprise</label><input id="cfg-nom-ent" type="text" value="${esc(c.nomEntreprise)}"></div>
      <div class="field full"><label>Activité / slogan</label><input id="cfg-activite" type="text" value="${esc(c.activite)}" placeholder="Prestations de services - commerce général..."></div>
      <div class="field full"><label>Adresse</label><input id="cfg-adresse" type="text" value="${esc(c.adresse)}"></div>
      <div class="field"><label>Email</label><input id="cfg-email" type="text" value="${esc(c.email)}"></div>
      ` : ``}
      <div class="field"><label>RCCM</label><input id="cfg-rccm" type="text" value="${esc(c.rccm)}"></div>
      <div class="field"><label>NIU</label><input id="cfg-niu" type="text" value="${esc(c.niu)}"></div>
      <div class="field"><label>Taux TVA (%)</label><input id="cfg-tva" type="number" step="0.01" value="${c.tauxTVA}"></div>
      <div class="field"><label>Taux IR (%, 0 = masqué)</label><input id="cfg-ir" type="number" step="0.01" value="${c.tauxIR}"></div>
      <div class="field"><label>Nom du signataire</label><input id="cfg-sign-nom" type="text" value="${esc(c.signataireNom)}" placeholder="Laisser vide pour afficher « LA DIRECTION »"></div>
      <div class="field"><label>Fonction du signataire</label><input id="cfg-sign-fonction" type="text" value="${esc(c.signataireFonction)}"></div>
      <div class="field">
        <label>Couleur du tableau (entête + ligne de total)</label>
        <div style="display:flex;align-items:center;gap:8px;">
          <input id="cfg-couleur-table-entete" type="color" value="${esc(c.couleurTableEntete||'#8FC24E')}" style="width:44px;height:32px;padding:2px;">
          <input id="cfg-couleur-table-entete-hex" type="text" value="${esc(c.couleurTableEntete||'#8FC24E')}" style="width:100px;">
        </div>
      </div>
      <div class="field">
        <label>Couleur du texte sur le tableau</label>
        <div style="display:flex;align-items:center;gap:8px;">
          <input id="cfg-couleur-table-texte" type="color" value="${esc(c.couleurTableTexte||'#111111')}" style="width:44px;height:32px;padding:2px;">
          <input id="cfg-couleur-table-texte-hex" type="text" value="${esc(c.couleurTableTexte||'#111111')}" style="width:100px;">
        </div>
      </div>
    </div>
    <p style="font-size:12px;color:var(--muted);margin:4px 0 0;">Ces couleurs s'appliquent à l'entête des colonnes et à la ligne « MONTANT TOTAL » / « TOTAL TTC » du tableau d'articles, sur tous les documents générés (PDF et aperçu).</p>
    <div class="form-actions" style="justify-content:flex-start;margin-top:20px;">
      <button class="btn btn-primary" id="cfg-entreprise-save">${ic('check')}Enregistrer l'en-tête des documents</button>
    </div>
  </div>
  <div class="panel" style="max-width:640px;margin-top:20px;">
    <div class="panel-title"><span class="dot"></span>Colonnes des tableaux de documents</div>
    <p style="font-size:13px;color:var(--muted);margin:-4px 0 14px;">
      Choisis, pour chaque type de document, quelles colonnes apparaissent dans le tableau des
      articles et sous quel libellé (par exemple « PRIX UNITAIRE » au lieu de « P.U. »).
      Décoche une colonne pour la masquer — utile par exemple pour retirer les prix d'un bordereau
      de livraison, ou pour reproduire exactement le tableau d'un modèle existant.
    </p>
    ${DOC_TYPES.map(dt=>colonnesDocPanel(dt)).join("")}
    <div class="form-actions" style="justify-content:flex-start;margin-top:6px;">
      <button class="btn btn-primary" id="cfg-colonnes-save">${ic('check')}Enregistrer les colonnes</button>
    </div>
  </div>`;
}

function colonnesDocPanel(dt){
  const cols = (state.colonnesDocuments && state.colonnesDocuments[dt.id]) || COLONNES_DOC_DEFAUT_JS[dt.id];
  const rows = COLONNES_CLES.map(ck=>{
    const c = cols.find(x=>x.key===ck.key) || {key:ck.key, label:ck.nomChamp, visible:true};
    return `<tr style="border-top:1px solid var(--border);">
      <td style="padding:6px 6px 6px 0;font-size:12.5px;color:var(--muted);white-space:nowrap;">${esc(ck.nomChamp)}</td>
      <td style="padding:6px;width:100%;"><input type="text" data-col-label="${dt.id}:${ck.key}" value="${esc(c.label)}" style="width:100%;"></td>
      <td style="padding:6px 0 6px 6px;text-align:center;"><input type="checkbox" data-col-visible="${dt.id}:${ck.key}" ${c.visible?'checked':''}></td>
    </tr>`;
  }).join("");
  return `
  <div style="margin:18px 0 4px;">
    <div style="display:flex;align-items:center;justify-content:space-between;">
      <div style="font-weight:600;font-size:13.5px;">${esc(dt.label)}</div>
      <button type="button" class="btn btn-outline btn-sm" data-col-reset="${dt.id}">Réinitialiser</button>
    </div>
    <table style="width:100%;margin-top:6px;border-collapse:collapse;">
      <thead><tr>
        <th style="text-align:left;font-size:11px;color:var(--muted);font-weight:500;padding:0 6px 4px 0;">Champ</th>
        <th style="text-align:left;font-size:11px;color:var(--muted);font-weight:500;padding:0 6px 4px;">Libellé affiché sur le PDF</th>
        <th style="text-align:center;font-size:11px;color:var(--muted);font-weight:500;padding:0 0 4px 6px;">Visible</th>
      </tr></thead>
      <tbody>${rows}</tbody>
    </table>
  </div>`;
}

// Sous-page "Apparence" : bascule entre le mode clair et le mode sombre.
function view_parametres_apparence(){
  const theme = getTheme();
  return `
  ${settingsBackLink()}
  <div class="page-title">Apparence</div>
  <div class="page-sub">Choisissez l'apparence de l'application sur cet appareil.</div>
  <div class="panel" style="max-width:640px;">
    <div class="panel-title"><span class="dot"></span>Thème</div>
    <p style="font-size:13px;color:var(--muted);margin:-4px 0 14px;">Ce réglage est mémorisé sur cet appareil et s'applique immédiatement.</p>
    <div class="theme-options">
      <div class="theme-option ${theme==='clair'?'active':''}" data-theme-choice="clair">
        <div class="theme-preview theme-preview-light">${ic('sun')}</div>
        <div class="theme-option-label">Clair</div>
      </div>
      <div class="theme-option ${theme==='sombre'?'active':''}" data-theme-choice="sombre">
        <div class="theme-preview theme-preview-dark">${ic('moon')}</div>
        <div class="theme-option-label">Sombre</div>
      </div>
    </div>
  </div>`;
}

// Sous-page IA : reprend le panneau existant, avec le lien de retour et un titre de page.
function view_parametres_ia_page(){
  return `
  ${settingsBackLink()}
  <div class="page-title">Intelligence artificielle</div>
  <div class="page-sub">Analyse de marché, prévisions de réappro. et chatbot assistés par IA.</div>
  ${window.__iaSettings===null ? loadingBlockHTML("Chargement de la configuration IA...") : view_parametres_ia()}`;
}

// Sous-page Centre Email : reprend le panneau de configuration SMTP/IMAP existant,
// déplacé depuis l'onglet "Paramètres" du Centre Email vers le hub des Paramètres.
function view_parametres_email_page(){
  return `
  ${settingsBackLink()}
  <div class="page-title">Centre Email</div>
  <div class="page-sub">Compte email (nyvorastock@gmail.com), notifications automatiques et rapports programmés.</div>
  ${view_email_settings()}`;
}

/* =========================================================
   PARAMETRES IA (analyse de marche / previsions de reappro)
========================================================= */
window.__iaSettings = window.__iaSettings || null;

function view_parametres_ia(){
  const s = window.__iaSettings || {actif:false, fournisseur:"gemini", modele:"claude-sonnet-5",
    apiKeyConfigure:false, geminiApiKeyConfigure:false, geminiModele:"gemini-3.5-flash"};
  const estGemini = s.fournisseur !== "anthropic";
  return `
  <div class="panel" style="max-width:640px;margin-top:16px;">
    <div class="panel-title"><span class="dot"></span>Intelligence artificielle — Analyse de marché &amp; chatbot</div>
    <p style="font-size:13px;color:var(--muted);margin:-4px 0 14px;">Alimente l'analyse IA du marché (dans « Prévisions de réappro. ») et l'« Assistant IA » (chatbot synchronisé avec vos données).</p>
    <div class="form-grid">
      <div class="field"><label>Activer l'IA</label>
        <select id="ia-actif"><option value="1" ${s.actif?'selected':''}>Activée</option><option value="0" ${!s.actif?'selected':''}>Désactivée</option></select>
      </div>
      <div class="field"><label>Fournisseur IA</label>
        <select id="ia-fournisseur">
          <option value="gemini" ${estGemini?'selected':''}>Google Gemini — GRATUIT</option>
          <option value="anthropic" ${!estGemini?'selected':''}>Claude (Anthropic) — payant</option>
        </select>
      </div>
    </div>

    <div id="ia-bloc-gemini" style="${estGemini?'':'display:none;'}margin-top:6px;">
      <p style="font-size:12.5px;color:var(--muted);margin:0 0 10px;">Mode gratuit : utilise l'API Google Gemini (offre gratuite, sans carte bancaire). Créez une clé sur <b>aistudio.google.com/apikey</b> avec votre compte Google, puis collez-la ci-dessous.</p>
      <div class="form-grid">
        <div class="field"><label>Modèle Gemini</label>
          <select id="ia-gemini-modele">
            <option value="gemini-3.5-flash" ${s.geminiModele==='gemini-3.5-flash'?'selected':''}>Gemini 3.5 Flash (recommandé)</option>
            <option value="gemini-3.1-flash-lite" ${s.geminiModele==='gemini-3.1-flash-lite'?'selected':''}>Gemini 3.1 Flash-Lite (plus rapide)</option>
          </select>
        </div>
        <div class="field full"><label>Clé API Google Gemini ${s.geminiApiKeyConfigure?'<span style="color:var(--green-600);font-weight:600;">(déjà configurée — laisser vide pour ne pas changer)</span>':''}</label>
          <input id="ia-gemini-cle" type="password" placeholder="${s.geminiApiKeyConfigure?'••••••••••••••••':'AIza...'}">
        </div>
      </div>
    </div>

    <div id="ia-bloc-anthropic" style="${estGemini?'display:none;':''}margin-top:6px;">
      <p style="font-size:12.5px;color:var(--muted);margin:0 0 10px;">Mode payant : utilise l'API cloud Claude (Anthropic), facturée à l'usage. Nécessite une clé API.</p>
      <div class="form-grid">
        <div class="field"><label>Modèle</label>
          <select id="ia-modele">
            <option value="claude-sonnet-5" ${s.modele==='claude-sonnet-5'?'selected':''}>Claude Sonnet 5 (recommandé)</option>
            <option value="claude-opus-4-8" ${s.modele==='claude-opus-4-8'?'selected':''}>Claude Opus 4.8 (plus approfondi)</option>
            <option value="claude-haiku-4-5-20251001" ${s.modele==='claude-haiku-4-5-20251001'?'selected':''}>Claude Haiku 4.5 (plus rapide)</option>
          </select>
        </div>
        <div class="field full"><label>Clé API Anthropic ${s.apiKeyConfigure?'<span style="color:var(--green-600);font-weight:600;">(déjà configurée — laisser vide pour ne pas changer)</span>':''}</label>
          <input id="ia-cle" type="password" placeholder="${s.apiKeyConfigure?'••••••••••••••••':'sk-ant-...'}">
        </div>
      </div>
    </div>

    <div class="form-actions" style="justify-content:flex-start;margin-top:20px;">
      <button class="btn btn-primary" id="ia-settings-save">${ic('check')}Enregistrer la configuration IA</button>
    </div>
  </div>`;
}

// Meme correctif que sauvegardesChargerEtAfficher plus haut (verrou anti-doublon).
async function iaChargerParametresEtAfficher(){
  if(window.__iaParamsChargement) return;
  window.__iaParamsChargement = true;
  try{
    window.__iaSettings = await apiGet("/ia/settings");
  }catch(e){ window.__iaSettings = undefined; /* l'admin verra le panneau avec les valeurs par defaut */ }
  window.__iaParamsChargement = false;
  if(route==="parametres-ia") render();
}

async function iaSauvegarderParametres(){
  const fournisseur = document.getElementById("ia-fournisseur").value;
  const body = {
    actif: document.getElementById("ia-actif").value==="1",
    fournisseur,
    modele: document.getElementById("ia-modele")?.value || "claude-sonnet-5",
    apiKey: document.getElementById("ia-cle")?.value || null,
    geminiModele: document.getElementById("ia-gemini-modele")?.value || "gemini-3.5-flash",
    geminiApiKey: document.getElementById("ia-gemini-cle")?.value || null,
  };
  try{
    window.__iaSettings = await apiPut("/ia/settings", body);
    toast("Configuration IA enregistrée.");
    render();
  }catch(e){ toast(e.message, true); }
}

/* =========================================================
   CENTRE EMAIL (parametres SMTP/IMAP + boite de reception reelle)
========================================================= */
window.__emailTab = window.__emailTab || "inbox";
window.__emailSettings = window.__emailSettings || null;
window.__emailInbox = window.__emailInbox || null;
window.__emailInboxErreur = window.__emailInboxErreur || null;
