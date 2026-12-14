---
name: python-style
description: Apply the repository's Python conventions when writing or editing Python files or notebook code cells.
---

# Python style

## Required type hints and formatting

Always annotate every function and method in Python files, tests and notebook code cells. Annotate all parameters except `self` and `cls`, and always annotate the return type, including `-> None`. Annotate public attributes, dataclass fields and protocol members. Use quoted forward references where needed to avoid import cycles.

Always run Black on each edited `.py` file and each `.ipynb` file with changed Python cells before handing off. Use four spaces for indentation and keep Black's default line length target of 88 characters. Run the applicable command from the repository root.

```sh
uvx black path/to/solver.py
uvx --with black nbqa black path/to/notebook.ipynb
```

Use `uv` for project dependencies and `uvx` for standalone Python tools.

## Function calls

Always write calls with two or more arguments across multiple lines, even when the call fits on one line. Put one argument on each line and place the closing parenthesis on its own line. Keep a trailing comma after the last argument so Black preserves the layout.

```python
result = solve_linear_system(
    matrix=matrix,
    rhs=rhs,
    tolerance=1e-8,
    max_iterations=20,
)
```

## Names and structure

- Give each function and class one clear job. Extend existing abstractions when they fit and introduce new ones when the code needs them.
- Use verbs in function names, such as `solve_linear_system` and `build_sparse_matrix`. Name collections and arrays for what they store and how they are laid out, such as `row_indices` and `column_offsets`.
- Use `n` for a count owned by a named collection, such as `matrix.rows.n`. Use `n_rows` for a local variable or a result field that needs to stand on its own.
- Prefer direct attribute paths such as `state.residual`. Use local names when they make a repeated expression easier to read, and keep changes to solver state visible.

## Docstrings

Use docstrings for API documentation. State the purpose and behaviour of the module, class or function. Document its parameters, attributes and return values where applicable. Include implementation notes when they help explain the code. Keep tutorial narrative and references to lessons, notebooks and other teaching material out of docstrings.

Use NumPy style for every docstring, with underlined sections such as `Parameters`, `Returns`, `Attributes` or `Notes` where useful. In `Parameters`, write `name : type` and indent the description on the next line. Refer to code names in plain text or backticks.

## Notebooks

Keep the equations and code that teach each step in view. Put shared code or details that obscure the lesson in Python modules. Preserve the notebook prose during code edits unless the user requests a prose change, and flag any discrepancy between the prose and implementation.

## Numerical code

Define symbols and document units, array shapes and assumptions where they affect the calculation. Keep CPU and GPU inputs, outputs and convergence criteria comparable. Explain any differences in precision and data transfer. Check numerical agreement on a small reference case with tolerances suited to each precision. Measure the effect of performance changes.

Let unexpected errors surface where they occur. Use explicit checks for required contracts, solver outcomes such as non-convergence, and device requirements. Place checks at the point where they are needed and keep repeated validation out of the solver's inner loops.
