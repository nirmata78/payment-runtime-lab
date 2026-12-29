-- One database per service, each with two roles. Keep the two blocks identical.
--   *_owner  owns the database. Migrations connect as this role.
--   *_app    is what the service connects as. It owns nothing, so it can't create or drop a table.
--
-- Runs once, as the superuser, when the data volume is empty. After a change: make down && make up
--
-- Each password is the role's own name. That is only acceptable because compose.yaml publishes the
-- port on 127.0.0.1 and all data is made up.

-- By default every role may connect to every database, including the two that PostgreSQL creates itself.
-- (template0 refuses everyone.)
REVOKE ALL ON DATABASE postgres, template1 FROM PUBLIC;

CREATE ROLE ledger_java_owner LOGIN PASSWORD 'ledger_java_owner';
CREATE ROLE ledger_java_app LOGIN PASSWORD 'ledger_java_app';
CREATE DATABASE ledger_java OWNER ledger_java_owner;
REVOKE ALL ON DATABASE ledger_java FROM PUBLIC;
-- TEMPORARY, because reconcile loads the PSP's file into a temporary table (architecture §7).
GRANT CONNECT, TEMPORARY ON DATABASE ledger_java TO ledger_java_app;

CREATE ROLE ledger_go_owner LOGIN PASSWORD 'ledger_go_owner';
CREATE ROLE ledger_go_app LOGIN PASSWORD 'ledger_go_app';
CREATE DATABASE ledger_go OWNER ledger_go_owner;
REVOKE ALL ON DATABASE ledger_go FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE ledger_go TO ledger_go_app;
