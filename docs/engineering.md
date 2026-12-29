# How to review an engineering change

A change earns its place when it improves the required behaviour while preserving the interfaces that make that behaviour possible. Start with the current design and a simpler alternative.

## Five questions before construction

1. Which job will the part do better, in what pose and under which load?
2. What is the most credible failure, and which adjacent part would show it first?
3. Could the unchanged design, a simpler profile or an assembly adjustment achieve the same result?
4. Which measured result would reverse the recommendation?
5. What is still unknown about dimensions, contact, material, process or use?

Use the answers to select tests. An increase in a global score can conceal failure at a single joint.

## Review the affected interfaces

| Concern | Evidence worth collecting |
|---|---|
| Useful geometry | Relative displacement against an unchanged datum. Include left and right installations. |
| Load path | Draw force entry, reactions and the weakest section. Repeat at matched loads and alternate support conditions. |
| Bearings and location | Identify locating faces and free axes. Check shoulders, axial stacks, tolerance extremes and retention. |
| Fasteners | Verify grip, head and tool paths, land area, thread engagement and how load transfers if a seat moves. |
| Moving parts | Compare limiting poses, tracking, swept paths and travel under the same load. |
| Contact and wear | Measure actual support and interference separately. Check loss of contact as well as excessive compression. |
| Recovery | Include credible failed motions, external contacts, protective features and service after a fault. |
| Assembly | Demonstrate installation and removal order, access and bought-part envelopes. |
| Variation | Include asymmetric parts, tolerance extremes, heating, repeated assembly and relevant physical evidence. |
| Cost and mass | Count the complete installed change, transferred costs, setup and replacement work. |
| Edges and transitions | Examine roots, narrow lands, abrupt thickness changes and inaccessible corners. Record open edges and justify exceptions. |

## Build a profile that can be edited

Keep a single source for each shared dimension. Distinguish a master drawing from its placed occurrences. Derive related faces from functional datums. Prefer a continuous outline or pocket when a shelf was introduced by overlapping blocks. Inspect the unfinished profile before rounding its edges. Check sections on each side of the junction.

Select an edge by its predicted local position, direction, length, curve type and support surfaces. Fail a missing or ambiguous target. Never skip a failed feature, silently clamp an input, substitute a frozen solid or pick a nearby edge to keep a build green. If a different coordinate frame corrects numerical instability, restore the installation transform and record the retry.

## Four separate decisions

| Question | A useful counterexample |
|---|---|
| Did construction survive native and STEP checks? | One mirrored hand fails a blend after exchange. |
| Did the commanded surface move and the datum stay fixed? | An internal partition moves but the external wall stays put. |
| Are the interfaces still correct? | A washer loses support while the Boolean overlap remains zero. |
| Can the hardware advance? | A valid seated model lacks load, tolerance or service evidence. |

Compare the original control, immediate parent and proposed change at matched settings. Keep the worst loss, failed solutions, unanswered questions and the next useful measurement. Engineering judgement stays with the project owner and reviewer.
