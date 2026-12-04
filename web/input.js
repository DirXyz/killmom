// Unified Input Abstraction Layer (PC Mouse/Keyboard + Android Touch & Virtual Joystick)

export class InputManager {
  constructor(options) {
    this.isAndroid = Boolean(options.isAndroid);
    this.handCardsEl = options.handCardsEl;
    this.touchPttBtn = options.touchPttBtn;
    this.joystickRoot = options.joystickRoot;
    this.joystickKnob = options.joystickKnob;
    this.joystickConfirmBtn = options.joystickConfirmBtn;

    this.onVoiceDown = options.onVoiceDown;
    this.onVoiceUp = options.onVoiceUp;
    this.onCancelTarget = options.onCancelTarget;
    this.onNavigateHorizontal = options.onNavigateHorizontal;
    this.onConfirmFocused = options.onConfirmFocused;
    this.onEndTurn = options.onEndTurn;

    this.isTouchDevice =
      this.isAndroid ||
      (typeof window !== "undefined" &&
        (window.matchMedia?.("(pointer: coarse)").matches || "ontouchstart" in window));

    this.joystickMode = this.isTouchDevice ? "fixed" : "auto"; // "auto" | "fixed" | "floating" | "off"
    this.joystickEnabled = this.isTouchDevice;
    this.joystickSize = 100;
    this.joystickOpacity = 85;
    this.hapticEnabled = true;
    this.pcSensitivity = 100;
    this.keyBindings = {
      ptt: "v",
      confirm: "Enter",
      cancel: "Escape",
      endTurn: " ",
    };

    this._joyActivePointer = null;
    this._joyVec = { x: 0, y: 0 };
    this._joyStepCooldown = 0;
    this._joyActionTriggered = false;
    this._inGameScreen = false;
  }

  init() {
    this._bindPcWheelAndKeys();
    this._bindTouchPtt();
    this._bindVirtualJoystick();
    this.updateJoystickVisibility();
  }

  haptic(ms = 16) {
    if (!this.hapticEnabled) return;
    try {
      if (window.KillMomNative && typeof window.KillMomNative.vibrate === "function") {
        window.KillMomNative.vibrate(ms);
      } else {
        navigator.vibrate?.(ms);
      }
    } catch (_) {}
  }

  applySettings(cfg) {
    if (!cfg) return;
    this.pcSensitivity = Math.max(50, Math.min(200, Number(cfg.pc_sensitivity ?? 100)));
    this.keyBindings = {
      ptt: cfg.key_ptt || "v",
      confirm: cfg.key_confirm || "Enter",
      cancel: cfg.key_cancel || "Escape",
      endTurn: cfg.key_end_turn || " ",
    };
    this.joystickMode = cfg.joystick_mode || "auto";
    if (this.joystickMode === "off") {
      this.joystickEnabled = false;
    } else if (this.joystickMode === "fixed" || this.joystickMode === "floating") {
      this.joystickEnabled = true;
    } else {
      this.joystickEnabled = this.isTouchDevice;
    }
    this.joystickSize = Math.max(70, Math.min(140, Number(cfg.joystick_size ?? 100)));
    this.joystickOpacity = Math.max(30, Math.min(100, Number(cfg.joystick_opacity ?? 85)));
    this.hapticEnabled = cfg.haptic_enabled !== undefined ? Boolean(cfg.haptic_enabled) : true;
    this._applyJoystickStyles();
    this.updateJoystickVisibility(this._inGameScreen);
  }

  _applyJoystickStyles() {
    if (!this.joystickRoot) return;
    const scale = (this.joystickSize / 100).toFixed(2);
    this.joystickRoot.style.setProperty("--vj-scale", scale);
    this.joystickRoot.style.opacity = String(this.joystickOpacity / 100);
    if (this.joystickMode !== "floating") {
      this.joystickRoot.style.left = "";
      this.joystickRoot.style.bottom = "";
      this.joystickRoot.style.top = "";
    }
  }

  setJoystickEnabled(enabled) {
    this.joystickEnabled = Boolean(enabled);
    this.updateJoystickVisibility(this._inGameScreen);
  }

  updateJoystickVisibility(inGameScreen = this._inGameScreen) {
    this._inGameScreen = Boolean(inGameScreen);
    if (!this.joystickRoot) return;
    const show = this._inGameScreen && this.joystickEnabled && this.joystickMode !== "off";
    this.joystickRoot.classList.toggle("hidden", !show);
  }

  _matchesKey(eventKey, binding) {
    if (!binding) return false;
    return String(eventKey).toLowerCase() === String(binding).toLowerCase();
  }

  _bindPcWheelAndKeys() {
    if (this.handCardsEl) {
      this.handCardsEl.addEventListener(
        "wheel",
        (e) => {
          if (Math.abs(e.deltaY) > 0 || Math.abs(e.deltaX) > 0) {
            e.preventDefault();
            const sens = (this.pcSensitivity / 100) * 0.9;
            this.handCardsEl.scrollLeft += (e.deltaY || e.deltaX) * sens;
          }
        },
        { passive: false }
      );
    }

    window.addEventListener("keydown", (e) => {
      const tag = document.activeElement?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (document.body.dataset.capturingKey === "1") return;

      if (this._matchesKey(e.key, this.keyBindings.cancel)) {
        this.onCancelTarget?.();
        return;
      }
      if (e.key === "ArrowLeft") {
        this.onNavigateHorizontal?.(-1);
        return;
      }
      if (e.key === "ArrowRight") {
        this.onNavigateHorizontal?.(1);
        return;
      }
      if (this._matchesKey(e.key, this.keyBindings.confirm)) {
        this.onConfirmFocused?.();
        return;
      }
      if (this._matchesKey(e.key, this.keyBindings.endTurn)) {
        e.preventDefault();
        this.onEndTurn?.();
        return;
      }
      if (this._matchesKey(e.key, this.keyBindings.ptt) && !e.repeat) {
        this.onVoiceDown?.();
      }
    });

    window.addEventListener("keyup", (e) => {
      if (this._matchesKey(e.key, this.keyBindings.ptt)) {
        this.onVoiceUp?.();
      }
    });

    window.addEventListener("blur", () => {
      this.onVoiceUp?.();
    });
  }

  _bindTouchPtt() {
    const btn = this.touchPttBtn;
    if (!btn) return;
    const down = (ev) => {
      ev.preventDefault();
      btn.classList.add("talking");
      this.haptic(18);
      this.onVoiceDown?.();
    };
    const up = (ev) => {
      ev?.preventDefault?.();
      btn.classList.remove("talking");
      this.onVoiceUp?.();
    };

    btn.addEventListener("pointerdown", down);
    btn.addEventListener("pointerup", up);
    btn.addEventListener("pointercancel", up);
    btn.addEventListener("pointerleave", up);
  }

  _bindVirtualJoystick() {
    const root = this.joystickRoot;
    const knob = this.joystickKnob;
    if (!root || !knob) return;

    const base = root.querySelector(".vj-pad");
    if (!base) return;
    const maxRadius = 34;
    const deadZone = 0.28;

    const resetKnob = () => {
      this._joyActivePointer = null;
      this._joyVec = { x: 0, y: 0 };
      this._joyActionTriggered = false;
      knob.style.transform = "translate(-50%, -50%)";
      root.classList.remove("active");
    };

    const handleMove = (clientX, clientY) => {
      const rect = base.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      let dx = clientX - cx;
      let dy = clientY - cy;
      const dist = Math.hypot(dx, dy);
      if (dist > maxRadius) {
        dx = (dx / dist) * maxRadius;
        dy = (dy / dist) * maxRadius;
      }
      knob.style.transform = `translate(calc(-50% + ${dx.toFixed(1)}px), calc(-50% + ${dy.toFixed(1)}px))`;

      const nx = dx / maxRadius;
      const ny = dy / maxRadius;
      this._joyVec = { x: nx, y: ny };

      const now = performance.now();
      if (Math.abs(nx) > deadZone && now - this._joyStepCooldown > 210) {
        this._joyStepCooldown = now;
        const dir = nx > 0 ? 1 : -1;
        this.onNavigateHorizontal?.(dir);
        if (this.handCardsEl) {
          this.handCardsEl.scrollBy({ left: dir * 96, behavior: "smooth" });
        }
      }

      if (!this._joyActionTriggered && Math.abs(ny) > 0.72) {
        this._joyActionTriggered = true;
        this.haptic(15);
        if (ny < 0) {
          this.onConfirmFocused?.();
        } else {
          this.onCancelTarget?.();
        }
      }
    };

    const startDrag = (e) => {
      e.preventDefault();
      this._joyActivePointer = e.pointerId;
      this._joyActionTriggered = false;
      base.setPointerCapture?.(e.pointerId);
      root.classList.add("active");
      handleMove(e.clientX, e.clientY);
    };

    base.addEventListener("pointerdown", startDrag);

    // Floating mode: touching empty lower-left stage area anchors joystick directly under finger
    const stage = root.parentElement;
    if (stage) {
      stage.addEventListener("pointerdown", (e) => {
        if (this.joystickMode !== "floating" || !this.joystickEnabled || !this._inGameScreen) return;
        if (e.target.closest(".seat-pod, button, .modal-card, .guard-amount-bar, .draw-popup")) return;
        const rect = stage.getBoundingClientRect();
        if (e.clientX - rect.left > rect.width * 0.45 || e.clientY - rect.top < rect.height * 0.45) return;
        root.style.left = `${Math.max(54, e.clientX - rect.left - 44)}px`;
        root.style.bottom = `${Math.max(12, rect.bottom - e.clientY - 56)}px`;
        startDrag(e);
      });
    }

    base.addEventListener("pointermove", (e) => {
      if (this._joyActivePointer !== e.pointerId) return;
      e.preventDefault();
      handleMove(e.clientX, e.clientY);
    });

    base.addEventListener("pointerup", (e) => {
      if (this._joyActivePointer === e.pointerId) resetKnob();
    });
    base.addEventListener("pointercancel", resetKnob);

    if (this.joystickConfirmBtn) {
      this.joystickConfirmBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        this.haptic(18);
        this.onConfirmFocused?.();
      });
    }
  }
}
