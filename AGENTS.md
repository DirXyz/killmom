# 角色台词与音频

- 修改角色语音时，先对照 `game/engine.py` 实际发出的事件和当前视角可见字段。复活、觉醒、锁定和猜测结果有各自的事件名。不要把偷看、契约或秘密复制事件接入公共语音。用 `node tests/voice-events.mjs` 检查触发与队列。
- 以 `tools/generate_voices.py` 中的 ROLE_SPECS 为台词源。改词后运行 `python tools/generate_voices.py --sync-lines`，再用原有离线模型生成对应 OGG，运行 `python -m unittest tests.test_voice_system` 核对字幕、音频内嵌台词和总大小。实听确认读音，检查静音、连续出局、结算和退出重开。
