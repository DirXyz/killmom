"""Offline batch voice generator for all 25 KillMom characters.

Two-stage local Qwen3-TTS pipeline (zero cloud/runtime model calls):
  Stage 1 (Voice Anchor): Generate 1 expressive character anchor WAV per role
      using local Qwen3-TTS VoiceDesign (voice-q8.gguf) with distinct
      voice acting direction.
  Stage 2 (Consistent Clone): Synthesize skill / death / win lines using local
      Qwen3-TTS Base (base.gguf) in ICL clone mode (--voice-ref + --reference-text)
      to retain each role’s timbre across scenes and alternate takes.
  Post-process: trim room tone, shape character presence and space, then
      two-pass loudness matching to -17 LUFS. 44.1kHz mono OGG Vorbis.

Usage:
    python tools/generate_voices.py --sync-lines
    python tools/generate_voices.py --force --workers 3 --threads 8
    python tools/generate_voices.py --roles mom,cowboy,reaper --force --force-anchors
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "web" / "assets" / "voice"

DEFAULT_AUDIOCPP_BUNDLE = Path(r"D:\fei\qq-agent\runtime\audio-q8")

# All 25 roles: in-game dialogue + VoiceDesign anchor script & direction
# Run with --sync-lines after editing dialogue to regenerate the client subtitles.
ROLE_SPECS: Dict[str, Dict[str, Any]] = {
    # --- Mom Faction (10) ---
    "mom": {
        "name": "妈妈",
        "anchor_text": "外面风大雨大，别怕，有妈在这里守着，谁也别想伤你们分毫。",
        "anchor_instruct": "温婉坚毅的古风熟女配音演员，38岁，普通话标准，声音温暖柔和却暗含力量，情绪真挚自然，如三国杀步练师般端庄慈爱，绝不播音腔。",
        "lines": {
            "skill": "别哭，妈这不起来了吗？",
            "death": "锅里有饭，记得吃啊……",
            "win": "来，都把碗拿过来。开饭了！",
        },
        "seeds": [101, 201, 301],
    },
    "guard": {
        "name": "守卫",
        "anchor_text": "只要我还站在这里，这座防线就休想被任何人踏破一步！",
        "anchor_instruct": "沉稳忠厚的壮汉男配音演员，36岁，低沉浑厚，胸腔共鸣扎实有力，字字铿锵，如三国杀典韦、周泰般铁骨铮铮，充满守护的气魄。",
        "lines": {
            "skill": "拿去，我还站得住！",
            "death": "换个人吧……我得坐会儿。",
            "win": "门闩上了，踏实睡吧。",
            "alt": "别推辞，咱俩分着用。",
        },
        "seeds": [102, 202, 302],
    },
    "loyalist": {
        "seed_offsets": {"death": 97},
        "name": "忠臣",
        "anchor_text": "宁可战死沙场，绝不苟且偷生！今日便以我一腔热血，护我阵营周全！",
        "anchor_instruct": "刚烈激昂的青年男配音演员，27岁，声线铿锵热血，悲壮决绝，如三国杀北地王刘谌般满腔赤诚与爆发力，情绪饱满不破音。",
        "lines": {
            "skill": "诸位退后！我来断后！",
            "death": "别回头……快走！",
            "win": "那一声托付，我没忘。",
        },
        "seeds": [103, 203, 303],
    },
    "cowboy": {
        "name": "牛仔",
        "anchor_text": "哼，这乱世里靠的可不是嘴皮子。谁的枪快，谁就能活到天亮。",
        "anchor_instruct": "磁性沙哑的成年男性配音演员，35岁，声线低沉有质感，带一丝慵懒痞气与老练自信，自然口语化演出，绝不播音腔。",
        "lines": {
            "skill": "别眨眼，等钟响。",
            "death": "嘿……这回，钟快了。",
            "win": "账记我头上，今儿我请。",
            "alt": "听见了吗？正午了。",
        },
        "seeds": [77, 204, 304],
    },
    "knight": {
        "name": "骑士",
        "anchor_text": "吾乃正道骑士！既已披甲执枪，便当与敌阵堂堂正正一决高下！",
        "anchor_instruct": "清亮正气的英武青年男配音演员，25岁，声线挺拔洪亮，凛然骄傲，如三国杀赵云、马超般意气风发、充满荣誉感。",
        "lines": {
            "skill": "报上名来！我与你决斗。",
            "death": "扶我一把……我要站着。",
            "win": "胜负已分，容我致礼。",
        },
        "seeds": [105, 205, 305],
    },
    "doctor": {
        "name": "医生",
        "anchor_text": "别乱动，这口气我还能给你吊回来。悬壶济世，岂能见死不救？",
        "anchor_instruct": "知性沉静的成年女配音演员，31岁，咬字清晰柔和，从容专业中透着悲天悯人的仁心与果断，自然演戏感。",
        "lines": {
            "skill": "看着我，慢慢吸气。对。",
            "death": "我的脉……你来数吧。",
            "win": "今夜，终于能睡个整觉了。",
        },
        "seeds": [106, 206, 306],
    },
    "detective": {
        "name": "侦探",
        "anchor_text": "细微之处最见人心，你以为天衣无缝的谎言，早就被我一眼看穿了。",
        "anchor_instruct": "敏锐儒雅的青年男谋士配音演员，28岁，清朗利落，语速紧凑笃定，如三国杀郭嘉、诸葛亮般运筹帷幄、自信从容。",
        "lines": {
            "skill": "我没说丢了什么，你怎么知道？",
            "death": "笔记最后一页……别撕。",
            "win": "从第一句起，你就说漏了嘴。",
        },
        "seeds": [107, 207, 307],
    },
    "alchemist": {
        "seed_offsets": {"alt": 97},
        "name": "炼金术师",
        "anchor_text": "嘿嘿，别小看这些不起眼的材料，只要火候到了，立刻就能变废为宝！",
        "anchor_instruct": "机灵跳脱的少年青年男配音演员，21岁，语调生动轻快，带着发明家的兴奋与狡黠奇思，极具表现力。",
        "lines": {
            "skill": "别捂眼睛，这次有把握！",
            "death": "原来……得先放水。",
            "win": "快记下来！刚才放了什么？",
            "alt": "废牌？那可是宝贝！",
        },
        "seeds": [108, 208, 308],
    },
    "bishop": {
        "name": "主教",
        "anchor_text": "尘世纷扰，人心多苦。愿圣光常伴尔等左右，赐予安宁与庇佑。",
        "anchor_instruct": "庄严慈悲的长者男配音演员，55岁，声线苍老醇厚、温润悠长，如三国杀水镜先生般自带神圣厚重感，语速从容。",
        "lines": {
            "skill": "路还长，带上这盏灯。",
            "death": "灯留给……后来的人。",
            "win": "你听，晨钟响了。",
        },
        "seeds": [109, 209, 309],
    },
    "emperor": {
        "name": "皇帝",
        "anchor_text": "天下大势，合久必分。既敢犯朕威严，便让尔等见识何为君临天下！",
        "anchor_instruct": "威严霸气的帝王男配音演员，45岁，声线浑厚宏亮，不怒自威，如三国杀曹操、孙权般充满枭雄霸气与掌控感。",
        "lines": {
            "skill": "撤下仪仗，朕亲自去！",
            "death": "朕的名字……也会写错吗？",
            "win": "今日免朝，诸卿回家吧。",
        },
        "seeds": [110, 210, 310],
    },
    # --- Killer Faction (11) ---
    "killer": {
        "name": "杀手",
        "anchor_text": "对敌人仁慈，就是对自己残忍。既然接了这单买卖，就绝不留活口。",
        "anchor_instruct": "冷血低沉的成年男配音演员，32岁，声音冰冷克制，暗藏锋芒与杀意，咬字干脆狠绝，如三国杀冷酷猛将。",
        "lines": {
            "skill": "欠我的，先收一笔。",
            "death": "谁……替你付的钱？",
            "win": "账清了，收工。",
            "alt": "这笔账，记你名下。",
        },
        "seeds": [111, 211, 311],
    },
    "assassin": {
        "seed_offsets": {"alt": 97},
        "name": "刺客",
        "anchor_text": "暗影之中，胜负只在瞬息之间。你听见风声了吗？那就是你的死期。",
        "anchor_instruct": "清冷凌厉的御姐女配音演员，26岁，声线冷艳锋利，略带轻蔑气声，语速干脆果断，充满致命压迫感。",
        "lines": {
            "skill": "叫你真名，果然回头了。",
            "death": "原来……还有一个人。",
            "win": "风停了。没人见过我。",
            "alt": "认错人了。别笑。",
        },
        "seeds": [112, 212, 312],
    },
    "lord": {
        "name": "领主",
        "anchor_text": "区区蝼蚁，也敢在我面前放肆？在这片领域之内，我的话便是天命！",
        "anchor_instruct": "傲慢低沉的贵族男配音演员，38岁，磁性厚重，语调居高临下，如三国杀司马懿、袁绍般狂妄霸道、压迫感十足。",
        "lines": {
            "skill": "在我的领地，轮不到你开口。",
            "death": "谁准你们……散了的？",
            "win": "很好，终于安静了。",
        },
        "seeds": [113, 213, 313],
    },
    "undead": {
        "name": "亡灵",
        "anchor_text": "死亡不过是漫长黑夜的起点，只要执念未消，我便会一次次从灰烬中归来。",
        "anchor_instruct": "低沉沙哑、略显阴森沧桑的男配音演员，42岁，嗓音干哑带怨念与宿命感，语速偏慢沉稳，自然演戏而非机械变声。",
        "lines": {
            "skill": "土还没填平，我又回来了。",
            "death": "这回……埋深些吧。",
            "win": "等了这么久，总算有人作伴。",
        },
        "seeds": [114, 214, 314],
    },
    "reaper": {
        "name": "死神",
        "anchor_text": "生死簿上早已写好你的名字。时候到了，不必挣扎，随我走吧。",
        "anchor_instruct": "极低沉冰冷的男低音配音演员，40岁，声线厚重肃杀、毫无情绪波动，极具死亡宣判的庄严与寒意。",
        "lines": {
            "skill": "时辰到了。来，点个卯。",
            "death": "下一位……是我？",
            "win": "名册合上，今日事毕。",
            "alt": "奇怪，你的名字还在。",
        },
        "seeds": [115, 215, 315],
    },
    "cactus": {
        "name": "仙人掌",
        "anchor_text": "哼，离我远点！谁要是敢动我一根手指头，我就让他知道什么叫自讨苦吃！",
        "anchor_instruct": "清脆傲娇的少女配音演员，19岁，声线娇俏带刺，有点小毒舌和得意，灵动鲜活，如三国杀傲娇女将。",
        "lines": {
            "skill": "说了别碰，扎着了吧？",
            "death": "最后一根刺……也软了。",
            "win": "都说我扎手，怎么还送花呀？",
            "alt": "疼吗？我也疼啊！",
        },
        "seeds": [116, 216, 316],
    },
    "madman": {
        "name": "疯子",
        "anchor_text": "哈哈哈，规矩是给胆小鬼定的！不拼命、不赌血，这牌局还有什么意思？",
        "anchor_instruct": "狂放不羁、带点疯批笑意的青年男配音演员，25岁，语调张扬戏谑，如三国杀许攸、疯批谋士般狂妄有趣，声音饱满不刺耳破音。",
        "lines": {
            "skill": "一滴血，换两张！值！",
            "death": "等等……我还没看牌呢。",
            "win": "哈哈，我就说这把能翻吧！",
            "alt": "再发两张！我付得起！",
        },
        "seeds": [117, 217, 317],
    },
    "vampire": {
        "name": "吸血鬼",
        "anchor_text": "夜色如此迷人，你的脉搏跳得真快啊……别害怕，只是一点微不足道的代价。",
        "anchor_instruct": "优雅慵懒、华丽磁性的青年男贵族配音演员，29岁，声线如丝绒般低缓魅惑，带一丝危险的贵族笑意。",
        "lines": {
            "skill": "别急，这一杯得慢慢品。",
            "death": "把窗帘……拉上。",
            "win": "敬长夜，也敬诸位。",
        },
        "seeds": [118, 218, 318],
    },
    "ghost": {
        "name": "幽灵",
        "anchor_text": "嘘……你听见背后的脚步声了吗？别回头，我就在你眼前呀……",
        "anchor_instruct": "空灵轻柔、带点诡魅飘忽感的少女配音演员，20岁，气声细腻，语速轻缓似耳语，如暗夜魅影般捉摸不透。",
        "lines": {
            "skill": "嘘，你碰到的是影子。",
            "death": "这次……真没人看见我了。",
            "win": "我一直都在你旁边呀。",
        },
        "seeds": [119, 219, 319],
    },
    "succubus": {
        "name": "魅魔",
        "anchor_text": "哎呀，看你孤零零的多可怜呀。何必再为他们卖命？来奴家这边不好吗？",
        "anchor_instruct": "妩媚娇嗔、风情万种的御姐女配音演员，25岁，如三国杀貂蝉般声线娇柔撩人、尾音婉转带笑意，暗藏蛊惑之力。",
        "lines": {
            "skill": "他们丢下你了。跟我走吧。",
            "death": "你也要……松手吗？",
            "win": "瞧，你还是舍不得走。",
            "alt": "哎呀，原来是妈妈。",
        },
        "seeds": [120, 220, 320],
    },
    "thief": {
        "name": "窃贼",
        "anchor_text": "哟，诸位兜里揣着这么多好宝贝，放着多浪费呀，不如交给我替你们保管吧！",
        "anchor_instruct": "狡黠轻狂的青年男配音演员，23岁，语调油滑灵动、带点江湖气和得意坏笑，节奏轻快利落。",
        "lines": {
            "skill": "劳驾，袖子抬一抬。",
            "death": "谁把我的口袋……缝上了？",
            "win": "各位慢走，东西就别找了。",
            "alt": "咦？这不都是我的牌吗？",
        },
        "seeds": [121, 221, 321],
    },
    # --- Independent Factions (4) ---
    "demon": {
        "name": "恶魔之子",
        "anchor_text": "哼，什么阵营、什么道义，统统都是废话！强者生，弱者死，敢不敢跟我赌命！",
        "anchor_instruct": "狂傲暴烈、唯我独尊的青年男配音演员，26岁，声线铿锵霸道，如三国杀吕布般桀骜不驯、目空一切。",
        "lines": {
            "skill": "一局定生死。出什么？",
            "death": "早知道……就出布了。",
            "win": "还敢跟我猜拳吗？",
            "alt": "手藏好了，一起出！",
        },
        "seeds": [122, 222, 322],
    },
    "bounty": {
        "name": "赏金猎人",
        "anchor_text": "拿钱办事是规矩，但要是有人想拿我当垫背的，那这笔账就得重新算算了。",
        "anchor_instruct": "冷峻沧桑的成年男配音演员，34岁，声线干练低沉，带独狼式的疏离、精明与狠劲，吐字沉稳。",
        "lines": {
            "skill": "这条命，我自己赎了。",
            "death": "定金……恕不奉还。",
            "win": "钱货两清，后会无期。",
        },
        "seeds": [123, 223, 323],
    },
    "trickster": {
        "name": "欺诈师",
        "anchor_text": "别急着下结论嘛，你眼见的不一定是真，耳听的也未必是实，好好猜猜看咯。",
        "anchor_instruct": "笑面藏刀、玩世不恭的青年男配音演员，27岁，声线清润戏谑，如三国杀贾诩、戏志才般捉摸不定、从容戏弄众人。",
        "lines": {
            "skill": "好眼力，赏我两张如何？",
            "death": "散场了……还不肯鼓掌？",
            "win": "我说过吧，我跟你一伙的。",
            "alt": "这张脸，你也信？",
        },
        "seeds": [124, 224, 324],
    },
    "echo": {
        "name": "回声",
        "anchor_text": "镜中观花，水中望月。你所倚仗的一切本领，转瞬之间便会成为我的倒影。",
        "anchor_instruct": "清冷神秘、中性偏清澈的配音演员，24岁，声线干净通透，语调平静悠远，如三国杀左慈般超然莫测。",
        "lines": {
            "skill": "借你一句话，听好。",
            "death": "还有谁……会记得我的声音？",
            "win": "这一次，是我自己的声音。",
            "alt": "你刚才，是这么说的。",
        },
        "seeds": [125, 225, 325],
    },
}


def render_voice_lines() -> str:
    """Generate the JS module from the exact scripts used for synthesis."""
    rows = ["// Generated by tools/generate_voices.py --sync-lines. Edit ROLE_SPECS there.",
            "export const ROLE_VOICE_LINES = {"]
    for role, spec in ROLE_SPECS.items():
        rows.append(f"  {role}: {{")
        for kind, line in spec["lines"].items():
            rows.append(f"    {kind}: {json.dumps(line, ensure_ascii=False)},")
        rows.append("  },")
    return "\n".join(rows + ["};", ""])


def detect_audiocpp() -> Optional[Tuple[Path, Path, Optional[Path], Path]]:
    """Return (cli_exe, voice_design_gguf, base_clone_gguf, cache_dir) if local Qwen3-TTS exists."""
    env_bundle = os.environ.get("KILLMOM_AUDIOCPP_DIR", "").strip()
    candidates = [Path(env_bundle)] if env_bundle else []
    candidates.append(DEFAULT_AUDIOCPP_BUNDLE)
    for root in candidates:
        cli = root / "runtime" / "audiocpp_cli.exe"
        vdes_model = root / "voice-q8.gguf"
        base_model = root / "base" / "base.gguf"
        cache_dir = root / "cache"
        if cli.is_file() and vdes_model.is_file():
            cache_dir.mkdir(parents=True, exist_ok=True)
            return cli, vdes_model, (base_model if base_model.is_file() else None), cache_dir
    return None


def detect_local_http_tts() -> Optional[str]:
    endpoint = os.environ.get("KILLMOM_LOCAL_TTS_URL", "").strip()
    if endpoint and endpoint.startswith(("http://127.0.0.1", "http://localhost")):
        return endpoint
    return None


def inspect_wav(wav_path: Path, min_dur: float = 0.55, max_dur: float = 9.5) -> Tuple[bool, str, float]:
    """WAV QA: check valid PCM, non-silent RMS, no severe clipping, and sane duration."""
    if not wav_path.exists() or wav_path.stat().st_size < 2048:
        return False, "file_too_small", 0.0
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_frames = wf.getnframes()
            sr = wf.getframerate() or 24000
            sw = wf.getsampwidth()
            dur = n_frames / float(sr)
            if dur < min_dur:
                return False, f"too_short({dur:.2f}s)", dur
            if dur > max_dur:
                return False, f"too_long({dur:.2f}s)", dur
            raw = wf.readframes(n_frames)
    except Exception as exc:
        return False, f"invalid_wav({exc})", 0.0

    if sw == 2 and len(raw) >= 2:
        count = len(raw) // 2
        samples = struct.unpack(f"<{count}h", raw[: count * 2])
        rms = math.sqrt(sum((s / 32768.0) ** 2 for s in samples) / max(1, count))
        if rms < 0.008:
            return False, f"silent(rms={rms:.4f})", dur
    return True, "ok", dur


def _run_audiocpp(cmd: List[str], cache_dir: Path, out_wav: Path, timeout: int = 240) -> None:
    env = os.environ.copy()
    env["TEMP"] = str(cache_dir)
    env["TMP"] = str(cache_dir)
    res = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if res.returncode != 0 or not out_wav.exists():
        raise RuntimeError(f"audiocpp_cli failed (rc={res.returncode}): {(res.stderr or res.stdout)[-300:]}")


def synth_anchor_vdes(
    cli: Path,
    vdes_model: Path,
    cache_dir: Path,
    text: str,
    instruct: str,
    out_wav: Path,
    seed: int,
    threads: int,
) -> None:
    cmd = [
        str(cli),
        "--task", "tts",
        "--family", "qwen3_tts",
        "--backend", "cpu",
        "--threads", str(threads),
        "--seed", str(seed),
        "--language", "Chinese",
        "--model", str(vdes_model),
        "--instruct", instruct,
        "--text", text,
        "--out", str(out_wav),
    ]
    _run_audiocpp(cmd, cache_dir, out_wav)


def synth_line_clone(
    cli: Path,
    base_model: Path,
    cache_dir: Path,
    anchor_wav: Path,
    anchor_text: str,
    text: str,
    out_wav: Path,
    seed: int,
    threads: int,
) -> None:
    cmd = [
        str(cli),
        "--task", "tts",
        "--family", "qwen3_tts",
        "--backend", "cpu",
        "--threads", str(threads),
        "--seed", str(seed),
        "--language", "Chinese",
        "--model", str(base_model),
        "--voice-ref", str(anchor_wav),
        "--reference-text", anchor_text,
        "--text", text,
        "--out", str(out_wav),
    ]
    _run_audiocpp(cmd, cache_dir, out_wav)


def synth_with_local_http(endpoint: str, text: str, instruct: str, out_wav: Path) -> None:
    payload = json.dumps({"text": text, "instruct": instruct, "language": "zh"}).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        out_wav.write_bytes(resp.read())


def synth_with_sapi_fallback(text: str, out_wav: Path) -> None:
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{str(out_wav).replace(chr(39), chr(39)*2)}'); "
        f"$s.Speak('{text.replace(chr(39), chr(39)*2)}'); "
        "$s.Dispose();"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=30)
    if res.returncode != 0 or not out_wav.exists():
        raise RuntimeError(f"SAPI fallback failed: {res.stderr}")


def _measure_loudnorm(ffmpeg_bin: str, src_wav: Path, pre_af: str) -> Optional[Dict[str, str]]:
    """Measure integrated loudness before applying a fixed gain."""
    af = f"{pre_af},loudnorm=I=-17:TP=-2:LRA=11:print_format=json"
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostdin",
        "-i", str(src_wav),
        "-af", af,
        "-f", "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    if res.returncode != 0:
        return None
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, flags=re.DOTALL)
    if not matches:
        return None
    try:
        data = json.loads(matches[-1])
        # Reject invalid -inf measurements
        if "-inf" in str(data.get("input_i", "")).lower():
            return None
        return data
    except Exception:
        return None


def postprocess_to_ogg(ffmpeg_bin: str, src_wav: Path, dst_ogg: Path) -> None:
    """Keep the original pitch and breaths. Only spectral roles get audible reflections."""
    role, kind = dst_ogg.stem.rsplit("_", 1)
    trim = "silenceremove=start_periods=1:start_duration=0.01:start_silence=0.045:start_threshold=-43dB"
    pre_filters = [
        "highpass=f=70",
        trim, "areverse", trim, "areverse",
    ]
    if role in {"guard", "lord", "emperor", "reaper", "undead"}:
        pre_filters.append("equalizer=f=175:t=q:w=0.85:g=1.6")
    if role in {"knight", "loyalist", "madman", "cactus", "alchemist"}:
        pre_filters.append("equalizer=f=3500:t=q:w=1.1:g=-2")
    if kind == "death":
        pre_filters.append("highshelf=f=4200:g=-1.5")
    if role == "echo" and kind != "win":
        pre_filters.append("aecho=0.82:0.9:115|230:0.22|0.09")
    elif role in {"ghost", "undead", "reaper"}:
        pre_filters.append("aecho=0.85:0.9:47|93:0.12|0.06")
    pre_af = ",".join(pre_filters)
    measured = _measure_loudnorm(ffmpeg_bin, src_wav, pre_af)

    if measured:
        # Short lines with high crest factors can cause loudnorm to silently switch
        # to dynamic mode. Use measured gain and limit only the transient peaks.
        gain_db = -17.0 - float(measured["input_i"])
        ln = (f"volume={gain_db:.3f}dB,aresample=96000,"
              "alimiter=limit=0.80:attack=5:release=65:level=false:latency=true")
    else:
        ln = "loudnorm=I=-17:TP=-2:LRA=11"

    af = ",".join(
        pre_filters
        + [
            ln,
            "afade=t=in:st=0:d=0.012",
            "apad=pad_dur=0.05",
        ]
    )

    dst_ogg.parent.mkdir(parents=True, exist_ok=True)
    tmp_ogg = dst_ogg.with_name(f"{dst_ogg.stem}.tmp.ogg")
    cmd = [
        ffmpeg_bin,
        "-v", "error",
        "-nostdin",
        "-y",
        "-i", str(src_wav),
        "-af", af,
        "-ac", "1",
        "-ar", "44100",
        "-c:a", "libvorbis",
        "-b:a", "64k",
        "-metadata", f"title={ROLE_SPECS[role]['lines'][kind]}",
        "-metadata", f"artist={ROLE_SPECS[role]['name']}",
        "-f", "ogg",
        str(tmp_ogg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45)
    if res.returncode != 0 or not tmp_ogg.exists():
        tmp_ogg.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg postprocess failed: {res.stderr}")
    tmp_ogg.replace(dst_ogg)


def ensure_role_anchor(
    role_id: str,
    backend_info: Tuple[Path, Path, Optional[Path], Path],
    threads: int,
    force_anchor: bool,
) -> Path:
    cli, vdes_model, _base_model, cache_dir = backend_info
    anchors_dir = cache_dir / "km_anchors_v2"
    anchors_dir.mkdir(parents=True, exist_ok=True)
    anchor_wav = anchors_dir / f"{role_id}_anchor.wav"

    if anchor_wav.is_file() and not force_anchor:
        ok, _reason, _dur = inspect_wav(anchor_wav, min_dur=1.5, max_dur=11.0)
        if ok:
            return anchor_wav

    spec = ROLE_SPECS[role_id]
    seeds = spec.get("seeds", [101, 201, 301])
    last_err = "unknown"
    tmp_wav = anchors_dir / f"{role_id}_anchor.tmp.{os.getpid()}.wav"
    try:
        for attempt_idx, seed in enumerate(seeds):
            tmp_wav.unlink(missing_ok=True)
            try:
                synth_anchor_vdes(
                    cli,
                    vdes_model,
                    cache_dir,
                    spec["anchor_text"],
                    spec["anchor_instruct"],
                    tmp_wav,
                    seed + attempt_idx * 17,
                    threads,
                )
                ok, reason, _dur = inspect_wav(tmp_wav, min_dur=1.5, max_dur=11.0)
                if ok:
                    tmp_wav.replace(anchor_wav)
                    return anchor_wav
                last_err = reason
            except Exception as exc:
                last_err = str(exc)
        raise RuntimeError(f"anchor generation failed for {role_id}: {last_err}")
    finally:
        tmp_wav.unlink(missing_ok=True)


def generate_role(
    role_id: str,
    kinds: List[str],
    backend: str,
    backend_info: Any,
    ffmpeg_bin: str,
    threads: int,
    force: bool,
    force_anchors: bool,
) -> List[Dict[str, Any]]:
    spec = ROLE_SPECS[role_id]
    results: List[Dict[str, Any]] = []

    pending_kinds = []
    for kind in kinds:
        if kind not in spec["lines"]:
            continue
        out_ogg = OUTPUT_DIR / f"{role_id}_{kind}.ogg"
        if (not force and out_ogg.exists() and out_ogg.stat().st_size > 2000
                and spec["lines"][kind].encode("utf-8") in out_ogg.read_bytes()):
            results.append({"role": role_id, "kind": kind, "status": "skipped", "bytes": out_ogg.stat().st_size})
        else:
            pending_kinds.append(kind)

    if not pending_kinds:
        return results

    anchor_wav: Optional[Path] = None
    if backend == "audiocpp":
        cli, vdes_model, base_model, cache_dir = backend_info
        if base_model is not None:
            anchor_wav = ensure_role_anchor(role_id, backend_info, threads, force_anchors)

    seeds = spec.get("seeds", [101, 201, 301])
    for kind in pending_kinds:
        kind_idx = list(spec["lines"]).index(kind)
        t0 = time.monotonic()
        text = spec["lines"][kind]
        out_ogg = OUTPUT_DIR / f"{role_id}_{kind}.ogg"
        if backend == "audiocpp":
            cli, vdes_model, base_model, cache_dir = backend_info
            raw_wav = cache_dir / f"km_v2_{role_id}_{kind}_{os.getpid()}.wav"
        else:
            raw_wav = Path(tempfile.gettempdir()) / f"km_v2_{role_id}_{kind}_{os.getpid()}.wav"

        last_err = "unknown"
        done = False
        try:
            for attempt_idx, base_seed in enumerate(seeds):
                raw_wav.unlink(missing_ok=True)
                seed = base_seed + kind_idx * 31 + attempt_idx * 13 + spec.get("seed_offsets", {}).get(kind, 0)
                try:
                    if backend == "audiocpp":
                        cli, vdes_model, base_model, cache_dir = backend_info
                        if base_model is not None and anchor_wav is not None:
                            synth_line_clone(
                                cli,
                                base_model,
                                cache_dir,
                                anchor_wav,
                                spec["anchor_text"],
                                text,
                                raw_wav,
                                seed,
                                threads,
                            )
                        else:
                            synth_anchor_vdes(
                                cli,
                                vdes_model,
                                cache_dir,
                                text,
                                spec["anchor_instruct"],
                                raw_wav,
                                seed,
                                threads,
                            )
                    elif backend == "http":
                        synth_with_local_http(backend_info, text, spec["anchor_instruct"], raw_wav)
                    else:
                        synth_with_sapi_fallback(text, raw_wav)

                    ok, reason, dur = inspect_wav(raw_wav, min_dur=0.65, max_dur=5.4)
                    if ok:
                        postprocess_to_ogg(ffmpeg_bin, raw_wav, out_ogg)
                        sz = out_ogg.stat().st_size
                        results.append(
                            {
                                "role": role_id,
                                "kind": kind,
                                "status": "ok",
                                "bytes": sz,
                                "duration": round(dur, 2),
                                "elapsed": round(time.monotonic() - t0, 1),
                                "attempt": attempt_idx + 1,
                            }
                        )
                        done = True
                        break
                    last_err = reason
                except Exception as exc:
                    last_err = str(exc)
            if not done:
                results.append({"role": role_id, "kind": kind, "status": "fail", "error": last_err})
        finally:
            raw_wav.unlink(missing_ok=True)

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate offline OGG voice clips for all 25 KillMom roles.")
    parser.add_argument("--roles", type=str, default="", help="Comma-separated role IDs to generate (default: all 25)")
    parser.add_argument("--kinds", type=str, default="skill,death,win,alt", help="Comma-separated kinds: skill,death,win,alt")
    parser.add_argument("--force", action="store_true", help="Regenerate OGG clips even if target .ogg already exists")
    parser.add_argument("--force-anchors", action="store_true", help="Regenerate character voice anchors")
    parser.add_argument("--workers", type=int, default=3, help="Parallel role workers (default: 3)")
    parser.add_argument("--threads", type=int, default=8, help="CPU threads per worker for audiocpp_cli (default: 8)")
    parser.add_argument("--dry-run", action="store_true", help="Print detected backend and planned items without generating")
    parser.add_argument("--sync-lines", action="store_true", help="Write web/voice-lines.js only, without synthesis")
    args = parser.parse_args()
    if args.sync_lines:
        (REPO_ROOT / "web" / "voice-lines.js").write_text(render_voice_lines(), encoding="utf-8")
        return 0

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        print("ERROR: ffmpeg not found on PATH.", file=sys.stderr)
        return 1

    audiocpp_info = detect_audiocpp()
    http_endpoint = detect_local_http_tts()
    if audiocpp_info:
        backend = "audiocpp"
        backend_info = audiocpp_info
        mode_desc = "VoiceDesign Anchor + Base ICL Clone" if audiocpp_info[2] else "VoiceDesign Only"
        print(f"[TTS] Detected local Qwen3-TTS ({mode_desc}): {audiocpp_info[1]}", flush=True)
    elif http_endpoint:
        backend = "http"
        backend_info = http_endpoint
        print(f"[TTS] Detected local HTTP TTS endpoint: {http_endpoint}", flush=True)
    else:
        backend = "sapi"
        backend_info = None
        print("[TTS] WARNING: No local neural TTS found; falling back to Windows offline SAPI.", flush=True)

    selected_roles = (
        [r.strip() for r in args.roles.split(",") if r.strip()]
        if args.roles.strip()
        else list(ROLE_SPECS.keys())
    )
    selected_kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]

    unknown = [r for r in selected_roles if r not in ROLE_SPECS]
    if unknown:
        print(f"ERROR: Unknown role(s): {', '.join(unknown)}", file=sys.stderr)
        return 1

    if not selected_kinds or set(selected_kinds) - {"skill", "death", "win", "alt"}:
        parser.error("Expected skill, death, win or alt")
    total_planned = sum(kind in ROLE_SPECS[r]["lines"] for r in selected_roles for kind in selected_kinds)
    print(f"[TTS] Planned: {len(selected_roles)} roles x {len(selected_kinds)} kinds = {total_planned} clips -> {OUTPUT_DIR}", flush=True)
    if args.dry_run:
        return 0

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    t_start = time.monotonic()
    completed = 0
    failures: List[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {
            pool.submit(
                generate_role,
                role_id,
                selected_kinds,
                backend,
                backend_info,
                ffmpeg_bin,
                args.threads,
                args.force,
                args.force_anchors,
            ): role_id
            for role_id in selected_roles
        }
        for fut in concurrent.futures.as_completed(futs):
            role_id = futs[fut]
            try:
                items = fut.result()
                for res in items:
                    completed += 1
                    if res["status"] == "skipped":
                        print(f"[{completed:02d}/{total_planned}] SKIP {res['role']}_{res['kind']}.ogg ({res['bytes']/1024:.1f} KB)", flush=True)
                    elif res["status"] == "ok":
                        print(
                            f"[{completed:02d}/{total_planned}] OK   {res['role']}_{res['kind']}.ogg "
                            f"({res['bytes']/1024:.1f} KB, {res['duration']}s audio, {res['elapsed']}s wall)",
                            flush=True,
                        )
                    else:
                        failures.append(f"{res['role']}_{res['kind']}: {res.get('error')}")
                        print(f"[{completed:02d}/{total_planned}] FAIL {res['role']}_{res['kind']}: {res.get('error')}", file=sys.stderr, flush=True)
            except Exception as exc:
                failures.append(f"{role_id}: {exc}")
                print(f"[ERR] role {role_id} crashed: {exc}", file=sys.stderr, flush=True)

    total_bytes = sum(p.stat().st_size for p in OUTPUT_DIR.glob("*.ogg"))
    total_files = len(list(OUTPUT_DIR.glob("*.ogg")))
    print(
        f"\n[DONE] {total_files} OGG files in {OUTPUT_DIR}, total {total_bytes / (1024*1024):.2f} MB, "
        f"wall time {time.monotonic() - t_start:.1f}s, failures={len(failures)}",
        flush=True,
    )
    if failures:
        for f in failures:
            print("  -", f, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
