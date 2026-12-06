import { getRoleSvg } from "./art.js";

// Coordinates within the supplied effects sheet. Captions are drawn by the UI.
const frames = {
  mom: "137 76 425 309",
  guard: "717 75 420 307",
  doctor: "1309 68 370 310",
  loyalist: "1812 95 475 279",
  cowboy: "157 484 390 343",
  knight: "730 485 392 328",
  detective: "1313 485 363 322",
  killer: "1835 487 424 335",
  assassin: "154 914 411 343",
  lord: "677 909 496 350",
  reaper: "1291 910 439 353",
  undead: "1872 914 384 351",
  cactus: "99 1360 462 328",
  madman: "710 1351 434 341",
  demon: "1286 1432 446 270",
  trickster: "1853 1364 413 326",
};
const cardPhotos = { undead: "full", assassin: "full", trickster: "side", killer: "side" };

const scope = '<circle cx="39" cy="39" r="24" fill="none"/><path d="M39 7v22m0 20v22M7 39h22m20 0h22M39 35v8m-4-4h8" fill="none"/>';
const pistols = '<path d="M8 26h47l7 7v9H40l-8 23H19l6-23H8z"/><path d="M24 42h16l-2 9H26m14-18h15" fill="none"/><path d="M55 52h18l-3 6h-9l-4 11h-6z"/>';
const cardMotifs = {
  mom: '<path d="M11 38q6-4 14 3l9 9 13-3q8 0 7 7l-21 10q-5 2-10-1L8 51zM57 20q-8-10-15-2-7 9 15 21 22-12 15-21-7-8-15 2z"/>',
  guard: '<path d="M40 9 66 20v19q0 20-26 34Q14 59 14 39V20z"/><path d="M40 17 59 25v14q0 16-19 26-19-10-19-26V25z" fill="none"/>',
  doctor: '<path d="M33 13h14v20h20v14H47v20H33V47H13V33h20z"/>',
  cactus: '<path d="M29 68V44c-11 0-18-8-18-20v-8h9v9q0 9 9 10V19c0-17 22-17 22 0v19q9 0 9-10v-8h10v9c0 12-7 19-19 19v20z"/><path d="M36 23v28m9-30v36M23 68h37" fill="none"/>',
  cowboy: pistols,
  bounty: scope,
  knight: '<path d="M9 10 23 14 60 49 48 61 12 24zm61 0-3 14-35 37-12-12 37-35z"/><path d="m45 59 14-14m-9 10 11 12m-29-8L19 45m8 10L16 67" fill="none"/>',
  detective: '<circle cx="33" cy="31" r="22" fill="none" stroke-width="8"/><path d="m49 48 19 19" fill="none" stroke-width="10"/>',
  killer: '<path d="M46 15 70 26v17q0 15-24 28L23 56 46 52z"/><path d="m8 14 33 23-11 14L8 31zm2 45 28-22m-10 13-8 19" fill="none" stroke-width="5"/>',
  reaper: '<path d="M17 20q24-18 54 6-22-5-36 12z"/><path d="M38 29 20 69" fill="none" stroke-width="5"/><path d="M47 50a12 12 0 1 1 20 9l-2 7H50l-1-7z"/>',
  madman: '<circle cx="40" cy="40" r="29" fill="none"/><path d="M22 44q18 12 36 0-4 17-18 17T22 44z"/><path d="m23 35 8-7 6 7m6 0 7-7 8 7" fill="none"/>',
  demon: '<path d="M6 57V43l10-7 2-18q1-5 5-3l3 15 9-10q4-3 6 1l-6 14 6 9-7 16zm68 0V43l-10-7-2-18q-1-5-5-3l-3 15-9-10q-4-3-6 1l6 14-6 9 7 16z"/>',
};

export function skillArt(key) {
  if (!Object.hasOwn(frames, key)) return "";
  return `<svg class="skill-art skill-art-${key}" viewBox="${frames[key]}" aria-hidden="true" focusable="false">
    <image href="/static/assets/vfx/role-effects.jpg" width="2400" height="1792" />
  </svg>`;
}

export function roleCardArt(player) {
  if (!player.role) return "";
  if (Object.hasOwn(cardPhotos, player.role)) {
    return `<span class="role-card-art role-card-photo role-card-photo-${cardPhotos[player.role]}" aria-hidden="true">
      <img src="/static/assets/roles/${player.role}-card.jpg" alt="" />
    </span>`;
  }
  if (player.role === "bounty" && player.bounty_rogue) {
    return '<span class="role-card-art role-card-wanted" aria-hidden="true">赏金令</span>';
  }

  if (Object.hasOwn(cardMotifs, player.role)) {
    return `<span class="role-card-art" aria-hidden="true"><svg class="role-card-motif" viewBox="0 0 80 80">
      ${cardMotifs[player.role]}
    </svg></span>`;
  }

  let art;
  switch (player.role) {
    case "loyalist":
      art = `<svg viewBox="0 0 80 80">
        <path d="M54 27Q63 10 72 15" fill="none" stroke="#713f12" stroke-width="4" stroke-linecap="round"/>
        <path d="m72 8 3 5 5 2-5 3-3 5-2-5-6-3 6-2Z" fill="#ffc312"/>
        <rect x="14" y="27" width="17" height="37" rx="5" fill="#dc2626" stroke="#7f1d1d" stroke-width="3"/>
        <rect x="31" y="22" width="17" height="42" rx="5" fill="#ef4444" stroke="#7f1d1d" stroke-width="3"/>
        <rect x="48" y="28" width="17" height="36" rx="5" fill="#dc2626" stroke="#7f1d1d" stroke-width="3"/>
        <path d="M13 40H66M13 50H66" stroke="#92400e" stroke-width="5"/>
      </svg>`;
      break;
    case "lord":
      art = `<svg viewBox="0 0 80 80">
        <path d="M5 12 75 69M75 12 5 69" stroke="#531a37" stroke-width="9" stroke-linecap="round"/>
        <path d="M5 12 75 69M75 12 5 69" stroke="#f4a7bb" stroke-width="4" stroke-dasharray="5 6" stroke-linecap="round"/>
        <path d="m21 44-3-19 12 8 10-16 10 16 12-8-3 19Z" fill="#ffc65b" stroke="#531a37" stroke-width="3" stroke-linejoin="round"/>
        <rect x="27" y="45" width="26" height="22" rx="4" fill="#9f2450" stroke="#531a37" stroke-width="3"/>
        <path d="M40 51V60" stroke="#fff3c4" stroke-width="4" stroke-linecap="round"/>
      </svg>`;
      break;
    default:
      art = getRoleSvg(player.role);
  }
  return `<span class="role-card-art" aria-hidden="true">${art}</span>`;
}
