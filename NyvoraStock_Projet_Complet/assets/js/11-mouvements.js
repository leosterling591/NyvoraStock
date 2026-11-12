/* NyvoraStock — mouvements
   Entrees/sorties de stock et leur historique.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

/* ---------------------------------------------------------
   HISTORIQUE ILLIMITE DES ENTREES / SORTIES
   Liste virtualisee : seules les lignes visibles sont dans le DOM, et les pages de
   MVH_PAGE mouvements sont chargees a la demande pendant le defilement. Toutes les
   pages sont figees sur la meme "ancre" (dernier mouvement au premier chargement) :
   la liste ne se decale pas pendant que d'autres postes enregistrent des mouvements.
--------------------------------------------------------- */
const MVH_PAGE = 100;
const MVH_LIGNE = 44;          // hauteur d'une ligne (px), imposee par .mvh-table (nyvorastock.css)
const MVH_ENTETE = 38;         // hauteur de l'en-tete du tableau (px)
const MVH_HAUTEUR_MAX = 616;
const MVH_HAUTEUR_MIN = 230;
const MVH_MARGE = 10;          // lignes rendues hors de la zone visible, de chaque cote
const MVH_PAGES_GARDEES = 40;  // au-dela, les pages les plus eloignees sont oubliees
const MVH_HAUTEUR_PHYSIQUE_MAX = 12000000; // limite de hauteur d'un element : au-dela, defilement proportionnel
const MVH_LIGNE_ATTENTE = `<tr class="mvh-attente" aria-hidden="true">${[70, 64, 40, 66, 60]
  .map(l=>`<td><span class="mvh-squelette" style="width:${l}%"></span></td>`).join("")}</tr>`;

function _signatureFiltreMouvement(type, mf){
  return JSON.stringify([type, mf.catHist, mf.histDate, mf.hist]);
}

function mvhNouvelEtat(sig){
  return {sig, donnees: __loadAllSeqApplique, chargement: true, erreur: null, ancre: null, total: 0,
    pages: new Map(), enCours: new Set(), echecs: new Map(), gen: 0, versionPages: 0,
    scrollTop: 0, nouveaux: 0, cleRendu: null, minuteur: null, dernierPlan: 0};
}

// Etat de l'historique d'un type : recree quand les filtres changent, verifie quand les donnees changent.
function mvhEtat(type, mf){
  const sig = _signatureFiltreMouvement(type, mf);
  let etat = window.__mvCache[type];
  if(!etat || etat.sig !== sig){
    etat = mvhNouvelEtat(sig);
    window.__mvCache[type] = etat;
    mvhChargerDebut(type, false);
  } else if(etat.donnees !== __loadAllSeqApplique){
    etat.donnees = __loadAllSeqApplique;
    if(!etat.chargement) mvhChargerDebut(type, !etat.erreur);
  }
  return etat;
}

function mvhParams(type){
  const mf = window.__mvFilter[type];
  const params = new URLSearchParams({type, limit: String(MVH_PAGE)});
  if(mf.catHist) params.set("categorie", mf.catHist);
  if(mf.histDate) params.set("date", mf.histDate);
  if(mf.hist) params.set("q", mf.hist);
  return params;
}

// Premiere page + total. En verification (donnees modifiees ailleurs), si l'utilisateur consulte
// des lignes plus anciennes, les nouveaux mouvements sont signales au lieu de deplacer sa lecture.
async function mvhChargerDebut(type, verification){
  const etat = window.__mvCache[type];
  const gen = etat.gen;
  const params = mvhParams(type);
  params.set("offset", "0");
  let res;
  try{
    res = await apiGet(`/mouvements?${params.toString()}`);
  }catch(e){
    if(window.__mvCache[type] !== etat || etat.gen !== gen || verification) return;
    Object.assign(etat, {chargement: false, erreur: e.message});
    mvhApresChargement(type, true);
    return;
  }
  if(window.__mvCache[type] !== etat || etat.gen !== gen) return;
  if(verification){
    const page0 = etat.pages.get(0) || [];
    if(res.total === etat.total && res.items.length === page0.length && res.items.every((m, i)=>m.id === page0[i].id)){
      etat.ancre = res.ancre;
      return;
    }
    if(res.total > etat.total && etat.scrollTop >= MVH_LIGNE){
      etat.nouveaux = res.total - etat.total;
      mvhMajNouveaux(type);
      return;
    }
  }
  const structureChange = etat.chargement || !!etat.erreur || !etat.total !== !res.total;
  Object.assign(etat, {chargement: false, erreur: null, ancre: res.ancre, total: res.total,
    pages: new Map([[0, res.items]]), enCours: new Set(), echecs: new Map(), nouveaux: 0, cleRendu: null});
  etat.gen++;
  etat.versionPages++;
  mvhApresChargement(type, structureChange);
}

function mvhApresChargement(type, structureChange){
  if(route !== (type === "ENTREE" ? "entree" : "sortie")) return;
  if(structureChange || !document.getElementById(`mvh-defil-${type}`)){ render(); return; }
  const etat = window.__mvCache[type];
  document.getElementById(`mvh-defil-${type}`).style.height = mvhHauteurBoite(etat.total) + "px";
  const compte = document.getElementById(`mvh-compte-${type}`);
  if(compte) compte.textContent = mvhNombre(etat.total);
  mvhMajNouveaux(type);
  mvhDessiner(type);
}

async function mvhChargerPage(type, p){
  const etat = window.__mvCache[type];
  if(!etat || etat.pages.has(p) || etat.enCours.has(p) || p * MVH_PAGE >= etat.total) return;
  if(Date.now() - (etat.echecs.get(p) || 0) < 3000) return;
  // Page precedente en cours : on attendra sa fin pour lire celle-ci a sa suite (via `avant`).
  if(etat.enCours.has(p - 1)) return;
  const gen = etat.gen;
  const params = mvhParams(type);
  params.set("compter", "0");
  if(etat.ancre !== null && etat.ancre !== undefined) params.set("ancre", String(etat.ancre));
  const precedente = etat.pages.get(p - 1);
  if(precedente && precedente.length === MVH_PAGE){
    params.set("avant", String(precedente[MVH_PAGE - 1].ordre));
    params.set("offset", "0");
  } else {
    params.set("offset", String(p * MVH_PAGE));
  }
  etat.enCours.add(p);
  try{
    const res = await apiGet(`/mouvements?${params.toString()}`);
    if(window.__mvCache[type] !== etat || etat.gen !== gen) return;
    etat.pages.set(p, res.items);
    etat.echecs.delete(p);
    mvhOublierPagesLointaines(etat, p);
    etat.versionPages++;
  }catch(e){
    if(window.__mvCache[type] !== etat || etat.gen !== gen) return;
    etat.echecs.set(p, Date.now());
    setTimeout(()=>mvhDessiner(type), 3100);
  }finally{
    if(etat.gen === gen) etat.enCours.delete(p);
  }
  mvhDessiner(type);
}

function mvhOublierPagesLointaines(etat, centre){
  if(etat.pages.size <= MVH_PAGES_GARDEES) return;
  const lointaines = [...etat.pages.keys()].filter(k=>k !== 0).sort((a, b)=>Math.abs(b - centre) - Math.abs(a - centre));
  while(etat.pages.size > MVH_PAGES_GARDEES && lointaines.length) etat.pages.delete(lointaines.shift());
}

// Au plus un lot de requetes toutes les 120 ms pendant un defilement rapide (le dernier est toujours envoye).
function mvhPlanifierPages(type){
  const etat = window.__mvCache[type];
  if(!etat || !etat.total) return;
  clearTimeout(etat.minuteur);
  etat.minuteur = setTimeout(()=>{
    etat.dernierPlan = performance.now();
    mvhChargerPagesVisibles(type);
  }, Math.max(0, 120 - (performance.now() - etat.dernierPlan)));
}

function mvhChargerPagesVisibles(type){
  const etat = window.__mvCache[type];
  const box = document.getElementById(`mvh-defil-${type}`);
  if(!etat || !box) return;
  const g = mvhGeometrie(etat.total, box.scrollTop, box.clientHeight, mvhHauteurEntete(box));
  const premiere = Math.floor(g.debut / MVH_PAGE);
  const derniere = Math.floor(Math.min(g.fin + MVH_PAGE / 2, etat.total - 1) / MVH_PAGE); // + page suivante, prechargee
  for(let p = premiere; p <= derniere; p++) mvhChargerPage(type, p);
}

// Lignes a rendre pour une position de defilement. Au-dela de MVH_HAUTEUR_PHYSIQUE_MAX, la hauteur
// est compressee et la position lue proportionnellement (le haut et le bas restent exacts).
function mvhGeometrie(total, scrollTop, hauteurBoite, entete){
  const vue = Math.max(hauteurBoite - entete, MVH_LIGNE);
  const hauteurVirtuelle = total * MVH_LIGNE;
  const hauteurPhysique = Math.min(hauteurVirtuelle, MVH_HAUTEUR_PHYSIQUE_MAX);
  const maxPhysique = Math.max(hauteurPhysique - vue, 0);
  const s = Math.min(Math.max(scrollTop, 0), maxPhysique);
  const v = maxPhysique > 0 ? s * (Math.max(hauteurVirtuelle - vue, 0) / maxPhysique) : 0;
  const premier = Math.min(Math.floor(v / MVH_LIGNE), Math.max(total - 1, 0));
  const debut = Math.max(premier - MVH_MARGE, 0);
  const fin = Math.min(total, premier + Math.ceil(vue / MVH_LIGNE) + 1 + MVH_MARGE);
  const hautEspace = Math.max(Math.round(s - (v - premier * MVH_LIGNE) - (premier - debut) * MVH_LIGNE), 0);
  const basEspace = Math.max(hauteurPhysique - hautEspace - (fin - debut) * MVH_LIGNE, 0);
  return {debut, fin, hautEspace, basEspace, premier, dernier: Math.min(total, premier + Math.ceil(vue / MVH_LIGNE))};
}

function mvhHauteurBoite(total){
  return Math.min(MVH_HAUTEUR_MAX, MVH_ENTETE + Math.max(total, 1) * MVH_LIGNE + 2);
}

function mvhHauteurEntete(box){
  return box.querySelector("thead")?.offsetHeight || MVH_ENTETE;
}

function mvhNombre(n){
  return Number(n || 0).toLocaleString(localeCode());
}

function mvhTextePlage(g, total){
  const de = Math.min(g.premier + 1, total);
  const a = Math.max(g.dernier, de);
  return LANG === "en" ? `Rows ${mvhNombre(de)}–${mvhNombre(a)} of ${mvhNombre(total)}`
                       : `Lignes ${mvhNombre(de)} à ${mvhNombre(a)} sur ${mvhNombre(total)}`;
}

function mvhTexteNouveaux(n){
  return LANG === "en" ? `${mvhNombre(n)} new movement${n > 1 ? "s" : ""}`
                       : `${mvhNombre(n)} nouveau${n > 1 ? "x" : ""} mouvement${n > 1 ? "s" : ""}`;
}

let __mvhProduitsSource = null;
let __mvhProduitsParId = new Map();
function mvhProduitsParId(){
  if(__mvhProduitsSource !== state.produits){
    __mvhProduitsSource = state.produits;
    __mvhProduitsParId = new Map(state.produits.map(p=>[p.id, p]));
  }
  return __mvhProduitsParId;
}

// Categorie : celle, actuelle, du produit (le mouvement ne la stocke pas) ; "—" si le produit a ete supprime.
function mvhLigneHTML(m, isEntree, produitsParId){
  const [jour, heure] = String(m.dateHeure || "").split(" ");
  const cat = produitsParId.get(m.produitId)?.categorie || "";
  const valeur = isEntree ? fmtFCFA(m.coutTotal) : (m.motif || "");
  const tiers = m.fournisseur || "";
  return `<tr>`
    + `<td class="mvh-date"><div>${esc(jour)}</div><div class="mvh-sous">${esc(heure || "")}</div></td>`
    + `<td><div class="mvh-nom" title="${esc(m.produitNom)}">${esc(m.produitNom)}</div><div class="mvh-sous" title="${esc(cat)}">${cat ? esc(cat) : "—"}</div></td>`
    + `<td class="mvh-qte ${isEntree ? "entree" : "sortie"}">${isEntree ? "+" : "-"}${m.quantite}</td>`
    + `<td><div title="${esc(valeur)}">${esc(valeur) || "—"}</div></td>`
    + `<td class="mvh-tiers"><div title="${esc(tiers)}">${tiers ? esc(tiers) : "—"}</div></td>`
    + `</tr>`;
}

function mvhCorpsHTML(type, etat, g){
  const isEntree = type === "ENTREE";
  const produitsParId = mvhProduitsParId();
  const espace = h=>`<tr class="mvh-espace" aria-hidden="true"><td colspan="5" style="height:${h}px"></td></tr>`;
  let html = g.hautEspace ? espace(g.hautEspace) : "";
  for(let i = g.debut; i < g.fin; i++){
    const m = etat.pages.get(Math.floor(i / MVH_PAGE))?.[i % MVH_PAGE];
    html += m ? mvhLigneHTML(m, isEntree, produitsParId) : MVH_LIGNE_ATTENTE;
  }
  return html + (g.basEspace ? espace(g.basEspace) : "");
}

function mvhDessiner(type){
  const etat = window.__mvCache[type];
  const box = document.getElementById(`mvh-defil-${type}`);
  const corps = document.getElementById(`mvh-corps-${type}`);
  if(!etat || !box || !corps) return;
  const g = mvhGeometrie(etat.total, box.scrollTop, box.clientHeight, mvhHauteurEntete(box));
  const cle = `${g.debut}|${g.fin}|${g.hautEspace}|${etat.versionPages}`;
  if(cle !== etat.cleRendu){
    etat.cleRendu = cle;
    corps.innerHTML = mvhCorpsHTML(type, etat, g);
  }
  const plage = document.getElementById(`mvh-plage-${type}`);
  if(plage) plage.textContent = mvhTextePlage(g, etat.total);
  const haut = document.getElementById(`mvh-haut-${type}`);
  if(haut) haut.hidden = box.scrollTop < MVH_LIGNE;
  mvhPlanifierPages(type);
}

function mvhMajNouveaux(type){
  const etat = window.__mvCache[type];
  const bouton = document.getElementById(`mvh-nouveaux-${type}`);
  if(!etat || !bouton) return;
  bouton.hidden = !etat.nouveaux;
  bouton.querySelector("span").textContent = mvhTexteNouveaux(etat.nouveaux);
}

function mvhRevenirEnHaut(type){
  const etat = window.__mvCache[type];
  const box = document.getElementById(`mvh-defil-${type}`);
  if(!etat || !box) return;
  box.scrollTop = 0;
  etat.scrollTop = 0;
  if(etat.nouveaux){
    etat.nouveaux = 0;
    mvhMajNouveaux(type);
    mvhChargerDebut(type, false);
  }
}

// Branche le defilement apres chaque render() : la position de lecture survit aux re-rendus.
function mvhMonter(type){
  const etat = window.__mvCache[type];
  const box = document.getElementById(`mvh-defil-${type}`);
  if(!etat || !box) return;
  mvhAjusterHauteur(type);
  box.scrollTop = etat.scrollTop;
  let prevu = false;
  box.addEventListener("scroll", ()=>{
    if(prevu) return;
    prevu = true;
    requestAnimationFrame(()=>{
      prevu = false;
      if(window.__mvCache[type] !== etat) return;
      etat.scrollTop = box.scrollTop;
      if(etat.nouveaux && box.scrollTop < MVH_LIGNE){ mvhRevenirEnHaut(type); return; }
      mvhDessiner(type);
    });
  }, {passive: true});
  document.getElementById(`mvh-haut-${type}`)?.addEventListener("click", ()=>mvhRevenirEnHaut(type));
  document.getElementById(`mvh-nouveaux-${type}`)?.addEventListener("click", ()=>mvhRevenirEnHaut(type));
  mvhDessiner(type);
}

// La liste tient dans la fenetre : le pied "Lignes x a y sur N" reste visible sans faire defiler la page.
function mvhAjusterHauteur(type){
  const box = document.getElementById(`mvh-defil-${type}`);
  if(!box) return;
  const pied = document.getElementById(`mvh-plage-${type}`)?.parentElement;
  const reserve = (pied ? pied.offsetHeight + 8 : 40) + 28;
  const haut = box.getBoundingClientRect().top + (document.scrollingElement?.scrollTop || 0);
  box.style.maxHeight = Math.max(MVH_HAUTEUR_MIN, Math.floor(window.innerHeight - haut - reserve)) + "px";
}

window.addEventListener("resize", ()=>{
  const type = route === "entree" ? "ENTREE" : (route === "sortie" ? "SORTIE" : null);
  if(!type) return;
  mvhAjusterHauteur(type);
  mvhDessiner(type);
});

function mvhZoneHTML(type, etat, filtresActifs){
  const isEntree = type === "ENTREE";
  if(etat.chargement) return loadingBlockHTML(LANG === "en" ? "Loading movements..." : "Chargement des mouvements...");
  if(etat.erreur){
    return `<div class="empty">${esc(etat.erreur)}<div style="margin-top:12px;"><button type="button" class="btn btn-outline" id="mvh-reessayer-${type}">${ic('refresh')}Réessayer</button></div></div>`;
  }
  if(!etat.total){
    return `<div class="empty">${filtresActifs ? "Aucun mouvement ne correspond à cette recherche."
      : (isEntree ? "Aucune entrée enregistrée pour le moment." : "Aucune sortie enregistrée pour le moment.")}</div>`;
  }
  const hauteur = mvhHauteurBoite(etat.total);
  const g = mvhGeometrie(etat.total, etat.scrollTop, hauteur - 2, MVH_ENTETE);
  etat.cleRendu = null;
  return `
    <div class="mvh-zone">
      <button type="button" class="mvh-nouveaux" id="mvh-nouveaux-${type}" ${etat.nouveaux ? "" : "hidden"}>${ic('chev')}<span>${mvhTexteNouveaux(etat.nouveaux)}</span></button>
      <div class="mvh-defilement" id="mvh-defil-${type}" tabindex="0" style="height:${hauteur}px;">
        <table class="mvh-table">
          <colgroup><col style="width:86px"><col><col style="width:52px"><col style="width:${isEntree ? 112 : 116}px"><col style="width:26%"></colgroup>
          <thead><tr><th>Date</th><th>Produit</th><th>Qté</th><th>${isEntree ? "Coût" : "Motif"}</th><th>${isEntree ? "Fournisseur" : "Client"}</th></tr></thead>
          <tbody id="mvh-corps-${type}">${mvhCorpsHTML(type, etat, g)}</tbody>
        </table>
      </div>
    </div>
    <div class="mvh-pied">
      <span id="mvh-plage-${type}">${mvhTextePlage(g, etat.total)}</span>
      <button type="button" class="mvh-haut" id="mvh-haut-${type}" ${etat.scrollTop >= MVH_LIGNE ? "" : "hidden"}>${ic('chev')}Plus récents</button>
    </div>`;
}

function mouvementView(type){
  const isEntree = type==="ENTREE";
  window.__mvFilter = window.__mvFilter || {ENTREE:{prod:"",catProd:"",hist:"",catHist:"",histDate:""}, SORTIE:{prod:"",catProd:"",hist:"",catHist:"",histDate:""}};
  const mf = window.__mvFilter[type];
  if(mf.catProd===undefined) mf.catProd = "";
  if(mf.catHist===undefined) mf.catHist = "";
  if(mf.histDate===undefined) mf.histDate = "";
  // Saisie en cours : chaque refresh re-rend le formulaire, elle doit y survivre (sinon le produit saute au premier de la liste)
  if(!mf.saisie) mf.saisie = {produitId:null, qte:"1", cout:"0", motifIndex:0, tiers:"", tiersEdite:false};
  const saisie = mf.saisie;
  if(saisie.produitId!==null && !state.produits.some(p=>p.id===saisie.produitId)) saisie.produitId = null;
  const motsMv = motsDeRecherche(mf.prod);
  const produitsFiltres = state.produits.filter(p=>{
    const okQ = !motsMv.length || correspondTousLesMots([p.nom, p.categorie, p.fournisseur], motsMv);
    const okCat = !mf.catProd || p.categorie===mf.catProd;
    return okQ && okCat;
  });
  const etatHist = mvhEtat(type, mf);
  const filtresHist = !!(mf.hist || mf.catHist || mf.histDate);
  const optionsCategories = (selection) => `<option value="">Toutes catégories</option>${state.categories.map(c=>`<option ${selection===c.nom?'selected':''}>${esc(c.nom)}</option>`).join("")}`;
  const produitInitial = produitsFiltres.find(p=>p.id===saisie.produitId) || produitsFiltres[0];
  const tiersAffiche = saisie.tiersEdite ? saisie.tiers : (isEntree ? (produitInitial?.fournisseur || "") : "");
  return `
  <div class="page-title">${isEntree? "Entrée de stock":"Sortie de stock"}</div>
  <div class="page-sub">${isEntree? "Enregistrez une réception de marchandise.":"Enregistrez une vente, perte ou consommation."}</div>
  <div class="grid2 mv-grille">
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Nouveau mouvement</div>
      <div class="form-grid">
        <div class="field"><label>Rechercher un produit</label>${searchBox("mv-search","Filtrer la liste des produits...", mf.prod)}</div>
        <div class="field"><label>Catégorie</label>
          <select id="mv-cat">${optionsCategories(mf.catProd)}</select>
        </div>
        <div class="field full"><label>Produit</label>
          <select id="mv-prod">${produitsFiltres.length? produitsFiltres.map(p=>`<option value="${p.id}" ${p===produitInitial?'selected':''}>${esc(p.nom)} — stock: ${p.quantite}</option>`).join("") : `<option value="">Aucun produit ne correspond</option>`}</select>
        </div>
        <div class="field"><label>Quantité</label><input id="mv-qte" type="number" min="1" value="${esc(saisie.qte)}"></div>
        ${isEntree? `<div class="field"><label>Coût total (FCFA)</label><input id="mv-cout" type="number" min="0" value="${esc(saisie.cout)}"></div>`
                  : `<div class="field"><label>Motif</label><select id="mv-motif">
                      ${["Vente","Perte","Casse","Consommation interne","Expiration"].map((m,i)=>`<option ${i===saisie.motifIndex?'selected':''}>${m}</option>`).join("")}
                     </select></div>`}
        <div class="field full">
          <label>${isEntree? "Fournisseur (entreprise ou personne)" : "Client / destinataire (entreprise ou personne)"}</label>
          <input id="mv-tiers" type="text" placeholder="Nom de l'entreprise ou de la personne" value="${esc(tiersAffiche)}" ${saisie.tiersEdite?'data-user-edited="1"':''}>
        </div>
        ${isEntree? `<div class="field full" id="mv-capacite" style="font-size:12.5px;"></div>` : ``}
      </div>
      <div class="form-actions" style="justify-content:flex-start;margin-top:20px;">
        <button class="btn ${isEntree?'btn-green':'btn-red'}" id="mv-submit">${ic(isEntree?'plus':'minus')}Enregistrer ${isEntree?"l'entrée":"la sortie"}</button>
      </div>
    </div>
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>${isEntree? "Historique des entrées" : "Historique des sorties"}${etatHist.chargement || etatHist.erreur ? "" : `<span class="mvh-compte" id="mvh-compte-${type}" title="Nombre de mouvements">${mvhNombre(etatHist.total)}</span>`}</div>
      <div class="toolbar" style="margin-bottom:12px;flex-wrap:wrap;">
        ${searchBox("mv-hist-q","Nom, produit, catégorie, client/fournisseur...", mf.hist)}
        <select id="mv-hist-cat">${optionsCategories(mf.catHist)}</select>
        <input type="date" id="mv-hist-date" value="${esc(mf.histDate)}" title="Filtrer par date" style="max-width:160px;">
        ${filtresHist? `<button type="button" class="btn btn-outline" id="mv-hist-reset" style="padding:8px 12px;">${ic('close')}Réinitialiser</button>` : ``}
      </div>
      ${mvhZoneHTML(type, etatHist, filtresHist)}
    </div>
  </div>`;
}

function updateCapaciteEntree(){
  const box = document.getElementById("mv-capacite");
  if(!box) return; // vue Sortie de stock : rien a afficher
  const prodId = parseInt(document.getElementById("mv-prod")?.value);
  const qte = parseInt(document.getElementById("mv-qte")?.value)||0;
  const p = state.produits.find(x=>x.id===prodId);
  if(!p){ box.innerHTML=""; return; }
  const future = p.quantite + qte;
  const marge = Math.max(p.quantiteMax - p.quantite, 0);
  if(p.quantiteMax && future > p.quantiteMax){
    box.innerHTML = `<span style="color:var(--red-600);">${LANG==="en"
      ? `⚠ Current stock ${p.quantite}/${p.quantiteMax}. This stock-in would bring the stock to ${future}, above the maximum. Remaining margin: ${marge} unit(s).`
      : `⚠ Stock actuel ${p.quantite}/${p.quantiteMax}. Cette entrée porterait le stock à ${future}, au-dessus du maximum. Marge restante : ${marge} unité(s).`}</span>`;
  } else if(p.quantiteMax) {
    box.innerHTML = `<span style="color:var(--muted);">${LANG==="en"
      ? `Current stock ${p.quantite}/${p.quantiteMax} — after this stock-in: ${future}/${p.quantiteMax}.`
      : `Stock actuel ${p.quantite}/${p.quantiteMax} — après cette entrée : ${future}/${p.quantiteMax}.`}</span>`;
  } else {
    box.innerHTML = "";
  }
}

// Pre-remplit le champ "Fournisseur" (vue Entree uniquement) avec le
// fournisseur habituel du produit selectionne, sans jamais ecraser une
// saisie que l'utilisateur aurait deja tapee a la main (dataset.userEdited).
function updateTiersFournisseur(){
  const input = document.getElementById("mv-tiers");
  if(!input || input.dataset.userEdited==="1") return;
  const prodId = parseInt(document.getElementById("mv-prod")?.value);
  const p = state.produits.find(x=>x.id===prodId);
  input.value = p?.fournisseur || "";
}

async function submitMouvement(type, forcer){
  const isEntree = type==="ENTREE";
  const prodId = parseInt(document.getElementById("mv-prod").value);
  const qte = parseInt(document.getElementById("mv-qte").value)||0;
  const p = state.produits.find(x=>x.id===prodId);
  if(!p || qte<=0){ toast("Quantité invalide.", true); return; }
  const tiers = document.getElementById("mv-tiers")?.value.trim() || "";
  const body = {
    type, produitId: prodId, quantite: qte,
    fournisseur: tiers,
    coutTotal: isEntree? (parseFloat(document.getElementById("mv-cout").value)||0) : 0,
    motif: isEntree? "" : document.getElementById("mv-motif").value,
    forcer: !!forcer,
  };
  try{
    await apiPost("/mouvements", body);
    Object.assign(window.__mvFilter[type].saisie, {produitId: prodId, qte:"1", cout:"0", tiers:"", tiersEdite:false});
    toast(`${isEntree?"Entrée":"Sortie"} enregistrée avec succès.`);
    // Invalide les caches de recherche serveur (voir _chargerHistoriqueMouvements /
    // _chargerRechercheMouvements) : sans ca, le nouveau mouvement n'apparaitrait
    // dans l'historique/la recherche que lors du prochain changement de filtre,
    // le cache etant indexe par signature de filtres (inchangee par cet ajout).
    window.__mvCache[type] = null;
    window.__rqMvCache = {sig:null, items:[], total:0, chargement:false};
    await refresh();
  }catch(e){
    if(isEntree && !forcer && /surstockage|maximum autorisé/i.test(e.message)){
      if(await customConfirm(e.message, {title:"Confirmer quand même cette entrée ?", tone:"warning", confirmLabel:"Confirmer"})){
        return submitMouvement(type, true);
      }
      return;
    }
    toast(e.message, true);
  }
}
