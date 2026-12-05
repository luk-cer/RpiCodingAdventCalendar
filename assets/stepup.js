/* stepup.js — optional step-up challenges, unlocked per finished day (stored in this browser). */
(function () {
  "use strict";
  const KEY = "advent-done";
  const read = () => { try { const v = JSON.parse(localStorage.getItem(KEY)); return Array.isArray(v) ? v : []; } catch (e) { return []; } };
  const save = (v) => { try { localStorage.setItem(KEY, JSON.stringify(v)); return true; } catch (e) { return false; } };
  const pad = (n) => String(n).padStart(2, "0");

  function gate(el) {
    const n = +el.dataset.gate;
    let done = read().includes(n);
    function draw() {
      el.innerHTML = "<div class='note'><p><b>⚡ Optional step-up challenge</b> — not part of the advent calendar, and it needs extra parts.</p><p></p></div>";
      const p = el.querySelectorAll("p")[1];
      if (done) {
        p.innerHTML = "<a href='../stepup/day" + pad(n) + ".html'><b>Open step-up challenge " + n + " ▶</b></a>";
      } else {
        const b = document.createElement("button");
        b.type = "button"; b.className = "stepup-btn";
        b.textContent = "✅ I finished Day " + n + " — unlock the step-up";
        b.addEventListener("click", () => { const v = read(); if (!v.includes(n)) v.push(n); save(v); done = true; draw(); });
        p.appendChild(b);
      }
    }
    draw();
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-gate]").forEach(gate);
    const s = document.body.dataset.stepup;
    if (!s) return;
    const done = read();
    if (s === "index") {
      document.querySelectorAll(".st").forEach((e) => { e.textContent = done.includes(+e.dataset.n) ? "🔓" : "🔒"; });
      return;
    }
    const open = done.includes(+s);
    document.getElementById("content").hidden = !open;
    document.getElementById("locked").hidden = open;
  });
})();
