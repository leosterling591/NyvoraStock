/* NyvoraStock — selection-multiple
   Cases a cocher, barre d'actions groupees et suppression en masse.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const selection = {
  produits: new Set(),
  categories: new Set(),
  fournisseurs: new Set(),
  clients: new Set(),
};

function bulkBar(entity, label){
  const n = selection[entity].size;
  if(n===0) return "";
  return `<div class="toolbar" style="background:#FBE7E5;border:1px solid #F2C4C0;border-radius:8px;padding:10px 14px;margin-bottom:14px;">
    <span style="font-size:13px;font-weight:700;color:var(--red-600);">${n} ${translateString(label)} ${translateString("sélectionné(s)")}</span>
    <div class="spacer"></div>
    <button class="btn btn-outline btn-sm" data-bulk-clear="${entity}">${translateString("Annuler la sélection")}</button>
    <button class="btn btn-red btn-sm" data-bulk-delete="${entity}">${ic('trash')}${translateString("Supprimer la sélection")}</button>
  </div>`;
}
function toggleSelectAll(entity, ids, checked){
  if(checked) ids.forEach(id=>selection[entity].add(id));
  else selection[entity].clear();
  render();
}
function toggleSelectOne(entity, id, checked){
  if(checked) selection[entity].add(id);
  else selection[entity].delete(id);
  render();
}
async function bulkDelete(entity, apiPathFn){
  const ids = Array.from(selection[entity]);
  if(!ids.length) return;
  const message = entity==="categories"
    ? (LANG==="en" ? "The products they contain will be deleted along with them." : "Les produits qu'elles contiennent seront supprimés avec.")
    : (LANG==="en" ? "This action cannot be undone." : "Cette action est irréversible.");
  const titreConfirm = entity==="categories"
    ? (LANG==="en" ? `Delete these ${ids.length} categor${ids.length===1?"y":"ies"}?` : `Supprimer ces ${ids.length} catégorie(s) ?`)
    : (LANG==="en" ? `Delete these ${ids.length} item(s)?` : `Supprimer ces ${ids.length} élément(s) ?`);
  if(!(await customConfirm(message, {title:titreConfirm}))) return;
  let erreurs = 0;
  for(const id of ids){
    try{ await apiDelete(apiPathFn(id)); }
    catch(e){ erreurs++; }
  }
  selection[entity].clear();
  toast(erreurs
    ? (LANG==="en" ? `${ids.length-erreurs} deleted, ${erreurs} failed.` : `${ids.length-erreurs} supprimé(s), ${erreurs} en échec.`)
    : (LANG==="en" ? `${ids.length} item(s) deleted.` : `${ids.length} élément(s) supprimé(s).`), erreurs>0);
  await refresh();
}
