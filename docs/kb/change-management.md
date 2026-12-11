# Change management

## Change types

- Standard: pre-approved low-risk changes with a documented procedure.
- Normal: requires CAB review for scheduled windows.
- Emergency: used only to restore service during a major incident; retrospective CAB within 48 hours.

## Freeze periods

Production freezes run during fiscal close and major release weekends. Only emergency changes are allowed in a freeze. The change calendar is published in the ITSM portal.

## Implementation checklist

1. Backout plan documented.
2. Monitoring alerts tuned for the change window.
3. Communication sent to affected stakeholders.
4. Post-implementation verification steps recorded in the ticket.

## Failed changes

If verification fails, execute the backout plan and open an incident linking the change record. Do not leave the environment in a partial state overnight without incident commander approval.
