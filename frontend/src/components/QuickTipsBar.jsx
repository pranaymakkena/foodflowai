import React, { useState } from 'react';
import { Lightbulb, ChevronDown, ChevronUp } from 'lucide-react';

/**
 * Reusable Quick Tips Bar Component
 * Shows helpful tips relevant to the current page
 * Collapsible for better UX
 */
export default function QuickTipsBar({ title = "💡 Quick Tips", tips = [], narrow = false }) {
  const [isOpen, setIsOpen] = useState(true);

  if (!tips || tips.length === 0) return null;

  return (
    <div className="w-full bg-gradient-to-r from-blue-50 to-indigo-50 rounded-2xl border-2 border-blue-100 p-4 sm:p-5 mb-5">
      {/* Header */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between cursor-pointer"
      >
        <div className="flex items-center gap-3">
          <Lightbulb className="w-5 h-5 text-blue-600 flex-shrink-0" />
          <h3 className="font-black text-blue-900 text-base sm:text-lg">{title}</h3>
        </div>
        {isOpen ? (
          <ChevronUp className="w-5 h-5 text-blue-600 flex-shrink-0" />
        ) : (
          <ChevronDown className="w-5 h-5 text-blue-600 flex-shrink-0" />
        )}
      </button>

      {/* Tips Grid */}
      {isOpen && (
        <div className={`grid grid-cols-1 sm:grid-cols-2 ${narrow ? '' : 'lg:grid-cols-4'} gap-3 mt-4`}>
          {tips.map((tip, i) => (
            <div
              key={i}
              className="bg-white p-3 rounded-xl border border-blue-200 hover:shadow-md transition-all"
            >
              <div className="flex items-start gap-2">
                <span className="text-2xl flex-shrink-0">{tip.icon}</span>
                <div className="min-w-0">
                  <p className="font-black text-blue-900 text-base sm:text-sm">{tip.title}</p>
                  <p className="text-sm sm:text-xs text-stone-600 mt-1">{tip.desc}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
