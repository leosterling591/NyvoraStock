/* NyvoraStock — recherche-texte
   Normalisation, decoupage en mots et surlignage des resultats.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function normaliserTexte(s){
  return (s??"").toString().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"");
}
function motsDeRecherche(q){
  return normaliserTexte(q).split(/\s+/).filter(Boolean);
}
// Vrai si chaque mot de la requete se retrouve dans au moins un des champs fournis
function correspondTousLesMots(champs, mots){
  if(!mots.length) return false;
  const hay = normaliserTexte(champs.filter(Boolean).join(" "));
  return mots.every(m=>hay.includes(m));
}
function escRegex(s){ return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
// Echappe le texte puis surligne les mots recherches (comparaison simple,
// insensible a la casse ; les cas avec accents differents entre la requete
// et le texte ne seront pas surlignes meme si la recherche, elle, les trouve)
function surlignerTexte(texte, mots){
  let out = esc(texte);
  (mots||[]).forEach(m=>{
    if(!m) return;
    const re = new RegExp("("+escRegex(m)+")", "gi");
    out = out.replace(re, '<mark class="rq-mark">$1</mark>');
  });
  return out;
}

/* =========================================================
   BOITE DE RECHERCHE AVEC BOUTON "ALLER AU RESULTAT"
========================================================= */
function searchBox(id, placeholder, value, opts){
  opts = opts || {};
  const styleAttr = opts.style ? ` style="${opts.style}"` : "";
  const autofocus = opts.autofocus ? " autofocus" : "";
  return `<div class="search-box">
    <input type="text" id="${id}" class="search-input" placeholder="${esc(placeholder)}" value="${esc(value)}"${styleAttr}${autofocus}>
    <button type="button" class="search-btn" data-search-target="${id}" title="Aller au résultat">${ic('search')}</button>
  </div>`;
}

function focusFirstOption(selectId){
  const sel = document.getElementById(selectId);
  if(!sel || !sel.options.length || !sel.options[0].value){ toast("Aucun produit ne correspond.", true); return; }
  sel.selectedIndex = 0;
  sel.focus();
}

function jumpToFirstMatch(inputId){
  if(inputId==="mv-search"){ focusFirstOption("mv-prod"); return; }
  if(inputId==="doc-search"){ focusFirstOption("doc-prod"); return; }
  if(inputId==="rq-input"){
    // Sur la recherche rapide, les resultats sont actionnables : on ouvre
    // directement le premier resultat trouve plutot que de simplement y defiler.
    const premier = document.querySelector("#content .kv-row.clickable");
    if(!premier){ toast("Aucun résultat à afficher.", true); return; }
    premier.click();
    return;
  }
  const candidates = document.querySelectorAll("#content tbody tr, #content .kv-row, #modalRoot tbody tr");
  const row = Array.from(candidates).find(r => !r.querySelector(".empty"));
  if(!row){ toast("Aucun résultat à afficher.", true); return; }
  row.scrollIntoView({behavior:"smooth", block:"center"});
  row.classList.remove("row-flash");
  void row.offsetWidth; // relance l'animation meme si elle vient de jouer
  row.classList.add("row-flash");
  setTimeout(()=>row.classList.remove("row-flash"), 1600);
}

/* =========================================================
   CONNEXION A L'API (backend Python/FastAPI)
   Lancer d'abord : python server.py   (voir README)

   Adresse du serveur : configurable par poste, stockee dans le
   navigateur de ce poste (localStorage), pour permettre a plusieurs
   ordinateurs du meme reseau local de tous se connecter au meme
   serveur/base de donnees (celui qui a lance server.py), au lieu de
   chacun avoir sa propre base isolee sur "localhost".
   Reglable depuis Parametres -> General (champ "Adresse du serveur").
========================================================= */
