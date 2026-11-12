/* NyvoraStock — email
   Centre email : boite de reception, parametres, redaction.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

function view_email(){
  return `
  <div class="page-title" style="display:flex;align-items:center;gap:8px;"><span style="width:22px;height:22px;display:inline-flex;flex:none;">${ic('mail')}</span> Centre Email</div>
  <div class="page-sub">Boîte de réception réelle (IMAP) et envoi (SMTP) — messagerie professionnelle connectée.</div>
  <div id="email-tab-content">${view_email_inbox()}</div>`;
}

function emailInitiales(nom){
  const propre = (nom||"").replace(/<.*?>/g,"").trim();
  const mots = propre.split(/\s+/).filter(Boolean);
  if(mots.length===0) return "?";
  if(mots.length===1) return mots[0].slice(0,2).toUpperCase();
  return (mots[0][0]+mots[1][0]).toUpperCase();
}
const EMAIL_AVATAR_COLORS = ["#1D5FA3","#12805F","#B9790C","#6D3FC0","#C23B34","#2777C4"];
function emailCouleurAvatar(nom){
  let h=0; for(const c of (nom||"")) h = (h*31 + c.charCodeAt(0)) >>> 0;
  return EMAIL_AVATAR_COLORS[h % EMAIL_AVATAR_COLORS.length];
}
function emailNomCourt(de){
  const m = (de||"").match(/^"?([^"<]+)"?\s*</);
  return (m? m[1] : de).trim();
}

function view_email_inbox(){
  const s = window.__emailSettings;
  if(s && !s.imapHost){
    return `<div class="panel"><div class="empty">${ic('mail')}<div>Aucun serveur IMAP configuré. Rendez-vous dans <b>Paramètres → Centre Email</b> pour connecter votre messagerie.</div></div></div>`;
  }
  return `
  <div class="email-toolbar">
    <button class="btn btn-primary" id="btn-email-compose">${ic('plus')}Nouveau message</button>
    <button class="btn btn-outline" id="btn-email-refresh">${ic('archive')}Actualiser</button>
    <div class="spacer"></div>
  </div>
  <div class="panel" style="padding:0;overflow:hidden;" id="email-inbox-panel">
    <div>${loadingBlockHTML("Chargement de la boîte de réception...")}</div>
  </div>`;
}

function view_email_settings(){
  const s = window.__emailSettings || {
    actif:false, emailEntreprise:"", nomExpediteur:"NyvoraStock", replyTo:"", signature:"",
    notifierStockFaible:true, notifierNouveauClient:false, notifierNouveauFournisseur:false,
    notifierAchat:false, notifierMotDePasse:true,
    notifierNouveauProduit:true, notifProduitsDestinataires:"",
    rapportsAutoActif:false, rapportsFrequence:"quotidien", rapportsHeure:"07:00", rapportsDestinataires:"",
    rapportsInclureProduits:true, rapportsInclureClients:true, rapportsInclureMouvements:true,
  };
  return `
  <div class="panel" style="max-width:720px;">
    <div class="panel-title" style="display:flex;align-items:center;justify-content:space-between;">
      <span><span class="dot"></span>Compte email de l'entreprise</span>
      <span class="email-status-badge ${s.actif?'on':'off'}">${s.actif?'● Actif':'○ Inactif'}</span>
    </div>
    <p style="font-size:12.5px;color:var(--muted);margin:0 0 12px;">Les emails de NyvoraStock sont envoyés et reçus depuis le compte <strong>nyvorastock@gmail.com</strong>, déjà configuré. Choisissez simplement ci-dessous d'activer l'envoi et ce qui doit être envoyé.</p>
    <div class="form-grid">
      <div class="field"><label>Activer le centre email</label>
        <select id="em-actif"><option value="1" ${s.actif?'selected':''}>Activé</option><option value="0" ${!s.actif?'selected':''}>Désactivé</option></select>
      </div>
      <div class="field"><label>Email de l'entreprise (affiché aux destinataires)</label><input id="em-email" type="text" value="${esc(s.emailEntreprise)}" placeholder="contact@entreprise.com"></div>
      <div class="field"><label>Nom d'expéditeur</label><input id="em-nom" type="text" value="${esc(s.nomExpediteur)}"></div>
      <div class="field"><label>Répondre à (optionnel)</label><input id="em-replyto" type="text" value="${esc(s.replyTo)}"></div>
      <div class="field full"><label>Signature</label><textarea id="em-signature" rows="3" style="width:100%;border:1px solid var(--border);border-radius:8px;padding:8px 10px;font-family:inherit;font-size:13px;">${esc(s.signature)}</textarea></div>
    </div>
  </div>

  <div class="panel" style="max-width:720px;">
    <div class="panel-title"><span class="dot"></span>Emails automatiques</div>
    <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
      <label class="check-row"><input type="checkbox" id="em-notif-stock" ${s.notifierStockFaible?'checked':''}> Alerte stock faible / rupture</label>
      <label class="check-row"><input type="checkbox" id="em-notif-client" ${s.notifierNouveauClient?'checked':''}> Nouveau client enregistré</label>
      <label class="check-row"><input type="checkbox" id="em-notif-fournisseur" ${s.notifierNouveauFournisseur?'checked':''}> Nouveau fournisseur enregistré</label>
      <label class="check-row"><input type="checkbox" id="em-notif-achat" ${s.notifierAchat?'checked':''}> Achat effectué</label>
      <label class="check-row"><input type="checkbox" id="em-notif-mdp" ${s.notifierMotDePasse?'checked':''}> Changement de mot de passe</label>
    </div>
  </div>

  <div class="panel" style="max-width:720px;">
    <div class="panel-title" style="display:flex;align-items:center;justify-content:space-between;">
      <span><span class="dot"></span>Nouveaux produits</span>
      <span class="email-status-badge ${s.notifierNouveauProduit?'on':'off'}">${s.notifierNouveauProduit?'● Actif':'○ Inactif'}</span>
    </div>
    <p style="font-size:12.5px;color:var(--muted);margin:0 0 12px;">Recevez un email à chaque nouveau produit ajouté dans NyvoraStock : nom, catégorie, fournisseur, quantité initiale, prix d'achat et de vente, marge, valeur du stock et auteur de l'ajout.</p>
    <div class="form-grid">
      <div class="field"><label>Notification par email</label>
        <select id="em-prod-actif"><option value="1" ${s.notifierNouveauProduit?'selected':''}>Activée</option><option value="0" ${!s.notifierNouveauProduit?'selected':''}>Désactivée</option></select>
      </div>
      <div class="field"><label>Destinataire(s) — séparés par une virgule</label><input id="em-prod-dest" type="text" value="${esc(s.notifProduitsDestinataires||'')}" placeholder="${esc(s.emailEntreprise)||'contact@entreprise.com'}"></div>
    </div>
    <p style="font-size:12px;color:var(--muted);margin:10px 0 0;">Sans destinataire, l'email part à l'adresse de l'entreprise. L'exemple utilise le dernier produit ajouté et les paramètres enregistrés.</p>
    <div style="display:flex;gap:10px;margin-top:12px;">
      <button class="btn btn-outline" id="btn-email-prod-test">${ic('mail')}Envoyer un exemple</button>
    </div>
    <div id="email-prod-test-result" style="margin-top:10px;"></div>
  </div>


  <div class="panel" style="max-width:720px;">
    <div class="panel-title" style="display:flex;align-items:center;justify-content:space-between;">
      <span><span class="dot"></span>Rapports Excel automatiques</span>
      <span class="email-status-badge ${s.rapportsAutoActif?'on':'off'}">${s.rapportsAutoActif?'● Actif':'○ Inactif'}</span>
    </div>
    <p style="font-size:12.5px;color:var(--muted);margin:0 0 12px;">Recevez par email un fichier Excel (.xlsx) des produits, des clients et des entrées/sorties de stock, envoyé automatiquement chaque jour, chaque semaine ou chaque mois.</p>
    <div class="form-grid">
      <div class="field"><label>Envoi automatique</label>
        <select id="em-rap-actif"><option value="1" ${s.rapportsAutoActif?'selected':''}>Activé</option><option value="0" ${!s.rapportsAutoActif?'selected':''}>Désactivé</option></select>
      </div>
      <div class="field"><label>Fréquence</label>
        <select id="em-rap-freq">
          <option value="quotidien" ${s.rapportsFrequence==='quotidien'?'selected':''}>Quotidien (chaque jour)</option>
          <option value="hebdomadaire" ${s.rapportsFrequence==='hebdomadaire'?'selected':''}>Hebdomadaire (chaque lundi)</option>
          <option value="mensuel" ${s.rapportsFrequence==='mensuel'?'selected':''}>Mensuel (le 1er du mois)</option>
        </select>
      </div>
      <div class="field"><label>Heure d'envoi</label><input id="em-rap-heure" type="time" value="${esc(s.rapportsHeure||'07:00')}"></div>
      <div class="field full"><label>Destinataire(s) — séparés par une virgule</label><input id="em-rap-dest" type="text" value="${esc(s.rapportsDestinataires)}" placeholder="${esc(s.emailEntreprise)||'contact@entreprise.com'}"></div>
      <div class="field full">
        <label>Contenu du rapport</label>
        <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;margin-top:4px;">
          <label class="check-row"><input type="checkbox" id="em-rap-produits" ${s.rapportsInclureProduits?'checked':''}> Produits (stock, prix, seuils)</label>
          <label class="check-row"><input type="checkbox" id="em-rap-clients" ${s.rapportsInclureClients?'checked':''}> Clients (montants dus / payés)</label>
          <label class="check-row"><input type="checkbox" id="em-rap-mouvements" ${s.rapportsInclureMouvements?'checked':''}> Entrées / sorties de stock de la période</label>
        </div>
      </div>
    </div>
    <p style="font-size:12px;color:var(--muted);margin:10px 0 0;">⚠️ L'application doit être ouverte (en arrière-plan) au moment de l'heure programmée pour que l'envoi ait lieu — comme pour les sauvegardes automatiques.</p>
    <div style="display:flex;gap:10px;margin-top:12px;">
      <button class="btn btn-outline" id="btn-email-rap-test">${ic('mail')}Envoyer un rapport maintenant</button>
    </div>
    <div id="email-rap-test-result" style="margin-top:10px;"></div>
  </div>

  <div style="display:flex;gap:10px;max-width:720px;">
    <button class="btn btn-primary" id="btn-email-save">${ic('check')}Enregistrer</button>
    <button class="btn btn-outline" id="btn-email-test">${ic('archive')}Tester la connexion</button>
  </div>
  <div id="email-test-result" style="max-width:720px;margin-top:12px;"></div>`;
}

// Meme correctif que sauvegardesChargerEtAfficher plus haut (verrou anti-doublon).
async function emailChargerParametresEtAfficher(){
  if(window.__emailParamsChargement) return;
  window.__emailParamsChargement = true;
  try{
    window.__emailSettings = await apiGet("/email/settings");
  }catch(e){ toast(e.message, true); }
  window.__emailParamsChargement = false;
  if(route==="email" || route==="parametres-email") render();
}

async function emailChargerBoiteReception(){
  const panel = document.getElementById("email-inbox-panel");
  if(!panel) return;
  panel.innerHTML = loadingBlockHTML("Connexion au serveur IMAP...");
  try{
    const list = await apiGet("/email/inbox?limite=25");
    window.__emailInbox = list;
    panel.innerHTML = list.length? list.map(m=>{
      const nom = emailNomCourt(m.de);
      return `<div class="email-row ${m.lu?'':'unread'}" data-email-open="${esc(m.uid)}">
        ${m.lu? '<span style="width:8px;flex:none;"></span>' : '<span class="email-unread-dot"></span>'}
        <div class="email-avatar" style="background:${emailCouleurAvatar(nom)};">${emailInitiales(nom)}</div>
        <div class="email-row-body">
          <div class="email-row-top">
            <span class="email-from">${esc(nom)}</span>
            <span class="email-date">${esc(m.date)}</span>
          </div>
          <div class="email-subject">${esc(m.sujet)||'(sans sujet)'}</div>
        </div>
      </div>`;
    }).join("") : `<div class="empty">${ic('mail')}<div>Boîte de réception vide.</div></div>`;
  }catch(e){
    panel.innerHTML = `<div class="empty">${ic('mail')}<div>${esc(e.message)}</div></div>`;
  }
}

function emailComposerModal(prefill){
  prefill = prefill || {};
  openModal(`
    <h3>${prefill.replyUid? 'Répondre' : 'Nouveau message'}</h3>
    <div class="form-grid">
      <div class="field full"><label>Destinataire</label><input id="em-to" type="text" value="${esc(prefill.to||'')}"></div>
      <div class="field full"><label>Sujet</label><input id="em-subject" type="text" value="${esc(prefill.subject||'')}"></div>
      <div class="field full"><label>Message</label><textarea id="em-body" rows="8" style="width:100%;border:1px solid var(--border);border-radius:8px;padding:8px 10px;font-family:inherit;font-size:13px;">${esc(prefill.body||'')}</textarea></div>
    </div>
    <div style="display:flex;gap:10px;margin-top:14px;">
      <button class="btn btn-primary" id="btn-email-send">${ic('mail')}Envoyer</button>
      <button class="btn btn-outline" id="modal-cancel">Annuler</button>
    </div>`);
  document.getElementById("modal-cancel").onclick = closeModal;
  document.getElementById("btn-email-send").onclick = async ()=>{
    const destinataire = document.getElementById("em-to").value.trim();
    const sujet = document.getElementById("em-subject").value.trim();
    const corps = document.getElementById("em-body").value;
    if(!destinataire || !sujet){ toast("Destinataire et sujet requis.", true); return; }
    const btn = document.getElementById("btn-email-send");
    const restaurer = boutonChargement(btn, "Envoi...");
    try{
      await apiPost("/email/send", {destinataire, sujet, corps, estReponse: !!prefill.replyUid});
      toast("Email envoyé.");
      closeModal();
    }catch(e){ toast(e.message, true); restaurer(); }
  };
}
