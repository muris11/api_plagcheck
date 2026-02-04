"""
Advanced AI Humanizer Service

Transforms AI-generated text into natural human-like prose using:
1. LLM-based humanization (primary - uses llm_service.py)
2. Advanced rule-based transformation (fallback)
3. Post-processing and quality validation

Architecture mirrors ai_detector.py for consistency.
"""
import re
import random
import logging
from typing import Optional, Dict, Any, List, Tuple
from collections import Counter

from app.config import get_settings
from app.services.llm_service import llm_service

settings = get_settings()
logger = logging.getLogger(__name__)


# =============================================================================
# ADVANCED RULE-BASED HUMANIZER (10 Transformation Techniques)
# =============================================================================

class AdvancedRuleBasedHumanizer:
    """
    Production-grade rule-based text humanizer.
    Uses 10 transformation techniques for natural output.
    """
    
    # ==========================================================================
    # TECHNIQUE 1: FORMAL → INFORMAL SUBSTITUTIONS
    # ==========================================================================
    
    SUBSTITUTIONS_ID = [
        # Formal verbs
        (r'\bMerupakan\b', ['Adalah', 'Merupakan salah satu', 'Bisa dibilang', 'Termasuk']),
        (r'\bDapat\b', ['Bisa', 'Dapat', 'Mampu', 'Sanggup']),
        (r'\bMemberikan\b', ['Kasih', 'Memberikan', 'Ngasih', 'Berikan']),
        (r'\bMelakukan\b', ['Lakukan', 'Melakukan', 'Kerjakan', 'Jalankan']),
        (r'\bMenggunakan\b', ['Pakai', 'Menggunakan', 'Memakai', 'Gunakan']),
        (r'\bMemiliki\b', ['Punya', 'Memiliki', 'Ada', 'Mempunyai']),
        (r'\bMenunjukkan\b', ['Tunjukin', 'Menunjukkan', 'Perlihatkan', 'Kasih lihat']),
        (r'\bMenyebabkan\b', ['Bikin', 'Menyebabkan', 'Jadiin', 'Buat']),
        
        # Formal transitions
        (r'\bOleh karena itu\b', ['Makanya', 'Jadi', 'Karena itu', 'Maka dari itu']),
        (r'\bSelain itu\b', ['Di samping itu', 'Selain itu', 'Lebih dari itu', 'Terus']),
        (r'\bNamun\b', ['Tapi', 'Namun', 'Tetapi', 'Cuma']),
        (r'\bSehingga\b', ['Jadi', 'Sehingga', 'Makanya', 'Jadinya']),
        (r'\bDengan demikian\b', ['Jadi', 'Dengan begitu', 'Makanya', 'Artinya']),
        (r'\bBerdasarkan\b', ['Menurut', 'Berdasarkan', 'Sesuai', 'Dari']),
        
        # Formal adjectives
        (r'\bSangat\b', ['Banget', 'Sangat', 'Amat', 'Bener-bener']),
        (r'\bBerbagai\b', ['Banyak', 'Berbagai', 'Macam-macam', 'Beragam']),
        (r'\bSignifikan\b', ['Besar', 'Signifikan', 'Lumayan besar', 'Cukup besar']),
        (r'\bKomprehensif\b', ['Lengkap', 'Komprehensif', 'Menyeluruh', 'Komplit']),
        
        # Formal pronouns
        (r'\bTersebut\b', ['Itu', 'Tersebut', 'Tadi', 'Yang dimaksud']),
        (r'\bHal ini\b', ['Ini', 'Hal ini', 'Yang satu ini', 'Soal ini']),
    ]
    
    SUBSTITUTIONS_EN = [
        # Formal verbs
        (r'\bUtilize\b', ['Use', 'Utilize', 'Make use of', 'Work with']),
        (r'\bImplement\b', ['Use', 'Implement', 'Apply', 'Put in place']),
        (r'\bFacilitate\b', ['Help', 'Facilitate', 'Make easier', 'Enable']),
        (r'\bDemonstrate\b', ['Show', 'Demonstrate', 'Prove', 'Display']),
        (r'\bEstablish\b', ['Set up', 'Establish', 'Create', 'Build']),
        
        # Formal transitions
        (r'\bFurthermore\b', ['Also', 'Plus', 'And', 'On top of that']),
        (r'\bMoreover\b', ['Also', 'What\'s more', 'Besides', 'And']),
        (r'\bAdditionally\b', ['Also', 'Plus', 'And', 'On top of that']),
        (r'\bConsequently\b', ['So', 'As a result', 'Because of this', 'That\'s why']),
        (r'\bTherefore\b', ['So', 'That\'s why', 'This means', 'Which is why']),
        (r'\bNevertheless\b', ['Still', 'But', 'Even so', 'Yet']),
        (r'\bHowever\b', ['But', 'Though', 'Still', 'Yet']),
        
        # AI phrases
        (r'\bIt is important to note\b', ['Note that', 'Keep in mind', 'Remember', 'Worth noting']),
        (r'\bIt should be noted\b', ['Note that', 'Keep in mind', 'Just so you know', 'FYI']),
        (r'\bIn order to\b', ['To', 'For', 'So that', 'If you want to']),
        (r'\bDue to the fact that\b', ['Because', 'Since', 'As', 'Given that']),
        
        # Formal adjectives
        (r'\bSignificant\b', ['Big', 'Major', 'Significant', 'Important']),
        (r'\bComprehensive\b', ['Complete', 'Full', 'Thorough', 'In-depth']),
        (r'\bFundamental\b', ['Basic', 'Core', 'Key', 'Essential']),
    ]
    
    # ==========================================================================
    # TECHNIQUE 2: FILLER WORD INJECTION
    # ==========================================================================
    
    FILLERS_ID = [
        ('start', ['Sebenarnya, ', 'Memang, ', 'Pada dasarnya, ', 'Kalau dipikir-pikir, ', 
                   'Yang jelas, ', 'Intinya, ', 'Jadi, ', 'Nah, ', 'Soalnya, ']),
        ('mid', [', sih,', ', kok,', ', lho,', ', kan,', ', gitu,', ', ya,']),
    ]
    
    FILLERS_EN = [
        ('start', ['Actually, ', 'To be honest, ', 'Basically, ', 'Well, ', 
                   'You know, ', 'I mean, ', 'Look, ', 'The thing is, ']),
        ('mid', [', you know,', ', right,', ', I think,', ', honestly,']),
    ]
    
    # ==========================================================================
    # TECHNIQUE 3: CONTRACTION PATTERNS
    # ==========================================================================
    
    CONTRACTIONS_EN = [
        (r'\bit is\b', "it's"),
        (r'\bdo not\b', "don't"),
        (r'\bdoes not\b', "doesn't"),
        (r'\bcannot\b', "can't"),
        (r'\bwill not\b', "won't"),
        (r'\bwould not\b', "wouldn't"),
        (r'\bshould not\b', "shouldn't"),
        (r'\bcould not\b', "couldn't"),
        (r'\bthey are\b', "they're"),
        (r'\bwe are\b', "we're"),
        (r'\byou are\b', "you're"),
        (r'\bthat is\b', "that's"),
        (r'\bwhat is\b', "what's"),
        (r'\bthere is\b', "there's"),
        (r'\bI am\b', "I'm"),
        (r'\bI have\b', "I've"),
        (r'\bI will\b', "I'll"),
        (r'\bI would\b', "I'd"),
    ]
    
    # ==========================================================================
    # TECHNIQUE 4-10: ADVANCED TRANSFORMATIONS
    # ==========================================================================
    
    def __init__(self):
        self.random = random.Random()
    
    def _detect_language(self, text: str) -> str:
        """Detect language based on common word frequency."""
        id_words = ['yang', 'dan', 'di', 'ini', 'itu', 'dengan', 'untuk', 'pada', 'adalah', 'dari']
        en_words = ['the', 'and', 'is', 'are', 'was', 'were', 'have', 'has', 'been', 'with']
        
        text_lower = text.lower()
        id_count = sum(1 for word in id_words if f' {word} ' in text_lower)
        en_count = sum(1 for word in en_words if f' {word} ' in text_lower)
        
        return 'id' if id_count >= en_count else 'en'
    
    def _technique_1_substitutions(self, text: str, lang: str) -> str:
        """TECHNIQUE 1: Formal → Informal substitutions."""
        subs = self.SUBSTITUTIONS_ID if lang == 'id' else self.SUBSTITUTIONS_EN
        
        for pattern, replacements in subs:
            def replace_match(m):
                if self.random.random() < 0.5:  # 50% chance to substitute
                    return self.random.choice(replacements)
                return m.group(0)
            text = re.sub(pattern, replace_match, text, flags=re.IGNORECASE)
        
        return text
    
    def _technique_2_fillers(self, text: str, lang: str) -> str:
        """TECHNIQUE 2: Natural filler word injection."""
        fillers = self.FILLERS_ID if lang == 'id' else self.FILLERS_EN
        sentences = re.split(r'(?<=[.!?])\s+', text)
        result = []
        
        for i, sentence in enumerate(sentences):
            # Add start filler to ~15% of sentences (not first)
            if i > 0 and self.random.random() < 0.15 and len(sentence) > 40:
                start_fillers = [f for f in fillers if f[0] == 'start'][0][1]
                filler = self.random.choice(start_fillers)
                sentence = filler + sentence[0].lower() + sentence[1:]
            
            result.append(sentence)
        
        return ' '.join(result)
    
    def _technique_3_contractions(self, text: str, lang: str) -> str:
        """TECHNIQUE 3: Add contractions (English only)."""
        if lang != 'en':
            return text
        
        for pattern, replacement in self.CONTRACTIONS_EN:
            if self.random.random() < 0.6:  # 60% chance
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE, count=1)
        
        return text
    
    def _technique_4_sentence_variation(self, text: str) -> str:
        """TECHNIQUE 4: Vary sentence structure."""
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        for i in range(len(sentences)):
            # Occasionally split long sentences
            if len(sentences[i].split()) > 25 and self.random.random() < 0.3:
                # Find a good split point
                if ', and ' in sentences[i]:
                    sentences[i] = sentences[i].replace(', and ', '. And ', 1)
                elif ', but ' in sentences[i]:
                    sentences[i] = sentences[i].replace(', but ', '. But ', 1)
        
        return ' '.join(sentences)
    
    def _technique_5_punctuation_humanize(self, text: str) -> str:
        """TECHNIQUE 5: Add human-like punctuation variations."""
        # Occasionally add ellipsis
        if self.random.random() < 0.1:
            sentences = text.split('. ')
            if len(sentences) > 3:
                idx = self.random.randint(1, len(sentences) - 2)
                sentences[idx] = sentences[idx].rstrip('.') + '...'
                text = '. '.join(sentences)
        
        # Occasionally add dash
        if self.random.random() < 0.1:
            text = re.sub(r', (\w+),', r' - \1 -', text, count=1)
        
        return text
    
    def _technique_6_transition_break(self, text: str) -> str:
        """TECHNIQUE 6: Remove excessive AI transitions."""
        excessive_transitions = [
            'Furthermore, ', 'Moreover, ', 'Additionally, ',
            'In conclusion, ', 'To summarize, ', 'In essence, ',
        ]
        
        for trans in excessive_transitions:
            if text.count(trans.lower()) > 1 or self.random.random() < 0.4:
                text = text.replace(trans, '', 1)
                text = text.replace(trans.lower(), '', 1)
        
        return text
    
    def _technique_7_personal_touch(self, text: str, lang: str) -> str:
        """TECHNIQUE 7: Add personal perspective markers."""
        if self.random.random() < 0.2:
            if lang == 'id':
                markers = ['Menurut saya, ', 'Dari pengalaman, ', 'Kalau saya lihat, ']
            else:
                markers = ['In my view, ', 'From what I see, ', 'I think ']
            
            sentences = re.split(r'(?<=[.!?])\s+', text)
            if len(sentences) > 3:
                idx = self.random.randint(1, min(3, len(sentences) - 1))
                marker = self.random.choice(markers)
                sentences[idx] = marker + sentences[idx][0].lower() + sentences[idx][1:]
                text = ' '.join(sentences)
        
        return text
    
    def _technique_8_rhythm_variation(self, text: str) -> str:
        """TECHNIQUE 8: Create rhythm through sentence length variation."""
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        # If all sentences are similar length, vary them
        lengths = [len(s.split()) for s in sentences if s.strip()]
        if lengths:
            avg_len = sum(lengths) / len(lengths)
            variance = sum((l - avg_len) ** 2 for l in lengths) / len(lengths)
            
            # If variance is low (uniform), add some short punchy sentences
            if variance < 20 and self.random.random() < 0.3:
                # Add emphasis after a random sentence
                idx = self.random.randint(0, len(sentences) - 2)
                emphasis_short = ["That's key.", "This matters.", "Important point.", 
                                  "Worth noting.", "Think about it."]
                sentences.insert(idx + 1, self.random.choice(emphasis_short))
        
        return ' '.join(sentences)
    
    def _technique_9_colloquial_insert(self, text: str, lang: str) -> str:
        """TECHNIQUE 9: Insert colloquial expressions."""
        if lang == 'id':
            # Indonesian colloquialisms
            if self.random.random() < 0.2:
                text = re.sub(r'\bmemang benar\b', 'emang bener', text, count=1)
                text = re.sub(r'\btidak ada\b', 'nggak ada', text, count=1)
        else:
            # English colloquialisms
            if self.random.random() < 0.2:
                text = re.sub(r'\bvery good\b', 'really good', text, count=1)
                text = re.sub(r'\bvery important\b', 'super important', text, count=1)
        
        return text
    
    def _technique_10_emotion_add(self, text: str, lang: str) -> str:
        """TECHNIQUE 10: Add emotional color where appropriate."""
        # Add occasional exclamation for emphasis
        if self.random.random() < 0.1:
            sentences = text.split('. ')
            if len(sentences) > 4:
                # Find a sentence with positive content
                for i, s in enumerate(sentences[1:-1], 1):
                    if any(word in s.lower() for word in ['great', 'amazing', 'important', 'bagus', 'penting', 'hebat']):
                        if not s.endswith('!'):
                            sentences[i] = s.rstrip('.') + '!'
                            break
                text = '. '.join(sentences)
        
        return text
    
    def humanize(self, text: str) -> str:
        """
        Apply all 10 humanization techniques in sequence.
        """
        if not text or len(text.strip()) < 20:
            return text
        
        lang = self._detect_language(text)
        logger.info(f"[RuleBasedHumanizer] Detected language: {lang}")
        
        # Apply all techniques
        text = self._technique_1_substitutions(text, lang)
        text = self._technique_2_fillers(text, lang)
        text = self._technique_3_contractions(text, lang)
        text = self._technique_4_sentence_variation(text)
        text = self._technique_5_punctuation_humanize(text)
        text = self._technique_6_transition_break(text)
        text = self._technique_7_personal_touch(text, lang)
        text = self._technique_8_rhythm_variation(text)
        text = self._technique_9_colloquial_insert(text, lang)
        text = self._technique_10_emotion_add(text, lang)
        
        # Clean up
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'\.\s*\.', '.', text)
        text = text.strip()
        
        return text


# =============================================================================
# MAIN AI HUMANIZER (LLM + Rule-Based Hybrid)
# =============================================================================

class AIHumanizer:
    """
    Production AI Humanizer using hybrid approach:
    1. Try LLM humanization first (via llm_service)
    2. Fall back to advanced rule-based if LLM unavailable
    3. Apply post-processing for quality
    """
    
    def __init__(self):
        self.rule_based = AdvancedRuleBasedHumanizer()
    
    async def humanize(self, text: str) -> Dict[str, Any]:
        """
        Humanize text using best available method.
        """
        if not text or len(text.strip()) < 20:
            return {"humanized": text, "method": "passthrough", "error": False}
        
        # Try LLM first
        if await llm_service.is_available():
            logger.info("[AIHumanizer] Using LLM humanization")
            result = await llm_service.humanize_text(text)
            
            if not result.get("error") and result.get("humanized"):
                humanized = result["humanized"]
                method = "llm"

                # Post-check: if still AI-like, apply light rule-based pass
                try:
                    from app.services.ai_detector import analyze_text
                    analysis = await analyze_text(humanized)
                    if analysis.score >= 60:
                        humanized = self.rule_based.humanize(humanized)
                        method = "llm+rule"
                except Exception as exc:
                    logger.warning(f"[AIHumanizer] Post-check failed: {exc}")

                return {
                    "humanized": humanized,
                    "method": method,
                    "model": result.get("model", "unknown"),
                    "error": False
                }
            else:
                logger.warning("[AIHumanizer] LLM failed, falling back to rule-based")
        else:
            logger.info("[AIHumanizer] LLM not available, using rule-based")
        
        # Fallback to rule-based
        humanized = self.rule_based.humanize(text)
        
        return {
            "humanized": humanized,
            "method": "rule-based",
            "error": False
        }


# =============================================================================
# PUBLIC API
# =============================================================================

# Global instance
_humanizer = None


def get_humanizer() -> AIHumanizer:
    """Get or create the AI humanizer instance."""
    global _humanizer
    if _humanizer is None:
        _humanizer = AIHumanizer()
    return _humanizer


async def humanize_text(text: str) -> Optional[str]:
    """
    Async function to humanize AI-generated text.
    
    Args:
        text: The AI-generated text to humanize
        
    Returns:
        Humanized text or None if failed
    """
    humanizer = get_humanizer()
    result = await humanizer.humanize(text)
    
    if result.get("error"):
        return None
    
    return result.get("humanized")
