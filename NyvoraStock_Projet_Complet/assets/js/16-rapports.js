/* NyvoraStock — rapports
   Rapports de periode et utilitaires de dates.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_rapports(){
  return `
  <div class="page-title">Rapports</div>
  <div class="page-sub">Générez un rapport instantané à partir des données actuelles.</div>
  <div class="kpi-grid" style="grid-template-columns:repeat(4,1fr);">
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Rapport de stock</div>
      <p style="font-size:13px;color:var(--muted);">Récapitulatif complet des produits, quantités et valorisations.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-primary" id="rep-stock">${ic('file')}Générer</button>
        <button class="btn btn-outline" id="rep-stock-xlsx">${ic('download')}Excel</button>
      </div>
    </div>
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Rapport hebdomadaire</div>
      <p style="font-size:13px;color:var(--muted);">Entrées, sorties et alertes depuis le début de la semaine (lundi).</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-primary" id="rep-hebdo">${ic('file')}Générer</button>
        <button class="btn btn-outline" id="rep-hebdo-xlsx">${ic('download')}Excel</button>
      </div>
    </div>
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Rapport mensuel</div>
      <p style="font-size:13px;color:var(--muted);">Entrées, sorties et alertes depuis le 1er du mois en cours.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-primary" id="rep-mensuel">${ic('file')}Générer</button>
        <button class="btn btn-outline" id="rep-mensuel-xlsx">${ic('download')}Excel</button>
      </div>
    </div>
    <div class="panel">
      <div class="panel-title"><span class="dot"></span>Rapport annuel</div>
      <p style="font-size:13px;color:var(--muted);">Entrées, sorties et alertes depuis le 1er janvier de l'année en cours.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-primary" id="rep-annuel">${ic('file')}Générer</button>
        <button class="btn btn-outline" id="rep-annuel-xlsx">${ic('download')}Excel</button>
      </div>
    </div>
  </div>
  <div class="panel hidden" id="rep-output"></div>`;
}

function parseDateHeure(s){
  // format attendu : "DD/MM/YYYY HH:MM:SS"
  if(!s) return null;
  const [datePart, timePart] = s.split(" ");
  const parts = (datePart||"").split("/");
  if(parts.length!==3) return null;
  const [d,mo,y] = parts.map(Number);
  const [hh,mm,ss] = (timePart||"00:00:00").split(":").map(Number);
  if(!y) return null;
  return new Date(y, (mo||1)-1, d||1, hh||0, mm||0, ss||0);
}
// Formate une Date en "YYYY-MM-DD", le format natif des <input type="date">,
// pour pouvoir comparer directement une dateHeure de mouvement a la valeur
// choisie par l'utilisateur dans un filtre de date.
function fmtDateISO(d){
  const p = n => String(n).padStart(2,"0");
  return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}`;
}
function startOfWeek(d){
  const day = (d.getDay()+6)%7; // lundi = 0
  const r = new Date(d);
  r.setDate(d.getDate()-day);
  r.setHours(0,0,0,0);
  return r;
}
function startOfMonth(d){ return new Date(d.getFullYear(), d.getMonth(), 1); }
function startOfYear(d){ return new Date(d.getFullYear(), 0, 1); }

async function buildRapportPeriode(label, depuis){
  // Chiffres agreges + mouvements recents calcules cote serveur (voir
  // db.rapport_periode_mouvements) -- plus de filtrage de tout l'historique
  // charge en memoire (voir CORRECTIFS_PERFORMANCE_1M.md).
  const r = await apiGet(`/rapports/periode?depuis=${fmtDateISO(depuis)}`);
  const recents = r.recents;
  return `<div class="panel-title"><span class="dot"></span>${translateString(label)} — ${translateString("généré le")} ${nowStr()}</div>
    <div class="kv-row"><span>${translateString("Période couverte")}</span><span class="v">${translateString("depuis le")} ${depuis.toLocaleDateString(localeCode())}</span></div>
    <div class="kv-row"><span>${translateString("Entrées de stock")}</span><span class="v">${r.entrees}</span></div>
    <div class="kv-row"><span>${translateString("Sorties de stock")}</span><span class="v">${r.sorties}</span></div>
    <div class="kv-row"><span>${translateString("Coût total des entrées")}</span><span class="v">${fmtFCFA(r.coutEntrees)}</span></div>
    <div class="kv-row"><span>${translateString("Valeur des ventes (sorties)")}</span><span class="v">${fmtFCFA(r.valeurVentes)}</span></div>
    <div class="kv-row"><span>${translateString("Alertes générées sur la période")}</span><span class="v">${r.alertes}</span></div>
    ${recents.length? `<table style="margin-top:12px;"><thead><tr><th>${translateString("Date")}</th><th>${translateString("Type")}</th><th>${translateString("Produit")}</th><th>${translateString("Qté")}</th></tr></thead><tbody>
      ${recents.map(m=>`<tr><td style="font-size:11.5px;color:var(--muted);">${m.dateHeure}</td><td><span class="pill ${m.type==='ENTREE'?'vert':'rouge'}">${translateString(m.type==='ENTREE'?'Entrée':'Sortie')}</span></td><td>${esc(m.produitNom)}</td><td>${m.quantite}</td></tr>`).join("")}
    </tbody></table>${r.total>recents.length? `<p style="font-size:12px;color:var(--muted);margin-top:8px;">${LANG==="en"? `... and ${r.total-recents.length} more movement(s) for the period.` : `... et ${r.total-recents.length} mouvement(s) supplémentaire(s) sur la période.`}</p>` : ""}`
    : `<div class="empty" style="margin-top:10px;">${translateString("Aucun mouvement enregistré sur cette période.")}</div>`}`;
}

/* =========================================================
   EXPORT EXCEL PROFESSIONNEL (.xlsx)
   Feuilles mises en forme : titre, sous-titre, en-tête colorée,
   lignes zébrées, colonnes figées, filtre automatique, formats
   monétaires. Utilisé par la page Rapports (et Export).
========================================================= */
function dateFileStamp(){
  const d = new Date();
  const p = n=>String(n).padStart(2,"0");
  return `${d.getFullYear()}${p(d.getMonth()+1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}`;
}

// Largeur d'affichage approximative d'une valeur de cellule une fois formatée
// (utilisée uniquement pour calculer la largeur de colonne, pas pour l'affichage
// réel de la cellule qui reste un nombre natif Excel avec son propre format).
