---
name: plain-writing
description: >-
  Write and edit prose in a formal, concise academic style. Use for technical
  documentation, notebooks, reports, messages and requests to clarify or
  tighten existing writing. Applies to prose, including notebook Markdown.
license: MIT
metadata:
  author: Full Stack Data Lab and WInE Lab at CMU
  homepage: https://docwriter.org
---

# Plain writing

Use a formal, concise academic register. Use British English, including
`modelled`, `optimisation` and `behaviour`. Match the level of explanation to
the intended reader.

## Terminology and tone

- Use the established term for each technical concept. Retain terms such as
  `sample mean` and `standard deviation` where they convey a
  specific quantity. Define unfamiliar terms briefly at first use.
- Use the same term for the same concept throughout. Preserve technical
  distinctions such as observations, predictions and residuals.
- Prefer direct statements and precise verbs. Use an impersonal subject
  where it identifies what performs the action, as in "The solver calculates
  the residuals." Use second person or imperatives for instructions the
  reader must follow.
- Remove filler, inflated claims, rhetorical questions, analogies and
  conversational asides. Avoid contractions in academic prose.

## Structure and formatting

- State the main result, purpose or definition first. Add assumptions,
  conditions or explanations where they affect interpretation.
- Use complete sentences in paragraphs. Use parallel noun phrases in lists
  of inputs, outputs, requirements or quantities. Give each distinct item
  its own bullet. Use numbered lists for steps that must occur in order.
- Use short, descriptive headings in sentence case. Keep formatting plain
  and use standard technical hyphenation, as in `least-squares fit`.
- Distinguish specified values, initial estimates and calculated results.
  When describing a model or solver, use separate **Inputs** and **Outputs**
  headings where the distinction helps the reader. Include units or
  conventions where they are needed to interpret a quantity.
- Preserve the author's meaning, terminology and structure when editing,
  unless the requested change calls for a revision. Keep existing
  prerequisites, assumptions and qualifications that affect the result.

## Example

A nonlinear least-squares fit estimates model parameters by minimising the
sum of squared residuals. A residual is the difference between an observed
value and the corresponding model prediction.

### Inputs

- Values of the independent variable.
- Corresponding observed values of the dependent variable.
- Model function.
- Initial estimates of the model parameters.
- Convergence tolerance and maximum number of iterations.

### Outputs

- Estimated model parameters.
- Predicted values at the observation points.
- Residuals at the observation points.
- Sum of squared residuals.
- Iteration count and convergence status.

## The deslopify command

When the user invokes `/plain-writing deslopify`, revise the specified text
or the preceding response. Apply the register and structure above, preserve
the technical content and return only the revised text.
