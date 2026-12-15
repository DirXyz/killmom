import { ROLE_VOICE_LINES } from "./voice-lines.js";

// Only public actions can trigger a line. Never infer a role from a peek or a copy target.
const PUBLIC_SKILLS = {
  mom_passive_revive: "mom",
  skill_guard: "guard",
  skill_loyalist: "loyalist",
  skill_cowboy_lock: "cowboy",
  skill_cowboy_fire: "cowboy",
  skill_knight: "knight",
  skill_doctor: "doctor",
  skill_detective: "detective",
  skill_alchemist: "alchemist",
  skill_bishop: "bishop",
  skill_emperor: "emperor",
  skill_killer: "killer",
  skill_assassin_hit: "assassin",
  skill_assassin_miss: "assassin",
  skill_lord: "lord",
  undead_immortal: "undead",
  skill_reaper: "reaper",
  skill_cactus: "cactus",
  skill_madman: "madman",
  skill_vampire: "vampire",
  skill_ghost: "ghost",
  skill_succubus: "succubus",
  skill_thief: "thief",
  skill_demon: "demon",
  bounty_rogue: "bounty",
  skill_echo: "echo",
};

export const TAKE_LABELS = {
  cowboy: ["锁定", "开枪"],
  assassin: ["猜中", "猜错"],
  reaper: ["收割", "遭遇亡灵"],
  succubus: ["魅惑", "遇见妈妈"],
  trickster: ["侦探揭露", "身份公开"],
  echo: ["复制", "使用复制"],
};

function winSpeaker(game, winner, spectator) {
  // Faction changes (including charm) take precedence over the original role.
  const team = game.players.filter(p => p.faction === winner && ROLE_VOICE_LINES[p.role]);
  const living = team.filter(p => p.status === "alive");
  return (!spectator && living.find(p => p.seat === game.my_seat)) ||
    living.find(p => p.role === winner) || living[0] || team[0];
}

export function voiceForEvent(evt, game, spectator, previousTakes) {
  const seat = evt.source_seat ?? evt.seat;
  const actor = game.players.find(p => p.seat === seat);
  if (evt.type === "game_over") {
    const winner = evt.winner || game.winner;
    const speaker = winner && winSpeaker(game, winner, spectator);
    return speaker ? { seat: speaker.seat, role: speaker.role, take: "win" } : null;
  }
  if (evt.type === "player_dead") {
    const self = !spectator && seat === game.my_seat;
    if (!self && !actor?.revealed && !game.god_view && game.phase !== "game_over") return null;
    const role = actor?.role || evt.role;
    return ROLE_VOICE_LINES[role] ? { seat, role, take: "death" } : null;
  }
  if (evt.type === "role_revealed" && evt.role === "trickster" && !evt.on_death) {
    return { seat, role: "trickster", take: evt.by_detective != null ? "skill" : "alt" };
  }
  const role = PUBLIC_SKILLS[evt.type];
  if (!ROLE_VOICE_LINES[role]) return null;
  if (actor?.role === "echo" && role !== "echo") {
    return { seat, role: "echo", take: "alt" };
  }
  let alt = evt.type === "skill_cowboy_fire" || evt.type === "skill_assassin_miss" ||
    (role === "reaper" && evt.outcome === "dying") || (role === "succubus" && evt.mom_exposed);
  if (ROLE_VOICE_LINES[role].alt && !TAKE_LABELS[role]) {
    alt = previousTakes.get(role) === "skill";
    previousTakes.set(role, alt ? "alt" : "skill");
  }
  return { seat, role, take: alt ? "alt" : "skill" };
}
