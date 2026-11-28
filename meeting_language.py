"""Small, local language rules for names, meeting idioms and reply suggestions."""
import re
import unicodedata
from itertools import chain


def protected_names(raw=''):
    entries = (unicodedata.normalize('NFC', part.strip()) for part in re.split(r'[,;\n]', raw))
    names = {}
    for name in chain(('Duy',), entries):
        if name and len(name) <= 60:
            names.setdefault(name.casefold(), name)
    return tuple(names.values())[:20]


def name_pattern(names):
    return re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True))
                      + r')(?!\w)', re.I)


def normalize_recognized_names(text, names):
    canonical = {name.casefold(): name for name in names}
    # Real pronouns remain intact. ASR gets a separate bias for these names.
    if 'do' not in canonical:
        text = re.sub(r'^(?:(Hi|Hey|Hello)\s+)?Do\s*,(?=\s+(?:can|could|would|will|do|did|are) you\b)',
                      lambda m: f'{m[1]} Duy,' if m[1] else 'Duy,', text, flags=re.I)
    return name_pattern(names).sub(lambda m: canonical[m[0].casefold()], text)


TOPICS = (
    (r'\b(?:deploy(?:ment|ing)?|release|rollout|rollback|production)\b', 'the deployment'),
    (r'\b(?:tests?|test cases?|QA|regression|staging)\b', 'the test results'),
    (r'\b(?:API|endpoint|request|response|server)\b', 'the API behavior'),
    (r'\b(?:logs?|traces?|stack trace|error messages?)\b', 'the logs'),
    (r'\b(?:bugs?|issue|crash|error|reproduc\w*|fails?|failure|broken)\b', 'the reported issue'),
    (r'\b(?:pull request|PR|code review|patch|diff)\b', 'the code changes'),
    (r'\b(?:database|SQL|migration|query|schema)\b', 'the database changes'),
    (r'\b(?:deadline|ETA|schedule|timeline|by Friday|estimate)\b', 'the timeline'),
    (r'\b(?:design|UI|layout|screen|mobile|button)\b', 'the UI behavior'),
)


def topic_for(question, recent):
    for turn in (question, *reversed(recent)):
        ticket = re.search(r'\b[A-Z]{2,10}-\d+\b', turn)
        if ticket:
            return ticket[0]
        matches = [(found.start(), topic) for pattern, topic in TOPICS
                   if (found := re.search(pattern, turn, re.I))]
        if matches:
            return min(matches)[1]
    return ''


def prepare_meeting_english(text, recent=()):
    """Resolve common spoken idioms before sentence translation."""
    topic = topic_for(text, recent)
    api = topic == 'the API behavior'
    retry = re.search(r'\b(?:times|again|already|retry|try)\b', text, re.I)
    if (api or retry) and re.search(r'\bhit (?:it|that|this)\b', text, re.I):
        text = re.sub(r"\bI (?:was )?just hit\b", 'I hit', text, flags=re.I)
        text = re.sub(r'\bhit (?:it|that|this)\b', 'called the API' if api else 'tried it', text, flags=re.I)
        text = re.sub(r'\blike (?=(?:one|two|three|four|five|\d+) times\b)', 'about ', text, flags=re.I)
        if api:
            text = re.sub(r"\b(?:we|I) (?:don't|didn't) get it\b", 'we did not get the result', text, flags=re.I)
    substitutions = (
        (r'\bpull requests?\b', 'PR'),
        (r'\bpush (it|this|that) (?:back )?to\b', r'postpone \1 until'),
        (r'\b(?:circle|loop) back (?:to|on)\b', 'follow up on'),
        (r'\b(?:take|have) a stab at\b', 'try to solve'),
        (r'\bget (?:to )?the bottom of\b', 'identify the cause of'),
    )
    for pattern, rewrite in substitutions:
        text = re.sub(pattern, rewrite, text, flags=re.I)
    return text


def reply_options(source, recent=(), uncertain=False):
    question = source.strip()
    if not question:
        return ()
    interrogative = re.search(
        r"(?:^|[.!]\s+)(?:(?:so|and|hey|okay|ok|right)[, ]+)?"
        r"(?:[A-Z][\w-]*,\s+)?(?:how|what|why|when|where|who|which|"
        r"(?:can|could|would|will|should|do|did|does|are|is|have|has)\s+(?:you|we|it|they|this|that|there))\b",
        question, re.I)
    if not ('?' in question or interrogative) or len(question.split()) < 2:
        return ()
    if uncertain:
        return (('Hỏi lại', 'Sorry, could you repeat the question? I want to make sure I understood it.'),)
    lower = question.casefold()
    topic = topic_for(question, recent)
    subject = topic or 'this'
    if re.search(r'\b(?:agree|okay with|ok with|good with|sound good|work for you|on board)\b', lower):
        return (('Đồng ý', "That works for me. Let's confirm the next step."),
                ('Đồng ý có điều kiện', f"I'm open to that. Can we double-check {subject} first?"))
    if re.search(r'\b(?:think|opinion|feedback|thoughts?|review|recommend|which|prefer)\b', lower):
        return (('Nhận xét', f"I'd like to review {subject} before giving a firm recommendation."),
                ('Hỏi thêm', 'What trade-off matters most here: scope, timing, or risk?'))
    if re.search(r'\b(?:when|eta|deadline|how long|by (?:today|tomorrow|monday|friday))\b', lower):
        return (('Ước lượng', f"Let me check {subject} before giving you a time estimate."),
                ('Làm rõ', 'Is there a deadline I should plan around?'))
    if re.search(r'\b(?:fix|solve|handle|debug|investigate|reproduce|why|how|failed|failing)\b', lower):
        action = 'check the failing request and its response' if topic == 'the API behavior' else (
            'check the logs and reproduce the issue' if topic in ('the logs', 'the reported issue') else
            f'review {subject} and identify the first step')
        return (('Đề xuất xử lý', f"I can {action}, then share what I find."),
                ('Hỏi thêm', 'Could you share the steps to reproduce it or the expected behavior?'))
    if re.search(r'\b(?:done|ready|status|finished|completed|update|did you)\b', lower):
        return (('Cập nhật', f"Let me verify where we are with {subject}. I'll share a confirmed update."),
                ('Làm rõ', 'Which part would you like me to focus on?'))
    if re.search(r'\b(?:can|could|would|will) you\b', lower):
        return (('Nhận xử lý', f"I can take a look at {subject} and confirm the next step."),
                ('Làm rõ', 'Could you confirm the expected outcome and priority?'))
    return (('Làm rõ', f'Could you clarify what you need from me on {subject}?'),)
