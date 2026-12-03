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

    this.isTouchDevice =
      this.isAndroid ||
      (typeof window !== "undefined" &&
        (window.matchMedia?.("(pointer: coarse)").matches || "ontouchstart" in window));

    this.joystickEnabled = this.isTouchDevice;
    this._joyActivePointer = null;
    this._joyVec = { x: 0, y: 0 };
    this._joyStepCooldown = 0;
    this._joyActionTriggered = false;
  }

  init() {
    this._bindPcWheelAndKeys();
    this._bindTouchPtt();
    this._bindVirtualJoystick();
    this.updateJoystickVisibility();
  }

  setJoystickEnabled(enabled) {
    this.joystickEnabled = Boolean(enabled);
    this.updateJoystickVisibility();
  }

  updateJoystickVisibility(inGameScreen = false) {
    if (!this.joystickRoot) return;
    const show = inGameScreen && this.joystickEnabled;
    this.joystickRoot.classList.toggle("hidden", !show);
  }

  _bindPcWheelAndKeys() {
    if (this.handCardsEl) {
      this.handCardsEl.addEventListener(
        "wheel",
        (e) => {
          if (Math.abs(e.deltaY) > 0 || Math.abs(e.deltaX) > 0) {
            e.preventDefault();
            this.handCardsEl.scrollLeft += (e.deltaY || e.deltaX) * 0.9;
          }
        },
        { passive: false }
      );
    }

    window.addEventListener("keydown", (e) => {
      const tag = document.activeElement?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      if (e.key === "Escape") {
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
      if (e.key === "Enter") {
        this.onConfirmFocused?.();
        return;
      }
      if ((e.key === "v" || e.key === "V") && !e.repeat) {
        this.onVoiceDown?.();
      }
    });

    window.addEventListener("keyup", (e) => {
      if (e.key === "v" || e.key === "V") {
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
      try {
        navigator.vibrate?.(18);
      } catch (_) {}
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
        try {
          navigator.vibrate?.(15);
        } catch (_) {}
        if (ny < 0) {
          this.onConfirmFocused?.();
        } else {
          this.onCancelTarget?.();
        }
      }
    };

    base.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      this._joyActivePointer = e.pointerId;
      this._joyActionTriggered = false;
      base.setPointerCapture?.(e.pointerId);
      root.classList.add("active");
      handleMove(e.clientX, e.clientY);
    });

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
        try {
          navigator.vibrate?.(18);
        } catch (_) {}
        this.onConfirmFocused?.();
      });
    }
  }
}
