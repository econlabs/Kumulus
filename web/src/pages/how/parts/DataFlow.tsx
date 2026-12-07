/**
 * Part 3, where the data comes from and where Lena's work goes (SPEC 14.2, I3): the export is imported unchanged, the
 * pipeline writes its results next to it, Lena's work goes into her own database, and nothing writes back to the
 * Excel. With the import log of this run.
 */
import { useData } from '../../../data/context';
import styles from './parts.module.css';

export function DataFlow() {
  const { data } = useData();
  const imports = data.meta.imports ?? [];
  return (
    <>
      <div className={styles.diagram} role="img" aria-label="The export goes into kumulus.db; the pipeline writes its results and the app's data; the app reads kumulus.db and writes only workspace.db; a downloaded workspace.db goes back into the pipeline.">
        <div className={styles.box}>
          <strong>Claims export</strong>
          <span>The Excel file as received: 7 sheets and a README. Never changed.</span>
        </div>
        <div className={styles.box}>
          <strong>kumulus.db</strong>
          <span>
            <code>raw_*</code>: every sheet, row by row, unchanged. <code>tool_*</code>: the pipeline's links, work items,
            deadlines, checks and readings. <code>import_log</code>: file, SHA-256, rows.
          </span>
        </div>
        <div className={styles.box}>
          <strong>The app</strong>
          <span>Opens kumulus.db read-only in the browser, with the pipeline's results as one JSON file.</span>
        </div>
        <div className={styles.box}>
          <strong>workspace.db</strong>
          <span>
            Lena's work only: replies, handovers, calls, decisions, holds. In the browser's private storage; "Download my
            work" saves it, and the pipeline can read it back (<code>--workspace</code>).
          </span>
        </div>
      </div>
      <p className={styles.text}>
        Two databases, two owners. The pipeline owns kumulus.db and rebuilds it from the export on every run; the app never
        writes it. The app owns workspace.db and writes nothing else. Undo marks a row as undone and never deletes it, so the
        record of the morning is complete.
      </p>
      {imports.length > 0 && (
        <table className={styles.table}>
          <caption className={styles.note} style={{ textAlign: 'left' }}>
            Imports into kumulus.db in this run
          </caption>
          <thead>
            <tr>
              <th>File</th>
              <th>SHA-256</th>
              <th>Rows per sheet</th>
              <th>Issues</th>
            </tr>
          </thead>
          <tbody>
            {imports.map((imp) => (
              <tr key={imp.id}>
                <td>{imp.file}</td>
                <td>
                  <code title={imp.sha256}>{imp.sha256.slice(0, 12)}…</code>
                </td>
                <td>
                  {Object.entries(imp.rows)
                    .map(([tab, r]) => `${tab} ${r.inserted}`)
                    .join(', ')}
                </td>
                <td>{imp.issues.length || 'none'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
