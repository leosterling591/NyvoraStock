/* NyvoraStock — initialisation
   Demarrage de l'application (init).

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

let apiUnreachable = false;
let apiErrorHTML = "";
function afficherBandeauStockageTemporaire(){
  if(document.getElementById("bandeauStockageTemp")) return;
  const b = document.createElement("div");
  b.id = "bandeauStockageTemp";
  b.style.cssText = "position:sticky;top:0;left:0;right:0;z-index:99999;background:#FBE7E5;color:#7A2E27;padding:10px 16px;font-size:13px;text-align:center;border-bottom:1px solid #F2C4C0;";
  b.innerHTML = `⚠️ NyvoraStock a été ouvert depuis un dossier temporaire (probablement le ZIP telechargé, sans extraction). Vos données pourraient ne pas être conservées à la fermeture. <strong>Fermez l'application, extrayez d'abord le ZIP dans un dossier fixe (ex: Bureau), puis relancez NyvoraStock.exe depuis ce dossier.</strong>
    <button onclick="document.getElementById('bandeauStockageTemp').remove()" style="margin-left:10px;background:none;border:1px solid #7A2E27;border-radius:4px;padding:2px 8px;cursor:pointer;color:#7A2E27;">Fermer</button>`;
  document.body.prepend(b);
}
async function init(){
  try{
    const controller = new AbortController();
    const timeoutId = setTimeout(()=>controller.abort(), 6000);
    let r;
    try{
      r = await fetch(API_BASE+"/health", {signal: controller.signal});
    }finally{
      clearTimeout(timeoutId);
    }
    if(!r.ok) throw new Error("health check failed");
    try{
      const sante = await r.json();
      if(sante && sante.stockageDeSecoursUtilise){
        afficherBandeauStockageTemporaire();
      }
    }catch(e2){ /* reponse non-JSON : on ignore, pas bloquant */ }
  }catch(e){
    apiUnreachable = true;
    document.getElementById("loginScreen").classList.add("hidden");
    document.getElementById("appRoot").classList.remove("hidden");
    apiErrorHTML = `
    <div class="panel" style="max-width:640px;margin:40px auto;text-align:center;border-color:#F2C4C0;">
      <div style="width:44px;height:44px;border-radius:50%;background:#FBE7E5;color:var(--red-600);display:flex;align-items:center;justify-content:center;margin:0 auto 14px;overflow:hidden;"><span style="width:20px;height:20px;display:inline-flex;flex:none;">${ic('bell')}</span></div>
      <h3 style="margin:0 0 8px;">Impossible de joindre l'API NyvoraStock</h3>
      <p style="color:var(--muted);font-size:13.5px;">Le frontend essaie de contacter <code>${API_BASE}</code> et n'obtient pas de réponse.</p>
      <p style="color:var(--muted);font-size:13.5px;">Lance le serveur avec <code>python server.py</code> dans le dossier de l'application NyvoraStock, puis recharge cette page.</p>
      <button class="btn btn-primary" style="margin-top:8px;" id="btn-api-reessayer">${ic('check')}Réessayer</button>
    </div>`;
    document.getElementById("content").innerHTML = apiErrorHTML;
    document.getElementById("btn-api-reessayer").addEventListener("click", ()=>init());
    renderMenu();
    return;
  }
  apiUnreachable = false;
  try{
    const rl = await fetch(API_BASE + "/licence/etat");
    if(rl.ok){
      const etatLicence = await rl.json();
      if(etatLicence && etatLicence.statut !== "active"){
        showLicenceScreen(etatLicence);
        return;
      }
    }
  }catch(e){ /* verification de licence indisponible : on n'empeche pas l'affichage de la connexion,
                 le serveur re-verifiera de toute facon a chaque appel API protege. */ }
  showLogin();
}
