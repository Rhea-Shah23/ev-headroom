# Downloading VED

Raw data stays in `data/`, which git ignores. Needs about 3.2 GB of disk. Tested on macOS, whose
built-in `tar` reads `.7z` files. On Linux, use `7z x <file> -odata/raw/dynamic` instead of `tar`.

Run from the repository root. The commit hash pins the exact version of the data.

```bash
mkdir -p data/raw/archives data/raw/dynamic
BASE=https://raw.githubusercontent.com/gsoh/VED/6baa4963782d515a67d32a5490bd5d11f5d9bf0d/Data

curl -fL -o data/raw/archives/VED_DynamicData_Part1.7z "$BASE/VED_DynamicData_Part1.7z"
curl -fL -o data/raw/archives/VED_DynamicData_Part2.7z "$BASE/VED_DynamicData_Part2.7z"
curl -fL -o data/raw/archives/VED_Static_Data_PHEV_EV.xlsx "$BASE/VED_Static_Data_PHEV%26EV.xlsx"

(cd data/raw/archives && shasum -a 256 -c ../../../docs/ved_checksums.txt)

tar -xf data/raw/archives/VED_DynamicData_Part1.7z -C data/raw/dynamic
tar -xf data/raw/archives/VED_DynamicData_Part2.7z -C data/raw/dynamic
ls data/raw/dynamic | wc -l   # 54
```

The static file is saved without the `&` in its original name, which is awkward in a shell.

Uploading to a Databricks volume is part of Phase 1 and is not documented yet.
