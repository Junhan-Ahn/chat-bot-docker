
from pathlib import Path
import json
import re
import struct
import zlib

import olefile

INPUT_DIR = Path(r"D:\AI-Chatbot\data\documents")
OUTPUT_DIR = Path(r"D:\AI-Chatbot\data\processed")

PARA_TEXT_TAG = 67


def extract_section(data):
    texts = []
    offset = 0

    while offset + 4 <= len(data):
        header = struct.unpack_from("<I", data, offset)[0]
        offset += 4

        tag_id = header & 0x3FF
        size = (header >> 20) & 0xFFF

        if size == 0xFFF:
            if offset + 4 > len(data):
                break
            size = struct.unpack_from("<I", data, offset)[0]
            offset += 4

        if offset + size > len(data):
            break

        record = data[offset:offset + size]
        offset += size

        if tag_id != PARA_TEXT_TAG:
            continue

        # HWP 제어문자 및 확장 제어코드 처리
        chars = []
        pos = 0

        while pos + 2 <= len(record):
            code = struct.unpack_from("<H", record, pos)[0]

            if code in (10, 13):
                chars.append("\n")
                pos += 2
            elif code == 9:
                chars.append("\t")
                pos += 2
            elif code < 32:
                # 일부 HWP 제어코드는 16바이트 구조
                if code in (2, 3, 11, 12, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23):
                    pos += 16
                else:
                    pos += 2
            else:
                chars.append(chr(code))
                pos += 2

        text = "".join(chars).strip()
        if text:
            texts.append(text)

    return "\n".join(texts)


def extract_hwp(path):
    texts = []

    with olefile.OleFileIO(str(path)) as hwp:
        header = hwp.openstream("FileHeader").read()

        if header[:17] != b"HWP Document File":
            raise ValueError("지원하지 않는 HWP 파일입니다.")

        flags = struct.unpack_from("<I", header, 36)[0]
        compressed = bool(flags & 1)
        encrypted = bool(flags & 2)

        if encrypted:
            raise ValueError("암호화된 HWP는 지원하지 않습니다.")

        sections = sorted(
            [
                stream for stream in hwp.listdir()
                if len(stream) == 2
                and stream[0] == "BodyText"
                and re.fullmatch(r"Section\d+", stream[1])
            ],
            key=lambda x: int(x[1][7:])
        )

        for section in sections:
            data = hwp.openstream(section).read()

            if compressed:
                data = zlib.decompress(data, -15)

            text = extract_section(data)
            if text:
                texts.append(text)

    return "\n\n".join(texts)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for path in sorted(INPUT_DIR.glob("*.hwp")):
        print(f"\n처리 중: {path.name}")

        try:
            text = extract_hwp(path)

            if not text.strip():
                print("본문 텍스트를 추출하지 못했습니다.")
                continue

            result = [{
                "source": path.name,
                "page": None,
                "text": text,
            }]

            output = OUTPUT_DIR / f"{path.name}.json"
            output.write_text(
                json.dumps(result, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            print(f"추출 성공: {len(text):,}자")
            print(f"저장 위치: {output}")
            print("본문 미리보기:")
            print(text[:500])

        except Exception as e:
            print(f"추출 실패: {e}")


if __name__ == "__main__":
    main()
