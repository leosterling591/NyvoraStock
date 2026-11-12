/* NyvoraStock — api-client
   Adresse du serveur, jeton de session et appels HTTP (api/apiGet/apiPost...).

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function getServerHost(){
  try{
    const enregistree = localStorage.getItem("gestock_server_host");
    if(enregistree) return enregistree;
  }catch(e){ /* localStorage indisponible : on continue avec la detection automatique */ }
  // Aucune adresse enregistree manuellement -> on utilise par defaut l'adresse
  // depuis laquelle CETTE page a ete chargee (location.host). Sur un Poste
  // Client reseau, la page est servie directement par le Poste Serveur
  // (ex: http://11.11.11.190:8000/), donc location.host EST deja la bonne
  // adresse : ca marche "out of the box" sans configuration manuelle dans
  // Parametres -> General, meme sur un tout nouveau poste client.
  if(location.host && location.protocol.startsWith("http")){
    return location.host;
  }
  // Repli final (ex: page ouverte en double-clic depuis un fichier local,
  // ou serveur et frontend sur le meme PC) : on suppose un serveur local.
  return "localhost:8000";
}
function setServerHost(host){
  host = (host||"").trim().replace(/\/+$/,"").replace(/^https?:\/\//,"");
  try{
    if(!host){
      // Champ laisse vide -> on efface l'override manuel pour repasser
      // en detection automatique (voir getServerHost()), au lieu de figer
      // "localhost:8000" en dur (ce qui cassait la detection reseau).
      localStorage.removeItem("gestock_server_host");
    }else{
      localStorage.setItem("gestock_server_host", host);
    }
  }catch(e){ /* localStorage indisponible : rien a faire de plus */ }
}
let API_BASE = "http://" + getServerHost() + "/api";
let apiOnline = false;
let authToken = null;
let currentUser = {username:"", role:""};
// Poste Client : reponse "local" = copie de ce poste, servie pendant une coupure avec le Poste
// Serveur. Des que le Serveur repond a nouveau, l'affichage est recharge depuis lui.
let __donneesLocalesAffichees = false;
let __rechargementApresCoupure = -Infinity;

async function api(path, options){
  const headers = Object.assign({"Content-Type":"application/json"}, authToken? {"Authorization":"Bearer "+authToken} : {});
  // On transmet la langue active en query string sur CHAQUE requete (GET comme
  // POST/PUT) : certains endpoints (notifications, alertes, IA...) generent du
  // texte cote serveur avec des donnees variables (nom de produit, montant...)
  // qu'un dictionnaire cote client ne peut pas traduire a la volee -- le
  // serveur a besoin de savoir dans quelle langue repondre.
  const sep = path.includes("?") ? "&" : "?";
  const url = `${path}${sep}langue=${LANG}`;
  const res = await fetch(API_BASE + url, Object.assign({headers}, options||{}));
  const source = res.headers.get("X-Nyvora-Source");
  if(source === "local") __donneesLocalesAffichees = true;
  else if(source === "serveur" && __donneesLocalesAffichees && authToken && performance.now() - __rechargementApresCoupure > 5000){
    __donneesLocalesAffichees = false;
    __rechargementApresCoupure = performance.now();
    setTimeout(()=>{ refresh().catch(()=>{}); }, 0);
  }
  if(res.status===401){
    authToken = null;
    showLogin("Session expirée. Merci de vous reconnecter.");
    throw new Error("Session expirée.");
  }
  if(res.status===402){
    let data = {};
    try{ data = await res.json(); }catch(e){}
    authToken = null;
    showLicenceScreen(data.licence, data);
    throw new Error(data.detail || "Licence NyvoraStock absente ou expirée.");
  }
  if(!res.ok){
    let msg = "Erreur serveur";
    try{ msg = (await res.json()).detail || msg; }catch(e){}
    throw new Error(msg);
  }
  if(res.status===204) return null;
  return res.json();
}
const apiGet = (p)=>api(p);
const apiPost = (p,body)=>api(p,{method:"POST", body:JSON.stringify(body)});
const apiPut = (p,body)=>api(p,{method:"PUT", body:JSON.stringify(body)});
const apiDelete = (p)=>api(p,{method:"DELETE"});

async function apiDownloadPost(path, body, filename){
  const headers = Object.assign({"Content-Type":"application/json"}, authToken? {"Authorization":"Bearer "+authToken} : {});
  const res = await fetch(API_BASE + path, {method:"POST", headers, body: JSON.stringify(body)});
  if(res.status===401){ authToken=null; showLogin("Session expirée. Merci de vous reconnecter."); throw new Error("Session expirée."); }
  if(res.status===402){ let d={}; try{ d = await res.json(); }catch(e){} authToken=null; showLicenceScreen(d.licence, d); throw new Error(d.detail || "Licence NyvoraStock absente ou expirée."); }
  if(!res.ok){
    let msg = "Erreur lors de la génération du document";
    try{ msg = (await res.json()).detail || msg; }catch(e){}
    throw new Error(msg);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  URL.revokeObjectURL(url);
}

// Comme apiDownloadPost, mais ouvre le PDF dans un nouvel onglet au lieu de le
// telecharger : sert a l'aperçu "rendu professionnel reel" de l'editeur de
// mise en page (deuxieme interface qui montre le resultat final).
async function apiOpenPost(path, body){
  const headers = Object.assign({"Content-Type":"application/json"}, authToken? {"Authorization":"Bearer "+authToken} : {});
  const res = await fetch(API_BASE + path, {method:"POST", headers, body: JSON.stringify(body)});
  if(res.status===401){ authToken=null; showLogin("Session expirée. Merci de vous reconnecter."); throw new Error("Session expirée."); }
  if(!res.ok){
    let msg = "Erreur lors de la génération de l'aperçu";
    try{ msg = (await res.json()).detail || msg; }catch(e){}
    throw new Error(msg);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  window.open(url, "_blank");
  setTimeout(()=>URL.revokeObjectURL(url), 60000);
}

/* =========================================================
   ETAT (miroir local des donnees servies par l'API)
========================================================= */
