/* NyvoraStock — export-excel
   Construction et telechargement des classeurs .xlsx.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function _largeurAffichage(valeur, estMontant){
  if(valeur===null || valeur===undefined) return 0;
  if(estMontant && typeof valeur==="number"){
    // Reproduit la longueur du format '#,##0" FCFA"' (séparateur de milliers + suffixe)
    return Math.round(valeur).toString().replace(/\B(?=(\d{3})+(?!\d))/g,",").length + 5;
  }
  return String(valeur).length;
}

// Calcule automatiquement la largeur de chaque colonne à partir du contenu le
// plus long qu'elle contient (en-tête inclus), avec une marge de confort et un
// plafond au-delà duquel le retour à la ligne est activé plutôt que de laisser
// la colonne s'étirer indéfiniment.
const LARGEUR_COL_MIN = 10;
const LARGEUR_COL_MAX = 50;
const MARGE_COL = 3;

// Couleurs de marque NyvoraStock — le fond/texte de l'en-tête de tableau reprend
// la couleur configurable par l'utilisateur (Paramètres -> Entreprise & documents,
// state.config.couleurTableEntete / couleurTableTexte), la MÊME que sur les
// factures/proformas/bordereaux (voir view_document_editor() plus bas), plutôt
// qu'une couleur fixe indépendante (cf. cfg.get("couleurTableEntete") côté
// backend dans server.py -> generer_rapport_excel()). Titre/sous-titre/bordures/
// bandes zébrées restent alignés sur le style des rapports PDF génériques
// (build_pdf(), non personnalisable ; --navy-800/--muted dans :root plus haut).
const COULEUR_ENTETE_XLSX_DEFAUT = "8FC24E";
const COULEUR_ENTETE_TEXTE_XLSX_DEFAUT = "111111";
const COULEUR_TITRE_XLSX = "122A45";
const COULEUR_SOUSTITRE_XLSX = "6B7684";
const COULEUR_BORDURE_XLSX = "DDDDDD";
const COULEUR_ZEBRAGE_XLSX = "F5F7FA";

// Normalise une couleur '#RRGGBB' (ou deja sans '#') vers le format attendu par
// xlsx-js-style (6 caracteres hexadecimaux, sans '#').
function _hexSansDiese(valeur, defaut){
  const v = String(valeur||defaut||"").replace(/^#/,"").trim();
  return /^[0-9A-Fa-f]{6}$/.test(v) ? v.toUpperCase() : defaut;
}
function calculerLargeursColonnes(headers, rows, moneyCols=[]){
  return headers.map((h, c)=>{
    let maxLen = String(h).length;
    for(const row of rows){
      const l = _largeurAffichage(row[c], moneyCols.includes(c));
      if(l>maxLen) maxLen = l;
    }
    const largeur = Math.min(Math.max(maxLen+MARGE_COL, LARGEUR_COL_MIN), LARGEUR_COL_MAX);
    return {wch: largeur, tronquee: (maxLen+MARGE_COL) > LARGEUR_COL_MAX};
  });
}

function buildExcelSheet(title, subtitle, headers, rows, opts={}){
  if(typeof XLSX === "undefined"){
    throw new Error(LANG==="en"
      ? "The Excel library could not be loaded (this feature needs an internet connection). Try the CSV export instead, or retry once you're back online."
      : "La bibliothèque Excel n'a pas pu être chargée (fonctionnalité nécessitant une connexion internet). Utilisez l'export CSV à la place, ou réessayez une fois reconnecté.");
  }
  const {colWidths, moneyCols=[], moneyCells=[]} = opts;
  const nbCols = headers.length;
  const headerRow = 3; // ligne 0: titre, 1: sous-titre, 2: vide, 3: en-têtes
  const aoa = [[title], [subtitle], [], headers, ...rows];
  const ws = XLSX.utils.aoa_to_sheet(aoa);
  // Largeurs auto-calculées à partir du contenu réel (en-tête + toutes les
  // lignes), sauf si l'appelant impose des largeurs explicites (colWidths).
  const largeursAuto = calculerLargeursColonnes(headers, rows, moneyCols);
  const colonnesTronquees = new Set(largeursAuto.map((l,c)=>l.tronquee?c:-1).filter(c=>c>=0));

  // Couleur d'en-tête : reprise de la config Entreprise & documents (la même
  // que sur les factures), pas une couleur fixe.
  const couleurEntete = _hexSansDiese(state?.config?.couleurTableEntete, COULEUR_ENTETE_XLSX_DEFAUT);
  const couleurEnteteTexte = _hexSansDiese(state?.config?.couleurTableTexte, COULEUR_ENTETE_TEXTE_XLSX_DEFAUT);

  const setStyle = (r,c,style)=>{
    const addr = XLSX.utils.encode_cell({r,c});
    if(ws[addr]) ws[addr].s = {...(ws[addr].s||{}), ...style};
  };

  ws['!merges'] = [
    {s:{r:0,c:0}, e:{r:0,c:nbCols-1}},
    {s:{r:1,c:0}, e:{r:1,c:nbCols-1}},
  ];

  setStyle(0,0,{font:{bold:true, sz:16, color:{rgb:COULEUR_TITRE_XLSX}}});
  setStyle(1,0,{font:{italic:true, sz:11, color:{rgb:COULEUR_SOUSTITRE_XLSX}}});

  for(let c=0;c<nbCols;c++){
    setStyle(headerRow, c, {
      font:{bold:true, color:{rgb:couleurEnteteTexte}},
      fill:{fgColor:{rgb:couleurEntete}},
      alignment:{horizontal:"center", vertical:"center"},
      border:{bottom:{style:"thin", color:{rgb:couleurEntete}}},
    });
  }

  for(let r=0;r<rows.length;r++){
    const rowIdx = headerRow+1+r;
    for(let c=0;c<nbCols;c++){
      setStyle(rowIdx, c, {
        fill:{fgColor:{rgb: r%2===0? "FFFFFF":COULEUR_ZEBRAGE_XLSX}},
        border:{bottom:{style:"hair", color:{rgb:COULEUR_BORDURE_XLSX}}},
        alignment:{
          horizontal: moneyCols.includes(c) ? "right" : (typeof rows[r][c]==="number" ? "right" : "left"),
          vertical:"center",
          wrapText: colonnesTronquees.has(c),
        },
      });
      if(moneyCols.includes(c)){
        const addr = XLSX.utils.encode_cell({r:rowIdx,c});
        if(ws[addr]) ws[addr].z = '#,##0" FCFA"';
      }
    }
  }
  moneyCells.forEach(([r,c])=>{
    const addr = XLSX.utils.encode_cell({r:headerRow+1+r, c});
    if(ws[addr]) ws[addr].z = '#,##0" FCFA"';
  });

  // Largeurs de colonnes : auto-calculées à partir du contenu réel, plafonnées
  // (LARGEUR_COL_MAX) avec retour à la ligne activé au-delà — sauf si l'appelant
  // a explicitement fourni des largeurs (colWidths, ex: feuille "Résumé").
  ws['!cols'] = colWidths || largeursAuto.map(l=>({wch:l.wch}));
  // ws['!views'] n'est pas exploité par le moteur d'export de xlsx-js-style (voir
  // note sur le <script src=".../jszip..."> plus haut) : on mémorise donc la ligne
  // de gel sur une propriété custom, appliquée après coup par _appliquerGelVolets().
  ws['!freezeRow'] = headerRow + 1;
  ws['!autofilter'] = {ref: XLSX.utils.encode_range({s:{r:headerRow,c:0}, e:{r:headerRow, c:nbCols-1}})};
  return ws;
}

// Injecte le gel des volets (freeze panes) dans le XML de chaque feuille, une
// fois le classeur écrit en zip par XLSX.write(). Nécessaire car xlsx-js-style
// n'écrit pas nativement le <pane> Excel (voir commentaire sur JSZip plus haut).
async function _appliquerGelVolets(arrayBuffer, sheets){
  const zip = await JSZip.loadAsync(arrayBuffer);
  for(let i=0;i<sheets.length;i++){
    const ySplit = sheets[i].ws['!freezeRow'];
    if(!ySplit) continue;
    const chemin = `xl/worksheets/sheet${i+1}.xml`;
    const fichier = zip.file(chemin);
    if(!fichier) continue;
    let xml = await fichier.async("string");
    const topLeftCell = XLSX.utils.encode_cell({r: ySplit, c: 0});
    const paneXml = `<pane ySplit="${ySplit}" topLeftCell="${topLeftCell}" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="${topLeftCell}" sqref="${topLeftCell}"/>`;
    if(/<sheetView[^>]*\/>/.test(xml)){
      xml = xml.replace(/<sheetView([^>]*)\/>/, (m, attrs)=>`<sheetView${attrs}>${paneXml}</sheetView>`);
    } else if(/<sheetView[^>]*>/.test(xml)){
      xml = xml.replace(/<sheetView([^>]*)>/, (m, attrs)=>`<sheetView${attrs}>${paneXml}`);
    }
    zip.file(chemin, xml);
  }
  return await zip.generateAsync({type:"arraybuffer"});
}

function _declencherTelechargement(filename, arrayBuffer){
  const blob = new Blob([arrayBuffer], {type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  setTimeout(()=>URL.revokeObjectURL(url), 1000);
}

async function downloadExcel(filename, sheets){
  try{
    const wb = XLSX.utils.book_new();
    sheets.forEach(s=>XLSX.utils.book_append_sheet(wb, s.ws, s.name.slice(0,31)));
    const wbout = XLSX.write(wb, {type:"array", bookType:"xlsx"});
    const octets = await _appliquerGelVolets(wbout, sheets);
    _declencherTelechargement(filename, octets);
    toast(`${filename} téléchargé.`);
  }catch(e){
    toast("Erreur lors de la génération du fichier Excel.", true);
  }
}

function exportRapportStock(){
  const headers = [translateString("Nom"),translateString("Catégorie"),translateString("Quantité"),translateString("Seuil min"),translateString("Stock max"),translateString("Prix achat"),translateString("Prix vente"),translateString("Valeur stock (achat)"),translateString("Fournisseur")];
  const rows = state.produits.map(p=>[p.nom, p.categorie, p.quantite, p.quantiteMin, p.quantiteMax, p.prixAchat, p.prixVente, p.prixAchat*p.quantite, p.fournisseur]);
  const valTotale = state.produits.reduce((s,p)=>s+p.prixAchat*p.quantite,0);
  const ws = buildExcelSheet(
    `${translateString("Rapport de stock")} — NyvoraStock`,
    LANG==="en"
      ? `Generated on ${nowStr()}  •  ${state.produits.length} product(s)  •  Total stock value: ${fmtFCFA(valTotale)}`
      : `Généré le ${nowStr()}  •  ${state.produits.length} produit(s)  •  Valeur totale du stock : ${fmtFCFA(valTotale)}`,
    headers, rows, {moneyCols:[5,6,7]}
  );
  downloadExcel(`NyvoraStock_rapport_stock_${dateFileStamp()}.xlsx`, [{name:translateString("Rapport de stock"), ws}]);
}

async function exportRapportPeriode(label, depuis, prefix){
  // Agregats + detail complet de la periode recuperes depuis le serveur --
  // plus de filtrage de tout l'historique charge en memoire (voir
  // CORRECTIFS_PERFORMANCE_1M.md). Le detail est borne par la periode
  // choisie (semaine/mois/annee), pas par la totalite de l'historique.
  const depuisIso = fmtDateISO(depuis);
  const [r, exportData] = await Promise.all([
    apiGet(`/rapports/periode?depuis=${depuisIso}`),
    apiGet(`/mouvements/export?depuis=${depuisIso}`),
  ]);
  const mouvementsPeriode = exportData.items; // deja triees plus recent d'abord cote serveur

  const sumHeaders = [translateString("Indicateur"),translateString("Valeur")];
  const sumRows = [
    [translateString("Période couverte"), `${translateString("Depuis le")} ${depuis.toLocaleDateString(localeCode())}`],
    [translateString("Entrées de stock"), r.entrees],
    [translateString("Sorties de stock"), r.sorties],
    [translateString("Coût total des entrées"), r.coutEntrees],
    [translateString("Valeur des ventes (sorties)"), r.valeurVentes],
    [translateString("Alertes générées sur la période"), r.alertes],
  ];
  const wsSummary = buildExcelSheet(
    `${translateString(label)} — NyvoraStock`, `${translateString("Généré le")} ${nowStr()}`,
    sumHeaders, sumRows, {colWidths:[{wch:34},{wch:26}], moneyCells:[[3,1],[4,1]]}
  );

  const movHeaders = [translateString("Date / Heure"),translateString("Type"),translateString("Produit"),translateString("Quantité"),translateString("Coût total"),translateString("Motif"),translateString("Fournisseur / Client")];
  const movRows = mouvementsPeriode.map(m=>[m.dateHeure, translateString(m.type==="ENTREE"?"Entrée":"Sortie"), m.produitNom, m.quantite, m.coutTotal, m.motif||"", m.fournisseur||""]);
  const wsMov = buildExcelSheet(
    translateString("Détail des mouvements"), LANG==="en"? `${movRows.length} movement(s) for the period` : `${movRows.length} mouvement(s) sur la période`,
    movHeaders, movRows, {moneyCols:[4]}
  );

  await downloadExcel(`NyvoraStock_${prefix}_${dateFileStamp()}.xlsx`, [{name:translateString("Résumé"), ws:wsSummary}, {name:translateString("Mouvements"), ws:wsMov}]);
}

function view_export(){
  const card = (title, key, count) => `
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>${title}</div>
      <p style="font-size:13px;color:var(--muted);">${count} ${translateString("ligne(s)")}</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-primary" data-export-xlsx="${key}">${ic('download')}Excel (.xlsx)</button>
        <button class="btn btn-outline" data-export="${key}">${ic('download')}CSV</button>
      </div>
    </div>`;
  return `
  <div class="page-title">Export des données</div>
  <div class="page-sub">Téléchargez vos données au format Excel (mise en forme professionnelle) ou CSV.</div>
  <div class="grid2">
    ${card("Produits","produits", state.produits.length)}
    ${card("Fournisseurs","fournisseurs", state.fournisseurs.length)}
    ${card("Mouvements","mouvements", state.dashboardStats.totalMouvements)}
    ${card("Clients","clients", state.clients.length)}
  </div>`;
}

async function doExportExcel(kind){
  const stamp = dateFileStamp();
  const genLabel = LANG==="en" ? "Generated on" : "Généré le";
  if(kind==="produits"){
    const headers = [translateString("Nom"),translateString("Catégorie"),translateString("Quantité"),translateString("Prix achat"),translateString("Prix vente"),translateString("Seuil min"),translateString("Stock max"),translateString("Fournisseur")];
    const rows = state.produits.map(p=>[p.nom,p.categorie,p.quantite,p.prixAchat,p.prixVente,p.quantiteMin,p.quantiteMax,p.fournisseur]);
    const sousTitre = LANG==="en" ? `${genLabel} ${nowStr()}  •  ${rows.length} product(s)` : `${genLabel} ${nowStr()}  •  ${rows.length} produit(s)`;
    const ws = buildExcelSheet(`${translateString("Produits")} — NyvoraStock`, sousTitre, headers, rows, {moneyCols:[3,4]});
    await downloadExcel(`NyvoraStock_produits_${stamp}.xlsx`, [{name:translateString("Produits"), ws}]);
  } else if(kind==="fournisseurs"){
    const headers = [translateString("Nom"),translateString("Téléphone"),translateString("Email"),translateString("Ville")];
    const rows = state.fournisseurs.map(f=>[f.nom,f.telephone,f.email,f.ville]);
    const sousTitre = LANG==="en" ? `${genLabel} ${nowStr()}  •  ${rows.length} supplier(s)` : `${genLabel} ${nowStr()}  •  ${rows.length} fournisseur(s)`;
    const ws = buildExcelSheet(`${translateString("Fournisseurs")} — NyvoraStock`, sousTitre, headers, rows);
    await downloadExcel(`NyvoraStock_fournisseurs_${stamp}.xlsx`, [{name:translateString("Fournisseurs"), ws}]);
  } else if(kind==="mouvements"){
    // Export complet : action explicite et ponctuelle (bouton Export), jamais
    // chargee automatiquement au demarrage de l'application -- voir
    // CORRECTIFS_PERFORMANCE_1M.md. Peut prendre quelques secondes sur un tres
    // gros historique, ce qui est attendu pour un export complet.
    const data = await apiGet("/mouvements/export");
    const headers = [translateString("Date / Heure"),translateString("Type"),translateString("Produit"),translateString("Quantité"),translateString("Coût total"),translateString("Motif"),translateString("Fournisseur / Client")];
    const rows = data.items.map(m=>[m.dateHeure, translateString(m.type==="ENTREE"?"Entrée":"Sortie"), m.produitNom, m.quantite, m.coutTotal, m.motif||"", m.fournisseur||""]);
    const sousTitre = LANG==="en" ? `${genLabel} ${nowStr()}  •  ${rows.length} movement(s)` : `${genLabel} ${nowStr()}  •  ${rows.length} mouvement(s)`;
    const ws = buildExcelSheet(LANG==="en" ? "Stock movements — NyvoraStock" : "Mouvements de stock — NyvoraStock", sousTitre, headers, rows, {moneyCols:[4]});
    await downloadExcel(`NyvoraStock_mouvements_${stamp}.xlsx`, [{name:translateString("Mouvements"), ws}]);
  } else if(kind==="clients"){
    const headers = [translateString("Nom"),translateString("Type"),translateString("Total dû"),translateString("Total payé"),translateString("Statut")];
    const rows = state.clients.map(c=>{
      const t=(c.produits||[]).reduce((s,p)=>s+p.montant,0);
      const py=(c.produits||[]).reduce((s,p)=>s+p.montantPaye,0);
      return [c.nom, c.type, t, py, translateString(t-py<=0? "Soldé":"Reste à payer")];
    });
    const sousTitre = LANG==="en" ? `${genLabel} ${nowStr()}  •  ${rows.length} client(s)` : `${genLabel} ${nowStr()}  •  ${rows.length} client(s)`;
    const ws = buildExcelSheet(`${translateString("Clients")} — NyvoraStock`, sousTitre, headers, rows, {moneyCols:[2,3]});
    await downloadExcel(`NyvoraStock_clients_${stamp}.xlsx`, [{name:translateString("Clients"), ws}]);
  }
}
async function doExport(kind){
  let rows=[], headers=[];
  if(kind==="produits"){ headers=["ID",translateString("Nom"),translateString("Catégorie"),translateString("Quantité"),translateString("Prix achat"),translateString("Prix vente"),translateString("Seuil min"),translateString("Stock max"),translateString("Fournisseur")]; rows=state.produits.map(p=>[p.id,p.nom,p.categorie,p.quantite,p.prixAchat,p.prixVente,p.quantiteMin,p.quantiteMax,p.fournisseur]); }
  else if(kind==="fournisseurs"){ headers=["ID",translateString("Nom"),translateString("Téléphone"),translateString("Email"),translateString("Ville")]; rows=state.fournisseurs.map(f=>[f.id,f.nom,f.telephone,f.email,f.ville]); }
  else if(kind==="mouvements"){
    // Export complet : action explicite et ponctuelle, voir doExportExcel ci-dessus.
    const data = await apiGet("/mouvements/export");
    headers=["ID",translateString("Date / Heure"),translateString("Type"),translateString("Produit"),translateString("Quantité"),translateString("Coût total"),translateString("Motif"),translateString("Fournisseur / Client")];
    rows=data.items.map(m=>[m.id,m.dateHeure,translateString(m.type==="ENTREE"?"Entrée":"Sortie"),m.produitNom,m.quantite,m.coutTotal,m.motif,m.fournisseur]);
  }
  else if(kind==="clients"){ headers=["ID",translateString("Nom"),translateString("Type"),translateString("Total dû"),translateString("Total payé")]; rows=state.clients.map(c=>{const t=(c.produits||[]).reduce((s,p)=>s+p.montant,0); const py=(c.produits||[]).reduce((s,p)=>s+p.montantPaye,0); return [c.id,c.nom,c.type,t,py];}); }
  const csv = [headers.join(","), ...rows.map(r=>r.map(v=>`"${(v??"").toString().replace(/"/g,'""')}"`).join(","))].join("\r\n");
  const blob = new Blob(["\uFEFF"+csv], {type:"text/csv;charset=utf-8;"});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href=url; a.download=`${kind}.csv`; document.body.appendChild(a); a.click(); a.remove();
  URL.revokeObjectURL(url);
  toast(LANG==="en" ? `${kind}.csv downloaded.` : `${kind}.csv téléchargé.`);
}
