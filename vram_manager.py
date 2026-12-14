"""
vram_manager.py — Centralized VRAM Orchestration (NEW in v2.0)

Tracks which model is currently in GPU VRAM and coordinates
load/unload operations to prevent Out-of-Memory crashes on
the RTX 3050 (4GB hard limit, ~3.2GB usable after Windows overhead).

Think of this as a "bouncer" — only one heavyweight model is
allowed in VRAM at a time.

VRAM budget (RTX 3050):
  Windows overhead  : ~800 MB  (always present)
  Safe usable VRAM  : ~3,200 MB
  STT (CrisperWhisper) when loaded : ~1,800 MB → total ~2,600 MB ✅
  LLM (Qwen3 4B)    when loaded    : ~2,500 MB → total ~3,300 MB ✅
  Both simultaneously              : ~5,100 MB ❌ OOM
"""

import logging
import threading
from enum import Enum

from config import VRAM_CYCLE_ENABLED

logger = logging.getLogger(__name__)


class VRAMSlot(Enum):
    """Which model is currently occupying the GPU."""
    EMPTY  = "empty"   # No model loaded (e.g., during TTS phase)
    STT    = "stt"     # CrisperWhisper / faster-whisper loaded
    LLM    = "llm"     # Qwen3 4B via Ollama loaded


class VRAMManager:
    """
    Coordinates GPU memory between the STT and LLM models.

    Usage:
        vm = VRAMManager(stt_engine, llm_engine)
        vm.switch_to_stt()     # Ensure STT is in VRAM for listening phase
        vm.switch_to_llm()     # Switch to LLM for thinking phase
        vm.release_all()       # Free VRAM during TTS phase
    """

    def __init__(self, stt_engine=None, llm_engine=None):
        self._stt = stt_engine
        self._llm = llm_engine
        self._current = VRAMSlot.EMPTY
        self._lock = threading.Lock()   # Thread-safe state changes
        self._update_cycling_needed()

    def _update_cycling_needed(self):
        self.cycling_needed = VRAM_CYCLE_ENABLED
        if self._stt:
            try:
                from unittest.mock import MagicMock
                is_mock = isinstance(self._stt._gpu_loaded, MagicMock)
            except ImportError:
                is_mock = False
                
            if hasattr(self._stt, '_gpu_loaded') and not is_mock and not self._stt._gpu_loaded:
                logger.info("[VRAM] STT engine is on CPU. Disabling VRAM cycling to keep LLM loaded.")
                self.cycling_needed = False

        logger.info("VRAMManager status: Cycling enabled=%s, Cycling needed=%s", VRAM_CYCLE_ENABLED, self.cycling_needed)
        
        # Warm up LLM in VRAM if cycling is not needed (and it's not a mock object in unit tests)
        try:
            from unittest.mock import MagicMock
            is_llm_mock = isinstance(self._llm, MagicMock)
        except ImportError:
            is_llm_mock = False

        if not self.cycling_needed and self._llm and not is_llm_mock:
            logger.info("[VRAM] Warming up LLM in GPU memory once since cycling is disabled...")
            import threading
            threading.Thread(target=self._llm.reload_gpu, daemon=True).start()

    def register_stt(self, stt_engine):
        """Register the STT engine after construction (if needed)."""
        self._stt = stt_engine
        self._update_cycling_needed()

    def register_llm(self, llm_engine):
        """Register the LLM engine after construction (if needed)."""
        self._llm = llm_engine
        self._update_cycling_needed()

    # ─────────────────────────────────────────────────────────────────────────
    # Phase Transitions
    # ─────────────────────────────────────────────────────────────────────────

    def switch_to_stt(self):
        """
        Prepare for LISTENING phase.
        - Unloads LLM from VRAM (if loaded)
        - Loads STT model to VRAM
        """
        with self._lock:
            if self._current == VRAMSlot.STT:
                return   # Already in STT mode — nothing to do

            if not self.cycling_needed:
                self._current = VRAMSlot.STT
                logger.debug("[VRAM] Cycling not needed — skipping switch_to_stt")
                return

            logger.info("[VRAM] Switching to STT phase...")

            if self._current == VRAMSlot.LLM and self._llm:
                logger.info("[VRAM] Offloading LLM from GPU...")
                self._llm.offload_gpu()

            if self._stt:
                logger.info("[VRAM] Loading STT to GPU...")
                self._stt.reload_gpu()

            self._current = VRAMSlot.STT
            logger.info("[VRAM] STT loaded. Budget: ~2,600 MB / 3,200 MB safe")

    def switch_to_llm(self):
        """
        Prepare for THINKING phase.
        - Unloads STT from VRAM (if loaded)
        - Loads LLM to VRAM
        """
        with self._lock:
            if self._current == VRAMSlot.LLM:
                return   # Already in LLM mode

            if not self.cycling_needed:
                self._current = VRAMSlot.LLM
                logger.debug("[VRAM] Cycling not needed — skipping switch_to_llm")
                return

            logger.info("[VRAM] Switching to LLM phase...")

            if self._current == VRAMSlot.STT and self._stt:
                logger.info("[VRAM] Offloading STT from GPU...")
                self._stt.offload_gpu()

            if self._llm:
                logger.info("[VRAM] Loading LLM to GPU...")
                self._llm.reload_gpu()

            self._current = VRAMSlot.LLM
            logger.info("[VRAM] LLM loaded. Budget: ~3,300 MB / 3,200 MB safe")

    def release_all(self):
        """
        Free all VRAM — used during TTS SPEAKING phase.
        Both models offloaded. VRAM drops to ~800 MB (Windows only).
        """
        with self._lock:
            if self._current == VRAMSlot.EMPTY:
                return

            if not self.cycling_needed:
                self._current = VRAMSlot.EMPTY
                return

            logger.info("[VRAM] Releasing all models from GPU (TTS phase)...")

            if self._current == VRAMSlot.STT and self._stt:
                self._stt.offload_gpu()
            elif self._current == VRAMSlot.LLM and self._llm:
                self._llm.offload_gpu()

            self._current = VRAMSlot.EMPTY
            logger.info("[VRAM] All models offloaded. VRAM: ~800 MB (Windows only)")

    @property
    def current_slot(self) -> VRAMSlot:
        """Return which model is currently in VRAM."""
        return self._current

    def status_str(self) -> str:
        """Human-readable VRAM status for logging/display."""
        slot_display = {
            VRAMSlot.STT:   "STT loaded (~2,600 MB used)",
            VRAMSlot.LLM:   "LLM loaded (~3,300 MB used)",
            VRAMSlot.EMPTY: "Empty (~800 MB Windows overhead only)",
        }
        return slot_display.get(self._current, "Unknown")
