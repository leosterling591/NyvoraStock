/* NyvoraStock — site vitrine : langue, animations, téléchargements. */
(() => {
  "use strict";

  const doc = document.documentElement;
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => Array.from(c.querySelectorAll(s));
  const CFG = window.NYVORA_SITE || {};
  const I18N = window.NYVORA_I18N || { fr: {}, en: {} };
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const pointeurFin = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const hasGsap = !!(window.gsap && window.ScrollTrigger);
  const anime = hasGsap && !reduit;
  if (hasGsap) gsap.registerPlugin(ScrollTrigger);

  /* =========================== Langue =========================== */
  let LANG = (() => {
    try { const l = localStorage.getItem("nyvora_site_lang"); if (l === "fr" || l === "en") return l; } catch (e) { /* stockage indisponible */ }
    return (navigator.language || "fr").toLowerCase().startsWith("en") ? "en" : "fr";
  })();
  const t = (k) => (I18N[LANG] && I18N[LANG][k] != null) ? I18N[LANG][k] : (I18N.fr[k] != null ? I18N.fr[k] : k);
  const locale = () => (LANG === "fr" ? "fr-FR" : "en-US");
  const fmt = (v) => new Intl.NumberFormat(locale()).format(v);
  const fmtCompact = (v) => new Intl.NumberFormat(locale(), { notation: "compact", maximumFractionDigits: 0 }).format(v);

  function appliquerLangue(lang) {
    LANG = lang;
    try { localStorage.setItem("nyvora_site_lang", lang); } catch (e) { /* préférence non mémorisée */ }
    doc.lang = lang;
    $$("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    $$("[data-i18n-attr]").forEach((el) => el.dataset.i18nAttr.split(";").forEach((paire) => {
      const [attr, cle] = paire.split(":");
      el.setAttribute(attr, t(cle));
    }));
    document.title = t("meta.title");
    $('meta[name="description"]')?.setAttribute("content", t("meta.desc"));
    $$(".lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
    remplirBandes();
    majTailles();
    $$("[data-count]").forEach((el) => { if (el.dataset.val != null) ecrireCompteur(el, +el.dataset.val); });
    $$("[data-stat]").forEach((el) => { if (el.dataset.val != null) ecrireStat(el, +el.dataset.val); });
    majIA();
    majReseau();
    if (hasGsap) ScrollTrigger.refresh();
  }
  $$(".lang button").forEach((b) => b.addEventListener("click", () => appliquerLangue(b.dataset.lang)));

  /* =========================== Compteurs =========================== */
  function ecrireCompteur(el, v) {
    el.dataset.val = v;
    el.textContent = fmt(v) + (el.dataset.suffix || "");
  }
  function ecrireStat(el, v) {
    el.dataset.val = v;
    el.textContent = el.hasAttribute("data-compact") ? fmtCompact(v) : fmt(v);
  }

  /* =========================== Bandes défilantes =========================== */
  function remplirBandes() {
    $$("[data-marquee]").forEach((piste) => {
      const mots = t("mq." + piste.dataset.marquee).split("|");
      piste.replaceChildren();
      for (let copie = 0; copie < 2; copie++) {
        mots.forEach((m) => { const s = document.createElement("span"); s.textContent = m; piste.append(s); });
      }
    });
  }

  /* =========================== Téléchargements =========================== */
  const urlDe = (k) => (CFG.telechargements && CFG.telechargements[k] && CFG.telechargements[k].url) || $(`[data-download="${k}"]`).getAttribute("href");
  function majTailles() {
    $$("[data-size]").forEach((el) => {
      const mo = CFG.telechargements && CFG.telechargements[el.dataset.size] && CFG.telechargements[el.dataset.size].tailleMo;
      if (mo) el.textContent = new Intl.NumberFormat(locale(), { maximumFractionDigits: 1 }).format(mo) + (LANG === "fr" ? " Mo" : " MB");
    });
  }
  async function fichierDisponible(url) {
    try {
      const u = new URL(url, location.href);
      if (!/^https?:$/.test(location.protocol) || u.origin !== location.origin) return true; // vérification impossible : le navigateur s'en charge
      const r = await fetch(u, { method: "HEAD", cache: "no-store" });
      return r.ok;
    } catch (e) { return true; }
  }
  function lancerTelechargement(url) {
    const a = document.createElement("a");
    a.href = url;
    a.download = "";
    document.body.append(a);
    a.click();
    a.remove();
  }
  function initTelechargements() {
    if (CFG.version) $$("[data-version]").forEach((el) => { el.textContent = CFG.version; });
    $$("[data-download]").forEach((a) => {
      a.setAttribute("href", urlDe(a.dataset.download));
      a.addEventListener("click", async (e) => {
        e.preventDefault();
        const cle = a.dataset.download;
        const url = urlDe(cle);
        const dispo = await fichierDisponible(url);
        if (dispo) lancerTelechargement(url);
        ouvrirModal(cle, dispo, url);
      });
    });
    const c = CFG.contact || {};
    const mail = (c.email || "").trim();
    const wa = (c.whatsapp || "").replace(/\D/g, "");
    if (mail) { const a = $("#contactEmail"); a.href = "mailto:" + mail + "?subject=" + encodeURIComponent("Licence NyvoraStock"); a.hidden = false; }
    if (wa) { const a = $("#contactWhatsapp"); a.href = "https://wa.me/" + wa; a.hidden = false; }
    if (mail || wa) { $("#licenceContact").hidden = false; $("#licenceSansContact").hidden = true; }
    const ua = navigator.userAgent;
    if (!/Windows NT/i.test(ua)) $("#osNotice").hidden = false;
  }

  /* =========================== Fenêtre après téléchargement =========================== */
  const modal = $("#modal");
  let focusAvantModal = null;
  function ouvrirModal(cle, dispo, url) {
    focusAvantModal = document.activeElement;
    $("#modalTitre").textContent = dispo ? t("modal.title") : t("modal.soonTitle");
    $("#modalSub").textContent = dispo ? t("modal.sub").replace("{fichier}", decodeURIComponent(url.split("/").pop())) : t("modal.soon");
    $("#modalEtape3").textContent = t(cle === "serveur" ? "modal.s3s" : "modal.s3c");
    $(".modal__steps").hidden = !dispo;
    const relance = $("#modalRelance");
    relance.hidden = !dispo;
    relance.onclick = (e) => { e.preventDefault(); lancerTelechargement(url); };
    modal.hidden = false;
    requestAnimationFrame(() => modal.classList.add("is-open"));
    if (lenis) lenis.stop();
    $(".modal__close").focus();
  }
  function fermerModal() {
    modal.classList.remove("is-open");
    setTimeout(() => { modal.hidden = true; }, 380);
    if (lenis) lenis.start();
    if (focusAvantModal) focusAvantModal.focus();
  }
  modal.addEventListener("click", (e) => { if (e.target.closest("[data-close]")) fermerModal(); });
  document.addEventListener("keydown", (e) => {
    if (modal.hidden) return;
    if (e.key === "Escape") fermerModal();
    if (e.key === "Tab") {
      const f = $$("button, a[href]:not([hidden])", modal).filter((el) => el.offsetParent);
      if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
  });

  /* =========================== Défilement doux + navigation =========================== */
  let lenis = null;
  if (anime && window.Lenis) {
    lenis = new Lenis({ lerp: 0.085, smoothWheel: true });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add((temps) => lenis.raf(temps * 1000));
    gsap.ticker.lagSmoothing(0);
  }
  const nav = $("#nav");
  const barre = $(".progress span");
  let dernierY = 0;
  function surDefilement(y) {
    nav.classList.toggle("nav--solid", y > 40);
    nav.classList.toggle("nav--hidden", y > dernierY && y > 320 && !doc.classList.contains("menu-open"));
    dernierY = y;
    const h = doc.scrollHeight - innerHeight;
    barre.style.transform = `scaleX(${h > 0 ? Math.min(1, y / h) : 0})`;
  }
  if (lenis) lenis.on("scroll", (e) => surDefilement(e.scroll));
  else addEventListener("scroll", () => surDefilement(scrollY), { passive: true });

  const burger = $("#burger");
  const menu = $("#menuMobile");
  function fermerMenu() {
    doc.classList.remove("menu-open");
    burger.setAttribute("aria-expanded", "false");
    menu.setAttribute("aria-hidden", "true");
    if (lenis) lenis.start();
  }
  burger.addEventListener("click", () => {
    const ouvert = doc.classList.toggle("menu-open");
    burger.setAttribute("aria-expanded", String(ouvert));
    menu.setAttribute("aria-hidden", String(!ouvert));
    if (lenis) { if (ouvert) lenis.stop(); else lenis.start(); }
  });
  function allerA(id, immediat) {
    const cible = id && id.length > 1 ? $(id) : null;
    if (!cible) return false;
    if (lenis) lenis.scrollTo(cible, { offset: id === "#accueil" ? 0 : -60, duration: 1.6, immediate: !!immediat });
    else cible.scrollIntoView({ behavior: anime && !immediat ? "smooth" : "auto" });
    return true;
  }
  $$('a[href^="#"]').forEach((a) => a.addEventListener("click", (e) => {
    const id = a.getAttribute("href");
    if (id.length < 2 || !$(id)) return;
    e.preventDefault();
    fermerMenu();
    allerA(id);
    history.replaceState(null, "", id);
  }));

  /* =========================== Curseur + boutons magnétiques =========================== */
  function initCurseur() {
    if (!pointeurFin || !anime) return;
    doc.classList.add("has-cursor");
    const curseur = $(".cursor");
    const point = $(".cursor__dot");
    const anneau = $(".cursor__ring");
    const etiquette = $(".cursor__label");
    const px = gsap.quickTo(point, "x", { duration: 0.12, ease: "power3" });
    const py = gsap.quickTo(point, "y", { duration: 0.12, ease: "power3" });
    const ax = gsap.quickTo(anneau, "x", { duration: 0.45, ease: "power3" });
    const ay = gsap.quickTo(anneau, "y", { duration: 0.45, ease: "power3" });
    addEventListener("pointermove", (e) => { px(e.clientX); py(e.clientY); ax(e.clientX); ay(e.clientY); }, { passive: true });
    document.addEventListener("pointerover", (e) => {
      const interactif = e.target.closest("a, button, summary, [role=slider]");
      const libelle = e.target.closest("[data-cursor]")?.dataset.cursor || (e.target.closest(".compare__box") ? t("cursor.drag") : "");
      curseur.classList.toggle("is-hover", !!interactif && !libelle);
      curseur.classList.toggle("has-label", !!libelle);
      etiquette.textContent = libelle;
    });
    document.addEventListener("pointerleave", () => gsap.to(curseur, { opacity: 0, duration: 0.2 }));
    document.addEventListener("pointerenter", () => gsap.to(curseur, { opacity: 1, duration: 0.2 }));
    $$(".magnetic").forEach((el) => {
      const mx = gsap.quickTo(el, "x", { duration: 0.7, ease: "elastic.out(1, 0.4)" });
      const my = gsap.quickTo(el, "y", { duration: 0.7, ease: "elastic.out(1, 0.4)" });
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        mx((e.clientX - r.left - r.width / 2) * 0.3);
        my((e.clientY - r.top - r.height / 2) * 0.4);
      });
      el.addEventListener("pointerleave", () => { mx(0); my(0); });
    });
  }

  /* =========================== Préchargement =========================== */
  function preloader() {
    const pl = $("#preloader");
    if (!pl) return Promise.resolve();
    if (!anime) { pl.remove(); return Promise.resolve(); }
    return new Promise((resolve) => {
      const compte = $("#preloaderCount");
      const jauge = $("#preloaderBar");
      const o = { v: 0 };
      gsap.to(o, {
        v: 100, duration: 1.6, ease: "power2.inOut",
        onUpdate: () => { compte.textContent = Math.round(o.v); jauge.style.width = o.v + "%"; },
        onComplete: () => {
          gsap.to(pl, { clipPath: "inset(0 0 100% 0)", duration: 0.95, ease: "expo.inOut", onComplete: () => pl.remove() });
          setTimeout(resolve, 380);
        }
      });
    });
  }

  /* =========================== Héros : l'interface s'assemble =========================== */
  const hero = $(".hero");
  function initHero() {
    const laptop = $("#laptop");
    const ui = $("#ui");
    const pieces = $$(".piece", hero);
    const jetons = $$(".token", hero);
    const compteurs = $$("[data-count]", ui);
    const barres = $$(".ui__bars i", ui);
    const toast = $("#uiToast");
    pieces.forEach((p, i) => { p.style.setProperty("--fd", (5 + (i % 4) * 1.2) + "s"); p.style.animationDelay = (-i * 0.8) + "s"; });

    if (!anime) {
      hero.style.setProperty("--explosion", "0");
      compteurs.forEach((c) => ecrireCompteur(c, +c.dataset.count));
      [toast, $(".hero__tagline")].forEach((el) => { el.style.opacity = "1"; el.style.visibility = "visible"; });
      jetons.forEach((j) => { j.style.display = "none"; });
      return;
    }

    const lw = () => laptop.offsetWidth;
    const stage = $(".hero__stage");
    const mm = gsap.matchMedia();
    mm.add({ bureau: "(min-width: 901px)", mobile: "(max-width: 900px)" }, (ctx) => {
      const bureau = ctx.conditions.bureau;
      const k = bureau ? 1 : 0.4;
      const tl = gsap.timeline({
        defaults: { ease: "none" },
        scrollTrigger: { trigger: hero, start: "top top", end: bureau ? "+=240%" : "+=160%", scrub: 1, pin: ".hero__pin", anticipatePin: 1, invalidateOnRefresh: true }
      });
      tl.fromTo(stage,
        { x: () => (bureau ? innerWidth * 0.22 : 0), y: () => (bureau ? 0 : innerHeight * 0.2) },
        { x: 0, y: () => (bureau ? 0 : innerHeight * 0.04), duration: 1.1, ease: "power2.inOut" }, 0);
      tl.fromTo(laptop,
        { rotationY: bureau ? -20 : -10, rotationX: 10, scale: bureau ? 0.84 : 0.9 },
        { rotationY: 0, rotationX: 0, scale: 1, duration: 1.1, ease: "power2.inOut" }, 0);
      tl.fromTo(ui, { "--power": 0 }, { "--power": 1, duration: 0.5, ease: "power1.in" }, 0.55);
      pieces.forEach((p, i) => {
        const [ex, ey, ez, rx, ry, rz] = p.dataset.explode.split(",").map(Number);
        tl.fromTo(p,
          { x: () => ex * lw() * k, y: () => ey * lw() * 0.62 * k, z: ez * k, rotationX: rx, rotationY: ry, rotationZ: rz },
          { x: 0, y: 0, z: 0, rotationX: 0, rotationY: 0, rotationZ: 0, duration: 0.9, ease: "power3.inOut" }, 0.06 + (i % 5) * 0.05);
      });
      jetons.forEach((j, i) => {
        const [jx, jy] = j.dataset.pos.split(",").map(Number);
        tl.fromTo(j,
          { x: () => jx * lw() * (bureau ? 1 : 0.6), y: () => jy * lw() * (bureau ? 1 : 0.6), scale: 1, autoAlpha: 1 },
          { x: 0, y: 0, scale: 0.15, autoAlpha: 0, duration: 0.55, ease: "power2.in" }, 0.15 + i * 0.05);
      });
      tl.fromTo(hero, { "--explosion": 1 }, { "--explosion": 0, duration: 0.9 }, 0.05);
      tl.to(".hero__text", { autoAlpha: 0, y: bureau ? -50 : -30, x: bureau ? -30 : 0, duration: 0.45, ease: "power1.in" }, 0.12);
      tl.to(".hero__scroll", { autoAlpha: 0, duration: 0.12 }, 0);
      tl.fromTo(ui, { "--glow": 0 }, { "--glow": 1, duration: 0.3 }, 1.05);
      const etat = { p: 0 };
      tl.to(etat, { p: 1, duration: 0.45, ease: "power1.out", onUpdate: () => compteurs.forEach((c) => ecrireCompteur(c, Math.round(+c.dataset.count * etat.p))) }, 1.1);
      tl.fromTo(barres, { scaleY: 0 }, { scaleY: 1, duration: 0.35, stagger: 0.04, ease: "power2.out" }, 1.12);
      tl.fromTo(toast, { autoAlpha: 0, y: 24, scale: 0.94 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.25, ease: "back.out(2)" }, 1.62);
      tl.fromTo(".hero__tagline", { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.3, ease: "power2.out" }, 1.72);
      tl.to(laptop, { scale: bureau ? 0.96 : 1, duration: 0.35, ease: "power1.inOut" }, 1.72);
      tl.to(stage, { y: () => -innerHeight * (bureau ? 0.045 : 0), duration: 0.35, ease: "power1.inOut" }, 1.72);
      tl.to({}, { duration: 0.25 });
    });
  }
  function introHero() {
    if (!anime) return;
    gsap.timeline({ defaults: { ease: "expo.out" } })
      .from(".hero__title .line > *", { yPercent: 115, duration: 1.3, stagger: 0.09 })
      .from(".hero .eyebrow, .hero__lead, .hero__cta, .hero__trust, .hero__scroll", { y: 26, autoAlpha: 0, duration: 1.1, stagger: 0.08 }, 0.2)
      .from(".hero__float", { y: 90, autoAlpha: 0, duration: 1.6 }, 0.05)
      .from(".token__in", { scale: 0, duration: 1.1, stagger: 0.07, ease: "back.out(2.2)" }, 0.55);
  }

  /* =========================== Apparitions au défilement =========================== */
  function initApparitions() {
    $$("[data-stat]").forEach((el) => {
      const fin = +el.dataset.stat;
      if (!anime) { ecrireStat(el, fin); return; }
      ecrireStat(el, 0);
      const o = { v: 0 };
      gsap.to(o, { v: fin, duration: 2, ease: "power2.out", scrollTrigger: { trigger: el, start: "top 92%" }, onUpdate: () => ecrireStat(el, Math.round(o.v)) });
    });
    if (!anime) { $$(".step").forEach((s) => s.classList.add("is-on")); $("#timeline")?.style.setProperty("--progress", "1"); return; }
    $$(".title").forEach((titre) => {
      if (titre.closest(".hero")) return;
      gsap.from($$(".line > *", titre), { yPercent: 115, duration: 1.2, ease: "expo.out", stagger: 0.09, scrollTrigger: { trigger: titre, start: "top 88%" } });
    });
    gsap.set("[data-reveal]", { y: 46, autoAlpha: 0 });
    ScrollTrigger.batch("[data-reveal]", {
      start: "top 92%",
      onEnter: (lot) => gsap.to(lot, { y: 0, autoAlpha: 1, duration: 1.1, ease: "power3.out", stagger: 0.1, overwrite: true })
    });
    gsap.fromTo("#timeline", { "--progress": 0 }, { "--progress": 1, ease: "none", scrollTrigger: { trigger: "#timeline", start: "top 62%", end: "bottom 62%", scrub: true } });
    $$(".step").forEach((s) => ScrollTrigger.create({ trigger: s, start: "top 64%", onEnter: () => s.classList.add("is-on"), onLeaveBack: () => s.classList.remove("is-on") }));
    gsap.fromTo(".footer__giant", { yPercent: 40 }, { yPercent: 14, ease: "none", scrollTrigger: { trigger: ".footer", start: "top bottom", end: "bottom bottom", scrub: true } });
    gsap.fromTo(".hero__glow", { scale: 1 }, { scale: 1.25, ease: "none", scrollTrigger: { trigger: hero, start: "top top", end: "+=200%", scrub: true } });
    $$(".dark").forEach((s) => ScrollTrigger.create({ trigger: s, start: "top 40px", end: "bottom 40px", onToggle: (self) => nav.classList.toggle("nav--dark", self.isActive) }));
  }

  /* =========================== Bandes : vitesse liée au défilement =========================== */
  function initBandes() {
    if (!anime) return;
    const animations = $$(".marquee__row").map((rangee) => {
      const sens = +rangee.dataset.dir;
      return gsap.fromTo($(".marquee__track", rangee), { xPercent: sens > 0 ? 0 : -50 }, { xPercent: sens > 0 ? -50 : 0, duration: 42, ease: "none", repeat: -1 });
    });
    const inclinaison = gsap.quickTo(".marquee__track", "skewX", { duration: 0.6, ease: "power3" });
    const retour = gsap.delayedCall(0.18, () => { animations.forEach((a) => gsap.to(a, { timeScale: 1, duration: 0.9 })); inclinaison(0); }).pause();
    ScrollTrigger.create({
      trigger: ".marquee", start: "top bottom", end: "bottom top",
      onUpdate: (self) => {
        const v = self.getVelocity();
        inclinaison(gsap.utils.clamp(-10, 10, v / -220));
        animations.forEach((a) => gsap.to(a, { timeScale: 1 + Math.min(Math.abs(v) / 260, 6), duration: 0.25, overwrite: true }));
        retour.restart(true);
      }
    });
  }

  /* =========================== Cartes : reflet + inclinaison =========================== */
  function initCartes() {
    $$(".flux__track").forEach((piste) => piste.append(...Array.from(piste.children).map((n) => n.cloneNode(true))));
    if (!pointeurFin || !anime) return;
    $$(".card").forEach((carte) => {
      carte.addEventListener("pointermove", (e) => {
        const r = carte.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width;
        const py = (e.clientY - r.top) / r.height;
        carte.style.setProperty("--mx", px * 100 + "%");
        carte.style.setProperty("--my", py * 100 + "%");
        gsap.to(carte, { rotationY: (px - 0.5) * 5, rotationX: (0.5 - py) * 5, transformPerspective: 1000, duration: 0.6, ease: "power2.out" });
      });
      carte.addEventListener("pointerleave", () => gsap.to(carte, { rotationX: 0, rotationY: 0, duration: 0.9, ease: "elastic.out(1, 0.5)" }));
    });
  }

  /* =========================== Assistant IA : réponse tapée =========================== */
  let frappeIA = null;
  let iaDemarree = false;
  function majIA() {
    const el = $(".art-ia .tape");
    if (!el) return;
    if (frappeIA) { frappeIA.kill(); frappeIA = null; }
    el.textContent = (!anime || iaDemarree) ? t("art.a") : "";
  }
  function initIA() {
    const el = $(".art-ia .tape");
    if (!el || !anime) { majIA(); return; }
    el.textContent = "";
    ScrollTrigger.create({
      trigger: el, start: "top 86%", once: true,
      onEnter: () => {
        iaDemarree = true;
        const texte = t("art.a");
        const o = { n: 0 };
        frappeIA = gsap.to(o, { n: texte.length, duration: texte.length * 0.032, delay: 0.5, ease: "none", onUpdate: () => { el.textContent = texte.slice(0, Math.round(o.n)); } });
      }
    });
  }

  /* =========================== Galerie horizontale =========================== */
  function initGalerie() {
    if (!anime) return;
    gsap.matchMedia().add("(min-width: 901px)", () => {
      const piste = $("#galleryTrack");
      const distance = () => Math.max(0, piste.scrollWidth - innerWidth);
      gsap.to(piste, {
        x: () => -distance(), ease: "none",
        scrollTrigger: { trigger: ".gallery", start: "top top", end: () => "+=" + distance(), pin: true, scrub: 1, anticipatePin: 1, invalidateOnRefresh: true }
      });
    });
  }

  /* =========================== Comparateur clair / sombre =========================== */
  function initComparateur() {
    const boite = $("#compare");
    if (!boite) return;
    const poignee = $(".compare__handle", boite);
    let pos = 50;
    let actif = false;
    const regler = (p) => {
      pos = Math.max(0, Math.min(100, p));
      boite.style.setProperty("--pos", pos + "%");
      poignee.setAttribute("aria-valuenow", String(Math.round(pos)));
    };
    const depuis = (e) => { const r = boite.getBoundingClientRect(); regler(((e.clientX - r.left) / r.width) * 100); };
    boite.addEventListener("pointerdown", (e) => { actif = true; boite.setPointerCapture(e.pointerId); depuis(e); });
    boite.addEventListener("pointermove", (e) => { if (actif) depuis(e); });
    ["pointerup", "pointercancel"].forEach((ev) => boite.addEventListener(ev, () => { actif = false; }));
    poignee.addEventListener("keydown", (e) => {
      const pas = { ArrowLeft: -5, ArrowRight: 5, Home: -100, End: 100 }[e.key];
      if (pas == null) return;
      e.preventDefault();
      regler(pos + pas);
    });
    if (!anime) return;
    const o = { p: 50 };
    ScrollTrigger.create({
      trigger: boite, start: "top 72%", once: true,
      onEnter: () => gsap.timeline({ onUpdate: () => regler(o.p) })
        .to(o, { p: 18, duration: 1, ease: "power2.inOut" })
        .to(o, { p: 82, duration: 1.3, ease: "power2.inOut" })
        .to(o, { p: 50, duration: 1, ease: "power2.inOut" })
    });
  }

  /* =========================== Démonstration réseau =========================== */
  const reseau = { etat: "ok", file: 0, postes: [], pret: false };
  function majReseau() {
    if (!reseau.pret) return;
    $$(".net-label").forEach((l) => { l.textContent = t(l.dataset.k); });
    const statut = $("#netStatus");
    statut.classList.toggle("is-off", reseau.etat === "off");
    statut.classList.toggle("is-sync", reseau.etat === "sync");
    $("span", statut).textContent = reseau.etat === "off" ? t("net.off").replace("{n}", reseau.file) : t(reseau.etat === "sync" ? "net.sync" : "net.ok");
    $("#netToggle span").textContent = t(reseau.etat === "off" ? "net.restore" : "net.cut");
    reseau.postes[0].file.textContent = String(reseau.file);
  }
  function initReseau() {
    const svg = $("#networkSvg");
    if (!svg) return;
    const NS = "http://www.w3.org/2000/svg";
    const creer = (balise, attrs, parent) => {
      const el = document.createElementNS(NS, balise);
      Object.entries(attrs).forEach(([a, v]) => el.setAttribute(a, v));
      if (parent) parent.append(el);
      return el;
    };
    const lignes = $(".net-lines", svg);
    const paquets = $(".net-packets", svg);
    const noeuds = $(".net-nodes", svg);
    const S = { x: 280, y: 222 };
    const noeud = (x, y, r, icone, cle, classe) => {
      const g = creer("g", { class: "net-node " + (classe || ""), transform: `translate(${x} ${y})` }, noeuds);
      creer("circle", { class: "net-halo", r: r + 14 }, g);
      creer("circle", { class: "net-disc", r }, g);
      creer("use", { href: "#" + icone }, creer("svg", { class: "net-ico", x: -r * 0.46, y: -r * 0.46, width: r * 0.92, height: r * 0.92, viewBox: "0 0 24 24" }, g));
      const etiquette = creer("text", { class: "net-label", y: r + 28, "text-anchor": "middle" }, g);
      etiquette.dataset.k = cle;
      const badge = creer("g", { class: "net-queue", transform: `translate(${r * 0.8} ${-r * 0.8})` }, g);
      creer("circle", { r: 11 }, badge);
      const nombre = creer("text", { dy: 4, "text-anchor": "middle" }, badge);
      return { g, file: nombre };
    };
    reseau.postes = [
      { k: "net.n1", x: 92, y: 86 }, { k: "net.n2", x: 468, y: 86 },
      { k: "net.n3", x: 486, y: 350 }, { k: "net.n4", x: 74, y: 350 }
    ];
    reseau.postes.forEach((p) => {
      p.ligne = creer("line", { class: "net-line", x1: S.x, y1: S.y, x2: p.x, y2: p.y }, lignes);
      Object.assign(p, noeud(p.x, p.y, 30, "i-monitor", p.k));
    });
    noeud(S.x, S.y, 46, "i-server", "net.server", "net-node--serveur");
    reseau.pret = true;
    majReseau();

    const envoyer = (p, versServeur) => {
      if (!anime) return;
      const [a, b] = versServeur ? [p, S] : [S, p];
      const c = creer("circle", { class: "net-packet" + (versServeur ? "" : " net-packet--down"), r: 4.5, cx: a.x, cy: a.y }, paquets);
      gsap.to(c, { attr: { cx: b.x, cy: b.y }, duration: 1.15, ease: "power1.inOut", onComplete: () => c.remove() });
    };
    const caisse = reseau.postes[0];
    let minuterie = null;
    const battement = () => {
      if (reseau.etat === "off" && Math.random() < 0.45) { reseau.file++; majReseau(); return; }
      const p = reseau.postes[Math.floor(Math.random() * reseau.postes.length)];
      if (p === caisse && reseau.etat !== "ok") return;
      envoyer(p, Math.random() < 0.6);
    };
    if (anime) {
      ScrollTrigger.create({
        trigger: svg, start: "top bottom", end: "bottom top",
        onToggle: (self) => {
          clearInterval(minuterie);
          if (self.isActive) minuterie = setInterval(battement, 650);
        }
      });
    }
    $("#netToggle").addEventListener("click", () => {
      if (reseau.etat === "sync") return;
      if (reseau.etat === "ok") {
        reseau.etat = "off";
        reseau.file = 1;
      } else {
        reseau.etat = "sync";
        const n = reseau.file;
        for (let i = 0; i < n; i++) {
          setTimeout(() => { envoyer(caisse, true); reseau.file = Math.max(0, reseau.file - 1); majReseau(); }, i * 260);
        }
        setTimeout(() => { reseau.etat = "ok"; majReseau(); }, n * 260 + 1250);
      }
      caisse.ligne.classList.toggle("is-off", reseau.etat === "off");
      caisse.g.classList.toggle("is-off", reseau.etat === "off");
      majReseau();
    });
  }

  /* =========================== Démarrage =========================== */
  const annee = $("#annee");
  if (annee) annee.textContent = String(new Date().getFullYear());
  initCartes();
  initTelechargements();
  initReseau();
  appliquerLangue(LANG);
  initCurseur();
  initHero();
  initGalerie();
  initApparitions();
  initBandes();
  initIA();
  initComparateur();
  if (hasGsap) {
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => ScrollTrigger.refresh());
    addEventListener("load", () => ScrollTrigger.refresh());
  }
  preloader().then(() => {
    introHero();
    if (location.hash) setTimeout(() => allerA(location.hash, true), 60);
  });
})();
