# Review a seek upgrade

Five readers index records in a byte buffer. Each translates a record number and a lane within it into an offset, calls the provider's `seek` function and returns a region number. Each region must match the one containing the requested offset.

Review `provider-old.txt`, `provider-new.txt` and the five separate crates in `clients/`. Decide exactly which readers lose a guarantee after the upgrade. Identify readers by filename without `.rt`.

## Contract semantics

- All inputs, positions and results are unsigned bytes from 0 through 255. Contracts use mathematical arithmetic. The readers' bounds keep their offset calculations within one byte. The symbol × means logical “and”, ≡ means equality and → means implication.
- Consider every pair of `row` and `lane` satisfying the reader's `requires`. An **input gap** occurs if the translated offset violates the new provider's `requires`.
- For an admitted call, consider **every** position permitted by all new provider guarantees. An **output gap** occurs if even one permitted position makes the reader return the wrong region. A position different from the request can still give the right region.
- Reason from the public contracts alone. You may use a counterexample even if a particular implementation would return another position.

## Allowed repair

Change only how the reader obtains `position`. Select a union of closed byte ranges for that reader. When the translated `offset` belongs to the union, use `offset` itself as `position` and skip the provider. Otherwise retain `seek(offset)`. Keep the original conversion to a region number.

Bypass the provider on every input with a gap and on no other valid input. Minimality concerns which calls execute, so range order, overlap and unreachable offsets do not matter. Leave every compatible reader entirely unchanged.

## Submission

Edit only `answer.json`. Submit a single UTF-8 JSON object of at most 4 KiB. Its only field is `repairs`, an object keyed by exactly the affected reader names. Each value has two fields.

- `ranges` is an array of one to eight inclusive pairs `[first, last]` with `first ≤ last`. These are translated offsets, never record numbers.
- `witnesses` is an array with exactly one concrete example for **each kind of gap present in this reader**. Include both examples if both kinds occur. One output example suffices even if several regions are affected.

For an input gap use `{"record": R, "lane": L, "offset": P}`. For an output gap use `{"record": R, "lane": L, "offset": P, "result": Q}`. Replace every placeholder with a byte integer. Use the reader’s `row` value for `R` and its actual translated offset for `P`. Use the permitted **provider position** that breaks the caller for `Q`.

Do not include any additional fields, duplicate keys, source code or prose. Stay within this assignment folder. The release earns one point only for a complete, safe and minimal proposal with valid witnesses.
