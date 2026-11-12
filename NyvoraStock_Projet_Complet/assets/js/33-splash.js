/* NyvoraStock — splash
   Ecran de demarrage anime.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const SPLASH_MESSAGES = [
  "NyvoraStock, pour gérer votre stock au quotidien",
  "Suivez vos ventes et vos achats en temps réel",
  "Recevez une alerte dès qu'un produit vient à manquer",
  "Vos données restent en sécurité, stockées en local",
  "Des rapports clairs pour piloter votre activité",
  "Recherche instantanée sur tous vos produits"
];
const SPLASH_AUTO_DURATION = 7500; // ms avant fermeture automatique
const SPLASH_MSG_INTERVAL = 1600;  // ms entre deux messages

function initSplashParticles(){
  const box = document.getElementById("splashParticles");
  if(!box || box.dataset.done) return;
  box.dataset.done = "1";
  const n = 26;
  let html = "";
  for(let i=0;i<n;i++){
    const left = (Math.random()*100).toFixed(1);
    const dur = (14 + Math.random()*16).toFixed(1);
    const delay = (Math.random()*20).toFixed(1);
    const size = (2 + Math.random()*2.5).toFixed(1);
    html += `<span style="left:${left}%;bottom:-10px;width:${size}px;height:${size}px;animation-duration:${dur}s;animation-delay:-${delay}s;"></span>`;
  }
  box.innerHTML = html;
}

const SPLASH_MAX_DURATION = 15000; // ms : filet de sécurité si init() ne se termine jamais

// Les lanceurs ouvrent d'abord assets/demarrage.html et indiquent ici (#demarrage=ms) le temps
// deja passe sur cet ecran pendant le chargement : il est deduit de la duree minimale.
function dureeSplashRestante(){
  const m = location.hash.match(/demarrage=(\d+)/);
  if(!m) return SPLASH_AUTO_DURATION;
  history.replaceState(null, "", location.pathname + location.search);
  return Math.max(0, SPLASH_AUTO_DURATION - parseInt(m[1], 10));
}

function runSplashScreen(readyPromise){
  const splash = document.getElementById("splashScreen");
  const tagline = document.getElementById("splashTagline");
  const bar = document.getElementById("splashProgressBar");
  if(!splash) return;

  initSplashParticles();
  const duree = dureeSplashRestante();

  let msgIndex = 0;
  let dismissed = false;
  let msgTimer = null;
  let progressTimer = null;

  // Lance le remplissage de la barre de progression
  progressTimer = setTimeout(()=>{ bar.style.width = "100%"; }, 60);
  bar.style.transition = `width ${Math.max(duree - 60, 0)}ms linear`;

  // Fait défiler les messages d'accroche
  msgTimer = setInterval(()=>{
    msgIndex = (msgIndex + 1) % SPLASH_MESSAGES.length;
    tagline.classList.add("fade");
    setTimeout(()=>{
      tagline.textContent = SPLASH_MESSAGES[msgIndex];
      tagline.classList.remove("fade");
    }, 180);
  }, SPLASH_MSG_INTERVAL);

  function dismissSplash(){
    if(dismissed) return;
    dismissed = true;
    clearInterval(msgTimer);
    clearTimeout(progressTimer);
    bar.style.transition = "width .25s ease";
    bar.style.width = "100%";
    splash.classList.add("splash-out");
    setTimeout(()=>{ splash.classList.add("hidden"); }, 520);
  }

  // Ferme le splash uniquement quand la durée minimale est écoulée ET que
  // l'application est prête (init() -> écran de connexion déjà rempli, ou
  // écran d'erreur déjà affiché). Sans cela, si init() met plus de 7.5s
  // (serveur distant, réseau lent...), le splash se fermait quand même et
  // laissait apparaître la coquille vide de l'écran de connexion.
  const minDelay = new Promise(resolve=>setTimeout(resolve, duree));
  const safeReady = Promise.resolve(readyPromise).catch(()=>{});
  const safetyNet = new Promise(resolve=>setTimeout(resolve, SPLASH_MAX_DURATION));
  Promise.race([Promise.all([minDelay, safeReady]), safetyNet]).then(dismissSplash);
}

const appReadyPromise = init();
runSplashScreen(appReadyPromise);
