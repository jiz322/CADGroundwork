# Does the framework help an AI agent?

A stronger model of the part and a stronger process for editing it are separate results. Use paired tasks to distinguish them.

## Before giving the agent the task

Pick an already working part and a task whose answer depends on a neighbouring part. Record the starting geometry, explicit functional requirements, critical dimensions, poses and allowed changes. Reserve unseen edits and a geometric witness for independent assessment. Include a case where the correct answer is to reject an edit.

| Condition | Material the agent receives |
|---|---|
| A | Ordinary parametric Python source, assembly references and written task |
| B | Same initial geometry and task, with named dimensions, masters, placements and interface definitions |
| C | B plus executable probes, feature selection, regression feedback and the review guide |

Use the same model, effort, time and tool budget. Start clean sessions with no cross-condition answers. Rotate order over repeated tasks. If the original CAD is already structured, label a B versus C comparison honestly. Keep scoring checks outside the candidate workspace. Make the key requirements visible in every condition. Hold back the evaluator's specific test cases.

## What to measure

1. **Primary** — fraction of tasks solved on the hidden edits, across every linked placement, without an unintended datum change, lost support or interference. Count invalid builds and false claims of success as failures. Score correct rejections separately.
2. **Engineering** — first failed stage, worst dimensional error and signed fit margin, unintended changes to the nominal assembly, missed or wrongly selected edges.
3. **Effort** — authoring time for the adapter and checks, agent retries, human interventions, elapsed time, tool calls and token counts where available. Keep unavailable measurements blank.
4. **Transfer** — code reusable without new part names or exceptions, time to adapt a second family, and unseen failures found by someone other than the builder.

Use [the round form](round.md) for predictions and evidence. A script fixing known failures is a regression result. An AI advantage needs comparable agent trials. A useful publication candidate has a reproducible failing example, an inspectable repair and an independent application that can run with the same package.
