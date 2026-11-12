/* NyvoraStock — recherche-rapide
   Palette de recherche rapide.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function ouvrirRechercheRapide(){
  route = "recherche";
  render();
  requestAnimationFrame(()=>{
    const i = document.getElementById("rq-input");
    if(i){ i.focus(); i.select(); }
  });
}
document.getElementById("btn-quick-search").addEventListener("click", ouvrirRechercheRapide);
document.addEventListener("keydown", e=>{
  const k = e.key.toLowerCase();
  if((e.ctrlKey || e.metaKey) && k==="k"){
    e.preventDefault();
    if(document.getElementById("appRoot") && !document.getElementById("appRoot").classList.contains("hidden")) ouvrirRechercheRapide();
  }
});
document.getElementById("menuToggle").innerHTML = ic('menu') || '☰';
document.getElementById("menuToggle").addEventListener("click", openSidebarMobile);
document.getElementById("sidebarBackdrop").addEventListener("click", closeSidebarMobile);
document.getElementById("btn-notif").addEventListener("click", (e)=>{ e.stopPropagation(); toggleNotifDropdown(); });
document.addEventListener("click", (e)=>{
  const dd = document.getElementById("notif-dropdown");
  if(dd && !dd.classList.contains("hidden") && !dd.contains(e.target) && e.target.id!=="btn-notif" && !document.getElementById("btn-notif").contains(e.target)){
    dd.classList.add("hidden");
  }
});
rafraichirCompteurNotifications();
setInterval(rafraichirCompteurNotifications, 20000);

/* =========================================================
   SYNCHRONISATION TEMPS REEL AVEC LA BASE SQLITE
   Interroge periodiquement le serveur pour savoir si des donnees ont
   change (creation/modification/suppression d'un produit, d'une vente...),
   qu'elles viennent de cet appareil ou d'un autre poste connecte a la
   meme base. Des qu'un changement est detecte, l'affichage se recharge
   automatiquement, sans action de l'utilisateur.
========================================================= */
