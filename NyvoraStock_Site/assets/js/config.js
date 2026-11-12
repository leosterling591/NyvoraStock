/* NyvoraStock — réglages du site vitrine (à adapter avant la mise en ligne). */
window.NYVORA_SITE = {
  version: "1.0",

  // Fichiers proposés au téléchargement : chemin relatif au site, ou lien complet
  // (ex. https://github.com/<compte>/<depot>/releases/download/v1.0/NyvoraStock-Serveur.exe).
  telechargements: {
    serveur: { url: "telechargements/NyvoraStock-Serveur.exe", tailleMo: 53.6 },
    client: { url: "telechargements/NyvoraStock-Client.exe", tailleMo: 53.6 }
  },

  // Contact pour obtenir une licence : laisser vide pour masquer le bouton correspondant.
  // whatsapp au format international, chiffres uniquement (ex. "2376XXXXXXXX").
  contact: { email: "", whatsapp: "" }
};
