#!/bin/sh
set -eu
umask 077
set -C
{
  printf 'SECRET_KEY=%s\n' "$(openssl rand -hex 48)"
  printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 32)"
} > .env
