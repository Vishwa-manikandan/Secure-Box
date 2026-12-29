#!/bin/sh
# Writes .env.production with fresh random keys. It never overwrites a file,
# because losing these keys means losing access to the data.
#
#   sh infra/new-env.sh scan.example.com you@example.com
set -eu

if [ $# -ne 2 ]; then
  echo "Usage: sh infra/new-env.sh DOMAIN EMAIL" >&2
  exit 2
fi
case $1 in
  *[!A-Za-z0-9.-]* | "") echo "Give the domain alone, such as scan.example.com" >&2; exit 2 ;;
esac
case $2 in
  *[!A-Za-z0-9.@_+-]* | "") echo "Give a plain email address" >&2; exit 2 ;;
esac

file=$(dirname "$0")/../.env.production
if [ -e "$file" ]; then
  echo ".env.production exists already. Edit it, or move it away first." >&2
  exit 1
fi

umask 077
{
  cat <<EOF
# Secrets of this server. Keep a copy in a safe place and never commit this file.
SITE_DOMAIN=$1
ACME_EMAIL=$2

POSTGRES_PASSWORD=$(openssl rand -hex 32)
SECUREBOX_SECRET_KEY=$(openssl rand -hex 48)
# Encrypts the GitHub tokens that people connect. Without it they cannot be read again.
SECUREBOX_GITHUB_CREDENTIALS_KEY=$(openssl rand -base64 32 | tr '+/' '-_')

# Set this to false to close sign-up after your team has joined.
SECUREBOX_REGISTRATION_ENABLED=true

# Email for confirming addresses and resetting passwords. Fill in the values of
# your mail provider. Without them, only the operator can reset a password.
SECUREBOX_SMTP_HOST=
SECUREBOX_SMTP_PORT=587
SECUREBOX_SMTP_SECURITY=starttls
SECUREBOX_SMTP_USERNAME=
SECUREBOX_SMTP_PASSWORD=
SECUREBOX_MAIL_FROM=
EOF
} >"$file"
echo "Wrote .env.production. Add your mail provider's values, then start Securebox."
