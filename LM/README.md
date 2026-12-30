# LM run archive

The task was to build a 3D ghost character from a reference image while preserving the reversed body orientation. The [timeline](timeline.md) follows the main thread and the uniform, limbs, and hair branches. [Run metadata](run.json) lists the recorded model, thread and turn identifiers, times, and event counts.

[trajectory.jsonl](trajectory.jsonl) contains one JSON object per recorded project event, ordered by completion time in UTC. Each record has an actor, a one-based sequence number within that actor, the recorded event ID, a type, and start and completion timestamps. Parallel commands can overlap. The actor and sequence fields recover each individual thread's order.

| Event | Count | Archived fields |
|---|---:|---|
| UserMessage | 1 | Original task |
| AgentMessage | 14 | Progress messages and results |
| CommandExecution | 194 | Argument vector, working directory, result, exit code, and captured output |
| ImageView | 28 | File name at the time of viewing, archived [snapshot](images/), dimensions, and SHA-256 |
| SubAgentActivity | 40 | Lifecycle and coordination events, branch name and thread ID |

The public export covers the four threads' completed user-visible events. It excludes runtime internals and unrelated local directory listings. The log uses `$PROJECT`, `$HOME`, and `$OTHER_PROJECT` as path placeholders. Some image paths changed or were overwritten during the run. The `snapshot` field points to the exact image recorded at that step, relative to the repository root. Six unsuccessful command results are retained.

The runtime truncated part of one Blender asset inspection before saving it. The event carries `output_truncated` and a link to the [complete asset inventory](../work/asset.json). The recorded output has not been reconstructed.

## Integrity

The [project manifest](project.sha256) covers the original project entries. Regular files use the SHA-256 of the file bytes. Symbolic links use the SHA-256 of the stored link target text. Run `python3 LM/verify.py` from a checkout with symbolic links enabled to verify the original files and the recorded image snapshots.
