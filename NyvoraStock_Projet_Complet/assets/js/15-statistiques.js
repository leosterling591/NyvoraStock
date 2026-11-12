/* NyvoraStock — statistiques
   Graphiques et page statistiques.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function buildProVChart(groups){
  const all = groups.flatMap(g=>g.items);
  if(!all.length) return `<div class="vchart-empty" style="color:#7488A8;">${ic('check')}<div>Aucune donnée disponible.</div></div>`;
  const max = Math.max(1, ...all.map(i=>i.value));
  const cols = [];
  groups.forEach((g,gi)=>{
    g.items.forEach(i=>{
      const h = Math.max(3, Math.round(i.value/max*170));
      cols.push(`<div class="vchart-col">
        <div class="pro-chart-val">${i.short}</div>
        <div class="pro-vbar ${g.colorClass}" style="height:${h}px;" title="${esc(i.label)} — ${i.full}"></div>
      </div>`);
    });
    if(gi<groups.length-1) cols.push(`<div class="vchart-gap"></div>`);
  });
  const labels = [];
  groups.forEach((g,gi)=>{
    g.items.forEach(i=>labels.push(`<div class="lb" title="${esc(i.label)}">${esc(i.label)}</div>`));
    if(gi<groups.length-1) labels.push(`<div class="lb-gap"></div>`);
  });
  return `
  <div class="pro-chart-wrap">${cols.join("")}</div>
  <div class="pro-chart-labels">${labels.join("")}</div>`;
}

function buildMergedVChart(groups){
  const all = groups.flatMap(g=>g.items);
  if(!all.length) return `<div class="vchart-empty">${ic('check')}<div>Aucune donnée disponible.</div></div>`;
  const max = Math.max(1, ...all.map(i=>i.value));
  const cols = [];
  groups.forEach((g,gi)=>{
    g.items.forEach(i=>{
      const h = Math.max(3, Math.round(i.value/max*160));
      cols.push(`<div class="vchart-col">
        <div class="vchart-val">${i.short}</div>
        <div class="vbar ${g.colorClass}" style="height:${h}px;" title="${esc(i.label)} — ${i.full}"></div>
      </div>`);
    });
    if(gi<groups.length-1) cols.push(`<div class="vchart-gap"></div>`);
  });
  const labels = [];
  groups.forEach((g,gi)=>{
    g.items.forEach(i=>labels.push(`<div class="lb" title="${esc(i.label)}">${esc(i.label)}</div>`));
    if(gi<groups.length-1) labels.push(`<div class="lb-gap"></div>`);
  });
  return `
  <div class="vchart-wrap">${cols.join("")}</div>
  <div class="vchart-labels">${labels.join("")}</div>`;
}

const TICKER_TEXT = "● SYNCHRONISATION AVEC LE STOCK EN COURS &nbsp;—&nbsp; ● DONNÉES MISES À JOUR EN CONTINU &nbsp;—&nbsp; ● ANALYSE DES VENTES EN TEMPS RÉEL &nbsp;—&nbsp;";

function view_statistiques(){
  const parCat = {};
  state.produits.forEach(p=>{ parCat[p.categorie] = (parCat[p.categorie]||0) + p.prixAchat*p.quantite; });
  const maxCat = Math.max(1, ...Object.values(parCat));
  const topProduits = state.produits.slice().sort((a,b)=>(b.prixVente*b.quantite)-(a.prixVente*a.quantite)).slice(0,6);
  const maxProd = Math.max(1, ...topProduits.map(p=>p.prixVente*p.quantite));
  const totalBenef = state.produits.reduce((s,p)=>s+(p.prixVente-p.prixAchat)*p.quantite,0);

  // Top 5 produits par valeur de vente (bleu)
  const topProduitsV = state.produits.slice()
    .map(p=>({label:p.nom, value:p.prixVente*p.quantite}))
    .sort((a,b)=>b.value-a.value).slice(0,4)
    .map(i=>({...i, short:fmtFCFA(i.value), full:fmtFCFA(i.value)}));

  // Top 4 clients par montant total (rouge)
  const topClientsV = state.clients.slice()
    .map(c=>({label:c.nom, value:(c.produits||[]).reduce((s,p)=>s+(p.montant||0),0)}))
    .filter(c=>c.value>0)
    .sort((a,b)=>b.value-a.value).slice(0,4)
    .map(i=>({...i, short:fmtFCFA(i.value), full:fmtFCFA(i.value)}));

  // Top 4 catégories par valeur de stock (violet)
  const topCategoriesV = Object.entries(parCat)
    .map(([cat,v])=>({label:cat, value:v}))
    .sort((a,b)=>b.value-a.value).slice(0,4)
    .map(i=>({...i, short:fmtFCFA(i.value), full:fmtFCFA(i.value)}));

  return `
  <div class="page-title">Statistiques</div>
  <div class="page-sub">Vue d'ensemble de la valorisation du stock.</div>
  <div class="kpi-grid" style="grid-template-columns:repeat(3,1fr);">
    <div class="kpi k1"><div class="lbl">Bénéfice potentiel total</div><div class="val">${fmtFCFA(totalBenef)}</div></div>
    <div class="kpi k2"><div class="lbl">Nombre de catégories</div><div class="val">${state.categories.length}</div></div>
    <div class="kpi k3"><div class="lbl">Nombre de mouvements</div><div class="val">${state.dashboardStats.totalMouvements}</div></div>
  </div>
  <div class="pro-panel">
    <div class="pro-head">
      <div class="pro-title"><span class="pulse"></span>Top produits, clients &amp; catégories</div>
      <span class="pro-badge">TEMPS RÉEL</span>
    </div>
    <div class="pro-legend">
      <span class="sw" style="background:#2D97FF;color:#2D97FF;"></span>Top produits (valeur de vente)
      <span class="sw" style="background:#E9433A;color:#E9433A;"></span>Top clients (montant total)
      <span class="sw" style="background:#8A4DE8;color:#8A4DE8;"></span>Top catégories (valeur du stock)
    </div>
    <div class="pro-ticker"><div class="pro-ticker-track">${(TICKER_TEXT+" &nbsp; "+TICKER_TEXT)}</div></div>
    <div class="pro-chart-scroll">
      <div class="pro-scan"></div>
      ${buildProVChart([
        {colorClass:"pro-vbar-blue", items:topProduitsV},
        {colorClass:"pro-vbar-red", items:topClientsV},
        {colorClass:"pro-vbar-purple", items:topCategoriesV},
      ])}
    </div>
    <div class="pro-foot">
      <span>Source : données de stock en cours</span>
      <span>Mis à jour ${nowStr()}</span>

    </div>
  </div>`;
}
