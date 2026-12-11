# Password reset

## Self-service reset

Employees can reset their corporate account password through the identity portal at `https://id.example.com/reset`.

Steps:

1. Open the identity portal and choose **Forgot password**.
2. Enter the corporate email address.
3. Confirm the one-time code sent to the registered phone or authenticator app.
4. Set a new password that meets the complexity policy (minimum 12 characters, mixed case, number, symbol).
5. Sign in again on all active sessions. Old sessions are revoked automatically after a successful reset.

## Help desk assisted reset

If the employee cannot receive the one-time code, open an incident in the ITSM tool with category **Access / Password**. Verify identity using badge ID and manager confirmation before resetting. Temporary passwords expire in 24 hours and must be changed at first login.

## Common failures

- Locked account after five failed attempts: unlock in the identity admin console, then ask the user to wait two minutes.
- Expired password: the portal shows an expiry banner; use the same reset flow.
- Shared kiosk accounts must not use self-service reset; request a break-glass procedure from Security.
