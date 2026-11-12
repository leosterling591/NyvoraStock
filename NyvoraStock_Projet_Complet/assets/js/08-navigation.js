/* NyvoraStock — navigation
   Menu lateral, routes, theme clair/sombre.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

// Centre Email (boite de reception) masque a la demande du client ; l'envoi d'emails et Parametres > Centre Email restent actifs.
const CENTRE_EMAIL_VISIBLE = false;

const NAV = [
  {id:"dashboard", label:"Tableau de bord", icon:"grid"},
  {id:"clients", label:"Clients", icon:"users", sub:[
    {id:"clients", label:"Liste des clients"},
    {id:"clients-add", label:"Ajouter un client"},
    {id:"clients-hist", label:"Historique des achats"},
  ]},
  {id:"produits", label:"Gestion des produits", icon:"box"},
  {id:"categories", label:"Gestion des catégories", icon:"tag"},
  {id:"fournisseurs", label:"Gestion des fournisseurs", icon:"truck"},
  {id:"entree", label:"Entrée de stock", icon:"plus"},
  {id:"sortie", label:"Sortie de stock", icon:"minus"},
  {id:"recherche", label:"Recherche rapide", icon:"search"},
  {id:"alertes", label:"Alertes", icon:"bell"},
  {id:"previsions", label:"Prévisions de réappro.", icon:"trend"},
  {id:"assistant-ia", label:"Assistant IA", icon:"chat"},
  {id:"statistiques", label:"Statistiques", icon:"chart", adminOnly:true},
  {id:"rapports", label:"Rapports", icon:"file"},
  {id:"export", label:"Export CSV", icon:"download"},
  {id:"journal", label:"Journal d'activités", icon:"clock", adminOnly:true},
  {id:"sauvegardes", label:"Sauvegardes", icon:"archive", adminOnly:true},
  {id:"parametres", label:"Paramètres", icon:"settings", adminOnly:true},
  {id:"documents", label:"Documents commerciaux", icon:"doc"},
  {id:"email", label:"Centre Email", icon:"mail", adminOnly:true, masque:!CENTRE_EMAIL_VISIBLE},
  {id:"comptes", label:"Gestion des comptes", icon:"users", adminOnly:true},
];

// Routes reservees aux Administrateurs : un Operateur ne doit jamais pouvoir
// les afficher, meme en forcant la variable "route" (ex. via la console).
// Cette liste est verifiee de maniere centralisee dans render().
const ADMIN_ONLY_ROUTES = [
  "statistiques", "journal", "sauvegardes",
  "parametres", "parametres-general", "parametres-entreprise", "parametres-apparence",
  "parametres-email", "parametres-ia", "parametres-mise-en-page", "parametres-licence",
  "email", "comptes",
];
function estRouteReservee(r){
  return currentUser.role !== "Administrateur" && ADMIN_ONLY_ROUTES.includes(r);
}

let route = "dashboard";
let openSection = "clients";

/* =========================================================
   APPARENCE (mode clair / sombre)
========================================================= */
function getTheme(){
  try{ return localStorage.getItem("gestock_theme") || "clair"; }catch(e){ return "clair"; }
}
function applyTheme(theme){
  const t = theme==="sombre" ? "sombre" : "clair";
  document.documentElement.setAttribute("data-theme", t==="sombre" ? "dark" : "light");
  try{ localStorage.setItem("gestock_theme", t); }catch(e){}
  const bascule = document.getElementById("themeToggle");
  if(bascule){
    bascule.setAttribute("aria-checked", t==="sombre" ? "true" : "false");
    bascule.title = t==="sombre" ? "Passer en mode clair" : "Passer en mode sombre";
  }
}
function setTheme(theme){
  applyTheme(theme);
  if(route==="parametres-apparence") render();
}
applyTheme(getTheme());

// Interrupteur de la barre du haut : le nouveau theme se devoile en cercle a partir de l'interrupteur.
function basculerTheme(e){
  const suivant = document.documentElement.getAttribute("data-theme")==="dark" ? "clair" : "sombre";
  if(!document.startViewTransition || window.matchMedia("(prefers-reduced-motion: reduce)").matches){
    setTheme(suivant);
    return;
  }
  const r = e.currentTarget.getBoundingClientRect();
  const x = r.left + r.width/2, y = r.top + r.height/2;
  const rayon = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const racine = document.documentElement;
  racine.classList.add("bascule-theme");
  const transition = document.startViewTransition(()=>setTheme(suivant));
  transition.ready.then(()=>{
    racine.animate(
      {clipPath:[`circle(0px at ${x}px ${y}px)`, `circle(${rayon}px at ${x}px ${y}px)`]},
      {duration:550, easing:"cubic-bezier(.4,0,.2,1)", pseudoElement:"::view-transition-new(root)"}
    );
  }).catch(()=>{});
  const terminer = ()=>racine.classList.remove("bascule-theme");
  transition.finished.then(terminer, terminer);
}
document.getElementById("themeToggle")?.addEventListener("click", basculerTheme);

// Navigation utilisée par les tuiles et le lien "Retour" de la page Paramètres.
function navigateSettings(r){
  route = r;
  render();
}

function openSidebarMobile(){
  document.getElementById("sidebarEl")?.classList.add("open");
  document.getElementById("sidebarBackdrop")?.classList.add("open");
}
function closeSidebarMobile(){
  document.getElementById("sidebarEl")?.classList.remove("open");
  document.getElementById("sidebarBackdrop")?.classList.remove("open");
}

function renderMenu(){
  const el = document.getElementById("menu");
  const items = NAV.filter(item => !item.masque && (!item.adminOnly || currentUser.role === "Administrateur"));
  el.innerHTML = items.map(item=>{
    if(item.sub){
      const isOpen = openSection===item.id;
      const activeParent = item.sub.some(s=>s.id===route);
      return `
      <div class="nav-item ${activeParent && !isOpen ? 'active':''}" data-toggle="${item.id}">
        ${ic(item.icon)}<span>${item.label}</span>
        ${item.tag?`<span class="tag">${item.tag}</span>`:`<span class="chev" style="transform:rotate(${isOpen?90:0}deg)">${ic('chev')}</span>`}
      </div>
      <div class="submenu ${isOpen?'':'hidden'}">
        ${item.sub.map(s=>`<div class="nav-item ${route===s.id?'active':''}" data-route="${s.id}">${s.label}</div>`).join("")}
      </div>`;
    }
    const isActive = item.id==="parametres" ? route.startsWith("parametres") : route===item.id;
    return `<div class="nav-item ${isActive?'active':''}" data-route="${item.id}">${ic(item.icon)}<span>${item.label}</span></div>`;
  }).join("") + `<div style="height:1px;background:rgba(255,255,255,.08);margin:10px 6px;"></div>
  <div class="nav-item" data-route="deconnexion">${ic('logout')}<span>Déconnexion</span></div>`;

  el.querySelectorAll("[data-route]").forEach(n=>n.addEventListener("click", ()=>{
    const r = n.getAttribute("data-route");
    if(r==="deconnexion"){ doLogout(); return; }
    route = r;
    if(["clients","clients-add","clients-hist"].includes(r)) openSection="clients";
    closeSidebarMobile();
    render();
  }));
  el.querySelectorAll("[data-toggle]").forEach(n=>n.addEventListener("click", ()=>{
    const t = n.getAttribute("data-toggle");
    openSection = (openSection===t)? null : t;
    renderMenu();
  }));
}

/* =========================================================
   HELPERS UI
========================================================= */
