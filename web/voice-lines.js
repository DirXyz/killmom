// Offline character voice line text map for all 25 roles (Three-Kingdoms dramatic style)
// Synced with tools/generate_voices.py and static OGG assets under /static/assets/voice/{role}_{kind}.ogg

export const ROLE_VOICE_LINES = {
  // Mom Faction (10)
  mom: {
    skill: "别怕，有妈在，谁也伤不了你们！",
    death: "孩子们……往后的路……要照顾好自己……",
    win: "风波散尽，大家都平安无事了。",
  },
  guard: {
    skill: "此身虽残，亦当以命相护！",
    death: "防线……我守到最后了……",
    win: "固若金汤，何惧宵小来犯！",
  },
  loyalist: {
    skill: "宁为玉碎，与尔等共赴黄泉！",
    death: "忠魂不灭，来世再护吾主……",
    win: "肝胆照日月，此身死而无悔！",
  },
  cowboy: {
    skill: "午时已到，阁下可敢接我这一枪？",
    death: "呵……终究是慢了半拍……",
    win: "一枪定乾坤，这笔悬赏我收下了。",
  },
  knight: {
    skill: "既披重甲，便当堂堂正正一战！",
    death: "剑虽折……骑士之魂永不倒……",
    win: "长枪所指，荣耀尽归正道！",
  },
  doctor: {
    skill: "阎王要你三更死，我偏留你到五更！",
    death: "医者……终究不能自医啊……",
    win: "枯木逢春，诸位皆已无恙。",
  },
  detective: {
    skill: "破绽百出，你的伪装到此为止！",
    death: "只差最后一步……实在不甘……",
    win: "迷雾尽散，真相早已水落石出。",
  },
  alchemist: {
    skill: "化腐朽为神奇，看我点石成金！",
    death: "配方……怎么会算错呢……",
    win: "妙哉！这才是完美的等价交换！",
  },
  bishop: {
    skill: "圣光所至，愿佑此身百邪不侵！",
    death: "世间苦厄……愿圣光宽恕众生……",
    win: "光明终破长夜，善念必有回响。",
  },
  emperor: {
    skill: "普天之下，皆为王土，朕御驾亲征！",
    death: "霸业未成……护驾……何在……",
    win: "四海升平，天下尽归朕手！",
  },
  // Killer Faction (11)
  killer: {
    skill: "斩草不除根，春风吹又生！",
    death: "技不如人……下次换我先手……",
    win: "猎物已清，干净利落。",
  },
  assassin: {
    skill: "你的底牌，我早已看穿——受死吧！",
    death: "竟然……失手了……",
    win: "一击封喉，不留半分痕迹。",
  },
  lord: {
    skill: "吾之领域，尔等皆当俯首禁声！",
    death: "不可能……我的领域怎会崩塌……",
    win: "凡夫俗子，统统跪下臣服吧！",
  },
  undead: {
    skill: "区区生死，岂能困住不灭之魂！",
    death: "终究……还是归于尘土了吗……",
    win: "生者皆朽，唯有亡魂永存！",
  },
  reaper: {
    skill: "残灯将熄，你的性命我收下了！",
    death: "死神的镰刀……竟也会卷刃……",
    win: "生息断绝，灵魂尽数入册。",
  },
  cactus: {
    skill: "哼，敢碰我？那就尝尝扎手的滋味！",
    death: "可恶……刺都断光了……",
    win: "招惹我的人，可都没什么好下场！",
  },
  madman: {
    skill: "以血换牌，痛快！哈哈哈，再来！",
    death: "哈哈哈哈……死得……真痛快……",
    win: "世人笑我太疯癫，笑到最后才是赢家！",
  },
  vampire: {
    skill: "鲜红的琼浆，乖乖献给我吧。",
    death: "天亮了……好刺眼的阳光……",
    win: "永夜降临，盛宴才刚刚开始。",
  },
  ghost: {
    skill: "来无影，去无踪，你抓不住我哟……",
    death: "这一缕残魂……终究散了……",
    win: "生人退散，黑夜归我所有。",
  },
  succubus: {
    skill: "何必苦苦挣扎？乖乖归顺奴家吧~",
    death: "好狠的心……真不懂怜香惜玉……",
    win: "嘻嘻，谁能逃出奴家的掌心呢？",
  },
  thief: {
    skill: "手里的好牌，我就笑纳啦！",
    death: "失策……今天栽了跟头……",
    win: "满载而归，多谢诸位慷慨相赠！",
  },
  // Independent Factions (4)
  demon: {
    skill: "生死由命，敢不敢与我赌这一局！",
    death: "哼，这一局……算你走运……",
    win: "神挡杀神，这天下唯我独尊！",
  },
  bounty: {
    skill: "契约已破，从现在起，我只为自己而战！",
    death: "这笔买卖……亏大发了……",
    win: "独活到最后，所有赏金尽归我手！",
  },
  trickster: {
    skill: "真真假假，你猜哪个才是真正的我？",
    death: "戏演砸了……哈哈，甘拜下风……",
    win: "兵不厌诈，诸位都被我耍得团团转呢！",
  },
  echo: {
    skill: "你的招式，现在归我了。",
    death: "回声散尽……一切归于沉寂……",
    win: "千面百相，皆为我用！",
  },
};

// Public skill event type -> roleId mapping for voice playback.
// NOTE: Echo's secret copied skill event is intentionally omitted so copied roles never leak.
export const SKILL_EVENT_VOICE_ROLE = {
  skill_mom: "mom",
  skill_guard: "guard",
  skill_loyalist: "loyalist",
  skill_cowboy: "cowboy",
  skill_cowboy_fire: "cowboy",
  skill_knight: "knight",
  skill_doctor: "doctor",
  skill_detective: "detective",
  skill_alchemist: "alchemist",
  skill_bishop: "bishop",
  skill_emperor: "emperor",
  skill_killer: "killer",
  skill_assassin: "assassin",
  skill_lord: "lord",
  skill_undead: "undead",
  skill_reaper: "reaper",
  skill_cactus: "cactus",
  skill_madman: "madman",
  skill_vampire: "vampire",
  skill_ghost: "ghost",
  skill_succubus: "succubus",
  skill_thief: "thief",
  skill_demon: "demon",
  skill_bounty: "bounty",
  skill_trickster: "trickster",
  skill_echo: "echo",
};
