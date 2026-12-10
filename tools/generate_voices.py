"""Offline batch voice generator for all 25 KillMom characters (75 OGG clips).

Priority order for local TTS engines (zero cloud/runtime model calls):
1. Local Qwen3-TTS VoiceDesign via audiocpp_cli.exe + voice-q8.gguf
2. Local HTTP TTS service (CosyVoice / GPT-SoVITS / Fish Speech / OpenAI-compatible local endpoint)
3. Local Python TTS packages (kokoro / sherpa_onnx / piper)
4. Windows offline SAPI (System.Speech) fallback only when no local neural model is present

Usage:
    python tools/generate_voices.py
    python tools/generate_voices.py --roles mom,reaper --force
    python tools/generate_voices.py --workers 2 --threads 8
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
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

# All 25 roles x (skill, death, win) finalized lines + VoiceDesign instruct & ffmpeg DSP
ROLE_SPECS: Dict[str, Dict[str, Any]] = {
    # --- Mom Faction (10) ---
    "mom": {
        "name": "妈妈",
        "lines": {
            "skill": "别怕，妈还在！",
            "death": "晚安……孩子们……",
            "win": "都平安无事了。",
        },
        "instruct": {
            "skill": "温柔熟女，35到45岁，普通话，声音温暖厚实，语速偏慢，坚定地安抚保护孩子。",
            "death": "温柔熟女，35到45岁，普通话，临终气若游丝，声音微弱轻柔，极慢且充满悲剧与不舍。",
            "win": "温柔熟女，35到45岁，普通话，温暖厚实，如释重负地温柔叹息微笑，语速偏慢。",
        },
        "fx": "aecho=0.8:0.88:28:0.16,bass=g=1.5:f=180",
        "seeds": [42, 108, 2026],
    },
    "guard": {
        "name": "守卫",
        "lines": {
            "skill": "我的血，分你！",
            "death": "替你挡下了……",
            "win": "防线，寸步不让。",
        },
        "instruct": {
            "skill": "沉稳壮汉男声，30到40岁，普通话，低沉浑厚，胸腔共鸣强，字字落地，果决护卫。",
            "death": "沉稳壮汉男声，30到40岁，普通话，低沉虚弱但仍坚定宽慰，语速慢，带喘息感。",
            "win": "沉稳壮汉男声，30到40岁，普通话，低沉浑厚有力，稳重自豪，字字铿锵。",
        },
        "fx": "bass=g=3:f=140:w=0.8",
        "seeds": [43, 109, 2027],
    },
    "loyalist": {
        "name": "忠臣",
        "lines": {
            "skill": "一起陪葬吧！",
            "death": "忠魂不灭……",
            "win": "此身无悔！",
        },
        "instruct": {
            "skill": "刚烈青年男声，25到30岁，普通话，激昂决绝，充满爆发力与拼死嘶吼的气势，语速中快，尾音拉高。",
            "death": "刚烈青年男声，25到30岁，普通话，濒死仍倔强激昂，咬牙低吼，语速稍慢。",
            "win": "刚烈青年男声，25到30岁，普通话，慷慨激昂，热血豪迈，坚定收尾。",
        },
        "fx": "",
        "seeds": [44, 110, 2028],
    },
    "cowboy": {
        "name": "牛仔",
        "lines": {
            "skill": "午时已到——砰！",
            "death": "枪……慢了一步……",
            "win": "悬赏，我收下了。",
        },
        "instruct": {
            "skill": "沙哑大叔男声，35岁，普通话，烟嗓慵懒带痞气，前半句拉长从容，最后一个砰字冷酷干脆。",
            "death": "沙哑大叔男声，35岁，普通话，烟嗓低沉虚弱，无奈自嘲，语速偏慢。",
            "win": "沙哑大叔男声，35岁，普通话，烟嗓慵懒得意带笑意，从容不迫。",
        },
        "fx": "bass=g=1.5:f=160",
        "seeds": [45, 111, 2029],
    },
    "knight": {
        "name": "骑士",
        "lines": {
            "skill": "堂堂正正一战！",
            "death": "荣耀……永不倒……",
            "win": "胜利属于骑士道！",
        },
        "instruct": {
            "skill": "正气青年男声，22到28岁，普通话，清亮洪亮，凛然骄傲，中速有力，宣战感十足。",
            "death": "正气青年男声，22到28岁，普通话，虚弱但声线仍挺拔傲然，缓慢坚定。",
            "win": "正气青年男声，22到28岁，普通话，清亮高昂，充满正义与荣耀感。",
        },
        "fx": "aecho=0.8:0.85:35:0.20",
        "seeds": [46, 112, 2030],
    },
    "doctor": {
        "name": "医生",
        "lines": {
            "skill": "给我醒过来！",
            "death": "救人者……难自救……",
            "win": "全员平安，收工。",
        },
        "instruct": {
            "skill": "冷静知性成年女声，30岁，普通话，柔和清晰，专业克制却带着紧迫与命令感，中速平稳。",
            "death": "冷静知性成年女声，30岁，普通话，轻柔苦笑，虚弱缓慢，带淡淡遗憾。",
            "win": "冷静知性成年女声，30岁，普通话，温柔清晰，松一口气后的专业从容。",
        },
        "fx": "",
        "seeds": [47, 113, 2031],
    },
    "detective": {
        "name": "侦探",
        "lines": {
            "skill": "真相只有一个！",
            "death": "线索……就差一步……",
            "win": "案子，结了。",
        },
        "instruct": {
            "skill": "敏锐青年男声，25到30岁，普通话，清脆利落，自信笃定，语速偏快紧凑，尾音上扬。",
            "death": "敏锐青年男声，25到30岁，普通话，不甘心地低声叹息，语速放慢，声音渐弱。",
            "win": "敏锐青年男声，25到30岁，普通话，利落从容，胜券在握的轻快收尾。",
        },
        "fx": "",
        "seeds": [48, 114, 2032],
    },
    "alchemist": {
        "name": "炼金术师",
        "lines": {
            "skill": "废牌，点石成金！",
            "death": "配方……算错了……",
            "win": "完美的等价交换。",
        },
        "instruct": {
            "skill": "好奇神经质少年青年男声，20岁，普通话，轻快跳脱带兴奋狡黠，语速偏快有明显语调起伏。",
            "death": "好奇少年青年男声，20岁，普通话，错愕懊恼又虚弱，语速变慢。",
            "win": "好奇少年青年男声，20岁，普通话，得意洋洋又带点狂热赞叹，轻快上扬。",
        },
        "fx": "",
        "seeds": [49, 115, 2033],
    },
    "bishop": {
        "name": "主教",
        "lines": {
            "skill": "圣光，赐福于你！",
            "death": "愿主……宽恕你们……",
            "win": "圣光终将照耀。",
        },
        "instruct": {
            "skill": "庄严长者男声，50到60岁，普通话，苍老醇厚，神圣慈悲，语速慢而悠长，富有仪式感。",
            "death": "庄严长者男声，50到60岁，普通话，苍老虚弱却慈悲平和，缓慢祈祷般低语。",
            "win": "庄严长者男声，50到60岁，普通话，苍老厚重，庄重欣慰，悠长吟诵感。",
        },
        "fx": "aecho=0.8:0.88:65|130:0.32|0.20,bass=g=1.5:f=150",
        "seeds": [50, 116, 2034],
    },
    "emperor": {
        "name": "皇帝",
        "lines": {
            "skill": "朕，御驾亲征！",
            "death": "护驾……何在……",
            "win": "天下，尽归朕手！",
        },
        "instruct": {
            "skill": "威严帝王男声，40到50岁，普通话，霸气厚重，不怒自威，慢而稳重，君临天下。",
            "death": "威严帝王男声，40到50岁，普通话，厚重声音变得颤抖虚弱，仍带惊怒与威严，语速慢。",
            "win": "威严帝王男声，40到50岁，普通话，洪亮霸气，豪迈威严，缓慢停顿尽显王者风范。",
        },
        "fx": "aecho=0.8:0.88:55|110:0.28|0.18,bass=g=2.5:f=130",
        "seeds": [51, 117, 2035],
    },
    # --- Killer Faction (11) ---
    "killer": {
        "name": "杀手",
        "lines": {
            "skill": "斩草，除根！",
            "death": "下次……换我先手……",
            "win": "清理完毕。",
        },
        "instruct": {
            "skill": "冷血低音男声，30岁，普通话，冰冷平直，喉音狠厉，中慢语速，句尾下沉干脆。",
            "death": "冷血低音男声，30岁，普通话，冰冷咬牙，虚弱却充满杀意，压低嗓音。",
            "win": "冷血低音男声，30岁，普通话，毫无感情，冷硬干脆地汇报收尾。",
        },
        "fx": "bass=g=1.5:f=130",
        "seeds": [52, 118, 2036],
    },
    "assassin": {
        "name": "刺客",
        "lines": {
            "skill": "看穿了——受死！",
            "death": "失手了……",
            "win": "一击致命，干净利落。",
        },
        "instruct": {
            "skill": "清冷御姐女声，24岁，普通话，气声偏多，贴耳低语般锋利迅捷，语速快而轻狠。",
            "death": "清冷御姐女声，24岁，普通话，冷漠短促，气声渐弱，克制不甘。",
            "win": "清冷御姐女声，24岁，普通话，轻柔冰冷，迅捷淡漠，毫不拖泥带水。",
        },
        "fx": "",
        "seeds": [53, 119, 2037],
    },
    "lord": {
        "name": "领主",
        "lines": {
            "skill": "领域之内，禁声！",
            "death": "领域……碎了……",
            "win": "统统跪下。",
        },
        "instruct": {
            "skill": "傲慢贵族男声，35到40岁，普通话，磁性低沉，充满支配欲与居高临下的压迫感，偏慢顿挫。",
            "death": "傲慢贵族男声，35到40岁，普通话，低沉难以置信，骄傲崩塌后的虚弱低语。",
            "win": "傲慢贵族男声，35到40岁，普通话，磁性低沉带轻蔑嗤笑，缓慢命令。",
        },
        "fx": "aecho=0.8:0.86:45|90:0.24|0.14,bass=g=2:f=140",
        "seeds": [54, 120, 2038],
    },
    "undead": {
        "name": "亡灵",
        "lines": {
            "skill": "死亡，只是开始！",
            "death": "终究……归于尘土……",
            "win": "亡者，永生不灭！",
        },
        "instruct": {
            "skill": "嘶哑低沉沙哑非人感男声，干裂阴森充满怨念，语速慢而拖沓阴冷。",
            "death": "嘶哑低沉沙哑男声，气息涣散干枯，缓慢消散归于沉寂。",
            "win": "嘶哑低沉阴森男声，缓慢宣告，带着毛骨悚然的冷笑与执念。",
        },
        "fx": "asetrate=24000*0.95,aresample=24000,atempo=1.04,aecho=0.8:0.85:18|36:0.34|0.20,bass=g=3:f=120",
        "seeds": [55, 121, 2039],
    },
    "reaper": {
        "name": "死神",
        "lines": {
            "skill": "残血？收割！",
            "death": "镰刀……卷刃了……",
            "win": "灵魂，全部收齐。",
        },
        "instruct": {
            "skill": "极低沉宏大男声，空洞冰冷毫无温度，极慢语速，冷酷宣判死亡。",
            "death": "极低沉宏大男声，声音空洞缓慢衰减，带着一丝沉重滞涩。",
            "win": "极低沉宏大男声，空洞平稳毫无起伏，缓慢而充满压迫感。",
        },
        "fx": "asetrate=24000*0.88,aresample=24000,atempo=1.08,aecho=0.8:0.90:75|150|225:0.36|0.24|0.14,bass=g=4:f=110",
        "seeds": [56, 122, 2040],
    },
    "cactus": {
        "name": "仙人掌",
        "lines": {
            "skill": "扎手吗？活该！",
            "death": "刺……断光了……",
            "win": "碰我的人，都倒了。",
        },
        "instruct": {
            "skill": "尖锐傲娇少女声，18岁，普通话，脆生带刺，语带嘲讽得意，语速偏快俏皮。",
            "death": "傲娇少女声，18岁，普通话，委屈不甘又虚弱，声音变小放慢。",
            "win": "傲娇少女声，18岁，普通话，叉腰得意轻哼，脆生俏皮带嘲讽。",
        },
        "fx": "",
        "seeds": [57, 123, 2041],
    },
    "madman": {
        "name": "疯子",
        "lines": {
            "skill": "扣血摸牌，哈哈！",
            "death": "哈哈……真痛快……",
            "win": "疯到最后才是赢家！",
        },
        "instruct": {
            "skill": "癫狂青年男声，22岁，普通话，神经质兴奋，音调大起大落，夹杂放肆大笑，语速偏快。",
            "death": "癫狂青年男声，22岁，普通话，濒死仍神经质地边笑边喘，疯狂而病态。",
            "win": "癫狂青年男声，22岁，普通话，狂喜失控，语调夸张上扬充满疯癫张力。",
        },
        "fx": "acrusher=bits=12:mode=log:mix=0.16",
        "seeds": [58, 124, 2042],
    },
    "vampire": {
        "name": "吸血鬼",
        "lines": {
            "skill": "猩红，献给我！",
            "death": "天……亮了……",
            "win": "美味的盛宴。",
        },
        "instruct": {
            "skill": "优雅邪魅贵族男声，30岁，普通话，慵懒磁哑，尾音微颤迷醉，语速偏慢绵长。",
            "death": "优雅邪魅贵族男声，30岁，普通话，虚弱惊惧又凄美，气声轻颤缓慢。",
            "win": "优雅邪魅贵族男声，30岁，普通话，慵懒低沉充满满足感，轻柔品味般说道。",
        },
        "fx": "aecho=0.8:0.88:50|105:0.26|0.16,bass=g=1.5:f=150",
        "seeds": [59, 125, 2043],
    },
    "ghost": {
        "name": "幽灵",
        "lines": {
            "skill": "遁入虚空，拜拜～",
            "death": "魂飞……魄散……",
            "win": "抓不到我吧？",
        },
        "instruct": {
            "skill": "空灵飘渺少女声，轻柔气声，调皮又有点诡异渗人，中慢语速飘逸上扬。",
            "death": "空灵飘渺少女声，气若游丝飘散，幽幽地缓慢消逝。",
            "win": "空灵飘渺少女声，轻柔气声带着捉弄人的俏皮笑意，飘忽灵动。",
        },
        "fx": "highpass=f=120,aecho=0.8:0.88:110|220|330:0.42|0.26|0.14",
        "seeds": [60, 126, 2044],
    },
    "succubus": {
        "name": "魅魔",
        "lines": {
            "skill": "乖，过来帮我～",
            "death": "讨厌……真狠心……",
            "win": "你现在归我了哦。",
        },
        "instruct": {
            "skill": "妩媚甜腻御姐女声，26岁，普通话，气声软糯温柔，尾音上挑充满蛊惑与撒娇感，语速偏慢缱绻。",
            "death": "妩媚御姐女声，26岁，普通话，娇嗔埋怨又虚弱无力，气声柔软缓慢。",
            "win": "妩媚甜腻御姐女声，26岁，普通话，得意轻笑，软糯亲昵带占有欲，语速偏慢。",
        },
        "fx": "aecho=0.8:0.85:24:0.15,bass=g=1.5:f=170",
        "seeds": [61, 127, 2045],
    },
    "thief": {
        "name": "窃贼",
        "lines": {
            "skill": "牌不错，我拿了！",
            "death": "栽了……全还你……",
            "win": "满载而归，谢啦！",
        },
        "instruct": {
            "skill": "机灵油滑少年男声，20岁，普通话，轻浮狡黠，嬉皮笑脸，语速轻快利落。",
            "death": "机灵少年男声，20岁，普通话，苦笑认栽，虚弱无奈，语速放慢。",
            "win": "机灵油滑少年男声，20岁，普通话，得意吹哨般轻快爽朗，满不在乎地调侃。",
        },
        "fx": "",
        "seeds": [62, 128, 2046],
    },
    # --- Independent / Third Faction (4) ---
    "demon": {
        "name": "恶魔之子",
        "lines": {
            "skill": "猜拳，定生死！",
            "death": "居然……输给运气……",
            "win": "赌命，我从没输过！",
        },
        "instruct": {
            "skill": "狂妄傲慢少年男声，17岁，普通话，嚣张戏谑带中二压迫感，语速中快有力。",
            "death": "狂妄少年男声，17岁，普通话，震惊不甘又咬牙切齿，虚弱缓慢。",
            "win": "狂妄傲慢少年男声，17岁，普通话，不可一世地冷笑炫耀，语调高傲张扬。",
        },
        "fx": "asetrate=24000*0.97,aresample=24000,atempo=1.03,aecho=0.8:0.86:32:0.22,bass=g=3:f=130",
        "seeds": [63, 129, 2047],
    },
    "bounty": {
        "name": "赏金猎人",
        "lines": {
            "skill": "雇主？现在都是猎物！",
            "death": "猎人……反成猎物……",
            "win": "生意兴隆，诸位。",
        },
        "instruct": {
            "skill": "粗粝冷峻熟男声，35岁，普通话，声音有金属砂砾感，功利冷漠带危险笑意，中速干脆。",
            "death": "粗粝冷峻熟男声，35岁，普通话，沙哑自嘲苦笑，缓慢低沉无力。",
            "win": "粗粝冷峻熟男声，35岁，普通话，冷静老练，淡漠客套中透着冷酷，中速干脆。",
        },
        "fx": "bass=g=2:f=150",
        "seeds": [64, 130, 2048],
    },
    "trickster": {
        "name": "欺诈师",
        "lines": {
            "skill": "你猜，我是谁？",
            "death": "演砸了……",
            "win": "骗过全场，完美谢幕！",
        },
        "instruct": {
            "skill": "戏谑中性青年声，25岁，普通话，像舞台魔术师般圆滑神秘、笑里藏刀，抑扬顿挫轻快。",
            "death": "戏谑中性青年声，25岁，普通话，摊手自嘲般轻叹，虚弱带一丝戏剧感。",
            "win": "戏谑中性青年声，25岁，普通话，优雅鞠躬致谢般华丽轻快，充满戏谑得意。",
        },
        "fx": "aecho=0.8:0.85:38|76:0.22|0.12",
        "seeds": [65, 131, 2049],
    },
    "echo": {
        "name": "回声",
        "lines": {
            "skill": "你的绝活，借我！",
            "death": "声音……散了……",
            "win": "听见我的回声了吗？",
        },
        "instruct": {
            "skill": "神秘中性清冷声，无明确性别年龄感，普通话，空灵冷静平稳，中速清晰。",
            "death": "神秘中性清冷声，普通话，轻柔渐弱，如同声音消散在空气中，语速缓慢。",
            "win": "神秘中性清冷声，普通话，清冷空灵带轻问，中速平稳留白。",
        },
        "fx": "aecho=0.8:0.88:125|250:0.45|0.28",
        "seeds": [66, 132, 2050],
    },
}


def detect_audiocpp() -> Optional[Tuple[Path, Path, Path]]:
    """Detect local audiocpp_cli.exe + Qwen3-TTS VoiceDesign GGUF model + writable cache dir."""
    env_cli = os.environ.get("KILLMOM_AUDIOCPP_CLI", "").strip()
    env_model = os.environ.get("KILLMOM_QWEN_DESIGN_MODEL", "").strip()
    env_cache = os.environ.get("KILLMOM_AUDIOCPP_CACHE", "").strip()

    cli = Path(env_cli) if env_cli else DEFAULT_AUDIOCPP_BUNDLE / "runtime" / "audiocpp_cli.exe"
    model = Path(env_model) if env_model else DEFAULT_AUDIOCPP_BUNDLE / "voice-q8.gguf"
    cache = Path(env_cache) if env_cache else DEFAULT_AUDIOCPP_BUNDLE / "cache"

    if cli.is_file() and model.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        return cli, model, cache
    return None


def detect_local_http_tts() -> Optional[str]:
    """Optional locally running HTTP TTS endpoint specified via env var."""
    endpoint = os.environ.get("KILLMOM_TTS_ENDPOINT", "").strip()
    if endpoint and endpoint.startswith(("http://127.0.0.1", "http://localhost")):
        return endpoint
    return None


def inspect_wav(wav_path: Path) -> Tuple[bool, str, float]:
    """Basic WAV QA: check valid PCM, non-silent RMS, and sane duration."""
    if not wav_path.exists() or wav_path.stat().st_size < 1024:
        return False, "file_too_small", 0.0
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_frames = wf.getnframes()
            sr = wf.getframerate() or 24000
            sw = wf.getsampwidth()
            ch = wf.getnchannels()
            dur = n_frames / float(sr)
            if dur < 0.35:
                return False, f"too_short({dur:.2f}s)", dur
            if dur > 9.0:
                return False, f"too_long({dur:.2f}s)", dur
            raw = wf.readframes(n_frames)
    except Exception as exc:
        return False, f"invalid_wav({exc})", 0.0

    if sw == 2 and len(raw) >= 2:
        count = len(raw) // 2
        samples = struct.unpack(f"<{count}h", raw[: count * 2])
        rms = math.sqrt(sum((s / 32768.0) ** 2 for s in samples) / max(1, count))
        if rms < 0.005:
            return False, f"silent(rms={rms:.4f})", dur
    return True, "ok", dur


def synth_with_audiocpp(
    cli: Path,
    model: Path,
    cache_dir: Path,
    text: str,
    instruct: str,
    out_wav: Path,
    seed: int,
    threads: int,
) -> None:
    env = os.environ.copy()
    env["TEMP"] = str(cache_dir)
    env["TMP"] = str(cache_dir)
    cmd = [
        str(cli),
        "--task",
        "tts",
        "--family",
        "qwen3_tts",
        "--backend",
        "cpu",
        "--threads",
        str(threads),
        "--seed",
        str(seed),
        "--language",
        "Chinese",
        "--model",
        str(model),
        "--instruct",
        instruct,
        "--text",
        text,
        "--out",
        str(out_wav),
    ]
    res = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    if res.returncode != 0 or not out_wav.exists():
        raise RuntimeError(f"audiocpp_cli failed (rc={res.returncode}): {(res.stderr or res.stdout)[-300:]}")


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
    """Offline Windows SAPI fallback (only used if zero local neural TTS models exist)."""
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


def postprocess_to_ogg(
    ffmpeg_bin: str,
    src_wav: Path,
    dst_ogg: Path,
    role_fx: str,
) -> None:
    """Trim dead silence, apply character DSP FX, normalize to -16 LUFS, and encode mono OGG Vorbis."""
    filters = [
        "highpass=f=65",
        "silenceremove=start_periods=1:start_duration=0:start_threshold=-42dB:detection=peak",
        "areverse",
        "silenceremove=start_periods=1:start_duration=0:start_threshold=-42dB:detection=peak",
        "areverse",
    ]
    if role_fx:
        filters.append(role_fx)
    filters.extend(
        [
            "loudnorm=I=-16:TP=-1.5:LRA=9",
            "afade=t=in:st=0:d=0.01",
            "apad=pad_dur=0.06",
        ]
    )
    af = ",".join(filters)
    dst_ogg.parent.mkdir(parents=True, exist_ok=True)
    tmp_ogg = dst_ogg.with_name(f"{dst_ogg.stem}.tmp.ogg")
    cmd = [
        ffmpeg_bin,
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(src_wav),
        "-af",
        af,
        "-ac",
        "1",
        "-ar",
        "32000",
        "-c:a",
        "libvorbis",
        "-b:a",
        "48k",
        "-f",
        "ogg",
        str(tmp_ogg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45)
    if res.returncode != 0 or not tmp_ogg.exists():
        tmp_ogg.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg postprocess failed: {res.stderr}")
    tmp_ogg.replace(dst_ogg)


def generate_one(
    role_id: str,
    kind: str,
    backend: str,
    backend_info: Any,
    ffmpeg_bin: str,
    threads: int,
    force: bool,
) -> Dict[str, Any]:
    spec = ROLE_SPECS[role_id]
    text = spec["lines"][kind]
    instruct = spec["instruct"][kind]
    fx = spec.get("fx", "")
    seeds = spec.get("seeds", [42, 108, 2026])
    out_ogg = OUTPUT_DIR / f"{role_id}_{kind}.ogg"

    if out_ogg.exists() and out_ogg.stat().st_size > 1500 and not force:
        return {"role": role_id, "kind": kind, "status": "skipped", "bytes": out_ogg.stat().st_size}

    t0 = time.monotonic()
    if backend == "audiocpp":
        cli, model, cache_dir = backend_info
        raw_wav = cache_dir / f"km_gen_{role_id}_{kind}_{os.getpid()}.wav"
    else:
        raw_wav = Path(tempfile.gettempdir()) / f"km_gen_{role_id}_{kind}_{os.getpid()}.wav"

    last_err = "unknown"
    try:
        for attempt_idx, seed in enumerate(seeds):
            raw_wav.unlink(missing_ok=True)
            try:
                if backend == "audiocpp":
                    cli, model, cache_dir = backend_info
                    synth_with_audiocpp(cli, model, cache_dir, text, instruct, raw_wav, seed + attempt_idx, threads)
                elif backend == "http":
                    synth_with_local_http(backend_info, text, instruct, raw_wav)
                else:
                    synth_with_sapi_fallback(text, raw_wav)
                ok, reason, dur = inspect_wav(raw_wav)
                if ok:
                    postprocess_to_ogg(ffmpeg_bin, raw_wav, out_ogg, fx)
                    sz = out_ogg.stat().st_size
                    return {
                        "role": role_id,
                        "kind": kind,
                        "status": "ok",
                        "bytes": sz,
                        "duration": round(dur, 2),
                        "elapsed": round(time.monotonic() - t0, 1),
                        "attempt": attempt_idx + 1,
                    }
                last_err = reason
            except Exception as exc:
                last_err = str(exc)
        raise RuntimeError(f"{role_id}_{kind} failed after retries: {last_err}")
    finally:
        raw_wav.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate offline OGG voice clips for all 25 KillMom roles.")
    parser.add_argument("--roles", type=str, default="", help="Comma-separated role IDs to generate (default: all 25)")
    parser.add_argument("--kinds", type=str, default="skill,death,win", help="Comma-separated kinds: skill,death,win")
    parser.add_argument("--force", action="store_true", help="Regenerate even if target .ogg already exists")
    parser.add_argument("--workers", type=int, default=2, help="Parallel synthesis workers (default: 2)")
    parser.add_argument("--threads", type=int, default=8, help="CPU threads per worker for audiocpp_cli (default: 8)")
    parser.add_argument("--dry-run", action="store_true", help="Print detected backend and planned items without generating")
    args = parser.parse_args()

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        print("ERROR: ffmpeg not found on PATH.", file=sys.stderr)
        return 1

    audiocpp_info = detect_audiocpp()
    http_endpoint = detect_local_http_tts()
    if audiocpp_info:
        backend = "audiocpp"
        backend_info = audiocpp_info
        print(f"[TTS] Detected local Qwen3-TTS VoiceDesign: {audiocpp_info[1]}")
    elif http_endpoint:
        backend = "http"
        backend_info = http_endpoint
        print(f"[TTS] Detected local HTTP TTS endpoint: {http_endpoint}")
    else:
        backend = "sapi"
        backend_info = None
        print("[TTS] WARNING: No local neural TTS found; falling back to Windows offline SAPI.")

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

    tasks = [(r, k) for r in selected_roles for k in selected_kinds]
    print(f"[TTS] Planned clips: {len(tasks)} -> {OUTPUT_DIR}")
    if args.dry_run:
        return 0

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    t_start = time.monotonic()
    completed = 0
    failures: List[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {
            pool.submit(
                generate_one, role_id, kind, backend, backend_info, ffmpeg_bin, args.threads, args.force
            ): (role_id, kind)
            for role_id, kind in tasks
        }
        for fut in concurrent.futures.as_completed(futs):
            role_id, kind = futs[fut]
            completed += 1
            try:
                res = fut.result()
                if res["status"] == "skipped":
                    print(f"[{completed:02d}/{len(tasks)}] SKIP {role_id}_{kind}.ogg ({res['bytes']/1024:.1f} KB)", flush=True)
                else:
                    print(
                        f"[{completed:02d}/{len(tasks)}] OK   {role_id}_{kind}.ogg "
                        f"({res['bytes']/1024:.1f} KB, {res['duration']}s audio, {res['elapsed']}s wall)",
                        flush=True,
                    )
            except Exception as exc:
                failures.append(f"{role_id}_{kind}: {exc}")
                print(f"[{completed:02d}/{len(tasks)}] FAIL {role_id}_{kind}: {exc}", file=sys.stderr, flush=True)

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
