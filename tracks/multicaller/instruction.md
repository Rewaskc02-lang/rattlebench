# Release review · Frame reservation

A transport library has changed the contract of its frame reservation function. The two provider releases pass their own checks. Four clients call this function. Your job is to identify exactly which clients lose a guarantee on upgrade and propose the smallest safe fallback for each.

Read `provider-old.txt`, `provider-new.txt` and the files in `clients/`. Each client file represents a separate crate. Identify clients by their filenames without `.rt`.

## Rules

- Payload size `x`, header size `y` and return value are bytes in 0 through 255. Addition in contracts uses mathematical integers. The clients' bounds guarantee that their own byte sum fits.
- A caller may supply any inputs satisfying its `requires`. The provider must accept every call. Every output permitted by all provider `ensures` clauses must satisfy all caller guarantees. Read × as “and”, ≡ as equality, and → as implication.
- Reason only from published guarantees. A witness can be hypothetical. The provider implementation is unavailable.
- Preserve the caller contracts. Modify no unaffected client. For an affected client, select one byte threshold `T` for this exact replacement body:

```rust
if x + y >= T { x + y } else { reserve(x, y) }
```

The fallback computes the exact frame length locally. Use it on every input where the original call loses a guarantee and **only** on those inputs. Each client may have a different threshold. Unlisted clients retain their original call.

## Submission

Edit only `answer.json` (UTF-8, maximum 4 KiB). Submit a single JSON object with a `repairs` object. Its keys must be exactly the affected client names. Each value must contain these two fields:

- `threshold` — a byte integer for the fallback above.
- `witness` — for an excluded input, use `{"x": X, "y": Y}`. For an output gap, use `{"x": X, "y": Y, "result": R}`. Replace the placeholders with byte integers. Use a client-valid input, and include a result only when the provider accepts the input but permits a result forbidden by the client.

No additional fields, code or prose. The release earns one point only if the affected set, witnesses, safety and minimality all pass. Do not read controls or seek answers outside this folder.
