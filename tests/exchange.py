"""Generate independent HDF5 input and check both Shiki execution modes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import h5py

root = Path(__file__).resolve().parents[1]
for options in ([], ["--target", "native"]):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        with h5py.File(work / "input.h5", "w") as file:
            file["samples"] = [1., 2., 3.]
        (work / "a.csv").write_text("time,v\n1,1\n2,2\n")
        (work / "b.csv").write_text("time,v\n3,3\n")
        policy = work / "policy.json"
        policy.write_text(json.dumps({"files": {"root": tmp, "allow": ["read", "create"]}}))
        subprocess.run(["shiki", "run", *options, "--policy", str(policy)], check=True,
                       cwd=root / "examples/exchange")
        subprocess.run([sys.executable, root / "tools/hdf5_export.py", work / "out.json", work / "out.h5"], check=True)
        with h5py.File(work / "out.h5") as file:
            assert file["volts/values"][:].tolist() == [1., 2., 3.]
            assert file["reference/valid"][:].tolist() == [1, 1, 1]
            assert file["volts"].attrs["unit"] == "V"
