import assert from "node:assert/strict";
import { voiceForEvent } from "../web/voice-events.js";
import { SoundEngine } from "../web/audio.js";

const actor = { seat: 1, role: null, status: "alive" };
const game = { players: [actor], my_seat: 2 };
const history = new Map();
const play = (type, data = {}) => voiceForEvent({ type, seat: 1, ...data }, game, false, history);
for (const [event, role] of Object.entries({
  mom_passive_revive: "mom", undead_immortal: "undead", bounty_rogue: "bounty",
  skill_assassin_hit: "assassin", skill_cowboy_lock: "cowboy",
})) assert.deepEqual(play(event), { role, seat: 1, take: "skill" });
assert.equal(play("skill_assassin_miss").take, "alt");
assert.equal(play("skill_cowboy_fire").take, "alt");
assert.equal(play("skill_succubus", { mom_exposed: true }).take, "alt");
assert.equal(play("skill_reaper", { outcome: "dying" }).take, "alt");
assert.equal(play("skill_guard").take, "skill");
assert.equal(play("skill_guard").take, "alt");
assert.equal(play("skill_echo_secret"), null);
assert.equal(play("bounty_contract"), null);
assert.equal(play("role_revealed", { role: "trickster", on_death: true }), null);
actor.role = "echo";
assert.equal(play("player_dead"), null);
assert.equal(play("skill_guard").role, "echo");
actor.faction = "killer";
assert.equal(play("game_over", { winner: "echo" }), null);
assert.equal(play("game_over", { winner: "killer" }).role, "echo");

const sound = new SoundEngine();
sound.applySettings({ sfx_volume: 0, voice_volume: 80 });
assert.equal(sound._effectiveVoiceGain(), 0.8);
let resolve;
sound._loadRoleVoiceBuffer = () => new Promise(done => { resolve = done; });
const seen = [];
const speak = take => sound.playRoleVoice("mom", take, { onStart: () => seen.push(take) });
assert.ok(speak("skill"));
assert.equal(speak("skill"), false);
const old = resolve;
sound.clearVoiceQueue();
old(null);
await Promise.resolve();
assert.deepEqual(seen, []);
sound.applySettings({ muted: true });
speak("death");
speak("win");
await Promise.resolve();
assert.deepEqual(seen, ["death"]);
sound._voiceCurrent.finish(true);
await Promise.resolve();
assert.deepEqual(seen, ["death", "win"]);
sound.clearVoiceQueue();
