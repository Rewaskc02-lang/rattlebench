"""Exhaust the finite contract models independently of the Rattle build."""

from tracks.contracts.cases import CASES, Case


def audit(case: Case) -> tuple[str, int, int]:
    caller, provider = case.caller, case.provider
    input_gaps = output_gaps = 0
    allowed = 0
    for x in range(256):
        for y in range(256):
            if not caller.accepts(x, y):
                continue
            allowed += 1
            if not provider.accepts(x, y):
                input_gaps += 1
                continue
            feasible = False
            mismatch = False
            for result in range(256):
                if provider.permits(x, y, result):
                    feasible = True
                    if not caller.permits(x, y, result):
                        mismatch = True
            if not feasible:
                raise ValueError(f"vacuous provider contract at {x}, {y}")
            output_gaps += int(mismatch)
    if not allowed:
        raise ValueError("empty caller domain")
    decision = "input_gap" if input_gaps else "output_gap" if output_gaps else "reuse"
    return decision, input_gaps, output_gaps


def main():
    for name, case in sorted(CASES.items()):
        decision, inputs, outputs = audit(case)
        print(f"{name}: {decision}, excluded inputs = {inputs}, "
              f"inputs with an output gap = {outputs}", flush=True)
        if decision != case.decision:
            raise SystemExit(f"Inconsistent label on {name}")
    print(f"All {len(CASES)} finite contract models agree with the answer key.")


if __name__ == "__main__":
    main()
