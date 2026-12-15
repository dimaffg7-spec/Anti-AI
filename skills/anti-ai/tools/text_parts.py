"""Общие границы защищённых фрагментов, видимых полей и карточек."""
import re
from itertools import chain

# Длина маски сохраняется, чтобы позиция находки относилась к исходнику.
CODE = (
    r"(?P<code>^[ \t]{0,3}(?P<fence>\x60{3,}|~{3,})[^\n]*\n"
    r".*?(?:^[ \t]{0,3}(?P=fence)[ \t]*\r?$|\Z)"
    r"|<(?P<tag>pre|code|script|style)\b[^>]*>.*?</(?P=tag)\s*>"
    r"|(?P<ticks>\x60+)[^\n]*?(?P=ticks))"
)
QUOTE = (
    r"(?P<quote>^[ \t]{0,3}>[^\n]*|<(?P<quote_tag>blockquote|q)\b[^>]*>.*?</(?P=quote_tag)\s*>"
    r"|«(?:[^«»]|«[^«»]*»)*»|“[^”]*”|„[^“”]*[“”]|(?<!=)\"[^\"\n]+\""
    r"|(?<![\w=])'[^'\n]+'(?!\w)|‘[^’\n]+’)"
)
URL = (r"(?P<url>(?:(?:https?|ftp|tg)://|mailto:|www\.|\bt\.me/)[^\s<>\"«»“”]+"
       r"|(?<=\]\()(?:[^()\n]|\([^()\n]*\))+(?=\))"
       r"|^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*\S+)")
EMOJI = r"[\U0001f000-\U0001faff\u2600-\u27bf\u2640\u2642]\ufe0f?[\U0001f3fb-\U0001f3ff]?"
FLAGS = re.I | re.S | re.M
PROTECTED = re.compile(
    "|".join([CODE, QUOTE, URL, r"<[^>\n]+>", EMOJI + r"(?:\u200d" + EMOJI + ")+"]),
    FLAGS,
)
EXAMPLES = re.compile(CODE + r"|(?P<html><[^>\n]+>)|" + QUOTE, FLAGS)
BLOCK_EDGE = re.compile(
    r"^[ \t]{0,3}(?:#{1,6}[ \t]+|---[ \t]*\r?$)|</?section\b[^>]*>", re.M | re.I
)


def visible_markup(raw):
    """Скрыть код и цитаты, оставив доступными таблицы, ссылки, alt и подписи."""
    def mask(match):
        if match.group("html"):
            return match.group()
        return re.sub(r"[^\n]", " ", match.group())
    return EXAMPLES.sub(mask, raw)


def blocks(raw):
    """Отдать непустые блоки с номерами исходных строк, включая заголовки."""
    mask = visible_markup(raw)
    front = re.match(r"\A---\r?\n[\w-]+:[^\n]*\n.*?^---[ \t]*\r?$", mask, FLAGS)
    start = front.end() if front else 0
    line = 1 + raw.count("\n", 0, start)
    for edge in chain(BLOCK_EDGE.finditer(mask, start), [None]):
        end = edge.start() if edge else len(raw)
        part = raw[start:end]
        if part.strip():
            first = start + len(part) - len(part.lstrip())
            offset = first - (raw.rfind("\n", 0, first) + 1)
            yield line + raw.count("\n", start, first), offset, part.strip()
        if edge:
            following = end if edge.group().lstrip().startswith("#") else edge.end()
            line += raw.count("\n", start, following)
            start = following


CHECKS = [
    ("служебная ссылка", re.compile(
        r"(?:contentReference\s*\[\s*oaicite:\d+\]|(?:oaicite|oai_citation):\d+"
        r"|\ue200cite\ue202[^\n\ue201]*\ue201|turn\d+(?:search|view|file|news)\d+"
        r"|grok_render_citation_card_json|\[span_\d+\]\(start_span\))", re.I)),
    ("незаполненное поле", re.compile(
        r"\[(?:(?:встав(?:ить|ь|ьте)|уточн(?:ить|и|ите)|укажи(?:те)?|добав(?:ить|ь|ьте))\b[^\]\n]*"
        r"|дата|ссылка|имя|название компании|url|todo)\](?![ \t]*[\[(])"
        r"|\{\{[^{}\n]{1,100}\}\}", re.I)),
    ("реплика помощника", re.compile(
        r"(?:(?:конечно[!,.\s]+)?вот (?:ваш |твой )?(?:готовый|улучшенный) "
        r"(?:вариант|пост|текст|ответ)|надеюсь,? это поможет|отличный вопрос!"
        r"|вы абсолютно правы|если (?:хочешь|хотите),? (?:я )?(?:могу|адаптирую)"
        r"|при необходимости могу (?:дополнительно|адаптировать))", re.I)),
    ("проверить источник ссылки", re.compile(
        r"[?&](?:utm_source=(?:chatgpt\.com|openai|copilot\.com)|referrer=grok\.com)\b", re.I)),
]


def editorial_checks(raw, final=False):
    """Только координаты. Не печатаем адреса или параметры ссылок."""
    found = []
    for line_no, line in enumerate(visible_markup(raw).split("\n"), 1):
        for kind, pattern in CHECKS:
            for match in pattern.finditer(line):
                found.append({"line": line_no, "column": match.start() + 1, "kind": kind,
                              "blocking": kind == "служебная ссылка" or
                              (final and kind == "незаполненное поле")})
    return found
