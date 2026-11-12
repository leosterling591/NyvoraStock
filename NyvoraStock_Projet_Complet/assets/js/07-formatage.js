/* NyvoraStock — formatage
   Formatage des montants/dates et niveaux de stock.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function fmtFCFA(n){
  n = Math.round(n||0);
  return n.toString().replace(/\B(?=(\d{3})+(?!\d))/g,"\u202F") + " FCFA";
}
function nowStr(){
  const d = new Date();
  const p = x=>String(x).padStart(2,"0");
  return `${p(d.getDate())}/${p(d.getMonth()+1)}/${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}
// Classification purement visuelle (jauges/badges) ; les alertes elles-memes
// sont calculees et persistees cote serveur (voir server.py -> creer_alerte_si_necessaire)
const NIVEAU_LABEL = {RUPTURE:"Rupture", STOCK_CRITIQUE:"Stock critique", STOCK_FAIBLE:"Stock faible", SURSTOCKAGE:"Surstockage", REAPPROVISIONNEMENT:"Réappro.", NORMAL:"Normal"};
function niveauProduit(p){
  if(p.quantite<=0) return {niveau:"RUPTURE", classe:"rouge"};
  if(p.quantite <= p.quantiteMin*0.5) return {niveau:"STOCK_CRITIQUE", classe:"rouge"};
  if(p.quantite <= p.quantiteMin) return {niveau:"STOCK_FAIBLE", classe:"ambre"};
  if(p.quantite >= p.quantiteMax) return {niveau:"SURSTOCKAGE", classe:"bleu"};
  return {niveau:"NORMAL", classe:"vert"};
}

/* =========================================================
   NAVIGATION
========================================================= */
