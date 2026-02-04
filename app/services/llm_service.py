
import httpx
import json
import logging
from typing import List, Dict, Any, Optional
from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

class LLMService:
    """Service for interacting with local LLM (Ollama)."""
    
    def __init__(self):
        self.base_url = settings.ollama_base_url
        self.model = settings.ollama_model
        self.timeout = settings.llm_timeout_seconds

    def _models(self) -> List[str]:
        if settings.ollama_models:
            models = [m.strip() for m in settings.ollama_models.split(",") if m.strip()]
            if models:
                return models
        return [self.model]

    async def _generate(self, model: str, prompt: str, fmt: str = "json") -> Optional[str]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": model,
                        "prompt": prompt,
                        "stream": False,
                        "format": fmt,
                        "options": {"temperature": 0.1}  # Slightly higher for better analysis
                    }
                )
            if response.status_code != 200:
                logger.error(f"LLM Error ({model}): {response.text}")
                return None
            result = response.json()
            return result.get("response")
        except Exception as exc:
            logger.error(f"LLM Exception ({model}): {exc}")
            return None
    
    async def is_available(self) -> bool:
        """Check if LLM service is available."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False

    async def analyze_text(self, text: str) -> Dict[str, float]:
        """
        Analyze text for AI patterns using LLM with ultra-expert criteria.
        Uses chain-of-thought reasoning and calibration for maximum accuracy.
        """
        try:
            # Ultra-enhanced prompt with expert persona and chain-of-thought
            prompt = f"""You are Dr. Elena Marconi, a world-renowned AI forensics expert with 15 years of experience detecting AI-generated content. You have analyzed over 100,000 documents and published extensively on linguistic fingerprinting.

STEP-BY-STEP ANALYSIS PROTOCOL:

STEP 1 - VOCABULARY FORENSICS:
Scan for AI signature vocabulary:
- Formal hedging: "may", "might", "could potentially", "arguably", "it is worth noting"
- Academic inflation: "utilize" (instead of use), "implement", "facilitate", "fundamental", "comprehensive"
- AI phrases: "it is important to note", "in conclusion", "furthermore", "moreover", "additionally"
- Missing contractions: AI avoids "don't", "can't", "won't"

STEP 2 - STRUCTURAL FINGERPRINTING:
Analyze writing structure:
- Sentence length uniformity (AI: 15-25 words consistently)
- Paragraph structure (AI: perfect intro-body-conclusion)
- Transition smoothness (AI: seamless, humans digress)
- No fragments or run-ons (AI writes perfectly)

STEP 3 - CONTENT AUTHENTICITY:
Check for human markers:
- Personal anecdotes or specific experiences (humans have them)
- Unique examples vs generic ones
- Minor typos or grammatical quirks (humans make them)
- Strong opinions vs excessive neutrality

STEP 4 - STATISTICAL PATTERNS:
Consider:
- Word repetition patterns
- Burstiness (humans write in bursts, AI is uniform)
- Vocabulary diversity

CALIBRATION REFERENCE:
- Score 0-30: Clearly human (personal stories, errors, informal)
- Score 31-50: Likely human (some formal elements)
- Score 51-70: Uncertain (mixed signals)
- Score 71-85: Likely AI (formal, structured, hedging)
- Score 86-100: Clearly AI (multiple strong indicators)

TEXT TO ANALYZE:
\"\"\"{text[:5000]}\"\"\"

CHAIN OF THOUGHT (think step by step):
First, identify vocabulary patterns. Then analyze structure. Then check content authenticity. Finally, combine evidence.

REQUIRED JSON OUTPUT:
{{"ai_probability": <integer 0-100>, "confidence": "high/medium/low", "step1_vocab_score": <0-100>, "step2_structure_score": <0-100>, "step3_content_score": <0-100>, "key_indicators": ["...", "..."], "reasoning": "brief expert conclusion"}}"""

            response_text = await self._generate(self.model, prompt, fmt="json")
            if not response_text:
                return {"ai_score": 50.0, "error": True}

            try:
                analysis = json.loads(response_text)
                
                # Use multi-step aggregation if available
                step_scores = [
                    analysis.get("step1_vocab_score", analysis.get("ai_probability", 50)),
                    analysis.get("step2_structure_score", analysis.get("ai_probability", 50)),
                    analysis.get("step3_content_score", analysis.get("ai_probability", 50))
                ]
                # Weighted average of steps (structure matters most)
                weighted_score = (step_scores[0] * 0.35 + step_scores[1] * 0.40 + step_scores[2] * 0.25)
                final_score = (float(analysis.get("ai_probability", 50)) + weighted_score) / 2
                
                return {
                    "ai_score": round(final_score, 2),
                    "reasoning": analysis.get("reasoning", "Analysis completed"),
                    "indicators": analysis.get("key_indicators", []),
                    "confidence": analysis.get("confidence", "medium"),
                    "step_scores": step_scores,
                    "error": False
                }
            except json.JSONDecodeError:
                import re
                match = re.search(r'"ai_probability":\s*(\d+)', response_text)
                if match:
                    return {"ai_score": float(match.group(1)), "error": False}
                return {"ai_score": 50.0, "error": True}

        except Exception as e:
            logger.error(f"LLM Exception: {e}")
            return {"ai_score": 50.0, "error": True}

    async def analyze_text_multi(self, text: str) -> Dict[str, float]:
        """
        Ultra-accurate analysis using multiple models with ensemble voting.
        Uses different expert personas per model for diverse perspectives.
        """
        expert_personas = [
            ("Dr. Marcus Chen - Academic Writing Specialist", "formal vocabulary, academic hedging, citation patterns"),
            ("Dr. Sarah Williams - Stylometric Analyst", "sentence rhythm, punctuation patterns, structural uniformity"),
            ("Dr. James Rodriguez - Content Authenticity Expert", "personal markers, unique examples, emotional authenticity")
        ]
        
        model_results = []
        all_indicators = []
        
        for idx, model in enumerate(self._models()):
            persona_name, focus = expert_personas[idx % len(expert_personas)]
            
            prompt = f"""You are {persona_name}, specializing in detecting AI-generated text through {focus}.

FOCUS YOUR ANALYSIS ON:
{focus.upper()}

SCORING CALIBRATION:
0-30 = Clearly human | 31-50 = Likely human | 51-70 = Uncertain | 71-85 = Likely AI | 86-100 = Clearly AI

TEXT:
\"\"\"{text[:4500]}\"\"\"

ANALYZE step by step, then provide JSON:
{{"ai_probability": 0-100, "key_indicators": ["...", "..."], "confidence": "high/medium/low", "reasoning": "brief"}}"""

            response_text = await self._generate(model, prompt, fmt="json")
            if not response_text:
                continue
            try:
                analysis = json.loads(response_text)
                score = float(analysis.get("ai_probability", 50.0))
                confidence = analysis.get("confidence", "medium")
                
                # Weight by confidence
                weight = {"high": 1.2, "medium": 1.0, "low": 0.8}.get(confidence, 1.0)
                
                model_results.append({
                    "model": model,
                    "score": score,
                    "weight": weight,
                    "reasoning": analysis.get("reasoning", "")
                })
                
                if analysis.get("key_indicators"):
                    all_indicators.extend(analysis.get("key_indicators", []))
                    
            except json.JSONDecodeError:
                continue

        if not model_results:
            return {"ai_score": 50.0, "error": True}

        # Ensemble voting with confidence weighting
        total_weight = sum(r["weight"] for r in model_results)
        weighted_score = sum(r["score"] * r["weight"] for r in model_results) / total_weight
        
        # Cross-validation: check agreement between models
        scores = [r["score"] for r in model_results]
        score_variance = sum((s - weighted_score) ** 2 for s in scores) / len(scores) if len(scores) > 1 else 0
        
        # High variance = low confidence, apply conservative adjustment
        if score_variance > 400:  # Models disagree significantly
            confidence_level = "low"
            # Pull score toward 50 if uncertain
            weighted_score = weighted_score * 0.7 + 50 * 0.3
        elif score_variance > 100:
            confidence_level = "medium"
        else:
            confidence_level = "high"
        
        # Deduplicate indicators
        unique_indicators = list(dict.fromkeys(all_indicators))[:6]
        
        reasoning_parts = [f"{r['model']}: {r['reasoning']}" for r in model_results if r['reasoning']]
        
        return {
            "ai_score": round(weighted_score, 2),
            "reasoning": " | ".join(reasoning_parts)[:600],
            "indicators": unique_indicators,
            "confidence": confidence_level,
            "model_scores": scores,
            "agreement": "high" if score_variance < 100 else "low",
            "error": False
        }

    async def analyze_sentences(self, sentences: List[str]) -> Dict[str, Any]:
        """Score each sentence for AI-likeness with expert criteria."""
        if not sentences:
            return {"scores": [], "error": False}

        chunk_size = 30
        all_scores: List[float] = []

        for start in range(0, len(sentences), chunk_size):
            chunk = sentences[start:start + chunk_size]
            prompt = f"""You are an expert AI detector. Score each sentence for AI-likeness (0-100).

SCORING GUIDE:
- 80-100: Clearly AI (formal vocab, hedging, perfect structure, no personality)
- 60-79: Likely AI (some AI indicators present)
- 40-59: Uncertain (mixed signals)
- 20-39: Likely human (natural language, personality, minor errors)
- 0-19: Clearly human (very natural, personal, informal)

Check for: formal words, hedging language, AI phrases, lack of contractions, perfect grammar

SENTENCES TO ANALYZE:
{json.dumps(chunk, ensure_ascii=False)}

Return JSON only: {{"scores": [score1, score2, ...]}}
Output array length MUST equal input length. Use integers 0-100."""

            response_text = await self._generate(self.model, prompt, fmt="json")
            if not response_text:
                return {"scores": [], "error": True}
            try:
                parsed = json.loads(response_text)
                scores = parsed.get("scores", [])
                if isinstance(scores, list) and len(scores) == len(chunk):
                    all_scores.extend([float(s) for s in scores])
                else:
                    return {"scores": [], "error": True}
            except json.JSONDecodeError:
                return {"scores": [], "error": True}

        return {"scores": all_scores, "error": False}

    async def analyze_sentences_multi(self, sentences: List[str]) -> Dict[str, Any]:
        """Score each sentence using multiple models and aggregate for accuracy."""
        if not sentences:
            return {"scores": [], "error": False}

        chunk_size = 30
        model_scores = []
        for model in self._models():
            per_model_scores: List[float] = []
            for start in range(0, len(sentences), chunk_size):
                chunk = sentences[start:start + chunk_size]
                prompt = f"""Expert AI detector. Score each sentence 0-100 for AI-likeness.

Guide: 80-100=AI, 60-79=likely AI, 40-59=uncertain, 20-39=likely human, 0-19=human
Check: formal words, hedging, AI phrases, no contractions, perfect grammar

Sentences: {json.dumps(chunk, ensure_ascii=False)}

JSON only: {{"scores": [...]}}. Array length = input length. Integers 0-100."""

                response_text = await self._generate(model, prompt, fmt="json")
                if not response_text:
                    per_model_scores = []
                    break
                try:
                    parsed = json.loads(response_text)
                    scores = parsed.get("scores", [])
                    if isinstance(scores, list) and len(scores) == len(chunk):
                        per_model_scores.extend([float(s) for s in scores])
                    else:
                        per_model_scores = []
                        break
                except json.JSONDecodeError:
                    per_model_scores = []
                    break

            if per_model_scores and len(per_model_scores) == len(sentences):
                model_scores.append(per_model_scores)

        if not model_scores:
            return {"scores": [], "error": True}

        # Average across models per sentence
        agg = []
        for idx in range(len(sentences)):
            vals = [scores[idx] for scores in model_scores]
            agg.append(round(sum(vals) / len(vals), 2))
        return {"scores": agg, "error": False}

    async def humanize_text(self, text: str) -> Dict[str, Any]:
        """
        Humanize AI-generated text using LLM with expert persona.
        Uses chain-of-thought reasoning for high-quality output.
        """
        if not text or len(text.strip()) < 20:
            return {"humanized": text, "error": False}
        
        try:
            # Expert persona for humanization (similar to AI detector approach)
            prompt = f"""You are Dr. Maya Chen, a world-renowned creative writing expert with 20 years of experience transforming robotic AI text into natural human prose. Your specialty is making text feel genuinely human-written.

STEP-BY-STEP HUMANIZATION PROTOCOL:

STEP 1 - IDENTIFY AI PATTERNS:
Look for these AI signatures to fix:
- Formal hedging: "may", "potentially", "it is important to note"
- Transition overuse: "Furthermore", "Moreover", "Additionally"
- Uniform sentence lengths
- Lack of contractions
- Missing personal voice

STEP 2 - APPLY HUMAN TOUCHES:
Transform using these techniques:
- Add natural variations and occasional informal language
- Mix sentence lengths (short punchy + longer flowing)
- Use contractions where natural ("don't", "can't", "it's")
- Add conversational phrases ("sebenarnya", "memang", "jadi")
- Include personal perspective where appropriate
- Break up overly perfect structure

STEP 3 - PRESERVE MEANING:
- Keep all factual information intact
- Maintain the same language (Indonesian/English)
- Don't add new information
- Don't remove critical details

STEP 4 - FINAL POLISH:
- Read aloud test - does it sound like a real person?
- Check for natural rhythm and flow
- Ensure variety in expression

ORIGINAL TEXT TO HUMANIZE:
\"\"\"
{text[:4000]}
\"\"\"

IMPORTANT: 
- Return ONLY the rewritten text
- NO explanations, NO comments, NO markdown
- Keep the same language as input
- Make it sound like a real human wrote it

HUMANIZED VERSION:"""

            response_text = await self._generate(self.model, prompt, fmt="")
            
            if not response_text:
                return {"humanized": None, "error": True}
            
            # Clean up response
            import re
            result = response_text.strip()
            result = re.sub(r'^```\w*\n?', '', result)
            result = re.sub(r'\n?```$', '', result)
            result = result.strip()
            
            # Remove common LLM artifacts
            if result.lower().startswith("here is") or result.lower().startswith("here's"):
                lines = result.split('\n', 1)
                if len(lines) > 1:
                    result = lines[1].strip()
            
            return {
                "humanized": result,
                "method": "llm",
                "model": self.model,
                "error": False
            }
            
        except Exception as e:
            logger.error(f"LLM Humanize Exception: {e}")
            return {"humanized": None, "error": True}

llm_service = LLMService()
