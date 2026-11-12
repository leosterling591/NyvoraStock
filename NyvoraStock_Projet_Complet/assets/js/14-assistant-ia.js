/* NyvoraStock — assistant-ia
   Conversation avec l'assistant IA.

   Script classique (pas un module ES) : il partage la portee globale
   avec les autres fichiers de assets/js/, exactement comme lorsque tout
   tenait dans un seul <script>. L'ORDRE de chargement declare dans
   frontend.html est donc significatif. */

const IA_MESSAGES_ACCUEIL = [
  "Posez une première question, par exemple : « Quels produits sont en rupture ? » ou « Quel client me doit le plus d'argent ? »",
  "Ravi de vous retrouver ! Que puis-je faire pour vous aujourd'hui ? Stocks, clients, fournisseurs... je suis à votre écoute.",
  "Je suis prêt quand vous voulez 😊 Demandez-moi ce que vous voulez savoir sur vos produits, vos ventes ou vos clients.",
];

function iaRenduBulle(m){
  const estUser = m.role === "user";
  return `<div style="align-self:${estUser?'flex-end':'flex-start'};max-width:78%;
    background:${estUser?'var(--blue-600,#2563eb)':'var(--tint-gray)'};color:${estUser?'#fff':'inherit'};
    padding:10px 14px;border-radius:14px;font-size:13.5px;line-height:1.55;white-space:pre-wrap;">${esc(m.contenu)}</div>`;
}

function iaFormatDateCourte(dateStr){
  if(!dateStr) return "";
  // Le backend fournit des dates au format "YYYY-MM-DD HH:MM:SS".
  const [datePart, heurePart] = dateStr.split(" ");
  const [an, mois, jour] = (datePart||"").split("-");
  return jour && mois ? `${jour}/${mois} ${heurePart? heurePart.slice(0,5):""}`.trim() : dateStr;
}

function iaRenduSidebarConversations(){
  const convs = window.__iaConversations;
  const activeId = window.__iaConversationActive;
  if(convs === null){
    return `<div class="ligne-chargement" style="padding:14px;">${spinnerHTML(0.4)}<span>Chargement de l'historique...</span></div>`;
  }
  if(!convs.length){
    return `<div style="padding:14px;font-size:12.5px;color:var(--muted);">Vos prochaines conversations apparaîtront ici, pour que vous puissiez les retrouver à tout moment.</div>`;
  }
  return convs.map(c=>`
    <div class="ia-conv-item ${c.id===activeId?'active':''}" data-conv-id="${c.id}" style="display:flex;align-items:center;gap:8px;padding:10px 12px;border-radius:10px;cursor:pointer;margin:0 8px 4px;${c.id===activeId?'background:var(--tint-active);':''}">
      <div style="flex:1;min-width:0;">
        <div style="font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(c.titre)}</div>
        <div style="font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(c.apercu||"")}</div>
      </div>
      <div style="font-size:10.5px;color:var(--muted);flex:none;">${esc(iaFormatDateCourte(c.dateMaj))}</div>
      <button class="ia-conv-suppr" data-conv-id="${c.id}" title="Supprimer" style="flex:none;border:none;background:transparent;cursor:pointer;color:var(--muted);padding:2px 4px;">✕</button>
    </div>`).join("");
}

function view_assistant_ia(){
  const historique = window.__iaChatHistorique;
  const enCours = window.__iaChatEnCours;
  const messageAccueil = IA_MESSAGES_ACCUEIL[Math.floor(Math.random()*IA_MESSAGES_ACCUEIL.length)];
  return `
  <div class="page-title">Assistant IA</div>
  <div class="page-sub">Posez vos questions sur vos produits, clients, stocks et catégories — votre assistant, toujours de bonne humeur, synchronisé en direct avec les données de NyvoraStock.</div>
  <div class="panel" style="display:flex;height:68vh;padding:0;overflow:hidden;gap:0;">
    <div style="width:250px;flex:none;border-right:1px solid var(--border,#e5e7eb);display:flex;flex-direction:column;overflow:hidden;">
      <div style="padding:12px 12px 8px;">
        <button class="btn btn-primary btn-sm" id="ia-nouvelle-conv" style="width:100%;">+ Nouvelle conversation</button>
      </div>
      <div style="padding:6px 4px 4px;font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);padding-left:16px;">Historique</div>
      <div id="ia-conv-liste" style="flex:1;overflow-y:auto;padding-bottom:8px;">
        ${iaRenduSidebarConversations()}
      </div>
    </div>
    <div style="flex:1;display:flex;flex-direction:column;min-width:0;">
      <div style="display:flex;align-items:center;justify-content:space-between;padding:14px 16px;border-bottom:1px solid var(--border,#e5e7eb);">
        <div class="panel-title" style="margin:0;"><span class="dot"></span>Discuter avec l'IA</div>
        ${historique.length? `<button class="btn btn-outline btn-sm" id="ia-chat-effacer">Nouvelle conversation</button>` : ""}
      </div>
      <div id="ia-chat-messages" style="flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:12px;">
        ${window.__iaConvChargement? loadingBlockHTML("Ouverture de la conversation...") : historique.length? historique.map(iaRenduBulle).join("") :
          `<div class="empty">${ic('chat')}<div>👋 ${esc(messageAccueil)}</div></div>`}
        ${enCours? `<div class="ligne-chargement" style="align-self:flex-start;max-width:78%;background:var(--tint-gray);padding:10px 14px;border-radius:14px;font-size:13.5px;">${spinnerHTML(0.45)}<span>L'assistant réfléchit... 💭</span></div>` : ""}
      </div>
      <div style="display:flex;gap:8px;padding:12px 16px;border-top:1px solid var(--border,#e5e7eb);">
        <input id="ia-chat-input" type="text" placeholder="Écrivez votre question..." style="flex:1;" value="${esc(window.__iaChatBrouillon)}" ${enCours?'disabled':''}>
        <button class="btn btn-primary ${enCours?'btn-loading':''}" id="ia-chat-envoyer" style="min-width:96px;justify-content:center;" ${enCours?'disabled':''}>${enCours? spinnerHTML(0.45) : "Envoyer"}</button>
      </div>
    </div>
  </div>`;
}

function iaScrollChatEnBas(){
  requestAnimationFrame(()=>{
    const el = document.getElementById("ia-chat-messages");
    if(el) el.scrollTop = el.scrollHeight;
    const input = document.getElementById("ia-chat-input");
    if(input) input.focus();
  });
}

// Meme correctif que sauvegardesChargerEtAfficher plus haut (verrou anti-doublon) :
// window.__iaConversations===null etait reevalue a chaque render() (hook routeur
// ligne ~4903), donc chaque render() intermediaire pendant le chargement relancait
// un appel /ia/conversations redondant en parallele.
async function iaChargerListeConversations(){
  if(window.__iaConversationsChargement) return;
  window.__iaConversationsChargement = true;
  try{
    window.__iaConversations = await apiGet("/ia/conversations");
  }catch(e){
    window.__iaConversations = [];
  }
  window.__iaConversationsChargement = false;
  render();
}

async function iaOuvrirConversation(convId){
  if(window.__iaConvChargement) return;
  window.__iaConvChargement = true;
  render();
  try{
    const conv = await apiGet(`/ia/conversations/${convId}`);
    window.__iaConversationActive = conv.id;
    window.__iaChatHistorique = conv.messages.map(m=>({role:m.role, contenu:m.contenu}));
  }catch(e){
    toast("Impossible d'ouvrir cette conversation.", true);
  }finally{
    window.__iaConvChargement = false;
    render();
    iaScrollChatEnBas();
  }
}

function iaNouvelleConversation(){
  window.__iaConversationActive = null;
  window.__iaChatHistorique = [];
  window.__iaChatBrouillon = "";
  render();
  iaScrollChatEnBas();
}

async function iaSupprimerConversation(convId){
  try{
    await apiDelete(`/ia/conversations/${convId}`);
    if(window.__iaConversationActive === convId){
      iaNouvelleConversation();
    }
    await iaChargerListeConversations();
  }catch(e){
    toast("Impossible de supprimer cette conversation.", true);
  }
}

async function iaEnvoyerMessageChat(){
  const input = document.getElementById("ia-chat-input");
  const msg = (input?.value || "").trim();
  if(!msg || window.__iaChatEnCours) return;
  const historiquePrecedent = window.__iaChatHistorique.slice();
  window.__iaChatHistorique.push({role:"user", contenu: msg});
  window.__iaChatBrouillon = "";
  window.__iaChatEnCours = true;
  render();
  try{
    const res = await apiPost("/ia/chat", {
      message: msg,
      historique: historiquePrecedent,
      conversationId: window.__iaConversationActive,
      langue: LANG,
    });
    window.__iaChatHistorique.push({role:"assistant", contenu: res.reponse});
    window.__iaConversationActive = res.conversationId;
    iaChargerListeConversations();
  }catch(e){
    window.__iaChatHistorique.push({role:"assistant", contenu: "⚠️ " + e.message});
  }finally{
    window.__iaChatEnCours = false;
    render();
  }
}

function iaEffacerConversation(){
  iaNouvelleConversation();
}
