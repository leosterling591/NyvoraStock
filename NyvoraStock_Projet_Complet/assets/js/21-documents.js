/* NyvoraStock — documents
   Documents commerciaux et montant en toutes lettres.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const DOC_LABELS = {
  proforma: {title:"Facture proforma", tab:"Facture Proforma", needsClient:true, filename:"facture_proforma.pdf", prixChamp:"prixVente", afficherTotaux:true, clientBlockLabel:"DOIT", toggleDetail:true},
  "facture-achat": {title:"Facture d'achat", tab:"Facture d'Achat", needsClient:true, clientLabel:"Fournisseur", filename:"facture_achat.pdf", prixChamp:"prixAchat", afficherTotaux:true, clientBlockLabel:"DOIT", toggleDetail:true},
  bordereau: {title:"Bordereau de livraison", tab:"Bordereau de Livraison", needsClient:true, filename:"bordereau_livraison.pdf", prixChamp:"prixVente", afficherTotaux:false, clientBlockLabel:"DOIT"},
  garantie: {title:"Certificat de garantie", tab:"Certificat de Garantie", needsClient:true, filename:"certificat_garantie.pdf", prixChamp:"prixVente", afficherTotaux:false, clientBlockLabel:"INFORMATION CLIENT"},
};
const DOC_ORDER = ["proforma", "facture-achat", "bordereau", "garantie"];

function view_documents(){
  return `
  <div class="page-title">Documents commerciaux</div>
  <div class="page-sub">Générez un vrai PDF téléchargeable, avec plusieurs lignes d'articles, aperçu en direct et numérotation automatique.</div>
  <div class="grid2">
    <div class="panel"><div class="panel-title"><span class="dot"></span>Facture proforma</div><p style="font-size:13px;color:var(--muted);">Devis pour un client avant commande.</p><button class="btn btn-outline" data-doc="proforma">${ic('doc')}Créer</button></div>
    <div class="panel"><div class="panel-title"><span class="dot"></span>Bordereau de livraison</div><p style="font-size:13px;color:var(--muted);">Accompagne une livraison de marchandise.</p><button class="btn btn-outline" data-doc="bordereau">${ic('doc')}Créer</button></div>
    <div class="panel"><div class="panel-title"><span class="dot"></span>Facture d'achat</div><p style="font-size:13px;color:var(--muted);">Justificatif d'achat fournisseur.</p><button class="btn btn-outline" data-doc="facture-achat">${ic('doc')}Créer</button></div>
    <div class="panel"><div class="panel-title"><span class="dot"></span>Certificat de garantie</div><p style="font-size:13px;color:var(--muted);">Garantie remise au client.</p><button class="btn btn-outline" data-doc="garantie">${ic('doc')}Créer</button></div>
  </div>`;
}

/* =========================================================
   EDITEUR DE DOCUMENT (formulaire + apercu en direct, split-screen)
========================================================= */
function nombreEnLettresFr(n){
  const UNITES = ["", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
    "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", "dix-neuf"];
  const DIZAINES = ["", "", "vingt", "trente", "quarante", "cinquante", "soixante", "", "quatre-vingt", ""];
  function deuxChiffres(reste){
    if(reste===0) return "";
    if(reste<20) return UNITES[reste];
    const d = Math.floor(reste/10), u = reste%10;
    if(d===7){ if(u===0) return "soixante-dix"; if(u===1) return "soixante et onze"; return "soixante-"+UNITES[10+u]; }
    if(d===9){ return "quatre-vingt-"+UNITES[10+u]; }
    const dz = DIZAINES[d];
    if(u===0) return dz + (d===8 ? "s" : "");
    if(u===1 && d!==8) return dz + " et un";
    return dz + "-" + UNITES[u];
  }
  function troisChiffres(n){
    if(n===0) return "";
    let mots = [];
    const centaines = Math.floor(n/100), reste = n%100;
    if(centaines>0){
      if(centaines===1) mots.push("cent");
      else mots.push(UNITES[centaines] + " cent" + (reste===0 ? "s" : ""));
    }
    if(reste>0) mots.push(deuxChiffres(reste));
    return mots.join(" ");
  }
  n = Math.round(n);
  if(n===0) return "zéro";
  const negatif = n<0; n = Math.abs(n);
  let parties = [];
  const millions = Math.floor(n/1000000), resteApresMillions = n%1000000;
  const milliers = Math.floor(resteApresMillions/1000), unites = resteApresMillions%1000;
  if(millions>0) parties.push(millions===1 ? "un million" : troisChiffres(millions)+" millions");
  if(milliers>0) parties.push(milliers===1 ? "mille" : troisChiffres(milliers)+" mille");
  if(unites>0 || parties.length===0) parties.push(troisChiffres(unites));
  return (negatif?"moins ":"") + parties.filter(Boolean).join(" ");
}
function montantLettresFcfa(n){
  const texte = nombreEnLettresFr(n);
  return (texte.charAt(0).toUpperCase()+texte.slice(1)) + " francs CFA";
}

function ouvrirEditeurDocument(kind){
  window.__docEditor = {
    kind,
    client: "",
    clientAdresse: "",
    clientSiege: "", clientBoitePostale: "", clientRccm: "", clientNiu: "",
    clientContribuable: "", clientTelephone: "", clientEmail: "", clientWeb: "",
    infosOpen: false,
    date: new Date().toISOString().slice(0,10),
    dureeGarantie: "12 mois",
    detailTvaIr: false,
    lignes: [{designation:"", quantite:1, prixUnitaire:0}],
  };
  route = "documents-editeur";
  render();
}

/* =========================================================
   EDITEUR DE MISE EN PAGE DES DOCUMENTS (glisser-deposer des blocs)
========================================================= */
window.__mep = window.__mep || null;       // derniere version chargee/enregistree depuis le serveur
window.__mepData = window.__mepData || null; // copie de travail modifiee par l'utilisateur (avant enregistrement)
window.__mepType = window.__mepType || "proforma"; // type de document en cours d'edition (mise en page independante par type)
window.__mepZone = window.__mepZone || "entete";
window.__mepSelection = window.__mepSelection || null; // {kind:'bloc'|'libre', id}
