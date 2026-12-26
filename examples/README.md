# Same file count, same byte total, different history

Generate a reproducible pair of synthetic backups with Python 3.8+ from the repository root. Choose a fresh directory outside your project and app data. The script needs no network or third-party packages and refuses to overwrite an existing path.

```sh
python examples/make_sample.py ../thread-delta-sample
```

Open **ThreadDelta.html** locally. Select the two `sessions` folders, compare them, then repeat with the two `archived_sessions` folders. Select A as the original and B as the copy.

| Folders | Recognized files per side | Recognized bytes per side | Expected results by ID suffix |
| --- | ---: | ---: | --- |
| A/sessions and B/sessions | 105 | 18,480 | 103 identical, 0104 changed, 0105 missing from B, 0106 only in B |
| A/archived_sessions and B/archived_sessions | 2 | 386 | 0107 appended in B, 0108 smaller in B |

Each active folder also has an identical 31-byte `unsupported.jsonl`. Expect one exclusion per side. The active comparison has 106 distinct IDs because each side has one unique ID.

To verify by hand, open the two files ending in `0104.jsonl` in a text editor. The label changes from `alpha` to `bravo` with no change in size. For `0107.jsonl`, B adds a final line. For `0108.jsonl`, B lacks that line.

All records are invented for file comparisons. Keep them separate from actual Codex data.

## Across computers

With each `sessions` folder selected, use **+ Add folder** to include the corresponding `archived_sessions`. Save both manifests, reset, load them in A and B, then compare. Each side has 107 recognized files and 18,866 bytes. ID 0107 is **Longer, unverified** because the saved B fingerprint covers the entire file. Replace B with the actual folder containing both directories. The same ID should now read **Appended**.
