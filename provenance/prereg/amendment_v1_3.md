# Rendered completion receipt audit amendment

This audit correction addresses [#845](https://github.com/CultureBotAI/MicroGrowAgents/issues/845)
after partial execution. It must be committed and tagged `agentic-prereg-v1.3`
before further model calls. Earlier tags and original attempts remain immutable.
This correction was informed by retained traces after the response was observed.

Run `f19f3234-8c62-4104-ab30-658b00cd4fe8` completed the three registered
specialists. The parent received the genome completion as a rendered native
`queued_command` attachment in `task-notification` mode before its final
structured output. The v1.2 parser recognized user-message receipts but ignored
this delivered attachment. All deposited artifact hashes, model identities,
role counts, child traces, and output-schema checks passed. The original
`INVALID_TRACE` record remains unchanged.

The amended parser also accepts that native attachment format when its rendered
system-reminder content contains the complete notification prompt. It requires
one task identity, one tool-call identity, and completed status. Queue-only,
unrendered, ambiguous, mismatched, failed, quoted, and late notifications cannot
satisfy the gate. Every receipt must still join its parent invocation and retained
child transcript before the matching final output. The exact three-role and
runtime completion requirements remain unchanged.

[carry_forward_v1_3.json](carry_forward_v1_3.json) pins every existing attempt by
run identity, canonical record hash, and its original commit, including attempts
from both previous execution tags and terminal failures. All pinned attempts and
artifact hashes must verify. It explicitly allowlists only the run above for the
new rendered-receipt re-certification, and only when its original errors are the
two receipt-join errors. The complete retained-trace audit must then pass. The
earlier scheduling-flag correction remains available under the v1.2 rule, so its
previously certified attempt is carried forward without rewriting its raw record.

The launcher, scorer, and registrar share this audited view and retain original
and effective status in `trace_audit.json`. There is no model rerun or new run
identity for either audit correction. Wrong-model attempts (#829), model failure
(#831), actual specialist omissions (#838), and the extra specialist (#842)
remain excluded and cannot fill required coverage. Incomplete accounts remain
incomplete.

Models, tasks, evidence, role instructions, sampling, budgets, retry policy,
scoring arithmetic, and decision rules are unchanged. The protocol changes are
the rendered-receipt parser, per-attempt commit pins for successive amendments,
the explicit re-certification allowlist, and the active tag/inventory paths.
