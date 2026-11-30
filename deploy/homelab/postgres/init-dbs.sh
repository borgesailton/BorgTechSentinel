#!/bin/sh
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${ZABBIX_DB_USER}') THEN
            CREATE ROLE "${ZABBIX_DB_USER}" LOGIN PASSWORD '${ZABBIX_DB_PASSWORD}';
        END IF;
    END
    \$\$;

    SELECT 'CREATE DATABASE "${ZABBIX_DB_NAME}" OWNER "${ZABBIX_DB_USER}"'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${ZABBIX_DB_NAME}')\gexec
EOSQL
