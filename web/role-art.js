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

const ILLUSTRATED_ROLE_SVGS = {
  mom: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="momBg" cx="76%" cy="50%" r="66%">
        <stop offset="0%" stop-color="#881337" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#3b0722" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#140410" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#momBg)" />
    <g fill="none" stroke="#fda4af" opacity="0.55">
      <circle cx="242" cy="58" r="46" stroke-width="2" stroke-dasharray="7 5" />
      <circle cx="242" cy="58" r="34" stroke-width="1.6" opacity="0.7" />
    </g>
    <g stroke="#290512" stroke-width="2.4" stroke-linejoin="round">
      <path d="M188 54 C196 34, 214 34, 224 46 C214 58, 200 62, 188 54 Z" fill="#fef3c7" />
      <path d="M296 54 C288 34, 270 34, 260 46 C270 58, 284 62, 296 54 Z" fill="#fef3c7" />
      <path d="M242 92 C210 70, 206 38, 226 30 C236 26, 242 36, 242 42 C242 36, 248 26, 258 30 C278 38, 274 70, 242 92 Z" fill="#fb7185" />
      <polygon points="228,28 234,16 242,24 250,16 256,28" fill="#fde047" />
    </g>
    <circle cx="200" cy="28" r="2.5" fill="#fde047" />
    <circle cx="286" cy="86" r="2.8" fill="#fda4af" />
  </svg>`,
  guard: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="grdBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#1d4ed8" stop-opacity="0.92" />
        <stop offset="55%" stop-color="#0f172a" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#060c1c" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#grdBg)" />
    <g fill="none" stroke="#38bdf8" opacity="0.62">
      <circle cx="242" cy="60" r="46" stroke-width="2.2" stroke-dasharray="10 6" />
      <circle cx="242" cy="60" r="34" stroke-width="1.6" />
    </g>
    <g stroke="#081226" stroke-width="2.5" stroke-linejoin="round">
      <path d="M214 26 L270 26 L268 68 L242 96 L216 68 Z" fill="#38bdf8" />
      <path d="M222 34 L262 34 L260 64 L242 86 L224 64 Z" fill="#1e40af" />
      <path d="M242 74 C228 64, 226 49, 235 45 C239 43, 242 47, 242 50 C242 47, 245 43, 249 45 C258 49, 256 64, 242 74 Z" fill="#f472b6" />
    </g>
    <circle cx="196" cy="30" r="2.5" fill="#93c5fd" />
    <circle cx="290" cy="88" r="2.5" fill="#67e8f9" />
  </svg>`,
  loyalist: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="loyBg" cx="76%" cy="50%" r="66%">
        <stop offset="0%" stop-color="#9a3412" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#451a03" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#160904" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#loyBg)" />
    <g stroke="#fbbf24" stroke-width="2" opacity="0.5">
      <line x1="242" y1="60" x2="188" y2="20" />
      <line x1="242" y1="60" x2="296" y2="22" />
      <line x1="242" y1="60" x2="298" y2="96" />
      <line x1="242" y1="60" x2="192" y2="98" />
    </g>
    <g stroke="#290a04" stroke-width="2.4" stroke-linejoin="round">
      <path d="M254 34 Q266 16 280 22" fill="none" stroke="#fbbf24" stroke-width="3.2" stroke-linecap="round" />
      <polygon points="282,12 286,20 294,22 286,26 284,34 278,26 270,22 278,20" fill="#fde047" />
      <rect x="214" y="40" width="16" height="50" rx="5" fill="#dc2626" />
      <rect x="232" y="34" width="16" height="56" rx="5" fill="#ef4444" />
      <rect x="250" y="42" width="16" height="48" rx="5" fill="#dc2626" />
      <rect x="212" y="54" width="56" height="8" rx="2" fill="#fbbf24" />
      <rect x="212" y="70" width="56" height="8" rx="2" fill="#fbbf24" />
    </g>
  </svg>`,
  cowboy: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="cowBg" cx="76%" cy="48%" r="65%">
        <stop offset="0%" stop-color="#b45309" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#431407" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#170804" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#cowBg)" />
    <g fill="none" stroke="#fbbf24" opacity="0.65">
      <circle cx="242" cy="60" r="42" stroke-width="2.2" />
      <line x1="242" y1="12" x2="242" y2="30" stroke-width="2.6" />
      <line x1="242" y1="90" x2="242" y2="108" stroke-width="2.6" />
      <line x1="194" y1="60" x2="212" y2="60" stroke-width="2.6" />
      <line x1="272" y1="60" x2="290" y2="60" stroke-width="2.6" />
    </g>
    <g stroke="#1f0903" stroke-width="2.4" stroke-linejoin="round">
      <path d="M210 44 L268 44 L274 52 L254 56 L246 86 L232 86 L238 58 L212 58 Z" fill="#fde047" />
      <circle cx="242" cy="60" r="6" fill="#ef4444" />
    </g>
    <circle cx="196" cy="28" r="2.4" fill="#fef08a" />
    <circle cx="288" cy="92" r="2.6" fill="#fb923c" />
  </svg>`,
  knight: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="kniBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#0369a1" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#0f172a" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#060c1a" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#kniBg)" />
    <circle cx="242" cy="60" r="44" fill="none" stroke="#38bdf8" stroke-width="2" stroke-dasharray="8 6" opacity="0.65" />
    <g stroke="#081326" stroke-width="2.4" stroke-linejoin="round">
      <polygon points="196,24 208,18 266,76 254,84" fill="#e0f2fe" />
      <polygon points="288,24 276,18 218,76 230,84" fill="#e0f2fe" />
      <rect x="248" y="68" width="24" height="8" rx="3" fill="#fbbf24" transform="rotate(-45 260 72)" />
      <rect x="212" y="68" width="24" height="8" rx="3" fill="#fbbf24" transform="rotate(45 224 72)" />
      <polygon points="242,28 266,54 242,88 218,54" fill="#38bdf8" />
    </g>
    <circle cx="242" cy="56" r="5" fill="#fef08a" />
  </svg>`,
  doctor: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="docBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#047857" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#022c22" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#031410" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#docBg)" />
    <circle cx="242" cy="60" r="44" fill="none" stroke="#34d399" stroke-width="2.4" opacity="0.72" />
    <circle cx="242" cy="60" r="34" fill="none" stroke="#6ee7b7" stroke-width="1.8" stroke-dasharray="6 5" opacity="0.8" />
    <g stroke="#022c22" stroke-width="2.5" stroke-linejoin="round">
      <rect x="232" y="28" width="20" height="64" rx="5" fill="#34d399" />
      <rect x="210" y="50" width="64" height="20" rx="5" fill="#6ee7b7" />
    </g>
    <circle cx="200" cy="30" r="3.5" fill="#a7f3d0" />
    <circle cx="286" cy="86" r="3" fill="#34d399" />
    <circle cx="284" cy="30" r="2.4" fill="#ecfdf5" />
  </svg>`,
  detective: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="detBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#1e40af" stop-opacity="0.92" />
        <stop offset="55%" stop-color="#0f172a" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#060914" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#detBg)" />
    <polygon points="234,54 190,16 190,94" fill="#38bdf8" opacity="0.2" />
    <g stroke="#090d1e" stroke-width="2.5" stroke-linejoin="round">
      <rect x="252" y="64" width="32" height="12" rx="5" fill="#fbbf24" transform="rotate(42 268 70)" />
      <circle cx="234" cy="52" r="26" fill="#0f172a" stroke="#fbbf24" stroke-width="4" />
      <circle cx="234" cy="52" r="18" fill="#38bdf8" fill-opacity="0.35" stroke="#93c5fd" stroke-width="2" />
      <path d="M224 46 Q234 38 244 46" fill="none" stroke="#e0f2fe" stroke-width="2.5" stroke-linecap="round" />
    </g>
    <circle cx="282" cy="28" r="2.6" fill="#fde047" />
  </svg>`,
  killer: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="kilBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#991b1b" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#2c060c" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#0e0305" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#kilBg)" />
    <g fill="none" stroke="#ff4757" stroke-linecap="round" opacity="0.78">
      <path d="M190 92 Q238 46 292 22" stroke-width="4.5" />
      <path d="M198 100 Q246 58 298 36" stroke-width="2.6" />
    </g>
    <g stroke="#180408" stroke-width="2.4" stroke-linejoin="round">
      <polygon points="242,18 258,64 242,74 226,64" fill="#f8fafc" />
      <rect x="224" y="70" width="36" height="8" rx="3" fill="#ff4757" />
      <rect x="237" y="78" width="10" height="20" rx="3" fill="#be123c" />
    </g>
    <circle cx="272" cy="86" r="3" fill="#fda4af" />
  </svg>`,
  assassin: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="assBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#831843" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#28071a" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#0d030b" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#assBg)" />
    <circle cx="242" cy="60" r="38" fill="none" stroke="#fb7185" stroke-width="2.2" stroke-dasharray="8 6" opacity="0.72" />
    <g stroke="#140410" stroke-width="2.4" stroke-linejoin="round">
      <polygon points="204,26 260,72 252,82 196,34" fill="#f43f5e" />
      <polygon points="280,26 224,72 232,82 288,34" fill="#fecdd3" />
      <circle cx="242" cy="60" r="10" fill="#be123c" stroke="#fda4af" stroke-width="2" />
    </g>
    <circle cx="242" cy="60" r="3.5" fill="#fff1f2" />
  </svg>`,
  lord: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="lorBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#701a3c" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#1f0816" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#0c040b" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#lorBg)" />
    <g fill="none" stroke="#94a3b8" stroke-width="4" stroke-dasharray="10 6" opacity="0.78">
      <path d="M188 22 L296 98" />
      <path d="M296 22 L188 98" />
    </g>
    <g stroke="#1f0816" stroke-width="2.5" stroke-linejoin="round">
      <polygon points="212,56 208,30 226,42 242,22 258,42 276,30 272,56" fill="#fbbf24" />
      <rect x="220" y="58" width="44" height="32" rx="6" fill="#9f1239" />
      <circle cx="242" cy="74" r="6" fill="#fde047" />
    </g>
  </svg>`,
  undead: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="undBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#3730a3" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#141338" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#070817" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#undBg)" />
    <g fill="none" stroke="#818cf8" opacity="0.68">
      <circle cx="242" cy="60" r="44" stroke-width="2" stroke-dasharray="7 5" />
      <path d="M198 76 Q210 30 242 20 Q274 30 286 76" stroke="#38bdf8" stroke-width="2.4" />
    </g>
    <g stroke="#0b0c22" stroke-width="2.4" stroke-linejoin="round">
      <path d="M220 56 C218 32, 266 32, 264 56 C264 68, 256 72, 256 84 L228 84 C228 72, 220 68, 220 56 Z" fill="#c7d2fe" />
      <circle cx="233" cy="54" r="5" fill="#0f172a" />
      <circle cx="251" cy="54" r="5" fill="#0f172a" />
      <circle cx="233" cy="54" r="2" fill="#38bdf8" />
      <circle cx="251" cy="54" r="2" fill="#38bdf8" />
    </g>
    <circle cx="196" cy="34" r="2.6" fill="#a5b4fc" />
    <circle cx="288" cy="86" r="2.6" fill="#38bdf8" />
  </svg>`,
  reaper: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="reaBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#581c87" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#1e0b36" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#090414" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#reaBg)" />
    <circle cx="242" cy="58" r="38" fill="#c084fc" fill-opacity="0.16" stroke="#e879f9" stroke-width="2" />
    <g stroke="#0e041c" stroke-width="2.4" stroke-linejoin="round">
      <line x1="238" y1="24" x2="214" y2="96" stroke="#e2e8f0" stroke-width="5" stroke-linecap="round" />
      <path d="M210 28 Q254 8 292 38 Q260 32 232 48 Z" fill="#c084fc" />
    </g>
    <circle cx="278" cy="84" r="2.8" fill="#e879f9" />
    <circle cx="198" cy="26" r="2.4" fill="#d8b4fe" />
  </svg>`,
  cactus: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="cacBg" cx="76%" cy="52%" r="65%">
        <stop offset="0%" stop-color="#166534" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#052e16" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#031209" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#cacBg)" />
    <circle cx="242" cy="60" r="44" fill="none" stroke="#4ade80" stroke-width="2" stroke-dasharray="5 6" opacity="0.65" />
    <g stroke="#042210" stroke-width="2.4" stroke-linejoin="round">
      <rect x="232" y="24" width="20" height="68" rx="10" fill="#22c55e" />
      <path d="M232 58 L214 58 C206 58, 206 40, 214 40 L218 40 L218 50 L232 50 Z" fill="#4ade80" />
      <path d="M252 64 L270 64 C278 64, 278 44, 270 44 L266 44 L266 54 L252 54 Z" fill="#4ade80" />
    </g>
    <g stroke="#fde047" stroke-width="2" stroke-linecap="round">
      <line x1="228" y1="34" x2="220" y2="30" />
      <line x1="256" y1="34" x2="264" y2="30" />
      <line x1="204" y1="48" x2="196" y2="46" />
      <line x1="280" y1="52" x2="288" y2="50" />
    </g>
  </svg>`,
  madman: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="madBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#9f1239" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#310618" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#11030a" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#madBg)" />
    <path d="M242 60 m-42 0 a42 42 0 1 1 74 26" fill="none" stroke="#fde047" stroke-width="2.5" stroke-dasharray="10 6" opacity="0.72" />
    <g stroke="#18030c" stroke-width="2.4" stroke-linejoin="round">
      <circle cx="242" cy="60" r="32" fill="#e11d48" />
      <path d="M222 50 L234 40 L238 52 M246 52 L252 40 L262 50" fill="none" stroke="#fef08a" stroke-width="3" stroke-linecap="round" />
      <path d="M222 66 Q242 84 262 66 Q242 74 222 66 Z" fill="#fff1f2" />
    </g>
    <polygon points="196,24 204,36 196,38 202,50" fill="none" stroke="#fde047" stroke-width="2.4" />
  </svg>`,
  demon: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="demBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#7e22ce" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#3b0764" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#12041d" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#demBg)" />
    <circle cx="242" cy="60" r="44" fill="none" stroke="#f43f5e" stroke-width="2.2" stroke-dasharray="8 6" opacity="0.7" />
    <g stroke="#14031c" stroke-width="2.4" stroke-linejoin="round">
      <path d="M224 44 Q202 22 214 14 Q228 24 236 42 Z" fill="#e879f9" />
      <path d="M260 44 Q282 22 270 14 Q256 24 248 42 Z" fill="#e879f9" />
      <polygon points="242,34 264,62 242,92 220,62" fill="#f43f5e" />
      <polygon points="242,46 254,62 242,80 230,62" fill="#fde047" />
    </g>
  </svg>`,
  bounty: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="bouBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#0f766e" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#042f2e" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#031416" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#bouBg)" />
    <g fill="none" stroke="#2dd4bf" opacity="0.76">
      <circle cx="242" cy="60" r="38" stroke-width="2.5" />
      <circle cx="242" cy="60" r="24" stroke-width="2" />
      <line x1="242" y1="14" x2="242" y2="34" stroke-width="2.8" />
      <line x1="242" y1="86" x2="242" y2="106" stroke-width="2.8" />
      <line x1="196" y1="60" x2="216" y2="60" stroke-width="2.8" />
      <line x1="268" y1="60" x2="288" y2="60" stroke-width="2.8" />
    </g>
    <circle cx="242" cy="60" r="16" fill="#fbbf24" stroke="#042f2e" stroke-width="2.4" />
    <text x="242" y="67" text-anchor="middle" font-size="18" font-weight="900" fill="#451a03">$</text>
  </svg>`,
  trickster: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="triBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#86198f" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#2e1065" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#0f051c" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#triBg)" />
    <circle cx="242" cy="60" r="44" fill="none" stroke="#e879f9" stroke-width="2" stroke-dasharray="9 6" opacity="0.65" />
    <g stroke="#140424" stroke-width="2.4" stroke-linejoin="round">
      <rect x="206" y="34" width="36" height="50" rx="6" fill="#38bdf8" transform="rotate(-12 224 59)" />
      <rect x="242" y="34" width="36" height="50" rx="6" fill="#e879f9" transform="rotate(10 260 59)" />
      <path d="M214 54 Q224 64 234 54" fill="none" stroke="#0f172a" stroke-width="2.6" stroke-linecap="round" />
      <path d="M250 64 Q260 54 270 64" fill="none" stroke="#0f172a" stroke-width="2.6" stroke-linecap="round" />
    </g>
    <circle cx="196" cy="28" r="2.5" fill="#67e8f9" />
    <circle cx="288" cy="90" r="2.5" fill="#f0abfc" />
  </svg>`,
  echo: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="echoBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#4c1d95" stop-opacity="0.95" />
        <stop offset="55%" stop-color="#1e1b4b" stop-opacity="0.95" />
        <stop offset="100%" stop-color="#090b1a" />
      </radialGradient>
      <linearGradient id="echoNeon" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#38bdf8" />
        <stop offset="100%" stop-color="#e879f9" />
      </linearGradient>
    </defs>
    <rect width="320" height="120" fill="url(#echoBg)" />
    <g fill="none" stroke-linecap="round">
      <circle cx="242" cy="60" r="56" stroke="#7c3aed" stroke-width="2" stroke-dasharray="10 6" opacity="0.55" />
      <circle cx="242" cy="60" r="42" stroke="#38bdf8" stroke-width="2.6" opacity="0.7" />
      <circle cx="242" cy="60" r="28" stroke="#e879f9" stroke-width="3" opacity="0.88" />
      <path d="M126 60 Q144 36 162 60 T198 60" stroke="#38bdf8" stroke-width="3" opacity="0.75" />
      <path d="M136 60 Q152 44 168 60 T200 60" stroke="#c084fc" stroke-width="2.2" opacity="0.8" />
    </g>
    <g stroke="#0f172a" stroke-width="2.5" stroke-linejoin="round">
      <polygon points="218,50 250,32 250,88 218,70" fill="url(#echoNeon)" />
      <rect x="206" y="51" width="14" height="18" rx="4" fill="#c084fc" />
      <path d="M258 43 Q272 60 258 77" fill="none" stroke="#67e8f9" stroke-width="3.2" />
      <path d="M268 33 Q288 60 268 87" fill="none" stroke="#f0abfc" stroke-width="2.8" />
    </g>
    <circle cx="242" cy="60" r="6" fill="#f8fafc" stroke="#0f172a" stroke-width="2" />
    <circle cx="176" cy="24" r="2.5" fill="#67e8f9" opacity="0.8" />
    <circle cx="294" cy="26" r="2" fill="#f0abfc" opacity="0.85" />
    <circle cx="288" cy="96" r="2.5" fill="#38bdf8" opacity="0.75" />
  </svg>`,
  vampire: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="vampBg" cx="76%" cy="48%" r="64%">
        <stop offset="0%" stop-color="#881337" stop-opacity="0.92" />
        <stop offset="55%" stop-color="#2a0613" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#0d0308" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#vampBg)" />
    <g fill="none" stroke="#fb7185" opacity="0.55">
      <circle cx="242" cy="60" r="46" stroke-width="2" stroke-dasharray="6 5" />
      <polygon points="242,18 278,82 206,82" stroke-width="2" />
      <polygon points="242,102 278,38 206,38" stroke-width="1.6" />
    </g>
    <g stroke="#1a040c" stroke-width="2.4" stroke-linejoin="round">
      <path d="M222 44 C228 24, 256 24, 262 44 L254 80 L242 96 L230 80 Z" fill="#e11d48" />
      <path d="M232 45 L237 64 L242 45 L247 64 L252 45 Z" fill="#fff1f2" />
      <path d="M180 34 Q194 22 204 34 Q214 22 228 34 Q212 36 204 42 Q196 36 180 34 Z" fill="#18050b" stroke="#fb7185" stroke-width="1.6" />
      <path d="M262 24 Q273 14 281 24 Q289 14 300 24 Q287 26 281 31 Q275 26 262 24 Z" fill="#18050b" stroke="#fb7185" stroke-width="1.6" />
    </g>
    <path d="M242 96 C236 105, 248 109, 242 115" fill="none" stroke="#fda4af" stroke-width="2.5" stroke-linecap="round" />
    <circle cx="282" cy="84" r="3" fill="#fb7185" />
    <circle cx="194" cy="88" r="2.2" fill="#fda4af" opacity="0.75" />
  </svg>`,
  bishop: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="bishBg" cx="76%" cy="44%" r="65%">
        <stop offset="0%" stop-color="#b45309" stop-opacity="0.92" />
        <stop offset="55%" stop-color="#451a03" stop-opacity="0.95" />
        <stop offset="100%" stop-color="#140903" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#bishBg)" />
    <g opacity="0.34" fill="#fde047">
      <polygon points="242,4 202,120 226,120" />
      <polygon points="242,4 258,120 284,120" />
    </g>
    <g fill="none" stroke="#fbbf24">
      <circle cx="242" cy="54" r="42" stroke-width="2.6" opacity="0.8" />
      <circle cx="242" cy="54" r="32" stroke-width="2" stroke-dasharray="5 5" opacity="0.9" />
    </g>
    <g stroke="#291202" stroke-width="2.4" stroke-linejoin="round">
      <rect x="236" y="22" width="12" height="64" rx="3" fill="#fde047" />
      <rect x="218" y="40" width="48" height="12" rx="3" fill="#fbbf24" />
      <path d="M188 78 Q202 64 214 78 Q202 88 188 78 Z" fill="#fef3c7" />
      <path d="M270 80 Q284 66 296 80 Q284 90 270 80 Z" fill="#fef3c7" />
    </g>
    <rect x="198" y="88" width="24" height="16" rx="3" fill="#fef08a" stroke="#291202" stroke-width="2" transform="rotate(-10 210 96)" />
    <circle cx="284" cy="28" r="2.6" fill="#fef08a" />
  </svg>`,
  alchemist: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="alcBg" cx="76%" cy="52%" r="66%">
        <stop offset="0%" stop-color="#0f766e" stop-opacity="0.95" />
        <stop offset="55%" stop-color="#042f2e" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#031518" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#alcBg)" />
    <g fill="none" stroke="#2dd4bf" opacity="0.72">
      <circle cx="242" cy="60" r="46" stroke-width="2.2" />
      <polygon points="242,16 280,82 204,82" stroke-width="2" />
      <polygon points="242,104 280,38 204,38" stroke-width="2" />
    </g>
    <g stroke="#042f2e" stroke-width="2.4" stroke-linejoin="round">
      <path d="M232 32 L252 32 L250 48 L268 82 C270 88, 265 94, 258 94 L226 94 C219 94, 214 88, 216 82 L234 48 Z" fill="#14b8a6" />
      <path d="M220 76 C230 70, 254 82, 264 76 L266 84 C267 89, 263 92, 258 92 L226 92 C221 92, 217 89, 218 84 Z" fill="#a7f3d0" />
      <rect x="272" y="54" width="22" height="34" rx="8" fill="#38bdf8" />
      <rect x="278" y="46" width="10" height="10" rx="2" fill="#e0f2fe" />
    </g>
    <circle cx="242" cy="22" r="4" fill="#5eead4" stroke="#042f2e" stroke-width="1.8" />
    <circle cx="204" cy="40" r="3" fill="#6ee7b7" />
    <circle cx="284" cy="36" r="2.5" fill="#99f6e4" />
  </svg>`,
  ghost: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="ghoBg" cx="76%" cy="50%" r="64%">
        <stop offset="0%" stop-color="#3730a3" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#0f172a" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#050814" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#ghoBg)" />
    <g fill="none" stroke-linecap="round">
      <path d="M242 60 m-46 0 a46 46 0 1 1 82 26" stroke="#38bdf8" stroke-width="3" opacity="0.7" />
      <path d="M242 60 m-32 0 a32 32 0 1 0 58 -20" stroke="#a78bfa" stroke-width="2.6" opacity="0.8" />
    </g>
    <g stroke="#090d1e" stroke-width="2.4" stroke-linejoin="round">
      <path d="M218 76 C214 40, 232 24, 244 24 C260 24, 272 42, 268 78 L258 92 L248 82 L238 94 L228 82 Z" fill="#93c5fd" />
      <circle cx="236" cy="52" r="4.5" fill="#0f172a" />
      <circle cx="252" cy="52" r="4.5" fill="#0f172a" />
      <circle cx="236" cy="52" r="1.8" fill="#67e8f9" />
      <circle cx="252" cy="52" r="1.8" fill="#67e8f9" />
    </g>
    <circle cx="192" cy="34" r="2.6" fill="#bae6fd" />
    <circle cx="290" cy="30" r="2.4" fill="#c4b5fd" />
    <circle cx="286" cy="92" r="3" fill="#38bdf8" />
    <circle cx="198" cy="90" r="2" fill="#a78bfa" />
  </svg>`,
  emperor: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="empBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#991b1b" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#450a0a" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#1a0406" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#empBg)" />
    <g stroke="#fbbf24" stroke-width="2" opacity="0.45">
      <line x1="242" y1="60" x2="184" y2="14" />
      <line x1="242" y1="60" x2="242" y2="4" />
      <line x1="242" y1="60" x2="300" y2="14" />
      <line x1="242" y1="60" x2="306" y2="60" />
      <line x1="242" y1="60" x2="180" y2="60" />
    </g>
    <g stroke="#290808" stroke-width="2.4" stroke-linejoin="round">
      <polygon points="186,28 206,28 206,86 196,76 186,86" fill="#dc2626" />
      <polygon points="278,28 298,28 298,86 288,76 278,86" fill="#dc2626" />
      <path d="M214 34 L270 34 L268 72 L242 96 L216 72 Z" fill="#fbbf24" />
      <path d="M222 42 L262 42 L260 68 L242 86 L224 68 Z" fill="#b91c1c" />
      <polygon points="224,32 232,18 242,28 252,18 260,32" fill="#fde047" />
      <rect x="239" y="34" width="6" height="58" rx="2" fill="#fef3c7" />
      <rect x="228" y="48" width="28" height="6" rx="2" fill="#fde047" />
    </g>
  </svg>`,
  succubus: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="sucBg" cx="76%" cy="50%" r="65%">
        <stop offset="0%" stop-color="#9d174d" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#3b0764" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#160324" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#sucBg)" />
    <g fill="none" stroke-linecap="round">
      <path d="M180 94 Q212 68 242 84 T304 42" stroke="#f472b6" stroke-width="3.2" opacity="0.85" />
      <polygon points="298,38 309,38 304,50" fill="#f472b6" stroke="#1e042e" stroke-width="1.6" />
    </g>
    <g stroke="#1e042e" stroke-width="2.5" stroke-linejoin="round">
      <path d="M242 92 C210 72, 204 40, 224 30 C235 25, 242 35, 242 41 C242 35, 249 25, 260 30 C280 40, 274 72, 242 92 Z" fill="#ec4899" />
      <path d="M226 40 Q232 34 238 42" fill="none" stroke="#fbcfe8" stroke-width="2.8" stroke-linecap="round" />
    </g>
    <circle cx="196" cy="34" r="3.5" fill="#f472b6" opacity="0.7" />
    <circle cx="288" cy="84" r="3" fill="#e879f9" opacity="0.75" />
    <circle cx="212" cy="92" r="2.2" fill="#fbcfe8" opacity="0.8" />
  </svg>`,
  thief: `<svg class="role-card-svg role-card-illustrated" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>
      <radialGradient id="thiBg" cx="76%" cy="52%" r="65%">
        <stop offset="0%" stop-color="#312e81" stop-opacity="0.94" />
        <stop offset="55%" stop-color="#0f172a" stop-opacity="0.96" />
        <stop offset="100%" stop-color="#050814" />
      </radialGradient>
    </defs>
    <rect width="320" height="120" fill="url(#thiBg)" />
    <g fill="none" stroke="#818cf8" stroke-width="3" stroke-linecap="round" opacity="0.85">
      <path d="M188 26 L232 70" />
      <path d="M202 20 L246 64" />
      <path d="M216 26 L260 70" />
    </g>
    <g stroke="#090d1e" stroke-width="2.4" stroke-linejoin="round">
      <path d="M224 44 L260 44 L252 54 C270 62, 274 96, 242 96 C210 96, 214 62, 232 54 Z" fill="#d97706" />
      <rect x="228" y="48" width="28" height="7" rx="3" fill="#fbbf24" />
      <text x="242" y="83" text-anchor="middle" font-size="20" font-weight="900" fill="#fef3c7" stroke="none">$</text>
      <circle cx="278" cy="84" r="9" fill="#fbbf24" />
      <polygon points="204,76 216,66 226,78 214,90" fill="#38bdf8" />
    </g>
  </svg>`
};

const VECTOR_SKILL_SVGS = {
  echo: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="46" fill="none" stroke="#38bdf8" stroke-width="4" stroke-dasharray="14 8" opacity="0.85" />
    <circle cx="60" cy="60" r="31" fill="none" stroke="#e879f9" stroke-width="4.5" />
    <circle cx="60" cy="60" r="14" fill="#c084fc" stroke="#0f172a" stroke-width="3" />
  </svg>`,
  echo_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <polygon points="60,14 100,60 60,106 20,60" fill="rgba(124,58,237,0.35)" stroke="#67e8f9" stroke-width="4" />
    <circle cx="60" cy="60" r="22" fill="none" stroke="#f0abfc" stroke-width="4" stroke-dasharray="10 6" />
    <circle cx="60" cy="60" r="7" fill="#fff" />
  </svg>`,
  vampire: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="44" fill="rgba(136,19,55,0.4)" stroke="#fb7185" stroke-width="4" stroke-dasharray="8 6" />
    <path d="M40 38 L50 76 L60 44 L70 76 L80 38 Z" fill="#fff1f2" stroke="#1a040c" stroke-width="3" stroke-linejoin="round" />
  </svg>`,
  vampire_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="42" fill="rgba(225,29,72,0.32)" stroke="#e11d48" stroke-width="4" />
    <path d="M40 34 L50 70 L60 40 L70 70 L80 34" fill="none" stroke="#fda4af" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" />
    <path d="M60 76 C52 88, 68 92, 60 104" fill="none" stroke="#fb7185" stroke-width="4.5" stroke-linecap="round" />
  </svg>`,
  bishop: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="44" fill="rgba(251,191,36,0.22)" stroke="#fde047" stroke-width="4" />
    <rect x="53" y="24" width="14" height="72" rx="4" fill="#fde047" stroke="#291202" stroke-width="3" />
    <rect x="28" y="44" width="64" height="14" rx="4" fill="#fbbf24" stroke="#291202" stroke-width="3" />
  </svg>`,
  bishop_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <ellipse cx="60" cy="30" rx="34" ry="11" fill="none" stroke="#fde047" stroke-width="5" />
    <polygon points="36,36 84,36 96,104 24,104" fill="rgba(253,224,71,0.26)" />
    <path d="M34 74 Q48 56 60 74 Q72 56 86 74" fill="none" stroke="#fef3c7" stroke-width="4.5" stroke-linecap="round" />
  </svg>`,
  alchemist: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="44" fill="rgba(15,118,110,0.34)" stroke="#2dd4bf" stroke-width="4" />
    <polygon points="60,18 96,82 24,82" fill="none" stroke="#5eead4" stroke-width="3.5" />
    <polygon points="60,102 96,38 24,38" fill="none" stroke="#34d399" stroke-width="3.5" />
  </svg>`,
  ghost: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <path d="M60 60 m-44 0 a44 44 0 1 1 78 24" fill="none" stroke="#38bdf8" stroke-width="5" stroke-linecap="round" />
    <path d="M60 60 m-26 0 a26 26 0 1 0 48 -18" fill="none" stroke="#a78bfa" stroke-width="4.5" stroke-linecap="round" />
    <circle cx="60" cy="60" r="9" fill="#bae6fd" />
  </svg>`,
  emperor: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <path d="M26 30 L94 30 L90 74 L60 102 L30 74 Z" fill="rgba(251,191,36,0.3)" stroke="#fde047" stroke-width="4.5" stroke-linejoin="round" />
    <polygon points="36,30 48,14 60,26 72,14 84,30" fill="#fbbf24" stroke="#290808" stroke-width="3" stroke-linejoin="round" />
  </svg>`,
  succubus: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <path d="M60 96 C24 72, 20 38, 42 28 C53 23, 60 34, 60 40 C60 34, 67 23, 78 28 C100 38, 96 72, 60 96 Z" fill="rgba(236,72,153,0.45)" stroke="#f472b6" stroke-width="4.5" />
  </svg>`,
  succubus_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="42" fill="none" stroke="#e879f9" stroke-width="4" stroke-dasharray="10 6" />
    <path d="M60 86 C36 70, 34 46, 48 39 C55 36, 60 43, 60 47 C60 43, 65 36, 72 39 C86 46, 84 70, 60 86 Z" fill="#ec4899" stroke="#1e042e" stroke-width="3" />
  </svg>`,
  thief: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <path d="M24 34 L76 86 M40 22 L92 74 M56 26 L98 68" stroke="#818cf8" stroke-width="6" stroke-linecap="round" />
  </svg>`,
  thief_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <path d="M22 86 L86 22 M34 98 L98 34" stroke="#6366f1" stroke-width="6" stroke-linecap="round" />
    <circle cx="60" cy="60" r="20" fill="#fbbf24" stroke="#090d1e" stroke-width="3.5" />
    <text x="60" y="67" text-anchor="middle" font-size="22" font-weight="900" fill="#090d1e">$</text>
  </svg>`,
  guard_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <path d="M30 26 L90 26 L86 72 L60 98 L34 72 Z" fill="rgba(56,189,248,0.28)" stroke="#38bdf8" stroke-width="5" stroke-linejoin="round" />
  </svg>`,
  loyalist_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="40" fill="rgba(245,158,11,0.25)" stroke="#fbbf24" stroke-width="4.5" stroke-dasharray="12 6" />
    <path d="M60 22 L70 50 L60 96 L50 50 Z" fill="#fef3c7" stroke="#451a03" stroke-width="3" />
  </svg>`,
  doctor_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="42" fill="rgba(16,185,129,0.24)" stroke="#34d399" stroke-width="4" />
    <rect x="52" y="30" width="16" height="60" rx="4" fill="#34d399" stroke="#022c22" stroke-width="3" />
    <rect x="30" y="52" width="60" height="16" rx="4" fill="#34d399" stroke="#022c22" stroke-width="3" />
  </svg>`,
  detective_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="54" cy="54" r="28" fill="rgba(56,189,248,0.22)" stroke="#38bdf8" stroke-width="5" />
    <line x1="74" y1="74" x2="98" y2="98" stroke="#fbbf24" stroke-width="7" stroke-linecap="round" />
  </svg>`,
  demon_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <path d="M26 94 L94 26 M26 26 L94 94" stroke="#f43f5e" stroke-width="6" stroke-linecap="round" />
    <circle cx="60" cy="60" r="24" fill="none" stroke="#fbbf24" stroke-width="4" />
  </svg>`,
  lord_target: `<svg class="skill-art skill-art-svg" viewBox="0 0 120 120" aria-hidden="true" focusable="false">
    <circle cx="60" cy="60" r="44" fill="rgba(180,83,9,0.24)" stroke="#f59e0b" stroke-width="4.5" stroke-dasharray="10 6" />
    <polygon points="34,74 42,40 60,56 78,40 86,74" fill="#fbbf24" stroke="#451a03" stroke-width="3" stroke-linejoin="round" />
  </svg>`
};

export function hasSkillArt(key) {
  return Object.hasOwn(VECTOR_SKILL_SVGS, key) || Object.hasOwn(frames, key);
}

export function skillArt(key) {
  if (Object.hasOwn(VECTOR_SKILL_SVGS, key)) {
    return VECTOR_SKILL_SVGS[key];
  }
  if (!Object.hasOwn(frames, key)) return "";
  return `<svg class="skill-art skill-art-${key}" viewBox="${frames[key]}" aria-hidden="true" focusable="false">
    <image href="/static/assets/vfx/role-effects.jpg" width="2400" height="1792" />
  </svg>`;
}

export function roleCardArt(player) {
  if (!player.role) return "";
  if (Object.hasOwn(ILLUSTRATED_ROLE_SVGS, player.role)) {
    const wantedBadge =
      player.role === "bounty" && player.bounty_rogue
        ? '<span class="role-card-wanted" aria-hidden="true">赏金令</span>'
        : "";
    return `<span class="role-card-art role-card-art-full" aria-hidden="true">${ILLUSTRATED_ROLE_SVGS[player.role]}</span>${wantedBadge}`;
  }
  return `<span class="role-card-art" aria-hidden="true">${getRoleSvg(player.role)}</span>`;
}
