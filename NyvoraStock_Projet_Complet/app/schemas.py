"""Modeles Pydantic partages (corps de requetes et de reponses)."""

from pydantic import BaseModel, Field, field_validator
from typing import Dict, List, Optional

from app.core import IA_GEMINI_MODELE_DEFAUT, IA_MODELE_DEFAUT


# ---- Demandes de validation de reconnexion (voir section VALIDATION DE
# RECONNEXION plus haut). A la difference des autres endpoints /api/horsligne/*
# (toujours locaux), ceux-ci sont concus pour etre appeles a DISTANCE par un
# Poste Client (via _url_distante) : ils s'executent normalement sur la
# machine qui les recoit, ce qui est justement le Poste Serveur puisque
# c'est lui que le Client appelle explicitement. ----
class DemandeValidationIn(BaseModel):
    poste: str
    utilisateur: Optional[str] = None
    nbOperations: int
    resume: str = ""
    # Detail individuel des modifications (voir _details_outbox() cote Poste
    # Client) : une entree par operation, affichee integralement par
    # l'administrateur dans Gestion des comptes (voir view_comptes() cote
    # frontend.html) au lieu du seul resume agrege ci-dessus. Optionnel pour
    # rester compatible avec un ancien Poste Client pas encore reconstruit.
    details: List[dict] = []


class LoginIn(BaseModel):
    username: str
    password: str


class LicenceActivationIn(BaseModel):
    cle: str


class LicencePosteActivationIn(BaseModel):
    cle: str
    empreinte: str = Field(pattern=r"^[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}$")


class CompteIn(BaseModel):
    username: str
    password: str
    role: str = "Opérateur"
    email: str = ""


class CompteUpdateIn(BaseModel):
    password: Optional[str] = None
    role: Optional[str] = None
    email: Optional[str] = None


class ChangePasswordIn(BaseModel):
    oldPassword: str
    newPassword: str


class RegisterEnvoyerCodeIn(BaseModel):
    username: str
    email: str
    password: str
    role: str = "Opérateur"


class RegisterConfirmerIn(BaseModel):
    username: str
    code: str


class ForgotEnvoyerCodeIn(BaseModel):
    username: str
    email: str


class ForgotConfirmerIn(BaseModel):
    username: str
    code: str
    newPassword: str


class DemandeRejetIn(BaseModel):
    motif: Optional[str] = None


class ProduitIn(BaseModel):
    nom: str
    categorie: str
    fournisseur: str = ""
    quantite: int = 0
    prixAchat: float = 0
    prixVente: float = 0
    quantiteMin: int = 0
    quantiteMax: int = 0
    forcer: bool = False
    version: Optional[int] = None  # verrou optimiste : version lue par le client avant modif (voir /api/produits/{id} PUT)

    @field_validator("nom")
    @classmethod
    def nom_non_vide(cls, v):
        if not v or not v.strip():
            raise ValueError("Le nom du produit est requis.")
        return v

    @field_validator("quantite", "quantiteMin", "quantiteMax")
    @classmethod
    def quantites_non_negatives(cls, v):
        if v < 0:
            raise ValueError("Les quantités ne peuvent pas être négatives.")
        return v

    @field_validator("prixAchat", "prixVente")
    @classmethod
    def prix_non_negatifs(cls, v):
        if v < 0:
            raise ValueError("Les prix ne peuvent pas être négatifs.")
        return v


class CategorieIn(BaseModel):
    nom: str
    description: str = ""

    @field_validator("nom")
    @classmethod
    def nom_non_vide(cls, v):
        if not v or not v.strip():
            raise ValueError("Le nom de la catégorie est requis.")
        return v


class FournisseurIn(BaseModel):
    nom: str
    telephone: str = ""
    email: str = ""
    adresse: str = ""
    ville: str = ""

    @field_validator("nom")
    @classmethod
    def nom_non_vide(cls, v):
        if not v or not v.strip():
            raise ValueError("Le nom du fournisseur est requis.")
        return v


class ProduitFournisseurIn(BaseModel):
    nom: str
    quantite: int = 1
    prixUnitaire: float = 0


class MouvementIn(BaseModel):
    type: str          # "ENTREE" ou "SORTIE"
    produitId: int
    quantite: int
    fournisseur: str = ""
    coutTotal: float = 0
    motif: str = ""
    forcer: bool = False

    @field_validator("quantite")
    @classmethod
    def quantite_strictement_positive(cls, v):
        # BUG CRITIQUE CORRIGE : une quantite negative ou nulle permettait de contourner
        # entierement la logique de stock. Exemple reel reproduit : un mouvement ENTREE
        # avec quantite=-50 faisait BAISSER le stock (au lieu de l'augmenter) et rendait
        # le stock negatif sans jamais passer par la verification "stock insuffisant" ;
        # symetriquement, une SORTIE avec quantite negative AUGMENTAIT le stock. La
        # quantite d'un mouvement doit toujours etre strictement positive ; c'est le
        # champ "type" (ENTREE/SORTIE) qui determine le sens, jamais le signe du nombre.
        if v <= 0:
            raise ValueError("La quantité d'un mouvement de stock doit être supérieure à zéro.")
        return v


class ClientIn(BaseModel):
    nom: str
    type: str = "Client"
    siege: str = ""
    boitePostale: str = ""
    rccm: str = ""
    niu: str = ""
    contribuable: str = ""
    telephone: str = ""
    email: str = ""
    web: str = ""

    @field_validator("nom")
    @classmethod
    def nom_non_vide(cls, v):
        if not v or not v.strip():
            raise ValueError("Le nom du client est requis.")
        return v


class ProduitClientIn(BaseModel):
    nom: str
    quantite: int = 1
    montant: float
    montantPaye: float = 0

    @field_validator("nom")
    @classmethod
    def nom_non_vide(cls, v):
        if not v or not v.strip():
            raise ValueError("Le nom du produit est requis.")
        return v

    @field_validator("quantite")
    @classmethod
    def quantite_positive(cls, v):
        if v <= 0:
            raise ValueError("La quantité doit être supérieure à zéro.")
        return v

    @field_validator("montant", "montantPaye")
    @classmethod
    def montants_non_negatifs(cls, v):
        if v < 0:
            raise ValueError("Les montants ne peuvent pas être négatifs.")
        return v


class PaiementIn(BaseModel):
    produitNom: str
    montant: float
    index: Optional[int] = None  # index precis de la ligne dans le panier du client (prioritaire sur produitNom)

    @field_validator("montant")
    @classmethod
    def montant_positif(cls, v):
        if v <= 0:
            raise ValueError("Le montant du paiement doit être supérieur à zéro.")
        return v


class ParametresSauvegardeIn(BaseModel):
    auto: bool = False
    frequenceHeures: int = 24
    dossierExterne: str = ""


class RestaurationIn(BaseModel):
    fichier: str


class ConfigEntrepriseIn(BaseModel):
    nomEntreprise: str = "NyvoraStock"
    activite: str = ""
    adresse: str = ""
    ville: str = "Yaoundé"
    telephone: str = ""
    email: str = ""
    rccm: str = ""
    niu: str = ""
    tauxTVA: float = 19.25
    tauxIR: float = 0.0
    logoDataUrl: str = ""
    signataireNom: str = ""
    signataireFonction: str = "Directeur Général"
    enteteMode: str = "formulaire"
    enteteImageDataUrl: str = ""
    enteteHauteurMM: float = 35.0
    enteteNomFichier: str = ""
    couleurTableEntete: str = "#8FC24E"
    couleurTableTexte: str = "#111111"


class ColonneDocIn(BaseModel):
    key: str
    label: str
    visible: bool = True


class EnteteApercuIn(BaseModel):
    fileDataUrl: str
    filename: str = ""


class EnteteImporteIn(BaseModel):
    imageDataUrl: str       # image pleine page (PNG base64) renvoyee par l'apercu
    hauteurMM: float = 35.0
    nomFichier: str = ""


class EmailSettingsIn(BaseModel):
    actif: bool = False
    emailEntreprise: str = ""
    nomExpediteur: str = "NyvoraStock"
    replyTo: str = ""
    signature: str = ""
    notifierStockFaible: bool = True
    notifierNouveauClient: bool = False
    notifierNouveauFournisseur: bool = False
    notifierAchat: bool = False
    notifierMotDePasse: bool = True
    notifierNouveauProduit: bool = True
    notifProduitsDestinataires: str = ""
    rapportsAutoActif: bool = False
    rapportsFrequence: str = "quotidien"
    rapportsHeure: str = "07:00"
    rapportsDestinataires: str = ""
    rapportsInclureProduits: bool = True
    rapportsInclureClients: bool = True
    rapportsInclureMouvements: bool = True


# ---- Editeur de mise en page des documents (positionnement libre des blocs) ----

class MiseEnPageBlocIn(BaseModel):
    x: Optional[float] = None
    y: Optional[float] = None
    largeur: Optional[float] = None
    taille: Optional[float] = None
    gras: Optional[bool] = None
    souligne: Optional[bool] = None
    couleur: Optional[str] = None
    align: Optional[str] = None
    visible: Optional[bool] = None


class MiseEnPageLibreIn(BaseModel):
    id: Optional[str] = None
    texte: str = ""
    x: float = 10
    y: float = 10
    largeur: float = 80
    taille: float = 9
    gras: bool = False
    souligne: bool = False
    couleur: str = "#333333"
    align: str = "left"


class MiseEnPageZoneIn(BaseModel):
    hauteurMM: Optional[float] = None
    blocs: Dict[str, MiseEnPageBlocIn] = {}
    libres: List[MiseEnPageLibreIn] = []


class MiseEnPageBandeauIn(BaseModel):
    hauteurMM: Optional[float] = None
    couleur: Optional[str] = None
    opacite: Optional[float] = None
    actif: Optional[bool] = None


class MiseEnPageIn(BaseModel):
    entete: MiseEnPageZoneIn = MiseEnPageZoneIn()
    pied: MiseEnPageZoneIn = MiseEnPageZoneIn()
    bandeau: MiseEnPageBandeauIn = MiseEnPageBandeauIn()


class EmailEnvoiIn(BaseModel):
    destinataire: str
    sujet: str
    corps: str
    estReponse: bool = False


class IASettingsIn(BaseModel):
    actif: bool = False
    fournisseur: str = "gemini"
    modele: str = IA_MODELE_DEFAUT
    apiKey: Optional[str] = None
    geminiApiKey: Optional[str] = None
    geminiModele: str = IA_GEMINI_MODELE_DEFAUT


class IAAnalyseIn(BaseModel):
    langue: str = "fr"


# ---------------------------------------------------------------
# CHATBOT IA — synchronisé en direct avec les données du système
# ---------------------------------------------------------------
class IAChatMessageIn(BaseModel):
    role: str
    contenu: str


class IAChatIn(BaseModel):
    message: str
    historique: List[IAChatMessageIn] = []
    conversationId: Optional[int] = None
    langue: str = "fr"


class IAConvRenommerIn(BaseModel):
    titre: str
