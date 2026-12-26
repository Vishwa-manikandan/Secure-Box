"use client";
import { useId, useState, type CSSProperties } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import type { CardFinish } from '@/types';
import { cn } from '@/lib/utils';

export interface WalletCard {
  id: string;
  name: string;
  /** Shown at the right of the visible strip, e.g. a count. */
  mark: string | number;
  detail: string;
  markDetail: string;
  finish: CardFinish;
}

interface WalletProps {
  cards: WalletCard[];
  value: string | number;
  label: string;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}

const POCKET =
  'M3 32 Q3 3 32 3 H112 C158 3 164 36 220 36 C276 36 282 3 328 3 H408 Q437 3 437 32 V204 Q437 233 408 233 H276 Q266 233 264 222 L262 212 Q260 200 248 200 H192 Q180 200 178 212 L176 222 Q174 233 164 233 H32 Q3 233 3 204 Z';

export const Wallet = ({ cards, value, label, selectedId, onSelect }: WalletProps) => {
  const [open, setOpen] = useState(false);
  const gradient = useId();
  const isRaised = (card: WalletCard) => open || card.id === selectedId;

  return (
    <div className="wallet-frame">
      <div
        className="wallet"
        style={{ '--rows': cards.length, '--raised': cards.filter(isRaised).length } as CSSProperties}
      >
        {cards.map((card, row) => (
          <button
            key={card.id}
            type="button"
            className={cn('wallet-card', `finish-${card.finish}`)}
            style={{ '--row': row, '--above': cards.slice(0, row).filter(isRaised).length } as CSSProperties}
            data-raised={isRaised(card)}
            aria-pressed={card.id === selectedId}
            aria-label={`${card.name}, ${card.markDetail}, ${card.detail}`}
            onClick={() => onSelect(card.id === selectedId ? null : card.id)}
          >
            <span className="wallet-card-top">
              <span>{card.name}</span>
              <span className="tabular-nums">{card.mark}</span>
            </span>
            <span className="wallet-card-more">
              <span>{card.detail}</span>
              <span>{card.markDetail}</span>
            </span>
          </button>
        ))}

        <div className="wallet-pocket">
          <svg viewBox="0 0 440 236" aria-hidden="true">
            <defs>
              <linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="#ffffff" />
                <stop offset="1" stopColor="#e3e5ea" />
              </linearGradient>
            </defs>
            <path d={POCKET} fill={`url(#${gradient})`} stroke="#c6c9d0" strokeWidth="6" />
          </svg>
          <div className="wallet-total" aria-live="polite">
            <p className="wallet-value">{value}</p>
            <p className="wallet-label">{label}</p>
          </div>
          {cards.length > 0 && (
            <button
              type="button"
              className="wallet-tab"
              aria-expanded={open}
              aria-label={open ? 'Tuck cards in' : 'Pull cards out'}
              title={open ? 'Tuck cards in' : 'Pull cards out'}
              onClick={() => setOpen(!open)}
            >
              {open ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
