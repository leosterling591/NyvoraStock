/* NyvoraStock — etat-application
   Etat global partage (state) et chargement initial des donnees.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const state = {
  utilisateur: "admin",
  config:{ nomMagasin:"NyvoraStock", ville:"Yaoundé", telephone:"", seuilAlerteFaible:20, alertesActives:true, sauvegardeAuto:true,
    nomEntreprise:"NyvoraStock", activite:"", adresse:"", email:"", rccm:"", niu:"",
    tauxTVA:19.25, tauxIR:0, logoDataUrl:"", signataireNom:"", signataireFonction:"Directeur Général",
    enteteMode:"formulaire", enteteImageDataUrl:"", enteteHauteurMM:35, enteteNomFichier:"",
    couleurTableEntete:"#8FC24E", couleurTableTexte:"#111111" },
  categories:[],
  fournisseurs:[],
  clients:[],
  produits:[],
  // POINT DE SCALABILITE (voir CORRECTIFS_PERFORMANCE_1M.md) : l'historique complet
  // des mouvements n'est plus jamais charge en memoire du navigateur (a 1 million de
  // mouvements, c'etait ~200 Mo de JSON transferes a CHAQUE connexion). Seuls des
  // agregats (dashboardStats) sont geres ici ; l'historique detaille est recupere a
  // la demande, page par page, via l'API paginee /api/mouvements (voir mouvementView,
  // view_recherche, buildRapportPeriode).
  dashboardStats: {totalMouvements:0, valeurVentesTotal:0, valeurStock:0, valeurVente:0, beneficePotentiel:0, alertesActives:0, totalProduits:0, totalFournisseurs:0},
  alertes:[],
  journal:[],
  comptes: null,
  demandes: null,
  syncValidations: null,
  postesReseau: null,
  licencesPostes: null,
  colonnesDocuments: null,
  licence: null,
  licenceHistorique: null,
};

// Copie par defaut (miroir de COLONNES_DOCUMENTS_DEFAUT cote serveur) utilisee en
// repli avant le premier chargement, et par le bouton "Reinitialiser" de chaque
// type de document dans Parametres -> Entreprise & documents -> Colonnes des tableaux.
const DOC_TYPES = [
  {id:"proforma", label:"Facture proforma"},
  {id:"facture-achat", label:"Facture d'achat"},
  {id:"bordereau", label:"Bordereau de livraison"},
  {id:"garantie", label:"Certificat de garantie"},
];
const COLONNES_CLES = [
  {key:"numero", nomChamp:"N° de ligne"},
  {key:"designation", nomChamp:"Désignation"},
  {key:"quantite", nomChamp:"Quantité"},
  {key:"prixUnitaire", nomChamp:"Prix unitaire"},
  {key:"prixTotal", nomChamp:"Prix total"},
];
const COLONNES_DOC_DEFAUT_JS = {
  "proforma": [
    {key:"numero", label:"N°", visible:true}, {key:"designation", label:"Désignation", visible:true},
    {key:"quantite", label:"Qté", visible:true}, {key:"prixUnitaire", label:"P.U.", visible:true},
    {key:"prixTotal", label:"P.T.", visible:true},
  ],
  "facture-achat": [
    {key:"numero", label:"N°", visible:true}, {key:"designation", label:"Désignation", visible:true},
    {key:"quantite", label:"Qté", visible:true}, {key:"prixUnitaire", label:"P.U. achat", visible:true},
    {key:"prixTotal", label:"P.T.", visible:true},
  ],
  "bordereau": [
    {key:"numero", label:"N°", visible:true}, {key:"designation", label:"Désignation", visible:true},
    {key:"quantite", label:"Quantité livrée", visible:true}, {key:"prixUnitaire", label:"P.U.", visible:false},
    {key:"prixTotal", label:"P.T.", visible:false},
  ],
  "garantie": [
    {key:"numero", label:"N°", visible:true}, {key:"designation", label:"Désignation", visible:true},
    {key:"quantite", label:"Quantité", visible:true}, {key:"prixUnitaire", label:"P.U.", visible:false},
    {key:"prixTotal", label:"P.T.", visible:false},
  ],
};

// BUG CRITIQUE CORRIGE : deux rafraichissements (loadAll) peuvent partir en
// parallele -- ex. l'appel automatique verifierSyncTempsReel (toutes les 4s)
// et le refresh() declenche juste apres la creation d'un produit -- et rien
// ne garantissait que leurs reponses reviennent dans le meme ordre que leurs
// requetes. Si le rafraichissement le plus ANCIEN (donc avec des donnees
// perimees, d'avant la creation) repondait APRES le plus RECENT, il ecrasait
// silencieusement le state avec un instantane obsolete : le produit restait
// bien enregistre en base (confirme au redemarrage) mais disparaissait de
// l'affichage/recherche jusqu'au prochain lancement de l'appli. __loadAllSeq
// identifie a chaque appel la requete la plus recente ; toute reponse plus
// ancienne qui arrive en retard est desormais ignoree au lieu d'ecraser des
// donnees plus fraiches.
let __loadAllSeq = 0;
let __loadAllSeqApplique = 0; // on ne jette une reponse que si une plus recente a DEJA ete appliquee, pas seulement lancee
let __configEntrepriseJeton = null; // config entreprise (~800 Ko : logo + en-tete en base64) chargee une fois par session, plus a chaque synchro
// Logo et image d'en-tete : charges juste apres le premier affichage, l'ouverture de session ne les attend
// plus (seuls Parametres > Entreprise et l'editeur de documents les montrent).
let __configImagesJeton = null;
function chargerImagesConfigEntreprise(jeton){
  return apiGet("/config/entreprise").then(cfg=>{
    if(authToken !== jeton) return;
    Object.assign(state.config, cfg);
    __configImagesJeton = jeton;
    if(route === "documents-editeur") renderDocPreviewOnly();
  });
}
async function configEntrepriseComplete(){
  if(__configImagesJeton !== authToken) await chargerImagesConfigEntreprise(authToken);
  return state.config;
}
async function loadAll(){
  const monSeq = ++__loadAllSeq;
  // Journal (reserve aux Administrateurs, plusieurs centaines de lignes) : seulement quand sa page est affichee.
  const journalPromise = (currentUser.role === "Administrateur" && route === "journal") ? apiGet("/journal") : Promise.resolve(null);
  const jetonSession = authToken;
  const configPromise = __configEntrepriseJeton === jetonSession ? Promise.resolve(null) : apiGet("/config/entreprise?images=0").catch(()=>null);
  const [produits, categories, fournisseurs, dashboardStats, alertes, clients, journal, configEntreprise, colonnesDocuments] = await Promise.all([
    apiGet("/produits"), apiGet("/categories"), apiGet("/fournisseurs"),
    apiGet("/dashboard"), apiGet("/alertes"), apiGet("/clients"), journalPromise,
    configPromise,
    apiGet("/config/colonnes-documents").catch(()=>null),
  ]);
  if(monSeq <= __loadAllSeqApplique) return false;
  __loadAllSeqApplique = monSeq;
  state.produits = produits; state.categories = categories; state.fournisseurs = fournisseurs;
  state.dashboardStats = dashboardStats; state.alertes = alertes; state.clients = clients;
  if(journal) state.journal = journal;
  if(configEntreprise){
    Object.assign(state.config, configEntreprise);
    __configEntrepriseJeton = jetonSession;
    chargerImagesConfigEntreprise(jetonSession).catch(()=>{});
  }
  state.colonnesDocuments = colonnesDocuments || JSON.parse(JSON.stringify(COLONNES_DOC_DEFAUT_JS));
  return true;
}
async function refresh(){
  const applique = await loadAll();
  if(applique) render(); // ne re-rend que si ces donnees ont bien ete appliquees au state (pas une reponse perimee abandonnee)
  return applique;
}

/* =========================================================
   CENTRE DE NOTIFICATIONS
========================================================= */
