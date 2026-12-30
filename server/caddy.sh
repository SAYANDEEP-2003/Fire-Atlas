#!/bin/bash
# How the website is reached: https on DOMAIN, with a certificate that Caddy gets and renews by itself.
# setup.sh uses this file. It can also run alone, to give a running server new rules. It never asks for a body
# larger than a question to the assistant, and everything else is refused before it reaches the app.
set -euo pipefail
: "${DOMAIN:?DOMAIN is missing}"
cat > /etc/caddy/Caddyfile <<CADDY
{
	admin off
	servers {
		max_header_size 32KB
		timeouts {
			read_header 10s
			read_body 10s
			write 2m
			idle 2m
		}
	}
}
$DOMAIN {
	${CADDY_TLS:-}
	@question path /api/v1/day/*/chat
	@rest not path /api/v1/day/*/chat
	request_body @question {
		max_size 40KB
	}
	request_body @rest {
		max_size 1KB
	}
	header {
		Strict-Transport-Security "max-age=31536000"
		-Server
	}
	@outside path /api/v1/day/*/weather /api/v1/day/*/news /api/v1/day/*/chat
	reverse_proxy @outside 127.0.0.1:8001 {
		header_up X-Forwarded-For {remote_host}
	}
	reverse_proxy 127.0.0.1:8000 {
		header_up X-Forwarded-For {remote_host}
	}
}
CADDY
[ "${BASH_SOURCE[0]}" != "$0" ] || systemctl restart caddy
