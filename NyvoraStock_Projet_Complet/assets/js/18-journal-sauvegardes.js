/* NyvoraStock — journal-sauvegardes
   Journal d'activite et sauvegardes.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_journal(){
  if((!window.__journalAffiche || window.__journalChargement) && !state.journal.length){
    return `<div class="page-title">Journal d'activités</div>${loadingBlockHTML("Chargement du journal...")}`;
  }
  window.__journalFilter = window.__journalFilter || "";
  const q = window.__journalFilter.toLowerCase();
  const list = state.journal.filter(j=>!q || j.action.toLowerCase().includes(q) || j.details.toLowerCase().includes(q) || j.utilisateur.toLowerCase().includes(q));
  return `
  <div class="page-title">Journal d'activités</div>
  <div class="page-sub">${LANG==="en"?`${state.journal.length} action(s) recorded during this session.`:`${state.journal.length} action(s) enregistrée(s) durant cette session.`}</div>
  <div class="toolbar">${searchBox("journal-q","Rechercher une action, un détail...", window.__journalFilter)}</div>
  <div class="panel" style="padding:0;">
  ${list.length? `<table><thead><tr><th>${translateString("Date")}</th><th>${translateString("Utilisateur")}</th><th>${translateString("Action")}</th><th>${translateString("Détails")}</th></tr></thead><tbody>
    ${list.map(j=>`<tr><td style="color:var(--muted);font-size:11.5px;">${j.dateHeure}</td><td>${esc(j.utilisateur)}</td><td><span class="pill bleu">${translateString(j.action)}</span></td><td>${esc(j.details)}</td></tr>`).join("")}
  </tbody></table>` : `<div class="empty">${LANG==="en"?`No activity matches${q?' the search':''}.`:`Aucune activité ne correspond${q? ' à la recherche':''}.`}</div>`}
  </div>`;
}

window.__backups = window.__backups===undefined ? null : window.__backups;
window.__backupParams = window.__backupParams===undefined ? null : window.__backupParams;
window.__backupFilter = window.__backupFilter || "";

// BUG CORRIGE (meme famille que le bug de rafraichissement des produits et
// des comptes) : ce hook est appele a CHAQUE render(), y compris pendant
// qu'un chargement est deja en cours (ex. le rafraichissement automatique
// toutes les 4s qui peut se declencher pendant qu'une premiere requete vers
// /system/backups est encore en vol). Comme window.__backups ne devient
// non-null qu'a la toute fin du premier appel, chaque render() intermediaire
// relancait un NOUVEL appel identique en parallele -- et si l'un de ces
// appels redondants revenait apres coup avec des donnees perimees, il
// pouvait ecraser un etat plus a jour. Le verrou ci-dessous empeche de
// relancer un chargement tant qu'un autre est deja en cours.
async function sauvegardesChargerEtAfficher(){
  if(window.__sauvegardesChargement) return;
  window.__sauvegardesChargement = true;
  try{
    const [backups, params] = await Promise.all([
      apiGet("/system/backups"),
      apiGet("/system/backup-parametres"),
    ]);
    window.__backups = backups;
    window.__backupParams = params;
  }catch(e){
    window.__backups = [];
    toast(e.message, true);
  }
  window.__sauvegardesChargement = false;
  if(route==="sauvegardes") render();
}

function view_sauvegardes(){
  if(window.__backups===null){
    return `<div class="page-title">Sauvegardes</div>${loadingBlockHTML("Chargement des sauvegardes...")}`;
  }
  const q = window.__backupFilter.toLowerCase();
  const list = window.__backups.filter(b=>!q || b.nom.toLowerCase().includes(q) || b.dateHeure.toLowerCase().includes(q));
  const p = window.__backupParams || {auto:false, frequenceHeures:24, dossierExterne:""};
  return `
  <div class="page-title">Sauvegardes</div>
  <div class="page-sub">Copie complète des données (base + paramètres) sur le disque, restaurable à tout moment.</div>

  <div class="panel" style="max-width:720px;margin-bottom:16px;">
    <div class="panel-title"><span class="dot"></span>Sauvegarde automatique</div>
    <div class="form-grid">
      <div class="field full">
        <label class="check-row"><input type="checkbox" id="backup-auto" ${p.auto?'checked':''}> Activer la sauvegarde automatique</label>
      </div>
      <div class="field"><label>Fréquence (heures)</label><input id="backup-freq" type="number" min="1" value="${p.frequenceHeures}"></div>
      <div class="field full"><label>Dossier externe (optionnel — clé USB, dossier cloud synchronisé...)</label>
        <input id="backup-dossier" type="text" value="${esc(p.dossierExterne||"")}" placeholder="ex : C:\\Users\\...\\OneDrive\\NyvoraStock-backups">
      </div>
    </div>
    <p style="font-size:12px;color:var(--muted);margin:8px 0 0;">Une copie de chaque sauvegarde y sera automatiquement déposée en plus du dossier <code>backups/</code> local, pour survivre à une panne du disque principal.</p>
    <div class="form-actions" style="justify-content:flex-start;margin-top:16px;">
      <button class="btn btn-primary" id="btn-backup-params-save">${ic('check')}Enregistrer</button>
    </div>
  </div>

  <div class="toolbar">
    <button class="btn btn-primary" id="btn-backup">${ic('archive')}Créer une sauvegarde maintenant</button>
    <div class="spacer"></div>
    ${searchBox("backup-q","Rechercher par nom, date...", window.__backupFilter, {style:"max-width:260px;"})}
  </div>
  <div class="panel" style="padding:0;">
  ${list.length? `<table><thead><tr><th>Fichier</th><th>Date</th><th>Taille</th><th></th></tr></thead><tbody>
    ${list.map(b=>`<tr><td>${esc(b.nom)}</td><td>${b.dateHeure}</td><td>${b.tailleKo} Ko</td>
      <td style="text-align:right;"><button class="btn btn-outline btn-sm" data-restore="${esc(b.nom)}">Restaurer</button></td></tr>`).join("")}
  </tbody></table>`: `<div class="empty">Aucune sauvegarde ne correspond${q? ' à la recherche':' — créez-en une pour commencer'}.</div>`}
  </div>`;
}

// Page d'accueil des Paramètres : une grille de tuiles façon "Paramètres Windows".
// Chaque tuile redirige directement vers sa propre sous-page au clic.
