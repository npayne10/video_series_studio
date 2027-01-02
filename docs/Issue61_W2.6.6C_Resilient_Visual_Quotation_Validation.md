# W2.6.6C — Resilient visual proposal quotation validation

A syntactically valid six-criterion AI response may contain an unsupported
or missing explicit shot quotation. Previously this rejected the entire
proposal and discarded the other useful observations. The affected
criterion now becomes Unknown with a clear explanation, the unverified
quote, image evidence and impact flags removed. Other validated criteria
are preserved. Unknown is not approval, correction or waiver, even for a
MASTER viewpoint. The resulting sanitized draft is cached and can be
reopened without further inference. Duplicate or missing criteria, missing
scope and contradictory impact flags still reject the entire response.

The revised prompt asks for empty shot_requirement unless an explicit
violation is proposed and exact contiguous source text is available.
Policy v3 separates the revised proposal cache from previous policies;
human-confirmed reviews remain compatible. No automatic retry, paid
request, Canon mutation or execution authority is introduced. The UI
lists the criteria remaining unknown and requiring manual review.
A previously rejected response was not cached and cannot be recovered
from this application; a new explicitly authorized request or manual
assessment is required. Do not repeatedly request AI to resolve one
unknown criterion; inspect it against the original shot instead.
