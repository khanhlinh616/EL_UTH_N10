#!/bin/sh
set -eu

DOMAIN="${CK_DOMAIN:-localhost}"
MAX_UPLOAD_MB="${CK_MAX_UPLOAD_MB:-25}"
AUTH_USER="${CK_BASIC_AUTH_USER:-}"
AUTH_HASH="${CK_BASIC_AUTH_HASH:-}"

{
  printf '%s {\n' "$DOMAIN"
  cat <<'EOF'
    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
        Referrer-Policy "strict-origin-when-cross-origin"
        -Server
    }

    handle /healthz {
        reverse_proxy app:8000
    }

    route {
EOF
  if [ -n "$AUTH_USER" ] && [ -n "$AUTH_HASH" ]; then
    printf '        basic_auth {\n'
    printf '            %s %s\n' "$AUTH_USER" "$AUTH_HASH"
    printf '        }\n'
  fi
  printf '        request_body {\n'
  printf '            max_size %sMB\n' "$MAX_UPLOAD_MB"
  printf '        }\n'
  printf '        reverse_proxy app:8000\n'
  printf '    }\n'
  printf '}\n'
} > /etc/caddy/Caddyfile

exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
