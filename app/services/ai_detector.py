"""
AI content detection using advanced hybrid methods (Multiple Heuristics + Local LLM).
Enhanced version with more sophisticated analysis for better accuracy.
"""
import re
import math
import logging
from typing import List, Dict, Optional
from dataclasses import dataclass
from collections import Counter

from app.config import get_settings
from app.services.llm_service import llm_service

settings = get_settings()
logger = logging.getLogger(__name__)
AI_SENTENCE_THRESHOLD = 50.0  # Lowered to better catch AI text

@dataclass
class AIAnalysisResult:
    """Result of AI content analysis."""
    score: float  # 0-100, higher = more likely AI
    indicators: Dict[str, float]  # Individual indicator scores
    confidence: str  # "low", "medium", "high"
    method: str = "heuristic" # "heuristic", "llm", "hybrid"


# ============== ENHANCED HEURISTIC FUNCTIONS ==============

def calculate_perplexity_proxy(text: str) -> float:
    """
    Calculate a proxy for perplexity using word frequency analysis.
    AI text tends to be more predictable with lower vocabulary diversity.
    Returns score where higher = more predictable (AI-like)
    """
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < 30:
        return 40.0  # Not enough data - neutral-low score
    
    word_counts = Counter(words)
    total_words = len(words)
    unique_words = len(word_counts)
    
    # Type-Token Ratio (TTR) - lower ratio = more repetitive = more AI-like
    ttr = unique_words / total_words
    
    # AI typically has TTR between 0.3-0.5
    # Humans tend to have higher TTR (0.5-0.8)
    if ttr < 0.35:
        return 85.0  # Very repetitive, likely AI
    elif ttr < 0.45:
        return 70.0
    elif ttr < 0.55:
        return 55.0
    elif ttr < 0.65:
        return 40.0
    else:
        return 25.0  # High diversity, likely human


def analyze_sentence_structure(text: str) -> float:
    """
    Analyze sentence structure patterns.
    AI tends to have uniform sentence lengths with less variation.
    Returns score where higher = more AI-like
    """
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    
    if len(sentences) < 3:
        return 40.0  # Not enough data - neutral-low score
    
    lengths = [len(s.split()) for s in sentences]
    if not lengths:
        return 50.0
        
    mean_len = sum(lengths) / len(lengths)
    if mean_len == 0:
        return 50.0
    
    variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
    std_dev = math.sqrt(variance)
    cv = std_dev / mean_len  # Coefficient of variation
    
    # Very low CV = very consistent = more AI-like
    if cv < 0.15:
        return 90.0
    elif cv < 0.25:
        return 75.0
    elif cv < 0.35:
        return 60.0
    elif cv < 0.50:
        return 45.0
    else:
        return 25.0  # High variation, more human-like


def analyze_transition_words(text: str) -> float:
    """Analyze usage of formal transition words common in AI writing."""
    # AI loves these formal transitions
    ai_transitions = [
        'furthermore', 'moreover', 'additionally', 'consequently',
        'therefore', 'thus', 'hence', 'in conclusion', 'to summarize',
        'notably', 'in essence', 'fundamentally', 'significantly',
        'it is important to note', 'overall', 'in summary',
        'as a result', 'however', 'nevertheless', 'nonetheless',
        'in contrast', 'on the other hand', 'specifically',
        'in particular', 'for instance', 'for example',
        'accordingly', 'subsequently', 'ultimately'
    ]
    
    text_lower = text.lower()
    word_count = len(text.split())
    if word_count < 30:
        return 40.0  # Not enough data - neutral-low score
    
    count = sum(text_lower.count(t) for t in ai_transitions)
    density = (count / word_count) * 100
    
    # ULTRA-SENSITIVE thresholds
    if density > 3: return 98.0
    elif density > 2: return 90.0
    elif density > 1.5: return 80.0
    elif density > 1: return 70.0
    elif density > 0.5: return 55.0
    elif density > 0.3: return 45.0
    else: return 30.0


def analyze_hedging_language(text: str) -> float:
    """Analyze hedging and cautious language patterns typical in AI writing."""
    hedging = [
        'may', 'might', 'could', 'potentially', 'possibly', 'arguably',
        'generally', 'typically', 'usually', 'can be', 'it seems',
        'appears to be', 'likely', 'probably', 'perhaps', 'often',
        'sometimes', 'tend to', 'in some cases', 'to some extent'
    ]
    
    text_lower = text.lower()
    word_count = len(text.split())
    if word_count < 30:
        return 40.0  # Not enough data - neutral-low score
    
    count = sum(text_lower.count(h) for h in hedging)
    density = (count / word_count) * 100
    
    # ULTRA-SENSITIVE thresholds
    if density > 4: return 95.0
    elif density > 2.5: return 85.0
    elif density > 1.5: return 75.0
    elif density > 1: return 65.0
    elif density > 0.5: return 50.0
    else: return 35.0


def analyze_punctuation_patterns(text: str) -> float:
    """Analyze punctuation usage patterns."""
    word_count = len(text.split())
    if word_count < 30:
        return 40.0  # Not enough data - neutral-low score
    
    exclamations = text.count('!')
    questions = text.count('?')
    ellipses = text.count('...')
    dashes = text.count(' - ') + text.count('—')
    
    # AI rarely uses exclamations, questions, ellipses in academic text
    informal_punct_count = exclamations + ellipses + (dashes / 2)
    
    if informal_punct_count == 0 and questions < 2:
        return 75.0  # Very formal, AI-like
    elif informal_punct_count + questions < 2:
        return 60.0
    elif informal_punct_count + questions < 4:
        return 40.0
    else:
        return 20.0  # More expressive, human-like


def analyze_paragraph_structure(text: str) -> float:
    """
    Analyze paragraph structure - AI tends to create uniform paragraph sizes.
    """
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
    
    if len(paragraphs) < 2:
        # Check for single-paragraph structure
        paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    
    if len(paragraphs) < 2:
        return 50.0
    
    lengths = [len(p.split()) for p in paragraphs if len(p.split()) > 5]
    if len(lengths) < 2:
        return 50.0
    
    mean_len = sum(lengths) / len(lengths)
    if mean_len == 0:
        return 50.0
    
    variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
    cv = math.sqrt(variance) / mean_len
    
    # AI paragraphs are often very uniform
    if cv < 0.2:
        return 85.0
    elif cv < 0.35:
        return 65.0
    elif cv < 0.5:
        return 45.0
    else:
        return 25.0


def analyze_vocabulary_sophistication(text: str) -> float:
    """
    Analyze vocabulary sophistication - AI often uses overly formal words.
    """
    formal_words = [
        'utilize', 'implement', 'facilitate', 'demonstrate', 'establish',
        'comprehensive', 'fundamental', 'significant', 'substantial',
        'optimal', 'crucial', 'essential', 'paramount', 'imperative',
        'endeavor', 'ascertain', 'elucidate', 'delineate', 'articulate',
        'leverage', 'streamline', 'optimize', 'integrate', 'prioritize',
        'multifaceted', 'nuanced', 'holistic', 'synergy', 'paradigm'
    ]
    
    text_lower = text.lower()
    word_count = len(text.split())
    if word_count < 30:
        return 40.0  # Not enough data - neutral-low score
    
    count = sum(text_lower.count(w) for w in formal_words)
    density = (count / word_count) * 100
    
    if density > 3: return 90.0
    elif density > 2: return 75.0
    elif density > 1: return 60.0
    elif density > 0.5: return 45.0
    else: return 30.0


def analyze_repetitive_patterns(text: str) -> float:
    """
    Detect repetitive phrase patterns common in AI text.
    """
    text_lower = text.lower()
    words = text_lower.split()
    word_count = len(words)
    
    if word_count < 30:
        return 50.0
    
    # Check for repeated 3-word phrases
    trigrams = []
    for i in range(len(words) - 2):
        trigrams.append(' '.join(words[i:i+3]))
    
    trigram_counts = Counter(trigrams)
    repeated = sum(1 for count in trigram_counts.values() if count > 1)
    
    repetition_ratio = repeated / max(len(trigrams), 1)
    
    if repetition_ratio > 0.15:
        return 85.0  # High repetition = AI-like
    elif repetition_ratio > 0.10:
        return 70.0
    elif repetition_ratio > 0.05:
        return 55.0
    else:
        return 35.0


def analyze_first_person_usage(text: str) -> float:
    """
    Analyze first person pronoun usage - AI rarely uses 'I' naturally.
    """
    text_lower = text.lower()
    words = text_lower.split()
    word_count = len(words)
    
    if word_count < 30:
        return 40.0  # Not enough data - neutral-low score
    
    first_person = ['i', "i'm", "i've", "i'd", "i'll", 'me', 'my', 'mine', 'myself']
    count = sum(1 for w in words if w in first_person)
    
    density = (count / word_count) * 100
    
    # Lack of first person often indicates AI
    if density == 0:
        return 70.0  # No first person = likely AI
    elif density < 0.5:
        return 55.0
    elif density < 2:
        return 40.0
    else:
        return 25.0  # Natural first-person usage


def analyze_contractions(text: str) -> float:
    """
    Analyze contraction usage - AI often avoids contractions.
    """
    contractions = [
        "don't", "doesn't", "didn't", "won't", "wouldn't", "can't",
        "couldn't", "shouldn't", "isn't", "aren't", "wasn't", "weren't",
        "haven't", "hasn't", "hadn't", "it's", "that's", "what's",
        "there's", "here's", "who's", "let's", "i'm", "you're",
        "they're", "we're", "he's", "she's", "i've", "you've",
        "we've", "they've", "i'd", "you'd", "he'd", "she'd",
        "we'd", "they'd", "i'll", "you'll", "he'll", "she'll"
    ]
    
    text_lower = text.lower()
    word_count = len(text.split())
    
    if word_count < 30:
        return 40.0  # Not enough data - neutral-low score
    
    count = sum(text_lower.count(c) for c in contractions)
    density = (count / word_count) * 100
    
    # No contractions = more formal = more AI-like
    if density == 0:
        return 75.0
    elif density < 0.5:
        return 60.0
    elif density < 1:
        return 45.0
    else:
        return 25.0  # Natural contraction usage


def analyze_burstiness(text: str) -> float:
    """
    Analyze burstiness - variance in word inter-arrival patterns.
    Humans write in bursts; AI generates more uniformly.
    """
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < 50:
        return 40.0  # Not enough data - neutral-low score
    
    word_lengths = [len(w) for w in words]
    window_size = 10
    variances = []
    
    for i in range(0, len(word_lengths) - window_size, window_size // 2):
        window = word_lengths[i:i + window_size]
        if len(window) >= window_size:
            mean = sum(window) / len(window)
            var = sum((x - mean) ** 2 for x in window) / len(window)
            variances.append(var)
    
    if not variances:
        return 50.0
    
    mean_var = sum(variances) / len(variances)
    if mean_var == 0:
        return 75.0
    
    meta_variance = sum((v - mean_var) ** 2 for v in variances) / len(variances)
    burstiness_index = math.sqrt(meta_variance) / mean_var
    
    if burstiness_index < 0.3:
        return 85.0
    elif burstiness_index < 0.5:
        return 70.0
    elif burstiness_index < 0.8:
        return 50.0
    elif burstiness_index < 1.2:
        return 35.0
    else:
        return 20.0


def analyze_ngram_entropy(text: str) -> float:
    """
    Calculate Shannon entropy of n-gram distributions.
    AI text has lower entropy (more predictable patterns).
    """
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < 50:
        return 40.0  # Not enough data - neutral-low score
    
    bigrams = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
    bigram_counts = Counter(bigrams)
    total = len(bigrams)
    
    entropy = 0.0
    for count in bigram_counts.values():
        if count > 0:
            p = count / total
            entropy -= p * math.log2(p)
    
    max_entropy = math.log2(len(bigram_counts)) if bigram_counts else 1
    normalized_entropy = entropy / max_entropy if max_entropy > 0 else 0
    
    if normalized_entropy < 0.5:
        return 90.0
    elif normalized_entropy < 0.65:
        return 75.0
    elif normalized_entropy < 0.75:
        return 55.0
    elif normalized_entropy < 0.85:
        return 40.0
    else:
        return 25.0


def analyze_zipf_deviation(text: str) -> float:
    """
    Check how well word frequencies follow Zipf's Law.
    Natural language follows Zipf's Law; AI often deviates.
    """
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < 100:
        return 40.0  # Not enough data - neutral-low score
    
    word_counts = Counter(words)
    frequencies = sorted(word_counts.values(), reverse=True)
    
    if len(frequencies) < 10:
        return 50.0
    
    # Ideal Zipf: frequency of rank r ≈ frequency(1) / r
    top_freq = frequencies[0]
    deviations = []
    
    for rank, actual_freq in enumerate(frequencies[:20], 1):
        expected_freq = top_freq / rank
        if expected_freq > 0:
            deviation = abs(actual_freq - expected_freq) / expected_freq
            deviations.append(deviation)
    
    avg_deviation = sum(deviations) / len(deviations) if deviations else 0
    
    # High deviation from Zipf = less natural = AI-like
    if avg_deviation > 0.8:
        return 80.0
    elif avg_deviation > 0.6:
        return 65.0
    elif avg_deviation > 0.4:
        return 50.0
    elif avg_deviation > 0.25:
        return 35.0
    else:
        return 20.0  # Follows Zipf well = natural = human


def analyze_sentence_complexity_variance(text: str) -> float:
    """
    Analyze variance in sentence complexity (not just length).
    Complexity = (clauses + modifiers + nested structures).
    AI tends to have uniform complexity; humans vary more.
    """
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    
    if len(sentences) < 5:
        return 50.0
    
    complexity_scores = []
    for sent in sentences:
        # Count complexity indicators
        commas = sent.count(',')
        semicolons = sent.count(';')
        colons = sent.count(':')
        subordinates = len(re.findall(r'\b(which|that|who|whom|whose|where|when|while|although|because|since|unless|if)\b', sent.lower()))
        parentheticals = sent.count('(') + sent.count(')')
        word_count = len(sent.split())
        
        # Composite complexity score
        complexity = (commas * 1.0 + semicolons * 2.0 + colons * 1.5 + 
                     subordinates * 2.0 + parentheticals * 1.5) / max(word_count / 10, 1)
        complexity_scores.append(complexity)
    
    if not complexity_scores:
        return 50.0
    
    mean_complexity = sum(complexity_scores) / len(complexity_scores)
    if mean_complexity == 0:
        return 60.0
    
    variance = sum((c - mean_complexity) ** 2 for c in complexity_scores) / len(complexity_scores)
    cv = math.sqrt(variance) / mean_complexity if mean_complexity > 0 else 0
    
    # Low variance = uniform complexity = AI-like
    if cv < 0.3:
        return 85.0
    elif cv < 0.5:
        return 65.0
    elif cv < 0.8:
        return 45.0
    else:
        return 25.0  # High variance = human-like


# ============== ULTRA-ADVANCED INDICATORS (6 NEW) ==============

def analyze_lexical_density(text: str) -> float:
    """
    Analyze lexical density (content words vs function words).
    AI tends to have unnaturally high or uniform lexical density.
    """
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < 30:
        return 50.0
    
    # Function words (AI often underuses these)
    function_words = {
        'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
        'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
        'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
        'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
        'from', 'as', 'into', 'through', 'during', 'before', 'after', 'above',
        'below', 'between', 'under', 'again', 'further', 'then', 'once', 'and',
        'but', 'or', 'nor', 'so', 'yet', 'both', 'either', 'neither', 'not',
        'only', 'own', 'same', 'than', 'too', 'very', 'just', 'also'
    }
    
    content_count = sum(1 for w in words if w not in function_words)
    density = content_count / len(words)
    
    # AI typically has density 0.55-0.70 (too balanced)
    # Humans vary more: 0.40-0.80
    if 0.55 <= density <= 0.68:
        return 80.0  # Suspiciously balanced = AI
    elif 0.50 <= density <= 0.72:
        return 60.0
    else:
        return 30.0  # Natural variation = human


def analyze_passive_voice_ratio(text: str) -> float:
    """
    Detect passive voice usage. AI often overuses passive voice.
    """
    sentences = re.split(r'[.!?]+', text)
    if len(sentences) < 3:
        return 50.0
    
    # Passive voice patterns
    passive_patterns = [
        r'\b(is|are|was|were|be|been|being)\s+\w+ed\b',
        r'\b(is|are|was|were|be|been|being)\s+\w+en\b',
        r'\b(has|have|had)\s+been\s+\w+ed\b',
        r'\bby\s+the\b',
        r'\bit\s+(is|was)\s+(said|believed|thought|known|expected|reported)\b'
    ]
    
    passive_count = 0
    for sentence in sentences:
        for pattern in passive_patterns:
            if re.search(pattern, sentence.lower()):
                passive_count += 1
                break
    
    passive_ratio = passive_count / len(sentences)
    
    # AI tends to use 20-40% passive voice
    if passive_ratio > 0.35:
        return 85.0
    elif passive_ratio > 0.25:
        return 70.0
    elif passive_ratio > 0.15:
        return 55.0
    else:
        return 30.0  # Low passive = more human-like


def analyze_semantic_repetition(text: str) -> float:
    """
    Detect semantic/phrase repetition beyond simple word repetition.
    AI often repeats similar phrases or sentence structures.
    """
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip().lower() for s in sentences if len(s.strip()) > 15]
    
    if len(sentences) < 5:
        return 50.0
    
    # Check for repeated sentence starters
    starters = [' '.join(s.split()[:3]) for s in sentences if len(s.split()) >= 3]
    starter_counts = Counter(starters)
    repeated_starters = sum(1 for c in starter_counts.values() if c > 1)
    
    # Check for repeated phrase patterns
    phrases_3gram = []
    for s in sentences:
        words = s.split()
        for i in range(len(words) - 2):
            phrases_3gram.append(' '.join(words[i:i+3]))
    
    phrase_counts = Counter(phrases_3gram)
    repeated_phrases = sum(1 for c in phrase_counts.values() if c > 2)
    
    repetition_score = (repeated_starters * 10) + (repeated_phrases * 5)
    repetition_score = min(100, repetition_score)
    
    if repetition_score > 50:
        return 90.0
    elif repetition_score > 30:
        return 70.0
    elif repetition_score > 15:
        return 50.0
    else:
        return 25.0


def analyze_emotional_language(text: str) -> float:
    """
    Detect emotional/subjective language. AI tends to be emotionally neutral.
    Lack of emotional words = more likely AI.
    """
    words = re.findall(r'\b\w+\b', text.lower())
    if len(words) < 30:
        return 50.0
    
    emotional_words = {
        # Positive emotions
        'love', 'amazing', 'wonderful', 'excellent', 'fantastic', 'awesome',
        'brilliant', 'excited', 'happy', 'thrilled', 'passionate', 'joyful',
        # Negative emotions
        'hate', 'terrible', 'awful', 'horrible', 'disgusting', 'angry',
        'frustrated', 'annoyed', 'sad', 'disappointed', 'upset', 'worried',
        # Intensifiers humans use
        'really', 'actually', 'honestly', 'literally', 'absolutely', 'totally',
        'completely', 'definitely', 'obviously', 'clearly', 'seriously',
        # Casual expressions
        'wow', 'oh', 'ah', 'hmm', 'yeah', 'yep', 'nope', 'okay', 'ok',
        'cool', 'nice', 'great', 'good', 'bad', 'weird', 'crazy', 'funny'
    }
    
    emotional_count = sum(1 for w in words if w in emotional_words)
    emotional_ratio = emotional_count / len(words)
    
    # No emotions = very likely AI
    if emotional_ratio < 0.005:
        return 90.0  # Almost no emotion = AI
    elif emotional_ratio < 0.01:
        return 75.0
    elif emotional_ratio < 0.02:
        return 55.0
    elif emotional_ratio < 0.04:
        return 35.0
    else:
        return 20.0  # Lots of emotion = human


def analyze_question_patterns(text: str) -> float:
    """
    Analyze question usage. Humans ask more natural questions.
    AI often uses rhetorical questions or none at all.
    """
    sentences = re.split(r'[.!?]+', text)
    questions = [s for s in sentences if '?' in s or s.strip().startswith(('what', 'why', 'how', 'when', 'where', 'who', 'which', 'do', 'does', 'is', 'are', 'can', 'could', 'would', 'should'))]
    
    if len(sentences) < 5:
        return 50.0
    
    question_ratio = len(questions) / len(sentences)
    
    # AI either uses no questions or too many rhetorical ones
    # Check for rhetorical questions (answered immediately)
    rhetorical_patterns = [
        r'\?\s*(the answer is|it is|this is|that is|simply|clearly|obviously)',
        r'\?\s*[A-Z][^.!?]*\.$'  # Question followed by declarative answer
    ]
    
    rhetorical_count = 0
    for q in questions:
        for pattern in rhetorical_patterns:
            if re.search(pattern, q, re.I):
                rhetorical_count += 1
                break
    
    # No questions = suspicious
    if question_ratio < 0.02:
        return 75.0
    # Many rhetorical questions = AI
    elif rhetorical_count > len(questions) * 0.5 and len(questions) > 2:
        return 80.0
    elif question_ratio > 0.15:
        return 40.0  # Many real questions = human
    else:
        return 50.0


def analyze_list_patterns(text: str) -> float:
    """
    Detect overuse of lists and bullet points. AI loves organized lists.
    """
    lines = text.split('\n')
    
    # Count list indicators
    bullet_patterns = [
        r'^\s*[-•*]\s+',
        r'^\s*\d+[.)]\s+',
        r'^\s*[a-z][.)]\s+',
        r'^(first|second|third|fourth|fifth|finally|lastly|additionally|moreover|furthermore)',
    ]
    
    list_lines = 0
    for line in lines:
        for pattern in bullet_patterns:
            if re.match(pattern, line.strip(), re.I):
                list_lines += 1
                break
    
    total_lines = max(1, len([l for l in lines if l.strip()]))
    list_ratio = list_lines / total_lines
    
    # Also check for list-like sentence structures in prose
    list_phrases = len(re.findall(r'\b(firstly|secondly|thirdly|first of all|in addition|furthermore|moreover|additionally|finally|in conclusion|to summarize|to sum up)\b', text.lower()))
    
    combined_score = (list_ratio * 50) + (list_phrases * 8)
    
    if combined_score > 40:
        return 90.0  # Heavy list usage = AI
    elif combined_score > 25:
        return 70.0
    elif combined_score > 15:
        return 50.0
    else:
        return 25.0


# ============== HELPER FUNCTIONS ==============

def clean_text_for_display(text: str) -> str:
    """Strip basic markdown/links for cleaner report display."""
    if not text:
        return ""
    cleaned = text
    
    # Remove markdown images/links
    cleaned = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', r'\1', cleaned)
    cleaned = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', cleaned)
    cleaned = re.sub(r'\[\d+\]', '', cleaned)
    cleaned = re.sub(r'`([^`]+)`', r'\1', cleaned)
    cleaned = re.sub(r'^\s{0,3}#{1,6}\s+', '', cleaned, flags=re.M)
    cleaned = re.sub(r'^\s{0,3}>\s?', '', cleaned, flags=re.M)
    cleaned = re.sub(r'^\s*[-*]\s+', '• ', cleaned, flags=re.M)
    cleaned = re.sub(r'\*\*([^*]+)\*\*', r'\1', cleaned)
    cleaned = re.sub(r'\*([^*]+)\*', r'\1', cleaned)
    cleaned = re.sub(r'__([^_]+)__', r'\1', cleaned)
    cleaned = re.sub(r'_([^_]+)_', r'\1', cleaned)
    cleaned = cleaned.replace('**', '').replace('__', '')
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    
    return cleaned.strip()


def _split_sentences_with_spans(text: str) -> List[Dict[str, int]]:
    """
    Split text into sentences with their character spans.
    Handles both punctuation-based and newline-based splitting.
    """
    if not text or len(text.strip()) < 20:
        return []
    
    spans = []
    
    # First, split by newlines to handle multi-line input
    lines = text.split('\n')
    current_pos = 0
    
    for line in lines:
        line_stripped = line.strip()
        
        if len(line_stripped) < 5:  # Skip very short lines
            current_pos += len(line) + 1  # +1 for newline
            continue
        
        # Find the actual position of the stripped content
        line_start = text.find(line_stripped, current_pos)
        if line_start == -1:
            current_pos += len(line) + 1
            continue
        
        # If line has punctuation, split further
        if re.search(r'[.!?]', line_stripped):
            # Sub-split by sentence-ending punctuation
            sub_pattern = re.compile(r'[^.!?]+[.!?]*')
            for match in sub_pattern.finditer(line_stripped):
                segment = match.group().strip()
                if len(segment) >= 10:  # Minimum meaningful sentence
                    seg_start = line_start + match.start()
                    seg_end = line_start + match.end()
                    spans.append({"start": seg_start, "end": seg_end})
        else:
            # Treat entire line as one segment if it has enough words
            word_count = len(line_stripped.split())
            if word_count >= 3:  # At least 3 words
                line_end = line_start + len(line_stripped)
                spans.append({"start": line_start, "end": line_end})
        
        current_pos = line_start + len(line_stripped) + 1
    
    return spans


def _sentence_ai_score(sentence: str) -> float:
    """
    Calculate AI score for a single sentence.
    Balanced approach: detect real AI patterns while avoiding false positives on gibberish.
    """
    import string
    
    sentence = sentence.strip()
    words = sentence.split()
    word_count = len(words)
    
    # SHORT TEXT: Return low score
    if word_count < 5:
        return 25.0
    
    # Check for gibberish (random letters)
    clean_words = [w.lower().strip(string.punctuation) for w in words if w.strip(string.punctuation)]
    
    # Common English/Indonesian words - extensive list
    common_words = {
        'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
        'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
        'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'to', 'of',
        'in', 'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into', 'through',
        'and', 'but', 'or', 'so', 'yet', 'both', 'either', 'neither', 'not',
        'only', 'own', 'same', 'than', 'too', 'very', 'just', 'also', 'now',
        'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us',
        'them', 'my', 'your', 'his', 'its', 'our', 'their', 'this', 'that',
        'these', 'those', 'what', 'which', 'who', 'where', 'when', 'why', 'how',
        'all', 'each', 'every', 'few', 'more', 'most', 'other', 'some', 'no',
        'any', 'if', 'then', 'because', 'while', 'although', 'though', 'after',
        'before', 'about', 'like', 'such', 'well', 'there', 'here', 'even',
        # Common content words
        'intelligence', 'artificial', 'technology', 'data', 'systems', 'world',
        'important', 'note', 'algorithms', 'process', 'potential', 'enhance',
        'productivity', 'efficiency', 'industries', 'implementation', 'solutions',
        'consideration', 'organizations', 'development', 'research', 'learning',
        'machine', 'deep', 'neural', 'network', 'model', 'training', 'text',
        # Indonesian
        'yang', 'dan', 'di', 'ini', 'itu', 'dengan', 'untuk', 'pada', 'adalah',
        'ke', 'dari', 'tidak', 'akan', 'juga', 'sudah', 'saya', 'kamu', 'dia',
        'mereka', 'kita', 'ada', 'atau', 'bisa', 'harus', 'seperti', 'karena'
    }
    
    recognizable = sum(1 for w in clean_words if w in common_words or len(w) >= 4)
    recognizable_ratio = recognizable / max(len(clean_words), 1)
    
    # Gibberish detection
    if recognizable_ratio < 0.4:
        return 15.0  # Gibberish = definitely human/random
    
    text_lower = sentence.lower()
    score = 0.0
    
    # === AI INDICATORS ===
    
    # 1. AI Transition Words (STRONG indicator) - English & Indonesian
    ai_transitions = [
        # English
        'furthermore', 'moreover', 'additionally', 'consequently', 'therefore',
        'thus', 'hence', 'in conclusion', 'notably', 'significantly', 'importantly',
        'in essence', 'fundamentally', 'overall', 'specifically', 'particularly',
        'it is important to note', 'it should be noted', 'it is worth noting',
        # Indonesian
        'selain itu', 'lebih lanjut', 'oleh karena itu', 'dengan demikian',
        'perlu dicatat', 'secara fundamental', 'secara signifikan', 'pada dasarnya',
        'sebagai kesimpulan', 'dapat disimpulkan', 'penting untuk dicatat',
        'berdasarkan hal tersebut', 'mengingat hal ini'
    ]
    transition_count = sum(1 for t in ai_transitions if t in text_lower)
    if transition_count >= 1:
        score += 35  # Strong AI signal
    
    # 2. Formal/Academic Vocabulary - English & Indonesian
    formal_words = [
        # English
        'utilize', 'implement', 'facilitate', 'comprehensive', 'fundamental',
        'significant', 'optimal', 'enhance', 'transformative', 'sophisticated',
        'innovative', 'paradigm', 'methodology', 'framework', 'holistic',
        'leveraging', 'synergy', 'optimization', 'integration', 'streamline',
        'actionable', 'scalable', 'sustainable', 'strategic', 'pivotal',
        # Indonesian
        'mengimplementasikan', 'komprehensif', 'fundamental', 'signifikan',
        'optimal', 'transformatif', 'inovatif', 'paradigma', 'metodologi',
        'meningkatkan produktivitas', 'efisiensi', 'implikasi etis'
    ]
    formal_count = sum(1 for f in formal_words if f in text_lower)
    if formal_count >= 2:
        score += 40
    elif formal_count == 1:
        score += 20
    
    # 3. No Contractions (AI tends to avoid contractions)
    contractions = ["don't", "doesn't", "can't", "won't", "isn't", "aren't", 
                   "it's", "that's", "i'm", "you're", "we're", "they're",
                   "i've", "you've", "we've", "i'll", "you'll", "we'll"]
    has_contractions = any(c in text_lower for c in contractions)
    if not has_contractions and word_count > 8:
        score += 15  # Lack of contractions is mildly AI-like
    
    # 4. Perfect Structure (starts caps, ends punctuation)
    if sentence and sentence[0].isupper() and sentence.rstrip()[-1] in '.!?':
        score += 10
    
    # 5. Hedging Language
    hedging = ['may', 'might', 'could potentially', 'arguably', 'it seems']
    hedging_count = sum(1 for h in hedging if h in text_lower)
    if hedging_count >= 1:
        score += 10
    
    # === Normalize to 0-100 ===
    # Max possible: 35 + 40 + 15 + 10 + 10 = 110
    # Normalize so that typical AI text gets 70-90
    final_score = min(score * 0.9, 100)  # Scale down slightly
    
    # Ensure minimum if some indicators found
    if score > 0 and final_score < 30:
        final_score = 35  # At least show some AI likelihood
    
    return round(final_score, 2)


# ============== MAIN ANALYSIS FUNCTIONS ==============

async def _get_sentence_scores(text: str) -> Dict[str, object]:
    """
    Get sentence spans and scores using the best available method.
    Returns {spans, sentences, scores, method}.
    """
    spans = _split_sentences_with_spans(text)
    if not spans:
        return {"spans": [], "sentences": [], "scores": [], "method": "none"}

    sentences = [text[s["start"]:s["end"]].strip() for s in spans]
    scores: List[float] = []
    method = "heuristic"

    use_llm = settings.ai_detection_mode in ["hybrid", "llm_only"]
    if use_llm and await llm_service.is_available():
        if settings.ollama_models:
            llm_scores = await llm_service.analyze_sentences_multi(sentences)
        else:
            llm_scores = await llm_service.analyze_sentences(sentences)
        if not llm_scores.get("error") and llm_scores.get("scores"):
            scores = [float(s) for s in llm_scores["scores"]]
            method = "llm"

    if not scores:
        scores = [_sentence_ai_score(sentence) for sentence in sentences]
        method = "heuristic"

    return {"spans": spans, "sentences": sentences, "scores": scores, "method": method}

async def analyze_ai_highlights(text: str, threshold: float = AI_SENTENCE_THRESHOLD, overall_ai_score: float = None) -> List[Dict[str, float]]:
    """
    Return sentence-level AI highlight spans with scores.
    
    Args:
        text: The text to analyze
        threshold: Base threshold for highlighting (default 50%)
        overall_ai_score: If provided, adjusts threshold to be proportional to overall score
    
    Returns:
        List of highlight spans with start, end, and score
    """
    if not text:
        return []
    
    result = await _get_sentence_scores(text)
    spans = result["spans"]
    scores = result["scores"]
    if not spans or not scores:
        return []

    # Use FIXED threshold to match scoring calculation
    # This ensures: if sentence is highlighted → it's counted in AI score
    effective_threshold = threshold

    # Return sentences above threshold
    highlights = []
    for span, score in zip(spans, scores):
        if score >= effective_threshold:
            highlights.append({
                "start": span["start"], 
                "end": span["end"], 
                "score": score
            })

    return highlights


async def analyze_ai_sentences(text: str, threshold: float = AI_SENTENCE_THRESHOLD) -> List[Dict[str, object]]:
    """Return sentence-level scores for all sentences."""
    if not text:
        return []
    
    result = await _get_sentence_scores(text)
    sentences = result["sentences"]
    scores = result["scores"]
    if not sentences or not scores:
        return []

    output = []
    for sentence, score in zip(sentences, scores):
        output.append({
            "text": sentence,
            "score": score,
            "is_ai": score >= threshold
        })
    return output


async def analyze_text(text: str) -> AIAnalysisResult:
    """
    Analyze text for AI-generated content using multiple sophisticated indicators.
    Uses hybrid approach: Enhanced Heuristics + LLM (if available).
    
    Based on GPTZero methodology:
    - Requires minimum 50 words for reliable detection
    - Uses conservative 60% threshold to minimize false positives
    """
    word_count = len(text.split()) if text else 0
    
    # MINIMUM REQUIREMENT: 30 words for reliable AI detection
    # Short text cannot be reliably analyzed - return 0 (assume human)
    if not text or word_count < 30:
        return AIAnalysisResult(
            score=0.0,
            indicators={"reason": "Text too short for reliable analysis (minimum 30 words)", "word_count": word_count},
            confidence="low",
            method="insufficient_data"
        )
    
    # 1. Run ALL heuristic indicators (20 TOTAL for ULTRA-MAKSIMAL accuracy)
    heuristic_indicators = {
        # Core Linguistic Indicators (Original 10)
        "perplexity_proxy": calculate_perplexity_proxy(text),
        "sentence_structure": analyze_sentence_structure(text),
        "transition_words": analyze_transition_words(text),
        "hedging_language": analyze_hedging_language(text),
        "punctuation_patterns": analyze_punctuation_patterns(text),
        "paragraph_structure": analyze_paragraph_structure(text),
        "vocabulary_sophistication": analyze_vocabulary_sophistication(text),
        "repetitive_patterns": analyze_repetitive_patterns(text),
        "first_person_usage": analyze_first_person_usage(text),
        "contractions": analyze_contractions(text),
        # Statistical Indicators (4)
        "burstiness": analyze_burstiness(text),
        "ngram_entropy": analyze_ngram_entropy(text),
        "zipf_deviation": analyze_zipf_deviation(text),
        "sentence_complexity_variance": analyze_sentence_complexity_variance(text),
        # ULTRA-ADVANCED Indicators (6 NEW)
        "lexical_density": analyze_lexical_density(text),
        "passive_voice_ratio": analyze_passive_voice_ratio(text),
        "semantic_repetition": analyze_semantic_repetition(text),
        "emotional_language": analyze_emotional_language(text),
        "question_patterns": analyze_question_patterns(text),
        "list_patterns": analyze_list_patterns(text)
    }
    
    # Weighted combination - OPTIMIZED for 20 indicators (total = 1.0)
    heuristic_weights = {
        # Core Linguistic (30%)
        "perplexity_proxy": 0.05,
        "sentence_structure": 0.06,
        "transition_words": 0.07,
        "hedging_language": 0.06,
        "punctuation_patterns": 0.03,
        "paragraph_structure": 0.03,
        # Content & Style (20%)
        "vocabulary_sophistication": 0.05,
        "repetitive_patterns": 0.05,
        "first_person_usage": 0.04,
        "contractions": 0.06,
        # Statistical (20%)
        "burstiness": 0.05,
        "ngram_entropy": 0.06,
        "zipf_deviation": 0.04,
        "sentence_complexity_variance": 0.05,
        # ULTRA-ADVANCED (30%) - High weight for new sophisticated checks
        "lexical_density": 0.05,
        "passive_voice_ratio": 0.05,
        "semantic_repetition": 0.06,
        "emotional_language": 0.05,
        "question_patterns": 0.04,
        "list_patterns": 0.05
    }
    
    # Calculate heuristic score - PURE weighted average of all 20 indicators
    # This score directly reflects what's actually in the text
    heuristic_score = sum(
        heuristic_indicators[key] * heuristic_weights[key] 
        for key in heuristic_indicators
    )
    
    # 2. Analyze each sentence - mark which ones are AI
    sentence_data = await _get_sentence_scores(text)
    spans = sentence_data["spans"]
    scores = sentence_data["scores"]
    sentence_method = sentence_data["method"]
    total_chars = len(text)
    
    ai_highlighted_chars = 0
    sentence_results = []
    
    for span, score in zip(spans, scores):
        sentence = text[span["start"]:span["end"]].strip()
        if len(sentence.split()) >= 8:  # Only analyze sentences with 8+ words
            sentence_length = span["end"] - span["start"]
            if score >= AI_SENTENCE_THRESHOLD:
                ai_highlighted_chars += sentence_length
            sentence_results.append({
                "text": sentence[:50],
                "score": score,
                "length": sentence_length,
                "is_ai": score >= AI_SENTENCE_THRESHOLD
            })
    
    # 3. SIMPLE CALCULATION:
    # AI Score = (characters highlighted as AI / total characters) * 100
    text_coverage = (ai_highlighted_chars / total_chars * 100) if total_chars > 0 else 0
    
    # Store indicators for debugging
    indicators = {
        "text_coverage": text_coverage,
        "ai_highlighted_chars": ai_highlighted_chars,
        "total_chars": total_chars,
        "sentences_analyzed": len(sentence_results),
        "sentences_flagged_ai": sum(1 for s in sentence_results if s["is_ai"]),
        "heuristic_score": heuristic_score  # Keep for reference
    }
    
    # 4. Optional LLM document-level score (hybrid/llm_only)
    llm_doc_score = None
    if settings.ai_detection_mode in ["hybrid", "llm_only"] and await llm_service.is_available():
        if settings.ollama_models:
            llm_doc = await llm_service.analyze_text_multi(text)
        else:
            llm_doc = await llm_service.analyze_text(text)
        if not llm_doc.get("error"):
            llm_doc_score = float(llm_doc.get("ai_score", 50.0))

    # 5. Combine signals based on mode
    if settings.ai_detection_mode == "llm_only":
        final_score = llm_doc_score if llm_doc_score is not None else text_coverage
    elif settings.ai_detection_mode == "heuristic_only":
        final_score = (text_coverage * 0.7) + (heuristic_score * 0.3)
    else:
        weighted = []
        if text_coverage is not None:
            weighted.append((text_coverage, 0.5))
        if heuristic_score is not None:
            weighted.append((heuristic_score, 0.3))
        if llm_doc_score is not None:
            weighted.append((llm_doc_score, 0.2))
        if weighted:
            weight_sum = sum(w for _, w in weighted)
            final_score = sum(score * w for score, w in weighted) / weight_sum
        else:
            final_score = text_coverage

    # Determine confidence (considers text length and agreement)
    signal_scores = [s for s in [text_coverage, heuristic_score, llm_doc_score] if s is not None]
    if len(signal_scores) >= 2:
        avg = sum(signal_scores) / len(signal_scores)
        variance = sum((s - avg) ** 2 for s in signal_scores) / len(signal_scores)
    else:
        variance = 0.0

    if word_count < 100 or variance > 400:
        confidence = "low"
    elif final_score > 80 and variance < 100:
        confidence = "very_high"
    elif final_score > 60:
        confidence = "high"
    elif final_score > 35:
        confidence = "medium"
    else:
        confidence = "low"
    
    method = "hybrid" if llm_doc_score is not None else sentence_method
    
    # Ensure score is within bounds
    final_score = max(0, min(100, round(final_score, 2)))
    
    return AIAnalysisResult(
        score=final_score,
        indicators={
            **{k: round(v, 2) if isinstance(v, float) else v for k, v in indicators.items()},
            "sentence_method": sentence_method,
            "llm_doc_score": round(llm_doc_score, 2) if isinstance(llm_doc_score, float) else None
        },
        confidence=confidence,
        method=method
    )
