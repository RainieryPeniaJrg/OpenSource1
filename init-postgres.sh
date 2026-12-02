#!/bin/bash
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
# Create missing AxionERP databases without changing existing databases or credentials.
# The cluster locale is inherited; no platform-specific locale is assumed.

set -euo pipefail
: "${POSTGRES_USER:?POSTGRES_USER must name the existing cluster owner}"

psql -X -v ON_ERROR_STOP=1 --set=owner="$POSTGRES_USER" --username "$POSTGRES_USER" --dbname postgres <<'EOSQL'
SELECT pg_advisory_lock(672419880013);
SELECT format('CREATE DATABASE %I OWNER %I ENCODING %L TEMPLATE template0', name, :'owner', 'UTF8')
FROM (VALUES ('AxionERP_App'), ('AxionERP_Identity')) AS required(name)
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = required.name)
\gexec
SELECT pg_advisory_unlock(672419880013);
EOSQL

echo "Databases AxionERP_App and AxionERP_Identity are available; existing data and ownership were preserved."
