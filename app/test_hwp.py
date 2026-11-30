
from pathlib import Path
import olefile

folder = Path(r"D:\AI-Chatbot\data\documents")

for path in folder.glob("*.hwp"):
    print(f"\n파일: {path.name}")

    if not olefile.isOleFile(str(path)):
        print("OLE 형식이 아닙니다.")
        continue

    with olefile.OleFileIO(str(path)) as hwp:
        streams = hwp.listdir()
        print("OLE 파일 확인 성공")
        print("FileHeader:", hwp.exists("FileHeader"))
        print("BodyText:", any(
            s[0] == "BodyText" for s in streams
        ))
        print("섹션 수:", sum(
            s[0] == "BodyText" and s[-1].startswith("Section")
            for s in streams
        ))
