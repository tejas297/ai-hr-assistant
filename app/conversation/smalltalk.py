"""Deterministic small-talk handling for greetings and courtesy messages.

Pure chit-chat ("hi", "thanks", "bye") never reaches retrieval or the LLM,
so these replies cannot hallucinate policy information. Anything that is
not exactly small talk falls through to the normal RAG pipeline.
"""

import string
import zlib

GREETINGS = {
    "hi",
    "hii",
    "hiii",
    "hiiii",
    "hello",
    "helloo",
    "hey",
    "heyy",
    "hey there",
    "hi there",
    "hello there",
    "yo",
    "howdy",
    "greetings",
    "good morning",
    "good afternoon",
    "good evening",
    "good day",
    "namaste",
    "how are you",
    "how r u",
    "how are u",
    "hows it going",
    "whats up",
    "whatsup",
    "sup",
}

THANKS = {
    "thanks",
    "thank you",
    "thankyou",
    "thanks a lot",
    "thank you so much",
    "thanks so much",
    "thx",
    "ty",
    "appreciated",
    "much appreciated",
    "great thanks",
}

FAREWELLS = {
    "bye",
    "byee",
    "goodbye",
    "good bye",
    "see you",
    "see ya",
    "take care",
    "have a good day",
    "have a nice day",
    "good night",
    "later",
}

IDENTITY = {
    "who are you",
    "what are you",
    "what can you do",
    "what do you do",
    "help",
    "help me",
    "what is this",
    "what is this app",
    "how does this work",
    "how do i use this",
    "options",
    "menu",
    "start",
}

GREETING_REPLIES = [
    "Hello! I'm your HR policy companion. Ask me about leaves, work-from-home, travel, or any company policy — what can I help you with?",
    "Hi there! I can look up answers across your company's HR policies. What would you like to know?",
    "Hey! Great to see you. Tell me which policy you're curious about and I'll find the details.",
]

THANKS_REPLIES = [
    "You're welcome! Anything else I can look up for you?",
    "Happy to help! Let me know if you have another policy question.",
]

FAREWELL_REPLIES = [
    "Goodbye! Come back anytime you have an HR question.",
    "Take care! I'll be here whenever you need a policy answer.",
]

IDENTITY_REPLY = (
    "I'm your HR policy companion. I search your company's approved HR "
    "documents and answer in plain language, always with source references. "
    "Try asking about a topic below, or type any policy question."
)


def normalize(text: str) -> str:
    lowered = text.lower().strip()
    stripped = lowered.translate(str.maketrans("", "", string.punctuation))
    return " ".join(stripped.split())


def detect_intent(question: str) -> str | None:
    """Return greeting/thanks/farewell/identity, or None for policy questions."""

    text = normalize(question)

    if not text:
        return None

    if text in GREETINGS:
        return "greeting"
    if text in THANKS:
        return "thanks"
    if text in FAREWELLS:
        return "farewell"
    if text in IDENTITY:
        return "identity"
    return None


def build_reply(intent: str, question: str) -> str:
    """Pick a deterministic reply so the same input answers consistently."""

    if intent == "greeting":
        options = GREETING_REPLIES
    elif intent == "thanks":
        options = THANKS_REPLIES
    elif intent == "farewell":
        options = FAREWELL_REPLIES
    elif intent == "identity":
        return IDENTITY_REPLY
    else:
        raise ValueError(f"Unknown small-talk intent: {intent}")

    index = zlib.crc32(normalize(question).encode()) % len(options)
    return options[index]
