"""Check whether a legacy HWP 5 file is an OLE compound document."""
import sys
from pathlib import Path
import olefile

def main():
    if len(sys.argv) != 2:
        raise SystemExit("사용법: python app/test_hwp.py <파일.hwp>")
    path = Path(sys.argv[1])
    if not path.is_file():
        raise SystemExit(f"파일 없음: {path}")
    print("파일:", path.name)
    print("OLE 파일:", olefile.isOleFile(str(path)))
    if not olefile.isOleFile(str(path)):
        raise SystemExit("HWP 5 OLE 형식이 아닙니다.")
    with olefile.OleFileIO(str(path)) as ole:
        names = ole.listdir()
        print("FileHeader:", ole.exists("FileHeader"))
        print("BodyText:", any(x[0] == "BodyText" for x in names))
        print("섹션 수:", sum(x[0] == "BodyText" and x[-1].startswith("Section") for x in names))

if __name__ == "__main__":
    main()
