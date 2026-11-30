# MVC study protocol template

Status: template only. No school, participant, reviewer, legal approval or
effectiveness result has been supplied. Replace every bracketed value during
G0 and freeze the protocol before recruitment.

## A2 instructional effectiveness

- **Design owner and independent evaluation lead:** [name / organization]
- **School, cohort, classes and inclusion/exclusion rules:** [scope]
- **Primary outcome and delayed measurement window:** [curriculum aligned transfer/retention outcome, 7–14 days]
- **Usual-practice comparator:** [prespecified description]
- **Intervention workflow/version:** [content, model, deployment, vendor]
- **Smallest meaningful effect:** [numeric value and units]
- **Allocation unit, blocks and contamination plan:** [learner/class/school]
- **Variance, ICC (if clustered), alpha, power and attrition assumptions:** [values]
- **Allocation artifact and freeze timestamp:** [restricted path/checksum]
- **Scoring rubric, blinded assessor and agreement sample:** [details]
- **Authorization references:** [school / legal / ethics / data-processing IDs]
- **Analysis version:** [code commit/checksum]

Required result fields are `data_kind=AUTHORIZED_REAL_STUDY`,
`protocol_version`, `primary_outcome`, `meaningful_effect`, participant and
cluster IDs, arm, completion status and the primary outcome. The local
analyzer keeps incomplete rows in attrition and computes a cluster-summary
difference with an uncertainty interval. A result is descriptive and cannot
close A2 until the independent reviewer accepts the frozen protocol and the
authorized real dataset.

## A6 paired teacher time and quality

- **Product owner and independent evaluation lead:** [name / organization]
- **Teachers, task bundle and counterbalanced order:** [scope]
- **Manual and application conditions:** [exact versions and assistance limits]
- **Recurring task weights/frequency:** [prespecified values]
- **Active-time definition and idle/waiting treatment:** [instrumentation]
- **Quality rubric, blind reviewer and unacceptable-loss rule:** [details]
- **Reduction threshold:** [at least 0.30 unless changed before collection]
- **Minimum quality floor:** [numeric value]
- **Onboarding, failed, abandoned and rework accounting:** [details]
- **Authorization references:** [school / legal / data-processing IDs]
- **Analysis version:** [code commit/checksum]

Required rows contain teacher/task IDs, `MANUAL` or `APP`, active and elapsed
milliseconds, quality score and a completion status. The local analyzer pairs
within teacher and task, retains excluded/abandoned rows in its accounting,
reports median and teacher-level uncertainty, and keeps `criterion_met=false`
unless the input is explicitly marked `AUTHORIZED_REAL_STUDY`. A quick demo or
synthetic session therefore cannot become an A6 claim.
