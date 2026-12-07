/**
 * The workspace schema: the same file the pipeline reads back with --workspace (P18), imported as text so app and
 * pipeline can never disagree on a table.
 */
import schemaSql from '../../../prep/kumulus_prep/workspace/schema.sql?raw';

export const WORKSPACE_SCHEMA_SQL: string = schemaSql;

/** The schema version written into app_session ('schema'); the pipeline checks it. */
export const WORKSPACE_SCHEMA_VERSION = '1';
