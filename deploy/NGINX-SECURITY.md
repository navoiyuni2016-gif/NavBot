# LAN Nginx request limits

The current deployment serves NAVBOT on loopback8081 and exposes only LAN HTTP
through Nginx. The files here do not configure TLS or change UFW. Do not publish
the site on the Internet as a result of installing these files.

Install navbot-nginx-lan.conf at /etc/nginx/sites-available/navbot. The standard
Ubuntu configuration includes sites-enabled inside its http context; the zone
definitions at the top must remain outside the server block. Keep only one
enabled link to this file. Back up the original site first. Never reload before
`nginx -t` succeeds. If validation fails, restore the original site; the running
Nginx configuration remains unchanged until a reload. The existing NAVBOT
backup script captures this whole site file, including its zone definitions.

## University-only access via the subdomain

Use `navbot.tsuull.uz` as the internal name. In the university's internal DNS,
point it to `172.20.30.31` when Nginx terminates HTTPS on the NavBot server.
If Kerio terminates HTTPS, point it to Kerio's LAN listener instead and keep
`172.20.30.31` as the backend. The TLS certificate must match
`navbot.tsuull.uz` and be trusted by the kiosk, TVs and staff browsers.

Keep the listener and forwarding policy LAN-only. On Kerio, verify that no
WAN listener, destination NAT or reverse-proxy rule exposes NavBot. Reject
connections from outside the approved university VLANs, including public IPv6
where present. On the NavBot host, permit the verified LAN client networks when
they connect directly, or only the trusted Kerio proxy when it terminates
HTTPS. Keep the app's port 8081 bound to loopback. A private DNS record or a
`server_name` match by itself does not enforce this network boundary.

Keep existing kiosk and TV URLs available on the LAN during the move. First
verify internal DNS and HTTPS from the staff, kiosk and TV networks; then
update the devices to the subdomain (`/kiosk`, `/tv`, `/tablo?id=1`).
The bare host path `/` returns HTTP 404. Staff open `/login` explicitly;
configure Info KeyOS with `/kiosk` rather than the bare host. Staff can keep
using `http://172.20.30.31/login` on the LAN while the internal DNS and HTTPS
path are verified. Use an external connection with no university VPN to verify
that both HTTP and HTTPS access to the application are denied.

A Telegram Mini App opened on a phone must reach this same internal URL to
load. Restricting the site to LAN users also restricts the Mini App to devices
that can reach the university network. The server's outbound Telegram bot
connection is independent of inbound website exposure.

Limits:

- Login POST endpoint:10 requests/minute per source IP, burst10, excess429.
  Nginx limits all requests to that exact endpoint, not just failed passwords.
  The application retains its separate account-based failed-login limits.
- Concurrent requests:32/source IP. NAT-sharing clients share this allowance;
  monitor429 responses before increasing limits.
- Body16MiB, header/body/send idle timeouts, server version hidden.
- Uploads, TV polling and normal APIs have no generic request-per-second limit,
  preserving sequential500-file audio batches. Authentication and application
  upload type/size/count checks remain necessary. This is not malware scanning
  or a complete denial-of-service defence.

The real-process test was run with upstream Nginx1.26.3 compiled in an isolated
workspace, using a test HTTP backend. It checks login limiting (including spoofed
forwarding headers),500 sequential uploads, polling, oversized-body rejection,
32 active connections/429 overflow and recovery, and hidden server versions.
Run `python3 tests/nginx-security.py --nginx /usr/sbin/nginx` to repeat on the
target. Validate on the installed Ubuntu Nginx1.24 as well. Check `nginx -t`, then reload and confirm GET/login,
GET/api/me and authenticated workflows. Do not use `curl -I`: app HEAD is not
implemented. Never test rate limits with real passwords or deliberately trigger
account lockout. Use empty JSON requests from loopback if a controlled rate test
is needed, and wait for the limiter to refill afterward.

This file is for the current single LAN server, not a template to overwrite
an already configured TLS site. When HTTPS is installed, carry the same zones
and login/connection limits into the443 server while preserving certificates.

### Public Telegram Mini App on a separate entry point

For access outside the university network, use a separate HTTPS host, for example
`mini.navbot.tsuull.uz`. Keep the staff host `navbot.tsuull.uz` and its Nginx
listener off the WAN. The optional `navbot-mini.service` serves only the Mini
App on loopback `8086`, using the existing database. Match its service user and
group to the installed NavBot unit. The unit follows the main NavBot service
when it is stopped, including during backups.

Route only the separate Mini App HTTPS host in Kerio to the dedicated Nginx
listener at `172.20.30.31:8094` from `navbot-nginx-mini.conf`. Allow that backend
port only from the Kerio proxy, preserve the original Host, and use a trusted
certificate for the Mini App host. Tune the example API rate limit to observed
traffic if Kerio presents all requests under a single source IP.

Validate the new site with `nginx -t` before reload. From an external network,
check that `/student` loads and that `/login`, `/admin`, `/kiosk`, `/tv`, and
`/api/settings` return 404 on the Mini App host. Verify that the staff host
remains unreachable externally. Only then set the same
`https://mini.navbot.tsuull.uz/student` URL in the NavBot Telegram integration
and BotFather where applicable. Open it in the actual Telegram app and verify
that a linked student can read their own requests. Preserve the existing bot
token and database.
