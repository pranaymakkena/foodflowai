import React from 'react';

/**
 * A green rupee note with a ₹ sign. There is no rupee emoji, so this stands in
 * for 💰/💵. Sized in em, so it follows the font size of whatever holds it.
 */
export default function RupeeIcon({ className = '' }) {
  return (
    <span
      aria-hidden
      className={`inline-flex items-center justify-center align-middle rounded-[0.18em] border-[0.07em] border-emerald-700 bg-emerald-100 text-emerald-700 font-black leading-none shadow-sm ${className}`}
      style={{ width: '1.35em', height: '0.9em', fontSize: '0.85em' }}
    >
      <span style={{ fontSize: '0.7em' }}>₹</span>
    </span>
  );
}
