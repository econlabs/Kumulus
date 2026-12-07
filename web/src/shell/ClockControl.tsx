/**
 * The simulated clock in the top bar (SPEC 14.3): the time it shows, and a popover "Simulate the day" with a
 * slider in 5-minute steps and quick jumps to the moments that matter (all taken from the data).
 */
import { Popover, Slider } from 'radix-ui';
import { ChevronDown, Clock3 } from 'lucide-react';
import { formatDay, formatTime } from '../domain/time';
import { CLOCK_STEP, useClockStore } from '../state/clock';
import { useClock, useClockRange } from '../state/useClock';
import styles from './ClockControl.module.css';

export function ClockControl() {
  const clock = useClock();
  const setOffset = useClockStore((s) => s.setOffset);
  const { range, jumps } = useClockRange();
  const label = `${formatDay(clock.now)}, ${formatTime(clock.now)}`;
  const moveTo = (min: number) => setOffset(Math.min(Math.max(min, range.min), range.max) - range.snapshot);

  return (
    <Popover.Root>
      <Popover.Trigger className={styles.trigger} aria-label={`Simulated time ${label}. Simulate the day`}>
        <Clock3 size={16} strokeWidth={1.75} aria-hidden="true" />
        <span className="tabular">{label}</span>
        <ChevronDown size={14} strokeWidth={1.75} aria-hidden="true" />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content className={styles.panel} align="end" sideOffset={8} collisionPadding={16}>
          <p className={styles.heading}>Simulate the day</p>
          <p className={styles.now}>
            <span className="tabular">{formatTime(clock.now)}</span> <span className={styles.day}>{formatDay(clock.now)}</span>
          </p>
          <Slider.Root
            className={styles.slider}
            min={range.min}
            max={range.max}
            step={CLOCK_STEP}
            value={[clock.now]}
            onValueChange={([v]) => v !== undefined && moveTo(v)}
          >
            <Slider.Track className={styles.track}>
              <Slider.Range className={styles.range} />
            </Slider.Track>
            <Slider.Thumb className={styles.thumb} aria-label="Simulated time" aria-valuetext={label} />
          </Slider.Root>
          <div className={styles.ends}>
            <span>{`${formatDay(range.min)}, ${formatTime(range.min)}`}</span>
            <span>{`${formatDay(range.max)}, ${formatTime(range.max)}`}</span>
          </div>
          <ul className={styles.jumps} aria-label="Jump to">
            {jumps.map((j) => (
              <li key={j.at}>
                <button type="button" onClick={() => moveTo(j.at)} aria-pressed={j.at === clock.now}>
                  {j.label}
                </button>
              </li>
            ))}
          </ul>
          <p className={styles.note}>
            The clock doesn&apos;t run by itself, and it can&apos;t move back behind your last action. To replay the morning,
            use Start the morning again.
          </p>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
