/* NyvoraStock — recherche-globale
   Recherche transverse multi-entites.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const RQ_LIMITE = 8; // nb de resultats affiches par categorie avant "Voir les X autres..."

/* =========================================================
   RECHERCHE RAPIDE : le panneau "Mouvements de stock" est
   desormais cherche cote serveur (voir CORRECTIFS_PERFORMANCE_1M.md) --
   les 4 autres panneaux (produits, fournisseurs, clients, alertes)
   restent en memoire cote client, leur volume etant naturellement
   borne par la taille du catalogue, pas par l'historique.
   Limite connue : cette recherche serveur est insensible a la casse
   mais pas aux accents (contrairement aux 4 autres panneaux) -- voir
   db.rechercher_mouvements() pour le detail du compromis.
========================================================= */
window.__rqMvCache = window.__rqMvCache || {sig:null, items:[], total:0, chargement:false};
let __rqMvSeq = 0;
async function _chargerRechercheMouvements(q){
  const monSeq = ++__rqMvSeq;
  const donnees = __loadAllSeqApplique;
  let resultat;
  try{
    const res = await apiGet(`/mouvements?q=${encodeURIComponent(q)}&limit=${RQ_LIMITE}`);
    resultat = {sig:q, donnees, items: res.items, total: res.total, chargement:false};
  }catch(e){
    resultat = {sig:q, donnees, items: [], total: 0, chargement:false, erreur: e.message};
  }
  if(monSeq !== __rqMvSeq) return; // une recherche plus recente a deja pris le relais
  window.__rqMvCache = resultat;
  if(route==="recherche") render();
}

function view_recherche(){
  window.__searchQ = window.__searchQ || "";
  const mots = motsDeRecherche(window.__searchQ);
  const actif = mots.length>0;
  const hl = t => surlignerTexte(t||"", mots);

  const produitsTous   = actif? state.produits.filter(p=>correspondTousLesMots([p.nom, p.categorie, p.fournisseur], mots)) : [];
  const foursTous      = actif? state.fournisseurs.filter(f=>correspondTousLesMots([f.nom, f.ville, f.telephone, f.email, f.adresse], mots)) : [];
  const clientsTous    = actif? state.clients.filter(c=>correspondTousLesMots([c.nom, c.type, c.telephone, c.email, c.rccm, c.niu], mots)) : [];
  const alertesTous    = actif? state.alertes.filter(a=>correspondTousLesMots([a.produitNom, a.message, NIVEAU_LABEL[a.niveau]||a.niveau], mots)) : [];

  // Mouvements : recherche serveur mise en cache par requete (voir plus haut) --
  // on declenche la requete si besoin et on affiche un etat "chargement" en
  // attendant, plutot que de filtrer state.mouvements (voir CORRECTIFS_PERFORMANCE_1M.md).
  let mouvements = [], mouvementsTotal = 0, mouvementsChargement = false;
  if(actif){
    if(window.__rqMvCache.sig !== window.__searchQ){
      mouvementsChargement = true;
      window.__rqMvCache = {sig: window.__searchQ, donnees: __loadAllSeqApplique, items: [], total: 0, chargement: true};
      _chargerRechercheMouvements(window.__searchQ); // async : rappelle render() a la reponse
    } else {
      if(window.__rqMvCache.donnees !== __loadAllSeqApplique){
        window.__rqMvCache.donnees = __loadAllSeqApplique; // donnees rechargees depuis : resultats actuels gardes pendant le rechargement
        _chargerRechercheMouvements(window.__searchQ);
      }
      mouvements = window.__rqMvCache.items;
      mouvementsTotal = window.__rqMvCache.total;
    }
  }

  const produits = produitsTous.slice(0, RQ_LIMITE);
  const fours = foursTous.slice(0, RQ_LIMITE);
  const clients = clientsTous.slice(0, RQ_LIMITE);
  const alertes = alertesTous.slice(0, RQ_LIMITE);

  const totalResultats = produitsTous.length + foursTous.length + clientsTous.length + mouvementsTotal + alertesTous.length;
  // Tant que la recherche de mouvements est en cours, on evite de conclure a tort
  // "aucun resultat" si les 4 autres panneaux sont vides pour l'instant.
  const enAttente = actif && mouvementsChargement;

  const voirPlus = (restant, texte, attr) => restant>0 ? `<div class="rq-more" ${attr}>${ic('chev')}${LANG==="en"?`See ${restant} more ${translateString(texte)} →`:`Voir les ${restant} autre(s) ${texte} →`}</div>` : "";

  return `
  <div class="page-title">Recherche rapide</div>
  <div class="page-sub">Recherchez simultanément parmi les produits, fournisseurs, clients, mouvements et alertes. Cliquez sur un résultat pour l'ouvrir directement.</div>
  <div class="toolbar">${searchBox("rq-input","Tapez un nom, une catégorie, un téléphone, une ville...", window.__searchQ, {style:"min-width:340px;", autofocus:true})}</div>
  ${!actif? `<div class="empty">${ic('search')}<div>Commencez à taper pour rechercher dans toute l'application.</div></div>` : ((totalResultats===0 && !enAttente)? `
  <div class="empty">${ic('search')}<div>Aucun résultat pour « ${esc(window.__searchQ)} ».</div></div>` : `
  <div class="page-sub" style="margin-top:-8px;">${LANG==="en"?`${totalResultats} result(s) in total.`:`${totalResultats} résultat(s) au total.`}</div>

  <div class="panel"><div class="panel-title"><span class="dot"></span>${translateString("Produits")} (${produitsTous.length})</div>
    ${produits.length? produits.map(p=>{
      const n = niveauProduit(p);
      return `<div class="kv-row clickable" data-rq-produit="${p.id}" title="Ouvrir la fiche produit">
        <div>${hl(p.nom)} <span class="pill gris">${hl(p.categorie)}</span><div class="rq-sub">${translateString("Fournisseur")} : ${hl(p.fournisseur)||'—'}</div></div>
        <span class="v">${p.quantite} ${LANG==="en"?"in stock":"en stock"} <span class="pill ${n.classe}" style="margin-left:6px;">${NIVEAU_LABEL[n.niveau]}</span></span>
      </div>`;
    }).join("") : '<div class="empty">Aucun résultat.</div>'}
    ${voirPlus(produitsTous.length-produits.length, "produit(s)", 'data-rq-more="produits"')}
  </div>

  <div class="panel"><div class="panel-title"><span class="dot"></span>${translateString("Fournisseurs")} (${foursTous.length})</div>
    ${fours.length? fours.map(f=>`<div class="kv-row clickable" data-rq-fournisseur="${f.id}" title="Ouvrir le catalogue fournisseur">
      <div>${hl(f.nom)}<div class="rq-sub">${hl(f.telephone)||'—'}${f.email? ' · '+hl(f.email):''}</div></div>
      <span class="v">${hl(f.ville)||'—'}</span>
    </div>`).join(""):'<div class="empty">Aucun résultat.</div>'}
    ${voirPlus(foursTous.length-fours.length, "fournisseur(s)", 'data-rq-more="fournisseurs"')}
  </div>

  <div class="panel"><div class="panel-title"><span class="dot"></span>${translateString("Clients")} (${clientsTous.length})</div>
    ${clients.length? clients.map(c=>`<div class="kv-row clickable" data-rq-client="${c.id}" title="Ouvrir la fiche client">
      <div>${hl(c.nom)} <span class="pill gris">${esc(c.type)}</span><div class="rq-sub">${hl(c.telephone)||'—'}${c.email? ' · '+hl(c.email):''}</div></div>
      <span class="v"></span>
    </div>`).join(""):'<div class="empty">Aucun résultat.</div>'}
    ${voirPlus(clientsTous.length-clients.length, "client(s)", 'data-rq-more="clients"')}
  </div>

  <div class="panel"><div class="panel-title"><span class="dot"></span>${translateString("Mouvements de stock")} (${mouvementsTotal})</div>
    ${mouvementsChargement? loadingBlockHTML(LANG==="en"?"Searching movements...":"Recherche parmi les mouvements...") : mouvements.length? mouvements.map(m=>`<div class="kv-row clickable" data-rq-mouvement="${m.produitId}" title="Ouvrir la fiche du produit concerné">
      <div>${m.type==="ENTREE"?'<span class="pill vert">Entrée</span>':'<span class="pill rouge">Sortie</span>'} ${hl(m.produitNom)}<div class="rq-sub">${esc(m.dateHeure)}${m.motif? ' · '+hl(m.motif):''}${m.fournisseur? ' · '+hl(m.fournisseur):''}</div></div>
      <span class="v">${m.type==="ENTREE"?'+':'-'}${m.quantite}</span>
    </div>`).join(""):'<div class="empty">Aucun résultat.</div>'}
  </div>

  <div class="panel"><div class="panel-title"><span class="dot"></span>${translateString("Alertes")} (${alertesTous.length})</div>
    ${alertes.length? alertes.map(a=>`<div class="kv-row clickable" data-rq-alerte="${esc(a.produitNom)}" title="Ouvrir dans le module Alertes">
      <div><span class="pill ${a.niveau==='RUPTURE'||a.niveau==='STOCK_CRITIQUE'?'rouge':a.niveau==='STOCK_FAIBLE'?'ambre':a.niveau==='SURSTOCKAGE'?'bleu':'gris'}">${NIVEAU_LABEL[a.niveau]||a.niveau}</span> ${hl(a.produitNom)}<div class="rq-sub">${hl(a.message)}</div></div>
      <span class="v">${a.statut==="ACTIVE"?'<span class="pill ambre">Active</span>':'<span class="pill gris">Résolue</span>'}</span>
    </div>`).join(""):'<div class="empty">Aucun résultat.</div>'}
  </div>
  `)}`;
}
