"""Deterministic JSON and NPZ serialization with fixed ZIP metadata."""

from io import BytesIO
import json
from pathlib import Path
import zipfile

import numpy as np

from self_ai.src.data_generation.hashing import sha256_file


def write_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")


def write_deterministic_npz(path,arrays):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(arrays):
            stream=BytesIO();np.save(stream,np.asarray(arrays[name]),allow_pickle=False)
            info=zipfile.ZipInfo(f"{name}.npy",date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.external_attr=0o600<<16
            archive.writestr(info,stream.getvalue())
    return sha256_file(path)
