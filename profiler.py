"""
profiler.py — End-to-End Function Profiler & Latency Timer (v1.0)
Tracks and logs execution time for every major function across STT, LLM, TTS,
Database, Analyzer, and Fact-Checking engines with colorized console output
and turn-by-turn performance summaries.
"""

import sys
import time
import functools
import logging
from contextlib import contextmanager

# Safe stream reconfigure for Windows console encoding
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

logger = logging.getLogger(__name__)

# ANSI Color codes
CYAN    = "\033[96m"
GREEN   = "\033[92m"
YELLOW  = "\033[93m"
RED     = "\033[91m"
MAGENTA = "\033[95m"
BOLD    = "\033[1m"
RESET   = "\033[0m"


class SessionTimelineLogger:
    """Saves a second-by-second timeline of every process to logs/sessions/<session>.log."""
    _log_file = None
    _session_start = 0.0

    @classmethod
    def start(cls, session_id: str, mode: str = "hybrid", device: str = "PC"):
        from pathlib import Path
        sessions_dir = Path(__file__).parent / "logs" / "sessions"
        sessions_dir.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y-%m-%d_%H-%M-%S")
        cls._log_file = sessions_dir / f"{ts}_{session_id[:8]}.log"
        cls._session_start = time.perf_counter()
        cls.log("SESSION", f"Started | id={session_id} | mode={mode} | device={device}")

    @classmethod
    def log(cls, tag: str, message: str):
        if not cls._log_file:
            return
        elapsed = time.perf_counter() - cls._session_start
        line = f"[{time.strftime('%H:%M:%S')}] [+{elapsed:7.2f}s] [{tag}] {message}\n"
        try:
            with open(cls._log_file, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass

    @classmethod
    def stop(cls):
        if cls._log_file:
            cls.log("SESSION", "Ended")
            cls._log_file = None


class SpeedTracker:
    """Records and aggregates latency benchmarks across conversational turns."""
    _current_turn_events = []
    _all_turns_history = []

    @classmethod
    def reset_turn(cls):
        """Reset turn metrics at the start of a new conversational turn."""
        cls._current_turn_events = []

    @classmethod
    def record_event(cls, name: str, category: str, duration_sec: float, success: bool = True):
        cls._current_turn_events.append({
            "name": name,
            "category": category,
            "duration_sec": duration_sec,
            "success": success,
            "timestamp": time.time()
        })

    @classmethod
    def print_turn_summary(cls, turn_number: int = 1):
        """Prints a clean ASCII performance summary table to the console."""
        if not cls._current_turn_events:
            return

        total_time = sum(e["duration_sec"] for e in cls._current_turn_events)
        if total_time <= 0:
            total_time = 0.0001

        line_bar = "=" * 66
        sub_bar  = "-" * 66

        try:
            print(f"\n{BOLD}{CYAN}{line_bar}{RESET}")
            print(f"{BOLD}{CYAN} >> TURN {turn_number} LATENCY BREAKDOWN (Total: {total_time:.2f}s / {total_time*1000:.0f}ms){RESET}")
            print(f"{BOLD}{CYAN}{line_bar}{RESET}")
            print(f" {BOLD}{'OPERATION':<36} | {'DURATION':<12} | {'SHARE':<8}{RESET}")
            print(f" {sub_bar}")

            for e in cls._current_turn_events:
                dur = e["duration_sec"]
                pct = (dur / total_time) * 100
                
                if dur >= 1.0:
                    dur_str = f"{dur:.2f}s ({dur*1000:.0f}ms)"
                else:
                    dur_str = f"{dur*1000:.1f}ms"

                status_icon = "[OK]" if e["success"] else "[ERR]"
                cat_tag = f"[{e['category']}]" if e['category'] else ""
                display_name = f"{status_icon} {cat_tag} {e['name']}"[:36]

                if dur < 0.5:
                    color = GREEN
                elif dur < 2.0:
                    color = YELLOW
                else:
                    color = RED

                print(f" {display_name:<36} | {color}{dur_str:<12}{RESET} | {pct:>5.1f}%")

            print(f"{BOLD}{CYAN}{line_bar}{RESET}\n")
        except Exception as ex:
            logger.warning("Error printing turn summary: %s", ex)
        finally:
            cls._all_turns_history.append(list(cls._current_turn_events))


def profile_func(category: str = "CORE", name: str = None):
    """
    Decorator to benchmark and log start/finish times of a function.
    Usage:
        @profile_func("STT")
        def transcribe_audio(...):
    """
    def decorator(fn):
        func_name = name or fn.__name__
        module_name = fn.__module__.split('.')[-1]
        full_label = f"{module_name}.{func_name}"

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                print(f"{CYAN}[START] {category:<9} | {full_label}{RESET}", flush=True)
            except Exception:
                pass
            logger.debug("[START] %s | %s", category, full_label)
            
            start_time = time.perf_counter()
            success = True
            try:
                result = fn(*args, **kwargs)
                return result
            except Exception as ex:
                success = False
                elapsed = time.perf_counter() - start_time
                try:
                    print(f"{RED}[FAIL]  {category:<9} | {full_label} failed after {elapsed:.2f}s | Error: {ex}{RESET}", flush=True)
                except Exception:
                    pass
                logger.error("[FAIL] %s | %s in %.3fs: %s", category, full_label, elapsed, ex)
                SpeedTracker.record_event(full_label, category, elapsed, success=False)
                raise
            finally:
                if success:
                    elapsed = time.perf_counter() - start_time
                    if elapsed >= 1.0:
                        el_str = f"{elapsed:.2f}s ({elapsed*1000:.0f}ms)"
                    else:
                        el_str = f"{elapsed*1000:.1f}ms"
                    
                    color = GREEN if elapsed < 1.0 else YELLOW
                    try:
                        print(f"{color}[DONE]  {category:<9} | {full_label} in {el_str}{RESET}", flush=True)
                    except Exception:
                        pass
                    logger.info("[DONE] %s | %s in %.3fs", category, full_label, elapsed)
                    SpeedTracker.record_event(full_label, category, elapsed, success=True)
                    SessionTimelineLogger.log(category, f"DONE {full_label} in {elapsed:.3f}s")

        return wrapper
    return decorator


@contextmanager
def profile_block(name: str, category: str = "BLOCK"):
    """
    Context manager to benchmark an arbitrary code block.
    """
    try:
        print(f"{CYAN}[START] {category:<9} | {name}{RESET}", flush=True)
    except Exception:
        pass
    logger.debug("[START BLOCK] %s | %s", category, name)
    
    start_time = time.perf_counter()
    success = True
    try:
        yield
    except Exception as ex:
        success = False
        elapsed = time.perf_counter() - start_time
        try:
            print(f"{RED}[FAIL]  {category:<9} | {name} failed after {elapsed:.2f}s | Error: {ex}{RESET}", flush=True)
        except Exception:
            pass
        logger.error("[FAIL BLOCK] %s | %s in %.3fs: %s", category, name, elapsed, ex)
        SpeedTracker.record_event(name, category, elapsed, success=False)
        raise
    finally:
        if success:
            elapsed = time.perf_counter() - start_time
            if elapsed >= 1.0:
                el_str = f"{elapsed:.2f}s ({elapsed*1000:.0f}ms)"
            else:
                el_str = f"{elapsed*1000:.1f}ms"
            color = GREEN if elapsed < 1.0 else YELLOW
            try:
                print(f"{color}[DONE]  {category:<9} | {name} in {el_str}{RESET}", flush=True)
            except Exception:
                pass
            logger.info("[DONE BLOCK] %s | %s in %.3fs", category, name, elapsed)
            SpeedTracker.record_event(name, category, elapsed, success=True)
            SessionTimelineLogger.log(category, f"DONE {name} in {elapsed:.3f}s")
