# VPN access

## Who needs VPN

Remote staff and contractors connect to internal systems through the company VPN. Access is granted after HR onboarding completes and the manager approves the **Network / VPN** catalog request.

## Client setup

1. Install the approved VPN client from the software center (not from third-party websites).
2. Import the configuration profile named `corp-remote`.
3. Authenticate with corporate SSO plus MFA.
4. Confirm the tunnel status shows **Connected** and that the DNS suffix `corp.example` resolves.

## Troubleshooting

- MFA timeout: refresh the authenticator seed or request a temporary bypass from the Security on-call (max 4 hours).
- Split tunnel missing an application: open a change request; do not disable the tunnel.
- Certificate errors usually mean the device clock is wrong or the root CA package is outdated. Reinstall the company root certificates from the software center.

## Offboarding

When employment ends, VPN groups are removed automatically by the joiner-mover-leaver workflow within one hour of HR status change. Emergency revoke is available from the Security playbook.
