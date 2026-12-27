"""Export jiku.encode_dataset JSON as HDF5. Preserve axes and validity."""
import json
import sys
import h5py
import numpy as np


def export(items, target):
    with h5py.File(target, "x") as h5:
        for item in items:
            name = item["name"]
            if not name or "/" in name or name in (".", ".."):
                raise ValueError("expected a simple variable name")
            shape = tuple(len(axis["labels"]) for axis in item["axes"])
            group = h5.create_group(name)
            group.create_dataset("values", data=np.asarray(item["xs"], dtype="f8").reshape(shape))
            group.create_dataset("valid", data=np.asarray(item["valid"], dtype="u1").reshape(shape))
            group.attrs["unit"] = item["unit"]
            group.create_dataset("axes", data=json.dumps(item["axes"], ensure_ascii=False))


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as source:
        export(json.load(source), sys.argv[2])
