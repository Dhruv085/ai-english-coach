from profiler import profile_func
import json
import logging
import re
import requests
import ast
import config
from config import OLLAMA_CHAT_URL, OLLAMA_ANALYZER_MODEL
from session_manager import SessionManager
import event_bus

logger = logging.getLogger(__name__)

# Blacklist of conversational pleasantries, procedural talk, apologies, and filler
BLACKLIST_PATTERNS = [
    # Greetings & Pleasantries
    r"\b(hope your evening|beautiful as you|good afternoon|good morning|good evening|good day|how are you|nice to meet you|pleasure to meet|have a great|wonderful evening)\b",
    # Procedural talk & Meta-dialogue
    r"\b(let's get started|get started with|what's our recipe|what is our recipe|recipe please|change the topic|talk about something else|can we change|can you give me|switch to another topic|start the session|end the session|begin the session|ready to begin)\b",
    # Apologies & Conversational fillers
    r"\b(sorry|i am sorry|excuse me|pardon me|keep you waiting|what did you say|not able to understand|clear that again|let me continue with that|stop me and point me out|like i said|as i was saying)\b",
    # Single-word or non-substantive affirmations/greetings
    r"^(yes|yeah|yep|no|nope|okay|ok|sure|alright|thank you|thanks|hi|hello|hey)[\s,\.!\?]*$",
]
BLACKLIST_REGEX = re.compile("|".join(BLACKLIST_PATTERNS), re.IGNORECASE)

# Common English words (filters out false positives for proper nouns)
COMMON_WORDS = {
    "i", "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could", "should",
    "may", "might", "shall", "must", "can", "need", "dare", "ought", "used",
    "and", "or", "but", "if", "then", "else", "so", "yet", "for", "nor",
    "in", "on", "at", "by", "to", "of", "from", "with", "about", "against",
    "between", "through", "during", "before", "after", "above", "below",
    "this", "that", "these", "those", "it", "its", "my", "your", "his",
    "her", "our", "their", "we", "they", "he", "she", "you", "me", "him",
    "us", "them", "what", "which", "who", "whom", "when", "where", "why",
    "how", "all", "both", "each", "few", "more", "most", "other", "some",
    "such", "no", "not", "only", "same", "than", "too", "very", "just",
    "also", "even", "still", "back", "there", "get", "go", "come", "say",
    "make", "think", "know", "see", "look", "want", "give", "use", "find",
    "tell", "ask", "seem", "feel", "try", "leave", "call", "keep", "let",
    "begin", "show", "hear", "play", "run", "move", "live", "believe",
    "hold", "bring", "happen", "write", "provide", "sit", "stand", "lose",
    "pay", "meet", "include", "continue", "set", "learn", "change", "lead",
    "understand", "watch", "follow", "stop", "create", "speak", "read",
    "spend", "grow", "open", "walk", "win", "offer", "remember", "love",
    "consider", "appear", "buy", "wait", "serve", "die", "send", "expect",
    "build", "stay", "fall", "cut", "reach", "kill", "remain", "suggest",
    "raise", "pass", "sell", "require", "report", "decide", "pull", "yes",
    "people", "time", "year", "day", "way", "man", "woman", "child", "world",
    "school", "state", "family", "student", "group", "country", "problem",
    "hand", "part", "place", "case", "week", "company", "system", "program",
    "question", "work", "government", "number", "night", "point", "home",
    "water", "room", "mother", "area", "money", "story", "fact", "month",
    "lot", "right", "study", "book", "eye", "job", "word", "business",
    "life", "value", "body", "music", "color", "data", "always", "never",
    "every", "many", "much", "new", "old", "good", "bad", "big", "small",
    "great", "high", "low", "next", "last", "long", "little", "own",
    "large", "early", "hard", "real", "important", "free", "true", "false",
    "better", "best", "able", "enough", "example", "actually",
    "basically", "literally", "definitely", "probably", "really", "already",
    "english", "language", "speaking", "today", "now", "here", "then",
    "because", "while", "since", "although", "however", "therefore",
    "first", "second", "third", "one", "two", "three", "four", "five",
    "thing", "things", "something", "anything", "everything", "nothing",
    "someone", "anyone", "everyone", "another", "others", "kind", "type",
    "sort", "bit", "idea", "topic", "argument", "side",
    "opinion", "perspective", "view", "issue", "subject", "matter",
    "reason", "purpose", "goal", "plan", "result", "effect", "impact",
    "process", "method", "approach", "technology", "internet", "online",
    "social", "media", "digital", "information", "content", "user", "users",
    "human", "humans", "person", "society", "culture", "education",
    "future", "past", "present", "modern", "current", "recent",
    "maybe", "perhaps", "anyway", "okay", "sure", "well", "like",
    "mean", "sense", "take", "put", "turn", "different", "same", "similar",
    "possible", "general", "specific", "main", "major", "simply", "quite", "rather",
}


class FactChecker:
    KNOWN_NAMES = [
        "chatgpt", "claude", "gemini", "gpt", "ollama", "llama", "notebooklm",
        "notebook lm", "copilot", "midjourney", "stable diffusion", "openai",
        "anthropic", "google", "microsoft", "apple", "meta", "nvidia", "tesla",
        "python", "javascript", "react", "pytorch", "tensorflow", "hugging face",
        "perplexity", "mistral", "groq", "cohere", "runway", "sora", "dalle",
        "dall-e", "whisper", "elevenlabs", "adobe", "figma", "notion", "slack",
        "discord", "reddit", "twitter", "instagram", "youtube", "tiktok",
        "spotify", "netflix", "amazon", "aws", "azure", "gcp", "atomic habits",
        "james clear", "deep work", "cal newport", "thinking fast and slow",
        "daniel kahneman"
    ]

    def _publish(self, state: str, progress: int):
        event_bus.bus.publish("factcheck_status", json.dumps({"state": state, "progress": progress}))

    def _log(self, msg: str):
        """Emit a detailed log line to the browser debug panel and the terminal."""
        event_bus.bus.publish("factcheck_log", json.dumps({"msg": msg}))
        from datetime import datetime
        ts = datetime.now().strftime('%H:%M:%S')
        print(f"\n[{ts}] FACT-CHECKER: {msg}")

    def _clean_json(self, content: str) -> str:
        """Strip think tokens and markdown blocks."""
        if "</think>" in content:
            content = content.split("</think>")[-1].strip()
        content = content.replace("```json", "").replace("```", "").strip()
        brace_start = content.find("{")
        brace_end = content.rfind("}")
        if brace_start != -1 and brace_end != -1:
            content = content[brace_start:brace_end + 1]
        content = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', content)
        return content

    def _parse_robust_json(self, raw_text: str, default_val=None):
        """Multi-stage robust JSON and AST parser."""
        cleaned = self._clean_json(raw_text)
        
        # 1. Standard json.loads
        try:
            return json.loads(cleaned)
        except Exception:
            pass

        # 2. Strip trailing commas
        cleaned_no_commas = re.sub(r',\s*([}\]])', r'\1', cleaned)
        try:
            return json.loads(cleaned_no_commas)
        except Exception:
            pass

        # 3. Replace unescaped newlines within strings
        cleaned_no_newlines = re.sub(r'(?<!\\)\n', ' ', cleaned_no_commas)
        try:
            return json.loads(cleaned_no_newlines)
        except Exception:
            pass

        # 4. AST literal evaluation fallback
        try:
            res = ast.literal_eval(cleaned_no_newlines)
            if isinstance(res, (dict, list)):
                return res
        except Exception:
            pass

        # 5. Regex extraction for required keys if dict expected
        if isinstance(default_val, dict):
            extracted = {}
            for key in ["verdict", "what_was_said", "what_is_real", "correct_perspective", "improvement_tip", "citation_url"]:
                m = re.search(rf'"{key}"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', cleaned_no_newlines)
                if m:
                    extracted[key] = m.group(1).encode().decode('unicode_escape', 'ignore')
            if extracted:
                return extracted

        return default_val

    def _llm(self, prompt: str, max_tokens: int = 800) -> str:
        import ai_router
        return ai_router.generate_text(
            [{"role": "user", "content": prompt}],
            task_type="analysis",
            temperature=0.1,
            max_tokens=max_tokens,
            ollama_model=OLLAMA_ANALYZER_MODEL,
        )

    def _find_known_names(self, transcript: str) -> list:
        lower = transcript.lower()
        return [n for n in self.KNOWN_NAMES if n in lower]

    def _find_unknown_possible_names(self, transcript: str) -> list:
        words = re.findall(r'\b[A-Z][a-zA-Z0-9]{2,}\b', transcript)
        candidates = [w for w in set(words) if w.lower() not in COMMON_WORDS]
        return [w.lower() for w in candidates[:8]]

    def _clean_transcript_for_claims(self, raw_user_texts: list) -> list:
        """
        Extract clean, substantive declarative statements across all user turns.
        Excludes greetings, procedural questions, pleasantries, and short fillers.
        """
        substantive_sentences = []
        for text in raw_user_texts:
            if not text:
                continue
            # Strip pause tags like [pause 3.2s]
            cleaned_text = re.sub(r'\[pause\s+[\d\.]+s\]', '', text)
            # Split into sentence units
            sentences = re.split(r'(?<=[.!?])\s+', cleaned_text)
            for s in sentences:
                s_strip = s.strip()
                # Skip questions - questions are inquiries, not claims to verify
                if s_strip.endswith('?'):
                    continue
                # Skip overly short fragments
                if len(s_strip) < 22 or len(s_strip.split()) < 4:
                    continue
                # Skip blacklist matches (greetings, pleasantries, apologies, recipes)
                if BLACKLIST_REGEX.search(s_strip):
                    continue
                # Strip leading conversational starters (e.g. "So basically", "Well", "And also")
                s_clean = re.sub(r'^(and\s+|so\s+|well\s+|like\s+|basically\s+|actually\s+)+', '', s_strip, flags=re.IGNORECASE).strip()
                if len(s_clean) >= 20 and s_clean not in substantive_sentences:
                    substantive_sentences.append(s_clean)
        return substantive_sentences

    @profile_func('FACTCHECK')
    def extract_candidate_claims(self, session_id: str) -> list:
        """
        Step 1 of the new workflow:
        Extracts candidate claims from the session transcript, cleans them of procedural talk,
        and returns a list of candidate strings for user review/editing.
        """
        sm = SessionManager()
        data = sm.get_full_session(session_id)
        sm.close()
        if not data:
            return []

        user_utts = [u["raw_text"] for u in data["utterances"] if u["speaker"] == "user"]
        substantive = self._clean_transcript_for_claims(user_utts)
        
        if not substantive:
            return []

        full_substantive_text = "\n".join(substantive)
        known = self._find_known_names(full_substantive_text)
        unknown = self._find_unknown_possible_names(full_substantive_text)
        all_names = list(set(known + unknown))

        name_hint = ""
        if all_names:
            name_hint = f"\nKey entities mentioned: {', '.join(all_names)}. Prioritize claims referencing these topics or concepts."

        prompt = f"""You are an analytical researcher. The following are declarative statements spoken by a learner in an English speaking session.
Extract between 2 and 5 clear, testable, real-world factual claims or assertions made by the speaker about books, psychology, habits, science, society, or concepts.

STRICT INSTRUCTIONS:
- NEVER extract greetings, personal compliments ("hope your evening is beautiful"), procedural instructions ("let's get started", "what's our recipe"), or questions.
- Extract ONLY assertive, declarative claims that can be objectively fact-checked on the internet.
- Each item must be a single standalone declarative sentence.
{name_hint}

Output ONLY a valid JSON list of strings. Example: ["The 21-day rule for forming habits is a myth.", "Atomic Habits emphasizes identity-based habit change."]

SPEAKER'S STATEMENTS:
{full_substantive_text}"""

        claims = []
        try:
            raw = self._llm(prompt, max_tokens=500)
            if "</think>" in raw:
                raw = raw.split("</think>")[-1].strip()
            arr_start = raw.find("[")
            arr_end = raw.rfind("]")
            if arr_start != -1 and arr_end != -1:
                raw_json = raw[arr_start:arr_end + 1]
                raw_json = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', raw_json)
                parsed = json.loads(raw_json)
                if isinstance(parsed, list):
                    for item in parsed:
                        if isinstance(item, str) and len(item.strip()) > 15:
                            item_clean = item.strip()
                            if not BLACKLIST_REGEX.search(item_clean) and not item_clean.endswith('?'):
                                claims.append(item_clean)
        except Exception as e:
            logger.warning("LLM claim extraction encountered error: %s", e)

        # Fallback to top filtered substantive sentences if LLM failed
        if not claims:
            claims = substantive[:4]

        # Deduplicate and cap at 5
        seen = set()
        unique_claims = []
        for c in claims:
            if c.lower() not in seen:
                seen.add(c.lower())
                unique_claims.append(c)

        return unique_claims[:5]

    @profile_func('FACTCHECK')
    def verify_claims(self, session_id: str, claims: list) -> dict:
        """
        Step 2 of the workflow:
        Takes the user-selected/edited claims, runs live DuckDuckGo web searches,
        evaluates each against search results via the LLM, and saves to DB.
        """
        sm = SessionManager()
        data = sm.get_full_session(session_id)
        if not data:
            self._publish("Error: Session not found", 0)
            sm.close()
            return {"status": "Error: Session not found", "results": []}

        # Filter out empty or whitespace-only claims
        valid_claims = [c.strip() for c in claims if isinstance(c, str) and len(c.strip()) > 5]
        if not valid_claims:
            summary = {"status": "No claims provided", "results": []}
            sm.save_fact_check(session_id, summary)
            sm.close()
            self._publish("Complete", 100)
            event_bus.bus.publish("factcheck_complete", json.dumps(summary))
            return summary

        # Initialize web search
        try:
            from ddgs import DDGS
            ddgs = DDGS()
            use_web = True
        except Exception:
            ddgs = None
            use_web = False

        self._publish(f"Starting verification for {len(valid_claims)} claim(s)...", 10)
        self._log(f"[START] Verifying {len(valid_claims)} claim(s)...")

        results = []
        for i, claim in enumerate(valid_claims):
            progress = 15 + int((i / len(valid_claims)) * 75)
            self._publish(f"Verifying claim {i+1} of {len(valid_claims)}...", progress)
            self._log(f"[CLAIM {i+1}] \"{claim[:100]}{'...' if len(claim) > 100 else ''}\"")

            context = "No web search results available."
            citation_url = None
            snippets_summary = []
            if use_web:
                try:
                    self._log(f"[WEB] Searching DuckDuckGo for evidence...")
                    search_results = ddgs.text(claim, max_results=4)
                    if search_results:
                        citation_url = search_results[0].get("href")
                        self._log(f"[WEB] Got {len(search_results)} result(s). Top: {citation_url}")
                        for res in search_results:
                            body = res.get('body', '').strip()
                            if body:
                                snippets_summary.append(body)
                        context = "\n".join([
                            f"Source: {res.get('href', 'unknown')}\nSnippet: {res.get('body', '')}"
                            for res in search_results
                        ])
                    else:
                        self._log("[WEB] No results returned from search engine.")
                except Exception as e:
                    logger.warning("DDGS search error for '%s': %s", claim, e)
                    self._log(f"[WEB] Search notice: {e}")
                    context = f"Search notice: {e}"

            verify_prompt = f"""You are a rigorous fact-checker and communication coach.

SPEAKER'S CLAIM: "{claim}"

WEB SEARCH EVIDENCE:
{context}

Analyze the claim against the web evidence. Respond in VALID JSON ONLY with this exact schema (no markdown, no extra explanation):
{{
  "verdict": "<True / Partially True / False / Outdated / Unverifiable>",
  "what_was_said": "<Restate the speaker's exact claim in 1 concise sentence>",
  "what_is_real": "<What the empirical facts or web evidence show in 2-3 sentences>",
  "correct_perspective": "<What the speaker should say or understand instead in 1-2 sentences>",
  "improvement_tip": "<One practical tip for the speaker to research or articulate this topic accurately>",
  "citation_url": "<URL string from web evidence, or null>"
}}"""

            fallback_obj = {
                "verdict": "Unverifiable",
                "what_was_said": claim,
                "what_is_real": " ".join(snippets_summary[:2]) if snippets_summary else "Evidence was inconclusive or web search returned limited details.",
                "correct_perspective": "Verify topic details through authoritative literature or primary research.",
                "improvement_tip": "Look up scholarly reviews or domain textbooks on this specific topic.",
                "citation_url": citation_url
            }

            try:
                self._log(f"[LLM] Analyzing claim {i+1} with AI...")
                raw = self._llm(verify_prompt, max_tokens=700)
                parsed = self._parse_robust_json(raw, default_val=fallback_obj)
                verified = parsed if isinstance(parsed, dict) else fallback_obj
                self._log(f"[VERDICT] Claim {i+1}: {verified.get('verdict', 'Complete')}")
            except Exception as e:
                logger.error("Verification failed for '%s': %s", claim, e)
                self._log(f"[NOTICE] Verification used search summary for claim {i+1}: {e}")
                verified = fallback_obj

            verified["claim"] = claim
            if not verified.get("citation_url"):
                verified["citation_url"] = citation_url
            results.append(verified)

        # Save and broadcast
        self._publish("Finalizing report...", 95)
        summary = {"status": "Complete", "results": results}
        sm.save_fact_check(session_id, summary)
        sm.close()
        
        self._publish("Complete", 100)
        self._log("[DONE] All claims verified and saved successfully.")
        event_bus.bus.publish("factcheck_complete", json.dumps(summary))
        return summary

    @profile_func('FACTCHECK')
    def run_fact_check(self, session_id: str):
        """
        Backwards-compatible execution: extracts candidate claims, then verifies them.
        """
        claims = self.extract_candidate_claims(session_id)
        return self.verify_claims(session_id, claims)
