/* QClaude — иконки интерфейса (те же, что в mockup/index.html). Линейные, 24×24, stroke 1.8, currentColor.
   Использование:
     <script src="icons.js"></script>
     <i data-i="van"></i> … затем QCIcons.hydrate()            // заменит <i data-i> на <svg class="qc-ic">
     el.innerHTML = QCIcons.ic("route")                        // строка <svg>
   Размер иконки = font-size родителя (1em). Цвет = color родителя.
   Сгенерировано из mockup/index.html (const ICONS); при изменении иконок там — перегенерировать. */
(function () {
const ICONS = {
  scooter: '<circle cx="5.5" cy="18" r="2.5"/><circle cx="18.5" cy="18" r="2.5"/><path d="M8 18h7.5l1.8-12.5"/><path d="M14.5 5.5h4.5"/>',
  moon: '<path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>',
  timer: '<circle cx="12" cy="13.5" r="7.5"/><path d="M12 13.5V9.5M10 2.5h4M18.5 6.5l1.2-1.2"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
  traffic: '<rect x="7.5" y="2.5" width="9" height="19" rx="3"/><circle cx="12" cy="7.3" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="12" cy="16.7" r="1.5"/>',
  cloud: '<path d="M7 18.5h10.2a4.3 4.3 0 0 0 .6-8.6A6 6 0 0 0 6.3 11a3.8 3.8 0 0 0 .7 7.5z"/>',
  rain: '<path d="M7 15h10.2a4.3 4.3 0 0 0 .6-8.6A6 6 0 0 0 6.3 7.5 3.8 3.8 0 0 0 7 15z"/><path d="M8.5 18l-1 2.5M12.5 18l-1 2.5M16.5 18l-1 2.5"/>',
  snow: '<path d="M12 2.5v19M3.8 7.25l16.4 9.5M3.8 16.75l16.4-9.5"/><path d="M9.5 3.8 12 6.2l2.5-2.4M9.5 20.2 12 17.8l2.5 2.4"/>',
  fog: '<path d="M7 13h10.2a4.3 4.3 0 0 0 .6-8.6A6 6 0 0 0 6.3 5.5 3.8 3.8 0 0 0 7 13z"/><path d="M4 16.5h16M6 20h12"/>',
  bolt: '<path d="M7 14.5h10.2a4.3 4.3 0 0 0 .6-8.6A6 6 0 0 0 6.3 7 3.8 3.8 0 0 0 7 14.5z"/><path d="m12.5 13.5-2 4h3l-2 4"/>',
  route: '<circle cx="6" cy="18" r="2.3"/><circle cx="18" cy="6" r="2.3"/><path d="M8.3 18H16a3 3 0 0 0 0-6H8a3 3 0 0 1 0-6h7.7"/>',
  box: '<path d="M3.5 7.5 12 3.5l8.5 4v9L12 20.5l-8.5-4z"/><path d="m3.5 7.5 8.5 4 8.5-4M12 11.5v9M7.8 5.5l8.5 4"/>',
  target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r=".6" fill="currentColor"/>',
  van: '<path d="M2.5 6.5h11v10h-11z"/><path d="M13.5 9.5h4l3 3.5v3.5h-7"/><circle cx="6.5" cy="17" r="2" fill="currentColor" stroke="none"/><circle cx="17" cy="17" r="2" fill="currentColor" stroke="none"/>',
  cube: '<path d="M12 2.8 20.5 7.5v9L12 21.2 3.5 16.5v-9z"/><path d="m3.5 7.5 8.5 4.8 8.5-4.8M12 12.3v8.9"/>',
  square: '<rect x="4" y="4" width="16" height="16" rx="3"/>',
  map: '<path d="M3 6.2 9 3.5l6 2.7 6-2.7v14.3L15 20.5l-6-2.7-6 2.7z"/><path d="M9 3.5v14.3M15 6.2v14.3"/>',
  globe: '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="3.8" ry="9"/><path d="M3 12h18"/>',
  graph: '<circle cx="5.5" cy="6" r="2.2"/><circle cx="18.5" cy="8" r="2.2"/><circle cx="9" cy="18.5" r="2.2"/><path d="M7.6 6.4l8.7 1.3M17 9.7l-6.4 7.2M6.2 8.1l2.1 8.3"/>',
  list: '<path d="M9 6h11.5M9 12h11.5M9 18h11.5"/><circle cx="4.5" cy="6" r="1" fill="currentColor"/><circle cx="4.5" cy="12" r="1" fill="currentColor"/><circle cx="4.5" cy="18" r="1" fill="currentColor"/>',
  play: '<path d="M8 4.8v14.4c0 .8.9 1.3 1.6.9l11.2-7.2c.6-.4.6-1.4 0-1.8L9.6 3.9C8.9 3.5 8 4 8 4.8z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  compass: '<circle cx="12" cy="12" r="9.2"/><path d="M12 4.6 14.6 12H9.4z" fill="#FF3B30" stroke="none"/><path d="M12 19.4 9.4 12h5.2z" fill="currentColor" stroke="none" opacity=".45"/>',
  pause: '<rect x="6" y="4.5" width="4.2" height="15" rx="1.2"/><rect x="13.8" y="4.5" width="4.2" height="15" rx="1.2"/>',
  restart: '<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3"/><path d="M4.5 3.5v4h4"/>',
  nosign: '<circle cx="12" cy="12" r="8.5"/><path d="M7.5 12h9" stroke-width="2.6"/>',
  up: '<circle cx="12" cy="12" r="9.2"/><path d="M12 16.5V7.8M8.2 11.4 12 7.6l3.8 3.8"/>',
  down: '<circle cx="12" cy="12" r="9.2"/><path d="M12 7.5v8.7M8.2 12.6l3.8 3.8 3.8-3.8"/>',
  alert: '<path d="M10.3 3.9 2.6 17.3c-.8 1.3.2 2.9 1.7 2.9h15.4c1.5 0 2.5-1.6 1.7-2.9L13.7 3.9c-.8-1.3-2.6-1.3-3.4 0z"/><path d="M12 9.2v4.3"/><circle cx="12" cy="16.6" r=".5" fill="currentColor"/>',
};
  const ic = n => `<svg class="qc-ic" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;
  const hydrate = (root = document) => root.querySelectorAll("i[data-i]").forEach(el => { el.outerHTML = ic(el.dataset.i); });
  window.QCIcons = { ICONS, ic, hydrate, names: Object.keys(ICONS) };
})();
