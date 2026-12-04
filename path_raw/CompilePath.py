from pathlib import Path
from base64 import b64encode
from gzip import compress
from base64 import b64decode
from gzip import decompress
import sys

BASE_DIR = Path(__file__).resolve().parent
fileInPath  = BASE_DIR
fileOutPath = BASE_DIR.parent / Path("path_patches")

def CompilePathFile(fileIn:Path):
    fileOutName:Path = fileOutPath / (fileIn.stem + ".path_patch")
    sys.stdout.write(f"{str(Path(fileIn).relative_to(BASE_DIR.parent)).ljust(48)} => {str(Path(fileOutName).relative_to(BASE_DIR.parent)).ljust(48)}".ljust(112))
    with open(fileIn, 'r', encoding='utf-8') as file:
        data:str = file.read()
    data = data.replace("\r","").replace("\n","").replace(" ","")
    data_compressed = compress(data.encode("utf-8"))
    data_b64 = b64encode(data_compressed)
    with open(fileOutName, 'wb') as file:
        file.write(data_b64)
    test = decompress(b64decode(data_b64)).decode("utf-8")
    print(f"Is Match == {test == data}")

paths = fileInPath.glob("*.json")
files = [x for x in paths if x.is_file()]

for file in files:
    CompilePathFile(file)

