import unicodedata


def get_all_yi_characters():
    """生成 Unicode U+A000 ~ U+A48C 共 1165 个凉山规范彝文"""
    chars = []
    for code in range(0xA000, 0xA48C + 1):
        ch = chr(code)
        try:
            name = unicodedata.name(ch).replace("YI SYLLABLE ", "")
        except ValueError:
            name = f"U+{code:04X}"
        chars.append({
            "code": f"U+{code:04X}",
            "hex": f"{code:04X}",
            "char": ch,
            "pinyin": name,
        })
    return chars
