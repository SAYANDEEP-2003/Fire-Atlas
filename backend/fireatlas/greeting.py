"""Where the flame may use an emoji: in a greeting and in a goodbye, and nowhere else.

A model puts a smile after nearly everything, also under a day on which people lost their homes. So it is told to
use none, whatever it still writes is taken out, and one that fits goes in here, by what the visitor has written.
"""
from __future__ import annotations

import re
import unicodedata

MARK = r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u231A\u231B\u23E9-\u23FA\u203C\u2049\u3030\u303D\u3297\u3299]"
# The joiner (200D) belongs to an emoji only behind one. Alone it is a part of Hindi, Bengali and other scripts.
EMOJI = re.compile(rf"[ \t]*(?:{MARK}[\uFE0E\uFE0F\u20E3\u200D\U000E0020-\U000E007F]*[ \t]*)+|[\uFE0F\u20E3]+")
TYPED = re.compile(r"(?:(?<=\s)|^)(?:[:;=]['\u2019]?-?[)(DPp]|<3|\^_*\^)(?=[\s.,!?]|$)", re.MULTILINE)          # :) and ;-)
FIRST = re.compile(r"\s*[^.!?\u0964\u3002\uff01\uff1f\n]*[.!?\u0964\u3002\uff01\uff1f]*")

# What a visitor may write, in small letters and without marks. The first row that fits decides.
OCCASIONS = [
    ("\U0001F389", "happy new year|new year greetings|naya saal mubarak|nav varsh ki shubhkamnaye|नया साल मुबारक|नव वर्ष की शुभकामनाएं|নববর্ষের শুভেচ্ছা|শুভ নববর্ষ|shubho noboborsho|feliz año nuevo|bonne année|frohes neues jahr"),
    ("\U0001FA94", "happy diwali|shubh diwali|happy deepavali|शुभ दीपावली|शुभ दिवाली|শুভ দীপাবলি"),
    ("\U0001F384", "merry christmas|happy christmas|happy holidays|शुभ बड़ा दिन|শুভ বড়দিন|feliz navidad|joyeux noël|frohe weihnachten"),
    ("\U0001F319", "eid mubarak|happy eid|ramadan mubarak|ramzan mubarak|ईद मुबारक|ঈদ মোবারক|عيد مبارك"
                   "|good night|goodnight|gn|shubh ratri|shubho ratri|शुभ रात्रि|শুভ রাত্রি|শুভরাত্রি|buenas noches|bonne nuit|gute nacht|boa noite|спокойной ночи"
                   "|good evening|shubh sandhya|shubho sondhya|शुभ संध्या|শুভ সন্ধ্যা|buenas tardes|bonsoir|guten abend|добрый вечер|مساء الخير"),
    ("\u2600\uFE0F", "good morning|gm|morning|suprabhat|suprabhatam|shuprobhat|shubho sokal|सुप्रभात|शुभ प्रभात|সুপ্রভাত|শুভ সকাল|buenos días|buenos dias|bom dia|guten morgen|доброе утро|おはよう|おはようございます|صباح الخير"),
    ("\U0001F64F", "namaste|namaskar|namaskaram|nomoshkar|nomoskar|pranam|vanakkam|sat sri akal|jai hind|नमस्ते|नमस्कार|प्रणाम|নমস্কার|প্রণাম|வணக்கம்|నమస్కారం|నమస్తే|ನಮಸ್ಕಾರ|നമസ്കാരം|નમસ્તે|ਸਤ ਸ੍ਰੀ ਅਕਾਲ"),
    ("\U0001F60A", "how are you|how are you doing|how r u|how are u|how do you do|hows it going|whats up|nice to meet you|pleased to meet you|glad to meet you"
                   "|kaise ho|kaise hain aap|aap kaise hain|aap kaise ho|kemon acho|kemon achen|कैसे हो|कैसे हैं|आप कैसे हैं|कैसे हैं आप|কেমন আছো|কেমন আছেন|তুমি কেমন আছো|আপনি কেমন আছেন|cómo estás|como estas|comment ça va|wie geht es dir"
                   "|assalamu alaikum|assalam alaikum|assalamualaikum|as salamu alaikum|salaam|salam|adaab|আসসালামু আলাইকুম|السلام عليكم"),
    ("\U0001F44B", "hi|hii|hello|helo|hey|heyy|heya|hiya|yo|greetings|welcome|good day|good afternoon|hi there|hola|olá|ola|bonjour|salut|hallo|guten tag|ciao|привет|здравствуйте|merhaba|こんにちは|你好|您好|안녕하세요|안녕|مرحبا|أهلا"
                   "|हेलो|हैलो|हाय|হ্যালো|হাই|ওহে|bye|byee|goodbye|good bye|bye bye|cya|see you|see ya|see u|take care|farewell|tata|ta ta|cheerio|have a nice day|have a good day|have a great day|until next time|talk to you later|ttyl|i have to go|i must go"
                   "|alvida|phir milenge|abar dekha hobe|asi|बाय|अलविदा|फिर मिलेंगे|বাই|বিদায়|আবার দেখা হবে|আসি|adiós|adios|hasta luego|au revoir|à bientôt|tschüss|auf wiedersehen|tchau|пока|до свидания|さようなら|再见|再見|مع السلامة"),
]
THANKS = "thanks|thank you|thank u|thx|ty|many thanks|dhanyavad|dhanyawad|dhanyabad|shukriya|धन्यवाद|शुक्रिया|ধন্যবাদ|gracias|merci|danke|obrigado|спасибо|شكرا"
BESIDE = ("there|flame|the flame|little flame|fire atlas|friend|my friend|dear|dear flame|buddy|sir|maam|madam|mam|bro|dada|didi|bhai|ji|everyone|everybody|all|team|again|today|now|for now|later|soon|tomorrow|then|and|so|so much|very much|a lot"
          "|for everything|for your help|for the help|to you|to you too|you too|ok|okay|well|oh|that is all|thats all|the|a|जी|মশাই|दोस्त|বন্ধু")
FAREWELL = {"bye", "byee", "goodbye", "good bye", "bye bye", "see you", "take care", "have a nice day", "have a good day", "have a great day"}


def _phrases(words: str) -> list[str]:
    return [_plain(phrase) for phrase in words.split("|")]


def _plain(text: str) -> str:
    """Small letters with single spaces, without marks and emoji. "Hellooo!!" becomes "hello"."""
    text = re.sub(r"['\u2019`]", "", unicodedata.normalize("NFC", without_emoji(text)).lower())
    text = "".join(" " if unicodedata.category(letter)[0] in "PSZC" and letter not in "\u200c\u200d" else letter for letter in text)
    return re.sub(r"([a-z])\1{2,}", r"\1", " ".join(text.split()))


def without_emoji(text: str) -> str:
    """The same words, with no emoji and no typed smile, and without the gap that one leaves."""
    def gap(found: re.Match) -> str:
        before, after = text[:found.start()][-1:], text[found.end():][:1]
        return " " if before.strip() and after.strip() and after not in ".,!?;:)\u0964\u3002\uff01\uff1f" else ""
    text = EMOJI.sub(gap, text)
    return re.sub(r"[ \t]+(?=[.,!?](?:\s|$)|\n|$)", "", TYPED.sub("", text)) if TYPED.search(text) else text


KNOWN = {phrase: emoji for emoji, words in reversed(OCCASIONS) for phrase in _phrases(words)}
ORDER = [emoji for emoji, _ in OCCASIONS]
KIND = set(_phrases(THANKS))
AROUND = KIND | set(_phrases(BESIDE))
LONGEST = max(len(phrase.split()) for phrase in {*KNOWN, *AROUND})


def emoji_for(question: str) -> str | None:
    """The emoji for a visitor who only says hello or goodbye. None for everything else, also for a greeting with a question."""
    words, found, thanked, place = _plain(question).split(), [], False, 0
    if len(words) > 14:
        return None
    while place < len(words):
        for size in range(min(LONGEST, len(words) - place), 0, -1):
            phrase = " ".join(words[place:place + size])
            if phrase in KNOWN or phrase in AROUND:
                break
        else:
            return None                 # a word that is not part of a greeting, so there is something to answer
        if phrase in KNOWN:
            found.append(phrase)
        thanked |= phrase in KIND
        place += size
    if not found:
        return None
    if thanked and FAREWELL & set(found):
        return "\U0001F64F"             # thanks and goodbye
    return min((KNOWN[phrase] for phrase in found), key=ORDER.index)


def greeted(answer: str, question: str) -> str:
    """The answer with one emoji behind its first sentence when the visitor greets or leaves, and otherwise with none."""
    answer, emoji = without_emoji(answer), emoji_for(question)
    if not emoji or not answer:
        return answer
    end = FIRST.match(answer).end()
    return f"{answer[:end].rstrip()} {emoji}{answer[end:]}"
