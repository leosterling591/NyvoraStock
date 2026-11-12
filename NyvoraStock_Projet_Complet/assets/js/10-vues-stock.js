/* NyvoraStock — vues-stock
   Tableau de bord, produits, categories, fournisseurs.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

/* ---------- Tableau de bord : repartition des produits par categorie ----------
   Camembert SVG + legende. Chaque categorie a sa propre couleur, stable d'un jour a
   l'autre : celle de la palette qui correspond a son id, sauf si elle est deja prise. */
const PALETTE_CATEGORIES = ["#F2C14E", "#8DB8E8", "#D9534F", "#4CAF50", "#9C27B0", "#B8962E",
                            "#1D5FA3", "#00A6A6", "#F57C00", "#E91E63", "#607D8B", "#8BC34A"];
const COULEURS_CATEGORIES_CLAIRES = new Set(["#F2C14E", "#8DB8E8", "#8BC34A", "#A0AEC0"]);
const COULEUR_SANS_CATEGORIE = "#A0AEC0";
const COULEUR_AUTRES_CATEGORIES = "#64748B";
const MAX_CATEGORIES_GRAPHE = 20;

function couleursCategories(nomsUtilises){
  const couleurs = new Map(), prises = new Set(), n = PALETTE_CATEGORIES.length;
  const attribuer = (nom, rang)=>{
    let couleur = PALETTE_CATEGORIES[((rang % n) + n) % n];
    if(prises.has(couleur)) couleur = PALETTE_CATEGORIES.find(c=>!prises.has(c)) || `hsl(${Math.round(prises.size * 137.508) % 360} 58% 46%)`;
    prises.add(couleur);
    couleurs.set(nom, couleur);
  };
  [...state.categories].sort((a,b)=>a.id-b.id).forEach(c=>attribuer(c.nom, c.id - 1));
  nomsUtilises.filter(nom=>!couleurs.has(nom)).sort().forEach(nom=>attribuer(nom, couleurs.size));
  return couleurs;
}

// Pourcentages entiers dont la somme fait toujours 100 (methode du plus fort reste).
function pourcentagesEntiers(valeurs){
  const total = valeurs.reduce((s,v)=>s+v, 0) || 1;
  const bruts = valeurs.map(v=>v*100/total);
  const entiers = bruts.map(Math.floor);
  let reste = 100 - entiers.reduce((s,v)=>s+v, 0);
  bruts.map((b,i)=>[b - entiers[i], i]).sort((a,b)=>b[0]-a[0]).forEach(([,i])=>{ if(reste > 0){ entiers[i]++; reste--; } });
  return entiers;
}

function avecPourcentages(parts){
  pourcentagesEntiers(parts.map(p=>p.nb)).forEach((pct, i)=>{ parts[i].pctTexte = pct === 0 ? "< 1 %" : `${pct} %`; });
  return parts;
}

// Toutes les categories ayant des produits, de la plus fournie a la moins fournie.
function donneesCategories(){
  const comptes = new Map();
  state.produits.forEach(p=>{ const nom = (p.categorie || "").trim(); comptes.set(nom, (comptes.get(nom) || 0) + 1); });
  const couleurs = couleursCategories([...comptes.keys()].filter(Boolean));
  const connues = new Set(state.categories.map(c=>c.nom));
  return [...comptes].map(([nom, nb])=>({
    nom, nb, libelle: nom || (LANG === "en" ? "Uncategorized" : "Sans catégorie"),
    couleur: nom ? couleurs.get(nom) : COULEUR_SANS_CATEGORIE, cliquable: connues.has(nom),
  })).sort((a,b)=>b.nb - a.nb || a.libelle.localeCompare(b.libelle));
}

function texteNbProduits(nb){
  return LANG === "en" ? `${nb} product${nb > 1 ? "s" : ""}` : `${nb} produit${nb > 1 ? "s" : ""}`;
}

function repartitionCategoriesHTML(){
  const en = LANG === "en";
  const total = state.produits.length;
  const titre = `<div class="panel-title" style="margin:0;"><span class="dot"></span>Répartition des produits par catégorie</div>`;
  if(!total){
    return `<div class="panel cat-repartition" style="margin-top:16px;"><div class="cat-entete">${titre}</div>
      <div class="empty">${ic('box')}<div>Aucun produit enregistré pour le moment.</div></div></div>`;
  }
  const toutes = donneesCategories();
  // Au-dela de 20 categories, les plus petites sont regroupees dans « Autres » (liste complete via le lien).
  const parts = toutes.slice(0, MAX_CATEGORIES_GRAPHE);
  const reste = toutes.slice(MAX_CATEGORIES_GRAPHE);
  if(reste.length){
    parts.push({nom:"", nb: reste.reduce((s,p)=>s + p.nb, 0), couleur: COULEUR_AUTRES_CATEGORIES, autres: true,
                libelle: en ? `Other (${reste.length} categor${reste.length > 1 ? "ies" : "y"})` : `Autres (${reste.length} catégorie${reste.length > 1 ? "s" : ""})`});
  }
  avecPourcentages(parts);

  const C = 120, R = 112, RL = R * 0.6;
  const point = (angle, r)=>[(C + r*Math.cos(angle)).toFixed(2), (C + r*Math.sin(angle)).toFixed(2)];
  let angle = -Math.PI / 2;
  const tranches = parts.map((p, i)=>{
    const ouverture = p.nb / total * 2 * Math.PI;
    const milieu = angle + ouverture / 2;
    const [x1, y1] = point(angle, R), [x2, y2] = point(angle + ouverture, R);
    angle += ouverture;
    const forme = parts.length === 1
      ? `<circle cx="${C}" cy="${C}" r="${R}" fill="${p.couleur}"/>`
      : `<path d="M${C} ${C}L${x1} ${y1}A${R} ${R} 0 ${ouverture > Math.PI ? 1 : 0} 1 ${x2} ${y2}Z" fill="${p.couleur}"/>`;
    const [lx, ly] = parts.length === 1 ? [C, C] : point(milieu, RL);
    // Etiquette dans la tranche seulement si elle y tient (sinon : legende).
    const corde = parts.length === 1 ? 2 * R : 2 * RL * Math.sin(Math.min(ouverture / 2, Math.PI / 2));
    const placeX = Math.max(corde, Math.abs(Math.cos(milieu)) * R * 0.7) * 0.9;
    const placeY = Math.max(corde, Math.abs(Math.sin(milieu)) * R * 0.7);
    const maxCaracteres = Math.floor(placeX / 6.4);
    const couleurTexte = COULEURS_CATEGORIES_CLAIRES.has(p.couleur) ? "#1E293B" : "#FFFFFF";
    const etiquette = p.nb / total < 0.08 ? ""
      : p.libelle.length <= maxCaracteres && placeY >= 28
        ? `<text x="${lx}" y="${ly}" fill="${couleurTexte}"><tspan x="${lx}" dy="-.25em" class="cat-etiq-nom">${esc(p.libelle)}</tspan><tspan x="${lx}" dy="1.3em" class="cat-etiq-pct">${p.pctTexte}</tspan></text>`
        : `<text x="${lx}" y="${ly}" dy=".35em" fill="${couleurTexte}" class="cat-etiq-pct">${p.pctTexte}</text>`;
    const infobulle = en ? `${p.libelle}: ${p.nb} product${p.nb > 1 ? "s" : ""} (${p.pctTexte})` : `${p.libelle} : ${p.nb} produit${p.nb > 1 ? "s" : ""} (${p.pctTexte})`;
    return `<g class="cat-part${p.cliquable || p.autres ? " cliquable" : ""}" data-cat-i="${i}" style="--dx:${(Math.cos(milieu)*7).toFixed(2)}px;--dy:${(Math.sin(milieu)*7).toFixed(2)}px;--i:${i};"><title>${esc(infobulle)}</title>${forme}${etiquette}</g>`;
  }).join("");

  const legende = parts.map((p, i)=>{
    const attributs = p.autres ? `data-cat-autres="1" title="Voir toutes les catégories"`
      : p.cliquable ? `data-cat-nom="${esc(p.nom)}" title="Voir les produits de cette catégorie"` : "";
    const balise = p.cliquable || p.autres ? "button" : "div";
    return `<${balise} ${balise === "button" ? 'type="button"' : ""} class="cat-legende-item${p.autres ? " cat-autres" : ""}" data-cat-i="${i}" ${attributs}>
      <span class="cat-pastille" style="background:${p.couleur};"></span>
      <span class="cat-nom" title="${esc(p.libelle)}">${esc(p.libelle)}</span>
      <span class="cat-nb">${texteNbProduits(p.nb)}</span>
      <span class="cat-pct">${p.pctTexte}</span>
    </${balise}>`;
  }).join("");
  const nbCat = toutes.length;
  const resume = en ? `${nbCat} categor${nbCat > 1 ? "ies" : "y"} · ${total} product${total > 1 ? "s" : ""}`
                    : `${nbCat} catégorie${nbCat > 1 ? "s" : ""} · ${total} produit${total > 1 ? "s" : ""}`;
  const lienTout = reste.length
    ? `<button type="button" class="cat-voir-tout" data-cat-tout="1">${ic('grid')}${en ? `View all categories (${nbCat})` : `Voir toutes les catégories (${nbCat})`}</button>` : "";
  const anime = typeof __routeAffichee === "undefined" || __routeAffichee !== "dashboard";
  return `<div class="panel cat-repartition${anime ? " anime" : ""}" style="margin-top:16px;">
    <div class="cat-entete">${titre}<div class="cat-entete-droite">${lienTout}<span class="cat-resume">${resume}</span></div></div>
    <div class="cat-corps">
      <div class="cat-graphe"><svg class="cat-camembert" viewBox="0 0 240 240" role="img" aria-label="${esc(resume)}">${tranches}</svg></div>
      <div class="cat-legende">${legende}</div>
    </div>
  </div>`;
}

// Survol (tranche ou legende) : la categorie ressort, les autres s'estompent.
function surbrillanceCategorie(e){
  const bloc = e.target.closest && e.target.closest(".cat-repartition");
  document.querySelectorAll(".cat-repartition.focus").forEach(b=>{ if(b !== bloc){ b.classList.remove("focus"); b.querySelectorAll(".actif").forEach(el=>el.classList.remove("actif")); } });
  if(!bloc) return;
  const i = e.target.closest("[data-cat-i]")?.dataset.catI ?? null;
  bloc.classList.toggle("focus", i !== null);
  bloc.querySelectorAll("[data-cat-i]").forEach(el=>el.classList.toggle("actif", el.dataset.catI === i));
}
["mouseover", "focusin"].forEach(type=>document.getElementById("content").addEventListener(type, surbrillanceCategorie));
document.getElementById("content").addEventListener("mouseleave", surbrillanceCategorie);
document.getElementById("content").addEventListener("click", e=>{
  if(e.target.closest("[data-cat-tout]")){ ouvrirToutesCategories(); return; }
  const cible = e.target.closest(".cat-repartition [data-cat-i]");
  if(!cible) return;
  const legende = cible.closest(".cat-repartition").querySelector(`.cat-legende-item[data-cat-i="${cible.dataset.catI}"]`);
  if(legende?.dataset.catAutres){ ouvrirToutesCategories(); return; }
  const nom = legende?.dataset.catNom;
  if(!nom) return;
  window.__prodFilter = {q:"", cat:nom};
  route = "produits";
  render();
});

// Liste complete des categories (lien « Voir toutes les catégories » / tranche « Autres »).
function ouvrirToutesCategories(){
  const toutes = avecPourcentages(donneesCategories());
  const max = Math.max(1, ...toutes.map(p=>p.nb));
  const total = state.produits.length;
  const lignes = toutes.map((p, i)=>{
    const balise = p.cliquable ? "button" : "div";
    return `<${balise} ${p.cliquable ? `type="button" data-cat-modal="${esc(p.nom)}" title="Voir les produits de cette catégorie"` : ""} class="cat-modal-ligne" data-recherche="${esc(p.libelle)}">
      <span class="cat-modal-rang">${i + 1}</span>
      <span class="cat-pastille" style="background:${p.couleur};"></span>
      <span class="cat-modal-nom" title="${esc(p.libelle)}">${esc(p.libelle)}</span>
      <span class="cat-modal-barre"><i style="width:${(p.nb / max * 100).toFixed(1)}%;background:${p.couleur};"></i></span>
      <span class="cat-nb">${texteNbProduits(p.nb)}</span>
      <span class="cat-pct">${p.pctTexte}</span>
    </${balise}>`;
  }).join("");
  openModal(`<h3>Toutes les catégories</h3>
    <p class="modal-sub">${LANG === "en" ? `${toutes.length} categories · ${total} products, from the largest to the smallest.` : `${toutes.length} catégories · ${total} produits, de la plus fournie à la moins fournie.`}</p>
    <label class="cat-modal-recherche">${ic('search')}<input id="cat-modal-q" type="text" placeholder="Rechercher une catégorie..." autocomplete="off"></label>
    <div class="cat-modal-liste" id="cat-modal-liste">${lignes}</div>
    <div class="cat-modal-vide hidden" id="cat-modal-vide">Aucune catégorie ne correspond à la recherche.</div>
    <div class="form-actions"><button class="btn btn-outline" id="modal-cancel">Fermer</button></div>`);
  document.getElementById("modal-cancel").onclick = closeModal;
  const liste = document.getElementById("cat-modal-liste");
  document.getElementById("cat-modal-q").addEventListener("input", e=>{
    const mots = motsDeRecherche(e.target.value);
    let visibles = 0;
    liste.querySelectorAll(".cat-modal-ligne").forEach(ligne=>{
      const ok = !mots.length || correspondTousLesMots([ligne.dataset.recherche], mots);
      ligne.classList.toggle("hidden", !ok);
      visibles += ok;
    });
    document.getElementById("cat-modal-vide").classList.toggle("hidden", visibles > 0);
  });
  liste.addEventListener("click", e=>{
    const ligne = e.target.closest("[data-cat-modal]");
    if(!ligne) return;
    closeModal();
    window.__prodFilter = {q:"", cat:ligne.dataset.catModal};
    route = "produits";
    render();
  });
  setTimeout(()=>document.getElementById("cat-modal-q")?.focus(), 60);
}

function view_dashboard(){
  const totalProduits = state.produits.length;
  const valeurStock = state.produits.reduce((s,p)=>s+p.prixAchat*p.quantite,0);
  const valeurVente = state.produits.reduce((s,p)=>s+p.prixVente*p.quantite,0);
  const alertesActives = state.alertes.filter(a=>a.statut==="ACTIVE");
  const faibles = state.produits.filter(p=>niveauProduit(p).niveau!=="NORMAL" && niveauProduit(p).niveau!=="SURSTOCKAGE")
                    .sort((a,b)=>a.quantite-b.quantite).slice(0,5);
  const previsions = state.produits.filter(p=>p.quantite<p.quantiteMax && (p.quantite<=p.quantiteMin))
                    .map(p=>({...p, reco: p.quantiteMax - p.quantite})).slice(0,5);
  // Calcules cote serveur en SQL (voir db.obtenir_stats_dashboard) : a 1 million de
  // mouvements, parcourir state.mouvements en JS n'est plus une option (voir
  // CORRECTIFS_PERFORMANCE_1M.md).
  const ventesJour = state.dashboardStats.valeurVentesTotal;
  const nbMouvements = state.dashboardStats.totalMouvements;

  return `
  <div class="page-title">Bienvenue dans votre espace de gestion !</div>
  <div class="page-sub">${esc(state.config.nomMagasin)} · ${esc(state.config.ville)} · ${nowStr()}</div>

  <div class="kpi-grid">
    <div class="kpi k1"><div class="ico">${ic('box')}</div><div class="lbl">Produits en stock</div><div class="val">${totalProduits}</div></div>
    <div class="kpi k2"><div class="ico">${ic('truck')}</div><div class="lbl">Fournisseurs</div><div class="val">${state.fournisseurs.length}</div></div>
    <div class="kpi k3"><div class="ico">${ic('trend')}</div><div class="lbl">Valeur du stock</div><div class="val">${fmtFCFA(valeurStock)}</div></div>
    <div class="kpi k4"><div class="lbl">Clients enregistrés</div><div class="val">${state.clients.length}</div></div>
  </div>

  <div class="grid2">
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Aujourd'hui</div>
      <div class="kv-row"><span>Ventes potentielles (sorties)</span><span class="v">${fmtFCFA(ventesJour)}</span></div>
      <div class="kv-row"><span>Mouvements enregistrés</span><span class="v">${nbMouvements}</span></div>
      <div class="kv-row"><span>Alertes actives</span><span class="v" style="color:${alertesActives.length?'var(--red-600)':'inherit'}">${alertesActives.length}</span></div>
    </div>
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Valorisation du stock</div>
      <div class="kv-row"><span>Valeur au prix d'achat</span><span class="v">${fmtFCFA(valeurStock)}</span></div>
      <div class="kv-row"><span>Valeur au prix de vente</span><span class="v">${fmtFCFA(valeurVente)}</span></div>
      <div class="kv-row"><span>Bénéfice potentiel</span><span class="v" style="color:var(--green-600)">${fmtFCFA(valeurVente-valeurStock)}</span></div>
    </div>
  </div>

  ${repartitionCategoriesHTML()}

  <div class="grid2" style="margin-top:16px;">
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Alerte stock</div>
      ${faibles.length? `<table><thead><tr><th>#</th><th>Produit</th><th>Quantité</th><th>Statut</th></tr></thead><tbody>
        ${faibles.map((p,i)=>{const n=niveauProduit(p);return `<tr><td>${i+1}</td><td>${esc(p.nom)}</td><td class="num">${p.quantite}</td><td><span class="pill ${n.classe}">${NIVEAU_LABEL[n.niveau]}</span></td></tr>`}).join("")}
      </tbody></table>` : `<div class="empty">Aucune alerte de stock pour le moment.</div>`}
    </div>
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Prévisions de réapprovisionnement</div>
      ${previsions.length? `<table><thead><tr><th>#</th><th>Produit</th><th>À commander</th></tr></thead><tbody>
        ${previsions.map((p,i)=>`<tr><td>${i+1}</td><td>${esc(p.nom)}</td><td style="color:var(--green-600);font-weight:700;">+${p.reco}</td></tr>`).join("")}
      </tbody></table>` : `<div class="empty">Aucun réapprovisionnement à prévoir.</div>`}
    </div>
  </div>`;
}

function view_produits(){
  window.__prodFilter = window.__prodFilter || {q:"", cat:""};
  const f = window.__prodFilter;
  const motsProd = motsDeRecherche(f.q);
  let list = state.produits.filter(p=>{
    const okQ = !motsProd.length || correspondTousLesMots([p.nom, p.categorie, p.fournisseur], motsProd);
    const okC = !f.cat || p.categorie===f.cat;
    return okQ && okC;
  });
  // Compteur de résultats : reflète le filtre texte + catégorie actif (exigence #7)
  const filtreActif = !!(f.q || f.cat);
  const compteurTxt = LANG==="en"
    ? (filtreActif ? `${list.length} product(s) found out of ${state.produits.length} listed` : `${state.produits.length} product(s) listed`)
    : (filtreActif ? `${list.length} produit(s) trouvé(s) sur ${state.produits.length} référencé(s)` : `${state.produits.length} produit(s) référencé(s)`);
  return `
  <div class="page-title">Gestion des produits</div>
  <div class="page-sub">${compteurTxt}</div>
  ${bulkBar("produits","produit(s)")}
  <div class="toolbar">
    ${searchBox("pf-q","Rechercher un produit...", f.q)}
    <select id="pf-cat">
      <option value="">Toutes catégories</option>
      ${state.categories.map(c=>`<option ${f.cat===c.nom?'selected':''}>${esc(c.nom)}</option>`).join("")}
    </select>
    <div class="spacer"></div>
    <button class="btn btn-primary" id="btn-new-produit">${ic('plus')}Nouveau produit</button>
  </div>
  <div class="panel" style="padding:0;overflow:hidden;">
    <table>
      <thead><tr><th style="width:30px;"><input type="checkbox" id="pf-select-all" ${list.length && list.every(p=>selection.produits.has(p.id))?'checked':''}></th><th>ID</th><th>Nom</th><th>Catégorie</th><th>Stock</th><th>Prix achat</th><th>Prix vente</th><th>Valeur stock</th><th>Statut</th><th></th></tr></thead>
      <tbody>
      ${list.length? list.map(p=>{
        const n = niveauProduit(p);
        const pct = Math.min(100, Math.round((p.quantite/(p.quantiteMax||1))*100));
        return `<tr>
          <td><input type="checkbox" class="row-check" data-sel-entity="produits" data-sel-id="${p.id}" ${selection.produits.has(p.id)?'checked':''}></td>
          <td style="color:var(--muted)">#${p.id}</td>
          <td><div style="font-weight:600;">${esc(p.nom)}</div><div style="font-size:11.5px;color:var(--muted)">${esc(p.fournisseur)}</div></td>
          <td><span class="pill gris">${esc(p.categorie)}</span></td>
          <td style="min-width:130px;">
            <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted);margin-bottom:4px;"><span>${p.quantite}</span><span>min ${p.quantiteMin}</span></div>
            <div class="gauge"><i style="width:${pct}%;background:${n.classe==='rouge'?'var(--red-600)':n.classe==='ambre'?'var(--amber-600)':n.classe==='bleu'?'var(--blue-500)':'var(--green-500)'}"></i></div>
          </td>
          <td>${fmtFCFA(p.prixAchat)}</td>
          <td>${fmtFCFA(p.prixVente)}</td>
          <td>${fmtFCFA(p.prixAchat*p.quantite)}</td>
          <td><span class="pill ${n.classe}">${NIVEAU_LABEL[n.niveau]}</span></td>
          <td style="white-space:nowrap;">
            <button class="icon-action" data-edit="${p.id}">${ic('edit')}</button>
            <button class="icon-action" data-del="${p.id}">${ic('trash')}</button>
          </td>
        </tr>`;
      }).join("") : `<tr><td colspan="10"><div class="empty">${ic('search')}<div>Aucun produit ne correspond à la recherche.</div></div></td></tr>`}
      </tbody>
    </table>
  </div>`;
}

function produitForm(p){
  const cats = state.categories.map(c=>`<option ${p&&p.categorie===c.nom?'selected':''}>${esc(c.nom)}</option>`).join("");
  const fours = state.fournisseurs.map(f=>`<option ${p&&p.fournisseur===f.nom?'selected':''}>${esc(f.nom)}</option>`).join("");
  return `
  <h3>${p?'Modifier le produit':'Nouveau produit'}</h3>
  <p class="modal-sub">${p?'Mettez à jour les informations du produit.':'Renseignez les informations du nouveau produit.'}</p>
  <div class="form-grid">
    <div class="field full"><label>Nom du produit</label><input id="f-nom" type="text" value="${p?esc(p.nom):''}"></div>
    <div class="field full" id="f-nom-erreur" style="font-size:12.5px;"></div>
    <div class="field"><label>Catégorie</label><select id="f-cat">${cats}</select></div>
    <div class="field"><label>Fournisseur</label><select id="f-four">${fours}</select></div>
    <div class="field"><label>Quantité en stock</label><input id="f-qte" type="number" min="0" value="${p?p.quantite:0}"></div>
    <div class="field"><label>Prix d'achat (FCFA)</label><input id="f-pa" type="number" min="0" value="${p?p.prixAchat:0}"></div>
    <div class="field"><label>Prix de vente (FCFA)</label><input id="f-pv" type="number" min="0" value="${p?p.prixVente:0}"></div>
    <div class="field full" id="f-prix-erreur" style="font-size:12.5px;"></div>
    <div class="field"><label>Quantité min. (seuil alerte)</label><input id="f-min" type="number" min="0" value="${p?p.quantiteMin:5}"></div>
    <div class="field"><label>Quantité max.</label><input id="f-max" type="number" min="0" value="${p?p.quantiteMax:50}"></div>
    <div class="field full" id="f-capacite" style="font-size:12.5px;"></div>
  </div>
  <div class="form-actions">
    <button class="btn btn-outline" id="modal-cancel">Annuler</button>
    <button class="btn btn-primary" id="modal-save">${ic('check')}Enregistrer</button>
  </div>`;
}
function updateCapaciteProduitForm(){
  const box = document.getElementById("f-capacite");
  if(!box) return;
  const qte = parseInt(document.getElementById("f-qte").value)||0;
  const max = parseInt(document.getElementById("f-max").value)||0;
  if(max && qte > max){
    box.innerHTML = `<span style="color:var(--red-600);">⚠ La quantité en stock (${qte}) dépasse la quantité maximale autorisée (${max}) : ceci sera considéré comme du surstockage.</span>`;
  } else {
    box.innerHTML = "";
  }
}
function updatePrixProduitForm(){
  const box = document.getElementById("f-prix-erreur");
  if(!box) return;
  const pa = parseFloat(document.getElementById("f-pa").value)||0;
  const pv = parseFloat(document.getElementById("f-pv").value)||0;
  if(pv < pa){
    box.innerHTML = `<span style="color:var(--red-600);">⚠ Le prix de vente (${fmtFCFA(pv)}) est inférieur au prix d'achat (${fmtFCFA(pa)}) : vous perdriez ${fmtFCFA(pa-pv)} par unité vendue.</span>`;
  } else {
    box.innerHTML = "";
  }
}
function openProduitForm(id){
  const p = id? state.produits.find(x=>x.id===id) : null;
  openModal(produitForm(p));
  document.getElementById("modal-cancel").onclick = closeModal;
  document.getElementById("f-qte").addEventListener("input", updateCapaciteProduitForm);
  document.getElementById("f-max").addEventListener("input", updateCapaciteProduitForm);
  document.getElementById("f-pa").addEventListener("input", updatePrixProduitForm);
  document.getElementById("f-pv").addEventListener("input", updatePrixProduitForm);
  updateCapaciteProduitForm();
  updatePrixProduitForm();
  document.getElementById("modal-save").addEventListener("click", async ()=>{
    const nomBox = document.getElementById("f-nom-erreur");
    nomBox.innerHTML = "";
    const nom = document.getElementById("f-nom").value.trim();
    if(!nom){ toast("Le nom du produit est requis.", true); return; }
    const data = {
      nom,
      categorie: document.getElementById("f-cat").value,
      fournisseur: document.getElementById("f-four").value,
      quantite: parseInt(document.getElementById("f-qte").value)||0,
      prixAchat: parseFloat(document.getElementById("f-pa").value)||0,
      prixVente: parseFloat(document.getElementById("f-pv").value)||0,
      quantiteMin: parseInt(document.getElementById("f-min").value)||0,
      quantiteMax: parseInt(document.getElementById("f-max").value)||0,
    };
    const enregistrer = async (forcer)=>{
      try{
        if(p) await apiPut(`/produits/${p.id}`, {...data, forcer});
        else await apiPost("/produits", {...data, forcer});
        toast(p? "Produit mis à jour." : "Produit ajouté.");
        closeModal(); await refresh();
      }catch(e){
        if(!forcer && /surstockage|maximum autorisé|prix de vente.*inférieur au prix d'achat/i.test(e.message)){
          if(await customConfirm(e.message, {title:"Confirmer quand même ?", tone:"warning", confirmLabel:"Confirmer"})) return enregistrer(true);
          return;
        }
        if(/d[ée]j[àa] attribu[ée]|existe d[ée]j[àa]/i.test(e.message)){
          nomBox.innerHTML = `<span style="color:var(--red-600);">⚠ ${esc(e.message)}</span>`;
          document.getElementById("f-nom").focus();
        }
        toast(e.message, true);
      }
    };
    await enregistrer(false);
  });
}
async function deleteProduit(id){
  const p = state.produits.find(x=>x.id===id);
  if(!p) return;
  if(!(await customConfirm(`Cette action est irréversible.`, {title:`Supprimer le produit "${p.nom}" ?`}))) return;
  try{
    await apiDelete(`/produits/${id}`);
    toast("Produit supprimé.");
    await refresh();
  }catch(e){ toast(e.message, true); }
}

function view_categories(){
  window.__catFilter = window.__catFilter || "";
  const q = window.__catFilter.toLowerCase();
  const list = state.categories.filter(c=>!q || c.nom.toLowerCase().includes(q) || (c.description||"").toLowerCase().includes(q));
  return `
  <div class="page-title">Gestion des catégories</div>
  <div class="page-sub">${state.categories.length} ${LANG==="en"?`categor${state.categories.length===1?"y":"ies"}`:"catégorie(s)"}</div>
  ${bulkBar("categories","catégorie(s)")}
  <div class="toolbar">
    ${searchBox("cat-q","Rechercher une catégorie...", window.__catFilter)}
    <div class="spacer"></div>
    <button class="btn btn-primary" id="btn-new-cat">${ic('plus')}Nouvelle catégorie</button>
  </div>
  <div class="panel" style="padding:0;">
    <table><thead><tr><th style="width:30px;"><input type="checkbox" id="cat-select-all" ${list.length && list.every(c=>selection.categories.has(c.id))?'checked':''}></th><th>ID</th><th>Nom</th><th>Description</th><th>Produits</th><th></th></tr></thead>
    <tbody>${list.length? list.map(c=>`
      <tr><td><input type="checkbox" class="row-check" data-sel-entity="categories" data-sel-id="${c.id}" ${selection.categories.has(c.id)?'checked':''}></td><td style="color:var(--muted)">#${c.id}</td><td style="font-weight:600;">${esc(c.nom)}</td><td>${esc(c.description)||'—'}</td>
      <td>${state.produits.filter(p=>p.categorie===c.nom).length}</td>
      <td><button class="icon-action" data-cat-edit="${c.id}">${ic('edit')}</button><button class="icon-action" data-cat-del="${c.id}">${ic('trash')}</button></td></tr>`).join("") : `<tr><td colspan="6"><div class="empty">${ic('search')}<div>Aucune catégorie ne correspond à la recherche.</div></div></td></tr>`}
    </tbody></table>
  </div>`;
}
function catForm(c){
  return `<h3>${c?'Modifier la catégorie':'Nouvelle catégorie'}</h3>
  <div class="form-grid">
    <div class="field full"><label>Nom</label><input id="f-cnom" type="text" value="${c?esc(c.nom):''}"></div>
    <div class="field full" id="f-cnom-erreur" style="font-size:12.5px;"></div>
    <div class="field full"><label>Description</label><textarea id="f-cdesc">${c?esc(c.description):''}</textarea></div>
  </div>
  <div class="form-actions"><button class="btn btn-outline" id="modal-cancel">Annuler</button><button class="btn btn-primary" id="modal-save">${ic('check')}Enregistrer</button></div>`;
}
function openCatForm(id){
  const c = id? state.categories.find(x=>x.id===id): null;
  openModal(catForm(c));
  document.getElementById("modal-cancel").onclick = closeModal;
  document.getElementById("modal-save").addEventListener("click", async ()=>{
    const nomBox = document.getElementById("f-cnom-erreur");
    nomBox.innerHTML = "";
    const nom = document.getElementById("f-cnom").value.trim();
    if(!nom){toast("Le nom est requis.",true); return;}
    const desc = document.getElementById("f-cdesc").value.trim();
    try{
      if(c) await apiPut(`/categories/${c.id}`, {nom, description:desc});
      else await apiPost("/categories", {nom, description:desc});
      toast(c? "Catégorie mise à jour." : "Catégorie ajoutée.");
      closeModal(); await refresh();
    }catch(e){
      if(/existe déjà/i.test(e.message)){
        nomBox.innerHTML = `<span style="color:var(--red-600);">⚠ ${esc(e.message)}</span>`;
      }
      toast(e.message, true);
    }
  });
}

function view_fournisseurs(){
  window.__fourFilter = window.__fourFilter || "";
  const q = window.__fourFilter.toLowerCase();
  const list = state.fournisseurs.filter(f=>!q || f.nom.toLowerCase().includes(q) || (f.ville||"").toLowerCase().includes(q) || (f.telephone||"").includes(q));
  return `
  <div class="page-title">Gestion des fournisseurs</div>
  <div class="page-sub">${state.fournisseurs.length} ${translateString("fournisseur(s)")}</div>
  ${bulkBar("fournisseurs","fournisseur(s)")}
  <div class="toolbar">
    ${searchBox("four-q","Rechercher un fournisseur (nom, ville, tél.)...", window.__fourFilter)}
    <div class="spacer"></div>
    <button class="btn btn-primary" id="btn-new-four">${ic('plus')}Nouveau fournisseur</button>
  </div>
  <div class="panel" style="padding:0;">
    <table><thead><tr><th style="width:30px;"><input type="checkbox" id="four-select-all" ${list.length && list.every(f=>selection.fournisseurs.has(f.id))?'checked':''}></th><th>ID</th><th>Nom</th><th>Téléphone</th><th>Ville</th><th>Produits catalogués</th><th>Produits livrés</th><th></th></tr></thead>
    <tbody>${list.length? list.map(f=>{
      const nbLies = produitsLiesFournisseur(f).length;
      return `<tr><td><input type="checkbox" class="row-check" data-sel-entity="fournisseurs" data-sel-id="${f.id}" ${selection.fournisseurs.has(f.id)?'checked':''}></td><td style="color:var(--muted)">#${f.id}</td><td style="font-weight:600;">${esc(f.nom)}</td><td>${esc(f.telephone)||'—'}</td><td>${esc(f.ville)||'—'}</td>
      <td>${(f.produits||[]).length}</td>
      <td><span class="pill ${nbLies?'bleu':'gris'}" title="Synchronisé depuis la gestion de produit">${nbLies}</span></td>
      <td style="white-space:nowrap;"><button class="btn btn-outline btn-sm" data-four-detail="${f.id}">Catalogue</button> <button class="icon-action" data-four-edit="${f.id}">${ic('edit')}</button><button class="icon-action" data-four-del="${f.id}">${ic('trash')}</button></td></tr>`;
    }).join("") : `<tr><td colspan="8"><div class="empty">${ic('search')}<div>Aucun fournisseur ne correspond à la recherche.</div></div></td></tr>`}
    </tbody></table>
  </div>`;
}
function fourForm(f){
  return `<h3>${f?'Modifier le fournisseur':'Nouveau fournisseur'}</h3>
  <div class="form-grid">
    <div class="field full"><label>Nom</label><input id="f-fnom" type="text" value="${f?esc(f.nom):''}"></div>
    <div class="field full" id="f-fnom-erreur" style="font-size:12.5px;"></div>
    <div class="field"><label>Téléphone</label><input id="f-ftel" type="text" value="${f?esc(f.telephone):''}"></div>
    <div class="field"><label>Email</label><input id="f-fmail" type="text" value="${f?esc(f.email):''}"></div>
    <div class="field"><label>Ville</label><input id="f-fville" type="text" value="${f?esc(f.ville):''}"></div>
    <div class="field"><label>Adresse</label><input id="f-fadr" type="text" value="${f?esc(f.adresse):''}"></div>
  </div>
  <div class="form-actions"><button class="btn btn-outline" id="modal-cancel">Annuler</button><button class="btn btn-primary" id="modal-save">${ic('check')}Enregistrer</button></div>`;
}
function openFourForm(id){
  const f = id? state.fournisseurs.find(x=>x.id===id): null;
  openModal(fourForm(f));
  document.getElementById("modal-cancel").onclick = closeModal;
  document.getElementById("modal-save").addEventListener("click", async ()=>{
    const nomBox = document.getElementById("f-fnom-erreur");
    nomBox.innerHTML = "";
    const nom = document.getElementById("f-fnom").value.trim();
    if(!nom){toast("Le nom est requis.",true); return;}
    const data = {nom, telephone:document.getElementById("f-ftel").value.trim(), email:document.getElementById("f-fmail").value.trim(), ville:document.getElementById("f-fville").value.trim(), adresse:document.getElementById("f-fadr").value.trim()};
    try{
      if(f) await apiPut(`/fournisseurs/${f.id}`, data);
      else await apiPost("/fournisseurs", data);
      toast(f? "Fournisseur mis à jour." : "Fournisseur ajouté.");
      closeModal(); await refresh();
    }catch(e){
      if(/existe déjà/i.test(e.message)){
        nomBox.innerHTML = `<span style="color:var(--red-600);">⚠ ${esc(e.message)}</span>`;
      }
      toast(e.message, true);
    }
  });
}

let __fodEditIndex = null;

// Synchronisation Fournisseurs <-> Gestion de produit :
// un produit livré par un fournisseur est celui dont le champ "fournisseur" (renseigné
// dans la fiche produit) correspond au nom de ce fournisseur. Cette liste est recalculée
// à chaque affichage à partir de state.produits, donc toujours à jour automatiquement —
// que le fournisseur soit modifié depuis "Produits" ou depuis "Fournisseurs".
function produitsLiesFournisseur(f){
  if(f.produitsLies) return f.produitsLies; // renvoyé par l'API si disponible
  const nom = (f.nom||"").trim().toLowerCase();
  if(!nom) return [];
  return (state.produits||[]).filter(p=>(p.fournisseur||"").trim().toLowerCase()===nom);
}

function fournisseurDetailModal(fourId){
  const f = state.fournisseurs.find(x=>x.id===fourId);
  if(!f) return;
  const produits = f.produits||[];
  const valeurTotale = produits.reduce((s,p)=>s+(Number(p.quantite)||0)*(Number(p.prixUnitaire)||0),0);
  const lies = produitsLiesFournisseur(f);

  const rows = produits.map((p,i)=>{
    if(__fodEditIndex===i){
      return `<tr style="background:var(--tint-blue);">
        <td><input id="fod-edit-nom" type="text" value="${esc(p.nom)}" style="width:130px;padding:4px 6px;font-size:12px;"></td>
        <td><input id="fod-edit-qte" type="number" min="0" value="${p.quantite}" style="width:70px;padding:4px 6px;font-size:12px;"></td>
        <td><input id="fod-edit-prix" type="number" min="0" value="${p.prixUnitaire}" style="width:90px;padding:4px 6px;font-size:12px;"></td>
        <td style="white-space:nowrap;">
          <button class="icon-action" data-fod-save="${i}" title="Enregistrer">${ic('check')}</button>
          <button class="icon-action" data-fod-cancel title="Annuler">${ic('close')}</button>
        </td>
      </tr>`;
    }
    return `<tr>
      <td>${esc(p.nom)}</td><td>${p.quantite}</td><td>${fmtFCFA(p.prixUnitaire)}</td>
      <td style="white-space:nowrap;">
        ${fmtFCFA(p.quantite*p.prixUnitaire)}
        <button class="icon-action" data-fod-edit="${i}" title="Modifier">${ic('edit')}</button>
        <button class="icon-action" data-fod-delete="${i}" title="Supprimer">${ic('trash')}</button>
      </td>
    </tr>`;
  }).join("");

  openModal(`
    <h3>${esc(f.nom)}</h3>
    <p class="modal-sub">${LANG==="en"
      ? `Products supplied catalog · ${produits.length} item(s) · Total value ${fmtFCFA(valeurTotale)}`
      : `Catalogue produits fournis · ${produits.length} référence(s) · Valeur totale ${fmtFCFA(valeurTotale)}`}</p>

    <div class="panel" style="margin:0 0 16px 0;background:var(--tint-blue);">
      <div class="panel-title" style="font-size:13px;"><span class="dot"></span>Produits livrés à l'entreprise (synchronisé avec Gestion des produits)</div>
      <div style="max-height:200px;overflow-y:auto;">
      ${lies.length? `<table><thead><tr><th>Produit</th><th>Catégorie</th><th>Stock actuel</th><th>Prix d'achat</th></tr></thead><tbody>
        ${lies.map(p=>`<tr><td>${esc(p.nom)}</td><td><span class="pill gris">${esc(p.categorie)}</span></td><td>${p.quantite}</td><td>${fmtFCFA(p.prixAchat)}</td></tr>`).join("")}
      </tbody></table>` : `<div class="empty" style="padding:14px 0;">${ic('search')}<div>Aucun produit de la gestion de produit n'indique ce fournisseur pour le moment.</div></div>`}
      </div>
      <div class="modal-sub" style="margin:8px 0 0 0;font-size:11.5px;">Cette liste se met à jour automatiquement dès qu'un produit choisit « ${esc(f.nom)} » comme fournisseur.</div>
    </div>

    <div style="max-height:240px;overflow-y:auto;margin-bottom:16px;">
    ${produits.length? `<table><thead><tr><th>Produit</th><th>Quantité</th><th>Prix / unité</th><th>Valeur</th></tr></thead><tbody>
      ${rows}
    </tbody></table>` : `<div class="empty">Aucun produit catalogué pour ce fournisseur.</div>`}
    </div>

    <div class="panel" style="margin:0;background:var(--tint-panel);">
      <div class="panel-title" style="font-size:13px;"><span class="dot"></span>Ajouter un produit fourni</div>
      <div class="form-grid">
        <div class="field full"><label>Produit</label>
          <select id="fod-prod">
            ${state.produits.map(p=>`<option value="${esc(p.nom)}">${esc(p.nom)}</option>`).join("")}
            <option value="__custom__">Autre (saisir un nom)...</option>
          </select>
        </div>
        <div class="field full hidden" id="fod-custom-wrap"><label>Nom du produit</label><input id="fod-custom-nom" type="text"></div>
        <div class="field"><label>Quantité fournie</label><input id="fod-qte" type="number" min="0" value="1"></div>
        <div class="field"><label>Prix par unité (FCFA)</label><input id="fod-prix" type="number" min="0" value="0"></div>
      </div>
      <div class="form-actions" style="justify-content:flex-start;margin-top:12px;"><button class="btn btn-primary btn-sm" id="fod-add-produit">${ic('plus')}Ajouter au catalogue</button></div>
    </div>

    <div class="form-actions" style="margin-top:18px;"><button class="btn btn-outline" id="modal-cancel">Fermer</button></div>
  `);
  document.getElementById("modal-cancel").onclick = ()=>{ __fodEditIndex=null; closeModal(); };
  document.getElementById("fod-prod").addEventListener("change", e=>{
    document.getElementById("fod-custom-wrap").classList.toggle("hidden", e.target.value!=="__custom__");
  });
  document.getElementById("fod-add-produit").addEventListener("click", async ()=>{
    const sel = document.getElementById("fod-prod").value;
    const nom = sel==="__custom__"? (document.getElementById("fod-custom-nom")?.value||"").trim() : sel;
    const quantite = parseInt(document.getElementById("fod-qte")?.value)||0;
    const prixUnitaire = parseFloat(document.getElementById("fod-prix")?.value)||0;
    if(!nom){ toast("Le nom du produit est requis.", true); return; }
    try{
      await apiPost(`/fournisseurs/${fourId}/produits`, {nom, quantite, prixUnitaire});
      await loadAll();
      toast("Produit ajouté au catalogue.");
      fournisseurDetailModal(fourId);
      render();
    }catch(e){ toast(e.message, true); }
  });
  document.querySelectorAll("[data-fod-edit]").forEach(b=>b.addEventListener("click", ()=>{
    __fodEditIndex = parseInt(b.dataset.fodEdit);
    fournisseurDetailModal(fourId);
  }));
  document.querySelector("[data-fod-cancel]")?.addEventListener("click", ()=>{
    __fodEditIndex = null;
    fournisseurDetailModal(fourId);
  });
  document.querySelectorAll("[data-fod-save]").forEach(b=>b.addEventListener("click", async ()=>{
    const idx = parseInt(b.dataset.fodSave);
    if(!Number.isInteger(idx)){ toast("Ligne introuvable.", true); return; }
    const nom = (document.getElementById("fod-edit-nom")?.value||"").trim();
    const quantite = parseInt(document.getElementById("fod-edit-qte")?.value)||0;
    const prixUnitaire = parseFloat(document.getElementById("fod-edit-prix")?.value)||0;
    if(!nom){ toast("Le nom est requis.", true); return; }
    try{
      await apiPut(`/fournisseurs/${fourId}/produits/${idx}`, {nom, quantite, prixUnitaire});
      await loadAll();
      toast("Ligne modifiée.");
      __fodEditIndex = null;
      fournisseurDetailModal(fourId);
      render();
    }catch(e){ toast(e.message, true); }
  }));
  document.querySelectorAll("[data-fod-delete]").forEach(b=>b.addEventListener("click", async ()=>{
    if(!(await customConfirm("Ce produit sera retiré du catalogue de ce fournisseur.", {title:"Supprimer ce produit du catalogue ?"}))) return;
    try{
      await apiDelete(`/fournisseurs/${fourId}/produits/${b.dataset.fodDelete}`);
      await loadAll();
      toast("Produit retiré du catalogue.");
      fournisseurDetailModal(fourId);
      render();
    }catch(e){ toast(e.message, true); }
  }));
}

/* =========================================================
   MOUVEMENTS : historique recherche cote serveur, paginee et
   mise en cache par "signature" de filtres (voir
   CORRECTIFS_PERFORMANCE_1M.md). render() etant synchrone,
   on affiche un etat "chargement" pendant la requete puis on
   rappelle render() une fois la reponse arrivee -- meme
   principe que loadAll()/__loadAllSeq pour ignorer les
   reponses perimees si l'utilisateur retape entre-temps.
========================================================= */
window.__mvCache = window.__mvCache || {ENTREE:null, SORTIE:null};
