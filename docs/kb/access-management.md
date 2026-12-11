# Access management

## Joiner-mover-leaver

Access follows the joiner-mover-leaver lifecycle driven by HR events:

- Joiner: base applications are provisioned automatically.
- Mover: role changes trigger access reviews within two business days.
- Leaver: accounts are disabled within one hour; privileged sessions are killed immediately.

## Access requests

Request additional application access via the catalog. Include business justification and duration. Temporary access auto-expires on the end date.

## Privileged access

Privileged accounts must use a PAM vault. Standing admin rights on production are prohibited. Break-glass accounts are sealed and audited weekly.

## Recertification

Managers recertify direct reports' access quarterly. Unconfirmed entitlements are revoked after a 14-day grace period.
