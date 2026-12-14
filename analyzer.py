"""
analyzer.py â€” Post-Session Analysis & CEFR Feedback (v2.0)

v2.0 Changes:
  - CEFR-aligned evaluation (A1â€“C2) replaces bare 0â€“10 score
  - LLM prompt updated to return CEFR level + justification + next-level gaps
  - Report printer shows CEFR prominently
  - fluency_score (0-10) retained as secondary metric for numeric tracking

Flow:
  analyze_session() â†’ _compute_metrics() â†’ _llm_evaluate() â†’ _print_report()
"""

import json
import logging
import requests
from config import (
    OLLAMA_CHAT_URL, OLLAMA_MODEL, OLLAMA_ANALYZER_MODEL, LLM_TEMPERATURE,
    FILLER_WORDS, LONG_PAUSE_THRESHOLD_SEC,
    CEFR_ENABLED, CEFR_LEVELS, CEFR_DESCRIPTIONS
)

from profiler import profile_func
logger = logging.getLogger(__name__)


class Analyzer:
    """
    Generates post-session CEFR-aligned feedback report.

    Usage:
        analyzer = Analyzer()
        analyzer.analyze_session(session_id, session_manager)
    """

    @profile_func('ANALYSIS')
    def analyze_session(self, session_id: str, sm) -> dict:
        """
        Full analysis pipeline:
          1. Load session from DB
          2. Compute statistics (pure Python â€” no LLM)
          3. Ask LLM to evaluate (CEFR-aligned)
          4. Merge, save, print
        """
        data = sm.get_full_session(session_id)
        if not data:
            logger.error("No session data for %s", session_id)
            return {}

        session    = data["session"]
        utterances = data["utterances"]
        user_utts  = [u for u in utterances if u["speaker"] == "user"]

        if not user_utts:
            print("\nâš ï¸  No user speech found â€” cannot generate report.")
            return {}

        # Step 1: Pure-Python stats
        metrics = self._compute_metrics(user_utts)

        # Step 2: Build full transcript for LLM
        transcript_lines = []
        for u in utterances:
            role = "Learner" if u["speaker"] == "user" else "AI Coach"
            transcript_lines.append(f"{role}: {u['raw_text']}")
        full_transcript = "\n".join(transcript_lines)

        # Step 3: LLM evaluation (CEFR)
        llm_feedback = self._llm_evaluate(full_transcript, metrics, session)

        # Step 4: Merge report
        report = {
            "session_id":        session_id,
            "scenario":          session["scenario_name"],
            "difficulty":        session["difficulty"],
            "total_user_turns":  len(user_utts),
            "fluency_score":     llm_feedback.get("fluency_score", 0.0),
            "cefr_level":        llm_feedback.get("cefr_level", "B1"),
            "metrics":           metrics,
            **llm_feedback,
        }

        # Step 4.5: Curriculum Tracking (Memory & Progressive Overload)
        grammar_rules = [issue.get("rule", "") for issue in report.get("grammar_issues", []) if issue.get("rule")]
        if grammar_rules:
            try:
                sm.add_curriculum_goals(session_id, grammar_rules)
            except AttributeError:
                pass # Fallback if session manager not updated

        sm.save_feedback(session_id, report["fluency_score"], report)
        try:
            import event_bus
            event_bus.bus.publish("analysis_complete", json.dumps({"session_id": session_id, "feedback": report}))
        except Exception as e:
            logger.warning("Failed to publish analysis_complete event: %s", e)
        self._print_report(report)
        return report

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Statistics
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('METRICS')
    def _compute_metrics(self, user_utterances: list) -> dict:
        total_words = 0
        total_time  = 0.0
        all_fillers = []
        pauses      = []
        long_pauses = []
        cognitive   = 0
        structural  = 0

        for u in user_utterances:
            words = len((u["raw_text"] or "").split())
            total_words += words
            total_time  += u.get("duration_sec", 0.0)

            fillers = u["filler_words"] if isinstance(u["filler_words"], list) \
                      else json.loads(u.get("filler_words", "[]"))
            all_fillers.extend(fillers)
            
            cognitive += u.get("cognitive_fillers", 0)
            structural += u.get("structural_fillers", 0)

            pause = u.get("pause_before_sec", 0.0)
            if pause > 0:
                pauses.append(pause)
                if pause >= LONG_PAUSE_THRESHOLD_SEC:
                    long_pauses.append(round(pause, 1))

        wpm = round(total_words / total_time * 60, 1) if total_time > 0 else 0
        filler_breakdown = {}
        for f in all_fillers:
            filler_breakdown[f] = filler_breakdown.get(f, 0) + 1

        return {
            "words_per_minute":        wpm,
            "total_words_spoken":      total_words,
            "total_speaking_time_sec": round(total_time, 1),
            "total_filler_words":      len(all_fillers),
            "cognitive_fillers":       cognitive,
            "structural_fillers":      structural,
            "filler_breakdown":        filler_breakdown,
            "avg_pause_sec":           round(sum(pauses) / len(pauses), 2) if pauses else 0.0,
            "longest_pause_sec":       round(max(pauses), 2) if pauses else 0.0,
            "num_long_pauses":         len(long_pauses),
            "long_pauses":             long_pauses,
        }

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # LLM Evaluation â€” CEFR Aligned (v2.0)
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @profile_func('ANALYSIS_LLM')
    def _llm_evaluate(self, transcript: str, metrics: dict, session: dict) -> dict:
        """
        Ask Ollama to evaluate the session against CEFR descriptors or Impromptu Rubric.
        """
        is_impromptu = session['scenario_name'] == "impromptu_speaking"
        model_to_use = OLLAMA_ANALYZER_MODEL if is_impromptu else OLLAMA_MODEL

        if is_impromptu:
            prompt = f"""You are an elite communication coach evaluating an impromptu speaking exercise.
Analyse the following conversation between a Learner and an AI Coach.

SCENARIO: Impromptu Speaking ({session['difficulty']})

MEASURED STATISTICS:
  Words per minute : {metrics['words_per_minute']}
  Cognitive Fillers ("um", "uh"): {metrics['cognitive_fillers']}
  Structural Fillers ("basically", "you know"): {metrics['structural_fillers']}
  Average pause: {metrics['avg_pause_sec']}s

FULL CONVERSATION:
{transcript}

EVALUATION RUBRIC (Grade on a 0-100 scale):
Calculate a score from 0-100 based on Structural Coherence, Opening Impact, Argument Density, and Composure.
NEGATIVE MARKING: Subtract 3 points for EACH Cognitive Filler, and 4 points for EACH Structural Filler.
NOTE: Pay close attention to [pause X.Xs] markers in the transcript! A pause > 1.5s indicates the learner got stuck and struggled with fluency. You MUST mention long pauses in block_B_filler_audit and penalize them heavily.


Respond with VALID JSON ONLY strictly matching these keys (no extra text, no markdown):
{{
  "fluency_score": <final score 0-100>,
  "verdict_line": "<1 brutal, honest sentence summarizing their exact performance failure or success>",
  "block_A_diagnosis": "<Specific structural failure identification in 2 sentences>",
  "block_B_filler_audit": "<Analysis of their specific filler words and pacing habits>",
  "block_C_framework": "<Did they successfully use PREP+ or Columnar synthesis?>",
  "block_D_priority": "<The single most important immediate fix they must execute next time>",
  "block_E_strengths": "<What actually worked well, specifically citing a good turn>"
}}"""
        else:
            cefr_refs = "\n".join(
                f"  {lvl}: {CEFR_DESCRIPTIONS[lvl]}" for lvl in CEFR_LEVELS
            ) if CEFR_ENABLED else "Use a 0-10 fluency score instead."
    
            prompt = f"""You are a certified English language examiner using the CEFR framework.
Analyse the following English conversation between a Learner and an AI Coach.

SCENARIO: {session['scenario_name'].replace('_', ' ').title()}
DIFFICULTY: {session['difficulty']}

MEASURED STATISTICS:
  Words per minute : {metrics['words_per_minute']}
  Total filler words : {metrics['total_filler_words']} â†’ {metrics['filler_breakdown']}
  Average pause between turns : {metrics['avg_pause_sec']}s
  Longest pause : {metrics['longest_pause_sec']}s
  Long pauses (>{LONG_PAUSE_THRESHOLD_SEC}s) : {metrics['num_long_pauses']}

CEFR REFERENCE LEVELS:
{cefr_refs}

FULL CONVERSATION:
{transcript}

Analyse ONLY the "Learner" turns. Respond with VALID JSON ONLY (no extra text, no markdown).
NOTE: The transcript contains [pause X.Xs] markers when the learner paused for more than 1.5 seconds mid-sentence. Use these markers to evaluate their fluency and hesitation. Mention these pauses in your `improvement_tips` and factor them into the CEFR level.

Use this exact format:
{{
  "fluency_score": <number 0.0-10.0>,
  "cefr_level": "<one of: A1, A2, B1, B2, C1, C2>",
  "cefr_justification": "<2-3 sentences explaining why this CEFR level was assigned>",
  "next_level_target": "<the next CEFR level above>",
  "next_level_gaps": ["<specific thing missing for next level>", "..."],
  "grammar_issues": [
    {{"original": "<what they said>", "corrected": "<correct version>", "rule": "<simple explanation>"}}
  ],
  "vocabulary_used": ["<good words the learner used correctly>"],
  "vocabulary_missed": ["<relevant words they could have used>"],
  "strengths": ["<specific positive observations>"],
  "improvement_tips": ["<specific, actionable advice>"]
}}

CEFR scoring guide:
  A1/A2: Basic phrases only, many errors, long pauses, <80 WPM
  B1:    Can handle the situation with some hesitation, ~100 WPM
  B2:    Fluent interaction, minor errors, good vocabulary, ~120 WPM
  C1/C2: Near-native fluency, precise vocabulary, minimal errors, >130 WPM
"""

        try:
            import ai_router
            content = ai_router.generate_text(
                [{"role": "user", "content": prompt}],
                task_type="analysis",
                temperature=0.1,
                max_tokens=1000,
                ollama_model=model_to_use,
            )

            # Strip reasoning tags
            if "<think>" in content:
                content = content.split("</think>")[-1].strip()

            # Strip markdown code fences if present
            if "```" in content:
                parts = content.split("```")
                content = parts[1] if len(parts) > 1 else parts[0]
                if content.startswith("json"):
                    content = content[4:].strip()

            # Aggressively clean common LLM JSON pollution
            # 1. Extract only the JSON object (find first { to last })
            brace_start = content.find('{')
            brace_end = content.rfind('}')
            if brace_start != -1 and brace_end != -1:
                content = content[brace_start:brace_end + 1]

            # 2. Remove literal control characters that break JSON parsers
            import re as _re
            content = _re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', content)

            # 3. First attempt: parse as-is
            try:
                return json.loads(content)
            except Exception:
                pass

            # 4. Second attempt: strip trailing commas before } or ]
            content_fixed = _re.sub(r',\s*([}\]])', r'\1', content)
            try:
                return json.loads(content_fixed)
            except Exception:
                pass

            # 5. Third attempt: replace naked newlines inside strings
            content_fixed2 = _re.sub(r'(?<!\\)\n', ' ', content_fixed)
            try:
                return json.loads(content_fixed2)
            except Exception:
                pass

            # 6. Fourth attempt: Python literal evaluation fallback
            import ast
            try:
                res = ast.literal_eval(content_fixed2)
                if isinstance(res, dict):
                    return res
            except Exception:
                pass

            return json.loads(content_fixed2)

        except Exception as e:
            logger.error("LLM evaluation error: %s", e)
            return self._fallback_feedback(str(e), is_impromptu)

    def _fallback_feedback(self, error: str = "", is_impromptu: bool = False) -> dict:
        if is_impromptu:
            return {
                "fluency_score": 50,
                "verdict_line": "Session parsing failed. Analysis error.",
                "block_A_diagnosis": "Could not parse detailed feedback from the AI.",
                "block_B_filler_audit": "N/A due to error.",
                "block_C_framework": "Manual review recommended.",
                "block_D_priority": f"Analysis error: {error}" if error else "Please retry.",
                "block_E_strengths": "Session completed successfully despite analysis rendering issue."
            }
        return {
            "fluency_score": 5.0,
            "cefr_level": "B1",
            "cefr_justification": "Could not parse detailed feedback. Manual review recommended.",
            "next_level_target": "B2",
            "next_level_gaps": ["Review the transcript manually."],
            "grammar_issues": [],
            "vocabulary_used": [],
            "vocabulary_missed": [],
            "strengths": ["Session completed."],
            "improvement_tips": [f"Analysis error: {error}" if error else "Please retry."],
        }

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Report Display (v2.0 â€” CEFR prominent)
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _print_report(self, report: dict):
        m     = report.get("metrics", {})
        score = report.get("fluency_score", 0.0)
        cefr  = report.get("cefr_level", "?")
        filled = int(score)
        bar   = "â–ˆ" * filled + "â–‘" * (10 - filled)

        print("\n" + "â•"*62)
        print("  ðŸ“‹  POST-SESSION FEEDBACK REPORT (v2.0)")
        print("â•"*62)
        print(f"  Scenario  : {report.get('scenario', '?').replace('_', ' ').title()}")
        print(f"  Difficulty: {report.get('difficulty', '?').title()}")
        print(f"  Turns     : {report.get('total_user_turns', 0)} exchanges")

        # CEFR â€” most prominent element
        print()
        cefr_desc = CEFR_DESCRIPTIONS.get(cefr, "")
        print(f"  â•”â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•—")
        print(f"  â•‘  CEFR LEVEL:  {cefr:<6}  ({cefr_desc[:20]})  â•‘")
        print(f"  â•šâ•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•")
        print(f"\n  Fluency score : {score:.1f}/10  [{bar}]")

        if report.get("cefr_justification"):
            print(f"\n  {report['cefr_justification']}")

        if report.get("next_level_target") and report.get("next_level_gaps"):
            print(f"\n  ðŸŽ¯ To reach {report['next_level_target']}:")
            for gap in report["next_level_gaps"]:
                print(f"     â€¢ {gap}")

        print("\n  â”€â”€ SPEAKING STATS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
        print(f"  Speed          : {m.get('words_per_minute', 0)} words/min")
        print(f"  Total words    : {m.get('total_words_spoken', 0)}")
        print(f"  Filler words   : {m.get('total_filler_words', 0)}", end="")
        if m.get("filler_breakdown"):
            bd = ", ".join(f'"{k}"Ã—{v}' for k, v in m["filler_breakdown"].items())
            print(f"  ({bd})", end="")
        print()
        print(f"  Avg pause      : {m.get('avg_pause_sec', 0)}s | Longest: {m.get('longest_pause_sec', 0)}s")
        print(f"  Long pauses    : {m.get('num_long_pauses', 0)} pauses over {LONG_PAUSE_THRESHOLD_SEC}s")

        if report.get("grammar_issues"):
            print("\n  â”€â”€ GRAMMAR CORRECTIONS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
            for i, issue in enumerate(report["grammar_issues"], 1):
                print(f"\n  {i}. Said    : \"{issue.get('original', '')}\"")
                print(f"     Correct : \"{issue.get('corrected', '')}\"")
                print(f"     Rule    : {issue.get('rule', '')}")

        if report.get("strengths"):
            print("\n  â”€â”€ STRENGTHS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
            for s in report["strengths"]:
                print(f"  âœ… {s}")

        if report.get("improvement_tips"):
            print("\n  â”€â”€ IMPROVEMENT TIPS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
            for tip in report["improvement_tips"]:
                print(f"  ðŸ’¡ {tip}")

        if report.get("vocabulary_used"):
            print(f"\n  â”€â”€ VOCABULARY â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
            print(f"  ðŸ‘ Used well : {', '.join(report['vocabulary_used'])}")
        if report.get("vocabulary_missed"):
            print(f"  ðŸ“š Try next  : {', '.join(report['vocabulary_missed'])}")

        print("\n" + "â•"*62)
        print("  Report saved Â· Keep practising! ðŸš€")
        print("â•"*62 + "\n")


