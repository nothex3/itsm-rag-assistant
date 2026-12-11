# SLA and support metrics

## Definitions

- First response time: timestamp from ticket create to first agent public comment.
- Resolution time: timestamp from ticket create to resolved status, excluding waiting-on-customer pauses.
- CSAT: optional survey sent after resolution; target average score is 4.5 / 5.

## Reporting

Weekly operations reviews cover P1 count, breached SLAs, reopen rate, and top categories. Dashboards live in the ITSM analytics workspace.

## Breach handling

When an SLA is about to breach, the watcher creates a reminder task for the assignee and notifies the queue manager. Chronic breaches in a category trigger a problem record.

## Continuous improvement

Problem management owns systemic fixes. Recurring incidents with the same root cause should reference a problem ticket rather than being closed as one-off incidents.
