/* Pass 3 effects-only overlays for the pack-page reveal.
   Floor, Near and Hit use the generic overlays. Big hit and Top use the pack line.
   WebM with alpha where it plays; sprite sheet on Safari and iOS; poster when motion is reduced or skipped.
   Only the real tier overlay is loaded. */
(function () {
  "use strict";
  const SLOT = { x: 0.231481, y: 0.246875, w: 0.537037, h: 0.422917 };
  const LINES = ["pokemon", "onepiece", "gundam", "yugioh", "unionarena", "riftbound", "allgames"];

  function preferSprite() {
    const ua = navigator.userAgent || "";
    const iOS = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    const safari = /Safari/.test(ua) && !/Chrome|Chromium|CriOS|FxiOS|Edg|OPR|Android/.test(ua);
    return iOS || safari;
  }

  window.OUV_FX = {
    attach(stage, cardsEl, pack) {
      const box = stage.querySelector("#fxOverlay");
      const video = stage.querySelector("#fxVideo");
      const canvas = stage.querySelector("#fxSprite");
      const poster = stage.querySelector("#fxPoster");
      const title = stage.querySelector("#titlecard");
      let token = 0;
      let raf = 0;

      function line() {
        const id = String(pack.id || "").toLowerCase();
        if (id.indexOf("all") === 0) return "allgames";
        for (const l of LINES) if (id.indexOf(l) === 0) return l;
        if (id.indexOf("union") === 0) return "unionarena";
        if (id.indexOf("rift") === 0) return "riftbound";
        return "allgames";
      }
      function overlayId(lvl) {
        if (lvl <= 0) return "reveal_floor_fx";
        if (lvl === 1) return "reveal_near_fx";
        if (lvl === 2) return "reveal_hit_fx";
        if (lvl === 3) return "reveal_bighit_" + line() + "_fx";
        return "reveal_top_" + line() + "_fx";
      }
      function layout() {
        const sr = stage.getBoundingClientRect();
        if (!sr.width || !sr.height) return;
        let h = sr.height;
        let w = h * 540 / 960;
        if (w > sr.width) { w = sr.width; h = w * 960 / 540; }
        const left = (sr.width - w) / 2;
        const top = (sr.height - h) / 2;
        box.style.width = w + "px";
        box.style.height = h + "px";
        box.style.left = left + "px";
        box.style.top = top + "px";
        cardsEl.style.left = left + "px";
        cardsEl.style.top = top + "px";
        cardsEl.style.width = w + "px";
        cardsEl.style.height = h + "px";
        cardsEl.style.right = "auto";
        cardsEl.style.bottom = "auto";
        const slotBottom = top + (SLOT.y + SLOT.h) * h;
        title.style.top = (slotBottom + Math.max(8, h * 0.02)) + "px";
        title.style.bottom = "auto";
      }
      function stop() {
        token++;
        if (raf) { cancelAnimationFrame(raf); raf = 0; }
        try { video.pause(); } catch (e) {}
      }
      function showPoster(id) {
        video.hidden = true;
        canvas.hidden = true;
        poster.hidden = false;
        poster.src = "assets/overlays/" + id + "_poster.png";
        box.hidden = false;
      }
      function playSprite(id, mine, still) {
        video.hidden = true;
        poster.hidden = true;
        canvas.hidden = false;
        box.hidden = false;
        Promise.all([
          fetch("assets/overlays/" + id + "_sprite.json").then((r) => r.json()),
          new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = "assets/overlays/" + id + "_sprite.png"; })
        ]).then(([meta, img]) => {
          if (mine !== token) return;
          const frames = meta.frames || [];
          const g = canvas.getContext("2d");
          canvas.width = meta.frame_w;
          canvas.height = meta.frame_h;
          const draw = (fr) => { g.clearRect(0, 0, canvas.width, canvas.height); g.drawImage(img, fr.x, fr.y, fr.w, fr.h, 0, 0, canvas.width, canvas.height); };
          if (still || !frames.length) { draw(frames[frames.length - 1] || { x: 0, y: 0, w: meta.frame_w, h: meta.frame_h }); return; }
          const t0 = performance.now();
          const tick = () => {
            if (mine !== token) return;
            const t = performance.now() - t0;
            let fr = frames[0];
            for (const f of frames) { if (f.t_ms <= t) fr = f; else break; }
            draw(fr);
            if (t < frames[frames.length - 1].t_ms + 80) raf = requestAnimationFrame(tick);
          };
          tick();
        }).catch(() => { if (mine === token) showPoster(id); });
      }
      function start(lvl, mode) {
        const id = overlayId(lvl);
        stage.classList.add("fx-live", "fx-below");
        stage.dataset.overlay = id;
        layout();
        box.hidden = false;
        stop();
        const mine = token;
        const still = mode === "poster";
        if (still) {
          if (preferSprite()) playSprite(id, mine, true);
          else showPoster(id);
          return id;
        }
        if (preferSprite()) { playSprite(id, mine, false); return id; }
        poster.hidden = true;
        canvas.hidden = true;
        video.hidden = false;
        video.muted = true;
        video.src = "assets/overlays/" + id + ".webm";
        const fail = () => { if (mine === token) playSprite(id, mine, false); };
        video.onerror = fail;
        const pp = video.play();
        if (pp && pp.catch) pp.catch(fail);
        return id;
      }
      function hide() {
        stop();
        box.hidden = true;
        stage.classList.remove("fx-live", "fx-below");
        delete stage.dataset.overlay;
      }
      addEventListener("resize", () => { if (stage.classList.contains("fx-live")) layout(); });
      return { start, hide, layout, overlayId, line };
    }
  };
})();
