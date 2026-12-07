/**
 * Buttons (17.2): primary filled in ink, secondary as text in ink. The label says what happens (17.7). A disabled
 * button can carry the reason it is disabled, shown next to it.
 */
import type { ButtonHTMLAttributes, ReactNode } from 'react';
import styles from './Button.module.css';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'quiet';
  icon?: ReactNode;
}

export function Button({ variant = 'secondary', icon, children, className, ...rest }: ButtonProps) {
  return (
    <button type="button" className={`${styles.button} ${styles[variant]} ${className ?? ''}`} {...rest}>
      {icon}
      {children}
    </button>
  );
}
