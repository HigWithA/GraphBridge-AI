import unicodedata as ud


def tokens(text):
    # Python's default word regex drops Bengali vowel signs.
    chars = []
    for c in ud.normalize("NFC", text).casefold():
        if c.isdecimal():
            c = str(ud.decimal(c))
        chars.append(c if ud.category(c)[0] in "LMN" else " ")
    return "".join(chars).split()


def language(text):
    return "bn" if any("\u0980" <= c <= "\u09ff" for c in text) else "en"


class Aliases:
    def __init__(self, pairs):
        self.mapping = {}
        self.width = 1
        for pair in pairs:
            for a, b in (("bn", "en"), ("en", "bn")):
                key = tuple(tokens(pair[a]))
                self.width = max(self.width, len(key))
                self.mapping[key] = tokens(pair[b])

    def expand(self, terms):
        extra = []
        i = 0
        while i < len(terms):
            for size in range(min(self.width, len(terms)-i), 0, -1):
                match = self.mapping.get(tuple(terms[i:i+size]))
                if match:
                    extra.extend(match)
                    i += size
                    break
            else:
                i += 1
        return terms + extra
