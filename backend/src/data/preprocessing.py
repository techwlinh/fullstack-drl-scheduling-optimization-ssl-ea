import io
import os
from collections import defaultdict
from typing import Dict, Any, List


class DataPreprocessing:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        
    def read_files(self) -> Dict[str, List[dict]]:
        files = {}
        for file in os.listdir(self.data_dir):
            if '.txt' in file:
                files[file] = self.read_txt(path=os.path.join(self.data_dir, file))
        return files

    def read_txt(self, path) -> List[dict]:
        with io.open(path, "r") as f:
            lines = f.read().split("\n")
        headers, lines = lines[0].split("\t"), lines[1:]
        dicts = []

        for line in lines:
            cols = line.split("\t")
            d = {}
            all_none = True

            for header, col in zip(headers, cols):
                if header.upper() != "IGNORE":
                    col = try_to_num(col)
                    d[header] = col
                    if col is not None:
                        all_none = False

            if len(line) > 0 and len(d) > 0 and not all_none:
                dicts.append(d)
        return dicts


def try_to_num(inp: str):
    try:
        return int(inp)
    except Exception:
        try:
            return float(inp)
        except Exception:
            return inp
