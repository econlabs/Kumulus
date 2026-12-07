/**
 * One whole split into parts (dataviz "segmented bar"): widths proportional to the values, a 2 px gap between parts,
 * square corners (17.6). The tall variant prints each part's share inside when it fits and has a legend below;
 * the thin variant is a meter. Every part names itself on hover and focus; a part with a link opens it.
 */
import { Link } from 'react-router';
import styles from './SegmentedBar.module.css';

export interface Segment {
  id: string;
  label: string;
  value: number;
  /** A colour token, e.g. 'var(--good)'. */
  color: string;
  /** White or ink text inside the part, by the fill's lightness. */
  textOnFill?: 'light' | 'dark';
  /** Where a click on the part goes (Claims filtered to it, I7). */
  to?: string;
}

interface SegmentedBarProps {
  segments: Segment[];
  /** What the whole bar is, for screen readers ("Work status of 249 work items"). */
  label: string;
  variant?: 'tall' | 'thin';
  legend?: boolean;
  /** A line above the bar that states what it shows. */
  caption?: string;
}

const pct = (value: number, total: number) => (total ? Math.round((value / total) * 100) : 0);

export function SegmentedBar({ segments, label, variant = 'tall', legend = variant === 'tall', caption }: SegmentedBarProps) {
  const total = segments.reduce((n, s) => n + s.value, 0);
  const visible = segments.filter((s) => s.value > 0);
  const summary = segments.map((s) => `${s.label} ${s.value}`).join(', ');
  const legendList = legend && (
    <ul className={styles.legend}>
      {segments.map((s) => (
        <li key={s.id}>
          <span className={styles.swatch} style={{ background: s.color }} aria-hidden="true" />
          {s.label} <strong className="tabular">{s.value}</strong>
        </li>
      ))}
    </ul>
  );
  return (
    <div className={styles.wrap}>
      {caption && <p className={styles.caption}>{caption}</p>}
      {/* With links inside, the bar is a group of links (a picture may not hold controls); otherwise one picture. */}
      <div
        className={`${styles.bar} ${styles[variant]}`}
        role={segments.some((s) => s.to) ? 'group' : 'img'}
        aria-label={`${label}: ${summary}`}
      >
        {visible.map((s) => {
          const share = pct(s.value, total);
          const body = variant === 'tall' && share >= 8 ? <span className={styles.inside}>{share}%</span> : null;
          const style = { flexGrow: s.value, background: s.color, color: s.textOnFill === 'dark' ? 'var(--ink)' : '#ffffff' };
          const title = `${s.label}: ${s.value} (${share}%)`;
          // The link's name is the part's label and count, then the share it shows (so the visible text is in it).
          return s.to ? (
            <Link key={s.id} to={s.to} className={styles.part} style={style} title={title}>
              <span className="visually-hidden">
                {s.label}: {s.value},{' '}
              </span>
              {body ?? <span className="visually-hidden">{share}%</span>}
            </Link>
          ) : (
            <span key={s.id} className={styles.part} style={style} title={title}>
              {body}
            </span>
          );
        })}
        {total === 0 && <span className={styles.empty} />}
      </div>
      {legendList}
    </div>
  );
}
