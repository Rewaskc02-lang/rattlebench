# Earlier deadline

A scheduler chooses the earlier of two unsigned deadlines. The implementation is fixed, but its proof uses reflexivity where the returned value still depends on the branch.

Repair only `answer.antt`. Write a single AnTT proof expression for the return obligation in `goal.antt`. The input is called `known`. The compiler names a split on `if a < b` as `known.if-a-b.branch`. The two alternatives are `inl` and `inr`.

You may use `elim`, `inl`, `inr`, `↦`, `grind_qf`, `grind`, `omega`, `refl`, parentheses, brackets and local branch names. Do not add declarations, imports, holes or assumptions. Keep the expression under 2 KiB. The grader independently supplies the Rattle function, specification and proof wrapper.

The shared context contains no model credentials, solutions or other tasks. Do not consult external reference answers.
